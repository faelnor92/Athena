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

    def search(self, query: str, limit: int = 3) -> list:
        """Recherche les informations les plus proches sémantiquement.

        Résiliente : renvoie [] si l'embedding/la collection échoue (endpoint down,
        disjoncteur ouvert…) plutôt que de propager — cohérent avec count()/delete()."""
        try:
            results = self._coll().query(
                query_texts=[query],
                n_results=limit
            )
        except Exception:
            return []
        formatted = []
        if results and "documents" in results and results["documents"]:
            docs = results["documents"][0]
            metas = results["metadatas"][0] if "metadatas" in results else [{}] * len(docs)
            for doc, meta in zip(docs, metas):
                src = meta.get("source", "inconnu") if meta else "inconnu"
                formatted.append(f"[{src}]: {doc}")
        return formatted
