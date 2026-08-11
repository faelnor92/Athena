import json
import logging
import os
import threading
import time
import uuid
import chromadb

# ChromaDB 0.5.x logge « Failed to send telemetry event … capture() takes 1
# positional argument but 3 were given » à chaque opération : bug de sa télémétrie
# posthog, sans impact (la télémétrie est déjà coupée plus bas). On fait taire ce
# logger précis pour ne pas polluer les logs.
logging.getLogger("chromadb.telemetry.product.posthog").setLevel(logging.CRITICAL)


# --- Embeddings : LOCAL par défaut (intégré ChromaDB, marche partout), ou ENDPOINT optionnel ---
# Réglages (.env / UI) :
#   EMBEDDING_PROVIDER = "local" (défaut) | "http"
#   EMBEDDING_MODEL    = ex. "bge-m3" ou "qwen3-embedding" (si http)
#   EMBEDDING_API_BASE = défaut CUSTOM_LLM_API_BASE ; EMBEDDING_API_KEY = défaut CUSTOM_LLM_API_KEY
# Le défaut LOCAL (all-MiniLM intégré) garantit que l'app marche sans endpoint pour ceux qui la
# téléchargent ; ceux qui ont un endpoint multilingue (bge-m3…) gagnent en qualité (FR).
try:
    from chromadb.api.types import EmbeddingFunction as _ChromaEF
except Exception:  # vieux chromadb / import partiel : repli sur une base neutre
    class _ChromaEF:  # type: ignore
        pass


# --- Disjoncteur de l'endpoint d'embedding (même pattern que core/llm_health) --------------
# L'embedding HTTP est sur le CHEMIN CHAUD du swarm (RAG arrière-plan à chaque run). Si
# l'endpoint est down/lent, sans garde chaque run paie le timeout complet. On ouvre un
# disjoncteur après quelques échecs consécutifs → les appels suivants échouent VITE (sans
# réseau) pendant une courte fenêtre, puis on retente. État en mémoire par processus.
_EMB_LOCK = threading.Lock()
_EMB_STATE = {"fails": 0, "cooldown_until": 0.0, "last_err": ""}


def _emb_available() -> bool:
    with _EMB_LOCK:
        return _EMB_STATE["cooldown_until"] <= time.time()


def _emb_record_success():
    with _EMB_LOCK:
        _EMB_STATE["fails"] = 0
        _EMB_STATE["cooldown_until"] = 0.0
        _EMB_STATE["last_err"] = ""


def _emb_record_failure(err):
    with _EMB_LOCK:
        _EMB_STATE["fails"] += 1
        _EMB_STATE["last_err"] = str(err)[:300]
        if _EMB_STATE["fails"] >= int(os.getenv("EMBEDDING_HEALTH_FAILS", "3") or 3):
            _EMB_STATE["cooldown_until"] = time.time() + float(
                os.getenv("EMBEDDING_HEALTH_COOLDOWN", "60") or 60)


def embedding_health() -> dict:
    """État du disjoncteur d'embedding (debug / endpoint santé)."""
    now = time.time()
    with _EMB_LOCK:
        return {"fails": _EMB_STATE["fails"],
                "cooldown_remaining_s": max(0.0, round(_EMB_STATE["cooldown_until"] - now, 1)),
                "last_err": _EMB_STATE["last_err"]}


class _EmbeddingUnavailable(RuntimeError):
    """Disjoncteur ouvert : l'endpoint d'embedding est en cooldown, on échoue sans réseau."""


class _HttpEmbeddingFunction(_ChromaEF):
    """Embedding ChromaDB via un endpoint OpenAI-compatible /v1/embeddings.

    On HÉRITE de chromadb EmbeddingFunction → on bénéficie de embed_query / embed_with_retries
    (qui délèguent à __call__ avec la bonne signature `input`). On n'implémente que __call__,
    name() et get_config (persistance de la collection en chromadb 1.x)."""

    def __init__(self, base: str, key: str, model: str):
        self._base = base.rstrip("/")
        self._key = key
        self._model = model

    def _embed(self, texts):
        import requests
        texts = [str(t) for t in (texts or [])]
        if not texts:
            return []
        # Disjoncteur ouvert → on échoue TOUT DE SUITE, sans toucher au réseau (évite de payer
        # le timeout à chaque run quand l'endpoint est down/lent).
        if not _emb_available():
            raise _EmbeddingUnavailable(
                f"endpoint d'embedding en cooldown ({_EMB_STATE['last_err'] or 'indisponible'})")
        headers = {"Content-Type": "application/json"}
        if self._key:
            headers["Authorization"] = f"Bearer {self._key}"
        # Timeout resserré (défaut 5 s) : appel inline sur le chemin chaud, pas 30 s.
        timeout = float(os.getenv("EMBEDDING_TIMEOUT", "5") or 5)
        try:
            r = requests.post(self._base + "/embeddings",
                              json={"model": self._model, "input": texts},
                              headers=headers, timeout=timeout)
            r.raise_for_status()
            data = r.json().get("data", [])
        except Exception as e:
            _emb_record_failure(e)
            raise
        _emb_record_success()
        if data and isinstance(data[0], dict) and "index" in data[0]:
            data = sorted(data, key=lambda d: d.get("index", 0))
        return [d["embedding"] for d in data]

    def __call__(self, input):
        # ChromaDB 1.x appelle TOUJOURS avec le paramètre `input` (liste de textes).
        return self._embed(input)

    @staticmethod
    def name() -> str:
        # chromadb 1.x appelle name() AU NIVEAU CLASSE (staticmethod dans la base) lors de
        # l'enregistrement de la config d'embedding. Une méthode d'instance échouerait
        # (« missing 1 required positional argument: 'self' ») et casserait la persistance.
        return "http_embedding"

    # Persistance de la config de la collection (chromadb 1.x). On NE persiste PAS la clé.
    def get_config(self):
        return {"base": self._base, "model": self._model}

    @classmethod
    def build_from_config(cls, config):
        import os as _os
        return cls(config.get("base", ""), (_os.getenv("EMBEDDING_API_KEY", "")
                   or _os.getenv("CUSTOM_LLM_API_KEY", "")), config.get("model", "bge-m3"))


def _embedding_config():
    prov = (os.getenv("EMBEDDING_PROVIDER", "local") or "local").strip().lower()
    if prov != "http":
        return None  # défaut local (all-MiniLM intégré ChromaDB)
    model = (os.getenv("EMBEDDING_MODEL", "") or "").strip() or "bge-m3"
    base = (os.getenv("EMBEDDING_API_BASE", "") or os.getenv("CUSTOM_LLM_API_BASE", "") or "").strip()
    key = (os.getenv("EMBEDDING_API_KEY", "") or os.getenv("CUSTOM_LLM_API_KEY", "") or "").strip()
    if not base:
        return None  # http demandé mais pas d'URL → repli local
    return {"model": model, "base": base, "key": key}


def _embedding_function():
    cfg = _embedding_config()
    if not cfg:
        return None
    try:
        return _HttpEmbeddingFunction(cfg["base"], cfg["key"], cfg["model"])
    except Exception:
        return None


def _embedding_tag() -> str:
    """Suffixe de collection lié au moteur d'embedding (les dimensions diffèrent → on ISOLE les
    collections par moteur pour éviter tout mélange/crash de dimensions)."""
    cfg = _embedding_config()
    if not cfg:
        return ""  # local → pas de suffixe (rétro-compat avec les collections existantes)
    import re
    return "_" + re.sub(r"[^a-zA-Z0-9]", "", cfg["model"])[:20]

class CoreMemory:
    """Mémoire clé-valeur (JSON) des faits/préférences — PAR UTILISATEUR.

    Le fichier réel est suffixé par l'utilisateur courant (core_memory_<user>.json) ;
    `data` reflète toujours l'utilisateur courant (résolu à chaque accès)."""
    def __init__(self, filepath=None):
        import threading
        self._base = filepath or os.getenv("CORE_MEMORY_PATH", "core_memory.json")
        self._cache = {}      # user -> dict
        self._loaded = set()
        self._mtimes = {}     # user -> mtime du fichier au dernier chargement
        self._lock = threading.Lock()

    def _key(self) -> str:
        from core.user_config import current_user_key
        return current_user_key()

    def _path(self) -> str:
        from core.user_config import user_slug
        root, ext = os.path.splitext(self._base)
        return f"{root}_{user_slug()}{ext or '.json'}"

    def _disk_mtime(self) -> float:
        try:
            return os.path.getmtime(self._path())
        except OSError:
            return 0.0

    @property
    def data(self) -> dict:
        u = self._key()
        # Multi-worker : si le fichier a été modifié par un autre process depuis notre
        # dernier chargement (mtime plus récent), on recharge pour ne pas servir du périmé.
        if u not in self._loaded or self._disk_mtime() > self._mtimes.get(u, 0):
            self.load()
        return self._cache.setdefault(u, {})

    def load(self):
        u = self._key()
        d = {}
        p = self._path()
        mtime = 0.0
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    d = json.load(f)
                mtime = os.path.getmtime(p)
            except Exception as e:
                print(f"[\033[91mErreur\033[0m] Chargement core memory: {e}")
                d = {}
        with self._lock:
            self._cache[u] = d if isinstance(d, dict) else {}
            self._loaded.add(u)
            self._mtimes[u] = mtime

    def save(self):
        u = self._key()
        try:
            p = self._path()
            with open(p, "w", encoding="utf-8") as f:
                json.dump(self._cache.get(u, {}), f, indent=4, ensure_ascii=False)
            # Mémorise le mtime de notre propre écriture (évite un rechargement inutile).
            try:
                self._mtimes[u] = os.path.getmtime(p)
            except OSError:
                pass
        except Exception as e:
            print(f"[\033[91mErreur\033[0m] Sauvegarde core memory: {e}")

    def set(self, key: str, value: str):
        self.data[key] = value
        self.save()

    def delete(self, key: str) -> bool:
        if key in self.data:
            del self.data[key]
            self.save()
            return True
        return False

    def get_as_prompt(self) -> str:
        """Formate les informations mémorisées pour les injecter dans le prompt de Athena."""
        if not self.data:
            return ""
        prompt = "\n=== COMPÉTENCES/FAITS APPRIS SUR L'UTILISATEUR (COUCHES DE PREFERENCES) ===\n"
        for k, v in self.data.items():
            prompt += f"- {k}: {v}\n"
        prompt += "==============================================================\n"
        return prompt


def _median(values: list) -> float:
    s = sorted(values)
    n = len(s)
    if not n:
        return 0.0
    mid = n // 2
    return s[mid] if n % 2 else (s[mid - 1] + s[mid]) / 2.0


def _rows(value):
    """Itère sur les lignes d'un résultat ChromaDB sans jamais évaluer sa VÉRITÉ :
    selon la version, `embeddings` est une liste OU un tableau numpy (dont `or []` /
    `if not x` lèvent « truth value of an array is ambiguous »)."""
    if value is None:
        return []
    try:
        return [v for v in value if v is not None]
    except TypeError:
        return []


def _first_row(results: dict, key: str):
    """Première (et unique) ligne de résultats pour `key`, ou [] — sans test de vérité
    sur des tableaux numpy."""
    rows = _rows(results.get(key)) if isinstance(results, dict) else []
    if not len(rows):
        return []
    first = rows[0]
    return list(first) if first is not None else []


class SemanticMemory:
    """Mémoire vectorielle (ChromaDB) PAR UTILISATEUR : chaque compte a sa propre
    collection (um_<user>) → les documents d'un utilisateur ne sont pas cherchables
    par un autre. Résolue à chaque accès via core.user_config."""
    def __init__(self, db_path=None):
        settings = chromadb.Settings(anonymized_telemetry=False)
        # Multi-worker : si CHROMA_SERVER_HOST est défini, tous les workers parlent au
        # MÊME serveur Chroma (écritures concurrentes sûres). Sinon, base locale embarquée
        # (PersistentClient) — parfait en mono-process.
        host = os.getenv("CHROMA_SERVER_HOST", "").strip()
        if host:
            port = int(os.getenv("CHROMA_SERVER_PORT", "8001") or 8001)
            self.client = chromadb.HttpClient(host=host, port=port, settings=settings)
        else:
            db_path = db_path or os.getenv("CHROMA_DB_PATH", ".chroma_db")
            self.client = chromadb.PersistentClient(path=db_path, settings=settings)
        self._collections = {}  # nom -> collection
        # Échantillon d'embeddings par collection, pour calibrer le seuil de pertinence
        # du RAG : nom -> (count, [vecteurs]). Invalidé dès que le nb de docs change.
        self._bg_samples = {}

    @staticmethod
    def collection_name(user: str = None) -> str:
        import re
        from core.user_config import user_slug
        safe = re.sub(r"[^a-zA-Z0-9]", "_", user_slug(user))[:55].strip("_") or "local"
        # Suffixe par moteur d'embedding : isole les collections (dimensions différentes).
        return f"um_{safe}{_embedding_tag()}"

    @staticmethod
    def _local_collection_name(user: str = None) -> str:
        """Nom de collection pour l'embedding LOCAL par défaut (sans suffixe moteur)."""
        import re
        from core.user_config import user_slug
        safe = re.sub(r"[^a-zA-Z0-9]", "_", user_slug(user))[:55].strip("_") or "local"
        return f"um_{safe}"

    def _coll(self):
        name = self.collection_name()
        coll = self._collections.get(name)
        if coll is None:
            ef = _embedding_function()  # None = défaut local (all-MiniLM intégré)
            if not ef:
                coll = self.client.get_or_create_collection(name=name)
            else:
                try:
                    coll = self.client.get_or_create_collection(name=name, embedding_function=ef)
                except Exception as e:
                    # Endpoint d'embedding injoignable/incompatible → repli sur le défaut LOCAL
                    # (collection séparée) pour ne JAMAIS casser la mémoire.
                    logging.warning(f"[memory] embedding endpoint KO ({e}) → repli local.")
                    name = self._local_collection_name()
                    coll = self.client.get_or_create_collection(name=name)
            self._collections[name] = coll
        return coll

    def drop_user(self, user: str) -> bool:
        """Supprime entièrement la collection d'un utilisateur (suppression de compte)."""
        name = self.collection_name(user)
        try:
            self.client.delete_collection(name=name)
            self._collections.pop(name, None)
            return True
        except Exception:
            return False

    def store(self, content: str, source: str = "user") -> str:
        """Enregistre un document/concept dans la base vectorielle."""
        # Robustesse : le LLM peut passer un nombre (ou None) comme contenu → chromadb fait
        # len() sur le document et lèverait « object of type 'int' has no len() ». On force
        # une chaîne (et idem pour la source, métadonnée).
        content = "" if content is None else str(content)
        source = "user" if source is None else str(source)
        doc_id = str(uuid.uuid4())
        self._coll().add(
            documents=[content],
            metadatas=[{"source": source, "ts": time.time()}],
            ids=[doc_id]
        )
        return doc_id

    def prune_source(self, source: str, keep: int = 50) -> int:
        """Consolidation anti-bloat : ne conserve que les `keep` documents les plus
        récents d'une source donnée (ex: 'retour_experience'). Renvoie le nb supprimé."""
        try:
            res = self._coll().get(where={"source": source}, include=["metadatas"])
        except Exception:
            return 0
        ids = res.get("ids", []) or []
        metas = res.get("metadatas", []) or []
        if len(ids) <= keep:
            return 0
        items = sorted(zip(ids, metas), key=lambda x: (x[1] or {}).get("ts", 0))
        to_del = [i for i, _ in items[:len(ids) - keep]]
        if to_del:
            try:
                self._coll().delete(ids=to_del)
            except Exception:
                return 0
        return len(to_del)

    def get_by_source(self, source: str) -> list:
        """Documents d'une source donnée : [{id, ts, content}], du plus ancien au plus
        récent. Sert à la distillation périodique (retours d'expérience → leçons)."""
        try:
            res = self._coll().get(where={"source": source}, include=["documents", "metadatas"])
        except Exception:
            return []
        out = [{"id": i, "ts": (m or {}).get("ts", 0), "content": d or ""}
               for i, d, m in zip(res.get("ids", []) or [],
                                  res.get("documents", []) or [],
                                  res.get("metadatas", []) or [])]
        return sorted(out, key=lambda x: x["ts"])

    def delete_ids(self, ids: list) -> int:
        """Supprime des documents par id (best-effort). Renvoie le nb demandé."""
        if not ids:
            return 0
        try:
            self._coll().delete(ids=list(ids))
            return len(ids)
        except Exception:
            return 0

    def delete_by_source_prefix(self, prefix: str) -> int:
        """Supprime tous les chunks dont la source COMMENCE par `prefix` (ex. les
        « fichier.txt (Partie i/N) » d'un fichier ré-ingéré ou supprimé)."""
        if not prefix:
            return 0
        try:
            res = self._coll().get(include=["metadatas"])
        except Exception:
            return 0
        ids = [i for i, m in zip(res.get("ids", []) or [], res.get("metadatas", []) or [])
               if str((m or {}).get("source", "")).startswith(prefix)]
        return self.delete_ids(ids)

    def list_documents(self, limit: int = 200) -> list:
        """Liste les documents indexés : [{id, source, preview}]."""
        try:
            res = self._coll().get(limit=limit, include=["documents", "metadatas"])
        except Exception:
            return []
        ids = res.get("ids", []) or []
        docs = res.get("documents", []) or []
        metas = res.get("metadatas", []) or []
        out = []
        for i, doc_id in enumerate(ids):
            doc = docs[i] if i < len(docs) else ""
            meta = metas[i] if i < len(metas) else {}
            out.append({
                "id": doc_id,
                "source": (meta or {}).get("source", "inconnu"),
                "preview": (doc or "")[:160],
                "length": len(doc or ""),
            })
        return out

    def count(self) -> int:
        try:
            return self._coll().count()
        except Exception:
            return 0

    def delete(self, doc_id: str) -> bool:
        try:
            self._coll().delete(ids=[doc_id])
            return True
        except Exception:
            return False

    # ------------------------------------------------------------------ #
    # PERTINENCE : un top-k n'est PAS une preuve de pertinence
    # ------------------------------------------------------------------ #
    # `query()` renvoie TOUJOURS les k plus proches, même si le plus proche est à des
    # kilomètres du sujet. Injecté tel quel dans le prompt (RAG auto), ça fait ressortir
    # de VIEUX contenus sans rapport avec la demande en cours. On ajoute donc un GARDE de
    # pertinence, calibré SUR LA BASE elle-même (indépendant du modèle d'embedding) :
    # un extrait n'est gardé que s'il est NETTEMENT plus proche de la requête qu'un
    # document QUELCONQUE de la mémoire (médiane + σ·MAD sur un échantillon).
    # Pourquoi pas un seuil absolu : le niveau de similarité dépend de l'embedder
    # (bge-m3 « tasse » les scores vers 0,5 ; all-MiniLM non) → un 0,6 codé en dur
    # sur-filtre chez l'un et ne filtre rien chez l'autre. Même philosophie que
    # core/tool_router (écart-au-meilleur plutôt que seuil fixe).

    @staticmethod
    def _cosine(a, b) -> float:
        num = na = nb = 0.0
        for x, y in zip(a, b):
            num += x * y
            na += x * x
            nb += y * y
        if na <= 0 or nb <= 0:
            return 0.0
        return num / ((na ** 0.5) * (nb ** 0.5))

    def _embed_query(self, coll, query: str):
        """Vecteur de la requête calculé avec la fonction d'embedding DE LA COLLECTION
        (donc exactement le même espace que les documents indexés). None si indisponible."""
        ef = getattr(coll, "_embedding_function", None)
        if ef is None:
            return None
        # chromadb 1.x : embed_query (côté requête, parfois préfixé différemment des
        # documents) ; 0.5.x : simple appel de l'EF.
        vecs = None
        eq = getattr(ef, "embed_query", None)
        if callable(eq):
            try:
                vecs = eq(input=[query])
            except TypeError:
                try:
                    vecs = eq([query])
                except Exception:
                    vecs = None
            except Exception:
                vecs = None
        if vecs is None:
            try:
                vecs = ef([query])
            except TypeError:
                try:
                    vecs = ef(input=[query])
                except Exception:
                    return None
            except Exception:
                return None
        try:
            v = list(vecs[0])
            return v if v else None
        except Exception:
            return None

    def _relevance_floor(self, coll, qv):
        """Seuil de similarité au-dessus duquel un extrait est vraiment « en rapport »
        avec la requête, calibré sur un échantillon de la collection. None si on ne peut
        pas calibrer (base trop petite, embeddings indisponibles) → aucun filtrage."""
        try:
            sigma = float(os.getenv("RAG_RELEVANCE_SIGMA", "3.0") or 3.0)
        except ValueError:
            sigma = 3.0
        if sigma <= 0:
            return None  # garde désactivé
        name = getattr(coll, "name", "?")
        try:
            count = coll.count()
        except Exception:
            return None
        cached = self._bg_samples.get(name)
        if not cached or cached[0] != count:
            n = max(8, int(os.getenv("RAG_RELEVANCE_SAMPLE", "64") or 64))
            try:
                res = coll.get(limit=n, include=["embeddings"])
                sample = [list(v) for v in _rows(res.get("embeddings"))]
            except Exception:
                return None
            self._bg_samples[name] = cached = (count, sample)
        sample = cached[1]
        if len(sample) < 8:
            return None  # trop peu de documents pour calibrer quoi que ce soit
        sims = [self._cosine(qv, v) for v in sample]
        # Statistique ROBUSTE (médiane + MAD) et non moyenne + écart-type : l'échantillon
        # contient aussi les documents PERTINENTS, qui feraient exploser l'écart-type et
        # donc le seuil (au point d'élaguer… les bons extraits). La médiane/MAD ignorent
        # jusqu'à la moitié de valeurs extrêmes → « le tout-venant » est bien mesuré.
        med = _median(sims)
        mad = _median([abs(s - med) for s in sims])
        floor = med + sigma * 1.4826 * mad  # 1.4826·MAD ≈ un écart-type gaussien
        # Filet : si la mémoire est très homogène (MAD énorme ou base mono-sujet), on ne
        # laisse pas le seuil grimper au point de tout rejeter — au plus à mi-chemin
        # (fraction 0,35) entre le tout-venant et la similarité maximale possible (1,0).
        return min(floor, med + (1.0 - med) * 0.35)

    def search_scored(self, query: str, limit: int = 3, relevance_gate: bool = False,
                      score: bool = False) -> list:
        """Comme `search`, mais renvoie [{source, content, score, relevant}] : `score` =
        cosinus requête↔document, `relevant` = verdict du garde (None si non calculable).
        `relevance_gate=True` élague réellement les extraits hors sujet ; `score=True` les
        garde tous mais les annote (diagnostic « pourquoi me sort-elle ça ? »)."""
        coll = self._coll()
        qv = self._embed_query(coll, query) if (relevance_gate or score) else None
        try:
            if qv is not None:
                results = coll.query(query_embeddings=[qv], n_results=limit,
                                     include=["documents", "metadatas", "embeddings"])
            else:
                results = coll.query(query_texts=[query], n_results=limit)
        except Exception:
            return []
        docs = _first_row(results, "documents") if results else []
        if not docs:
            return []
        metas = _first_row(results, "metadatas") or [{}] * len(docs)
        embs = _first_row(results, "embeddings") if qv is not None else []
        floor = self._relevance_floor(coll, qv) if qv is not None else None
        out = []
        for i, doc in enumerate(docs):
            meta = metas[i] if i < len(metas) else {}
            sim, relevant = None, None
            if qv is not None and i < len(embs) and embs[i] is not None:
                sim = self._cosine(qv, list(embs[i]))
                if floor is not None:
                    relevant = sim > floor
                    if relevance_gate and not relevant:
                        continue  # hors sujet : mieux vaut RIEN qu'un vieux contenu sans rapport
            out.append({"source": (meta or {}).get("source", "inconnu"),
                        "content": doc, "score": sim, "relevant": relevant})
        return out

    def search(self, query: str, limit: int = 3, relevance_gate: bool = False) -> list:
        """Recherche les informations les plus proches sémantiquement.

        `relevance_gate=True` : ne renvoie QUE les extraits réellement en rapport avec la
        requête (cf. `_relevance_floor`) — indispensable pour l'injection automatique.

        Résiliente : renvoie [] si l'embedding/la collection échoue (endpoint down,
        disjoncteur ouvert…) plutôt que de propager — cohérent avec count()/delete()."""
        formatted = []
        for r in self.search_scored(query, limit=limit, relevance_gate=relevance_gate):
            formatted.append(f"[{r['source']}]: {r['content']}")
        return formatted
