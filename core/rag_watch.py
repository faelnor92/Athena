"""Dossier de connaissances SURVEILLÉ : tout fichier texte posé dedans est ingéré
automatiquement dans la mémoire sémantique (RAG) — « ce que je pose là, Athena le sait ».

- RAG_WATCH_DIR : chemin du dossier (relatif au projet, ex. « workspace/connaissances »).
  Vide (défaut) = désactivé. Le dossier est créé s'il n'existe pas.
- RAG_WATCH_INTERVAL_MIN : période de scan (défaut 10 min).
- Extensions texte uniquement (txt, md, rst, csv, log) — un PDF passe par l'outil
  d'ingestion classique (analyze_document) qui sait l'extraire.

Dédup par hash (shared_store ns « rag_watch ») : un fichier inchangé n'est jamais
ré-ingéré ; modifié → ses anciens chunks sont purgés puis remplacés ; supprimé →
ses chunks sont retirés de la mémoire. Tourne dans le contexte par défaut (compte
local) : c'est la bibliothèque commune de l'instance.
"""
import hashlib
import os
import threading
import time

_NS = "rag_watch"
_EXTS = (".txt", ".md", ".rst", ".csv", ".log")


def _watch_dir() -> str:
    return os.getenv("RAG_WATCH_DIR", "").strip()


def _file_hash(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def scan_once() -> dict:
    """Une passe : ingère les nouveaux/modifiés, purge les supprimés.
    Renvoie {"ingested": [...], "removed": [...], "unchanged": n}."""
    from core import shared_store
    import tools.memory_tools as mt

    d = _watch_dir()
    out = {"ingested": [], "removed": [], "unchanged": 0}
    if not d:
        return out
    # ingest_file (et sa garde anti-traversée) travaille en RELATIF au projet :
    # un dossier hors du projet est refusé plutôt que d'affaiblir la garde.
    d = os.path.relpath(os.path.realpath(d))
    if d.startswith(".."):
        print("[rag_watch] RAG_WATCH_DIR doit être DANS le projet (ex. workspace/connaissances) — ignoré.")
        return out
    os.makedirs(d, exist_ok=True)

    known = {k: v for k, v in shared_store.items(_NS).items()}
    seen = set()
    for name in sorted(os.listdir(d)):
        path = os.path.join(d, name)
        if not os.path.isfile(path) or not name.lower().endswith(_EXTS):
            continue
        seen.add(name)
        try:
            digest = _file_hash(path)
        except OSError:
            continue
        if (known.get(name) or {}).get("hash") == digest:
            out["unchanged"] += 1
            continue
        # Nouveau ou modifié : on remplace les chunks existants de CE fichier.
        mt.semantic_mem.delete_by_source_prefix(name)
        res = mt.ingest_file(os.path.join(d, name))
        if str(res).lower().startswith("erreur"):
            print(f"[rag_watch] ingestion de {name} refusée : {res}")
            continue
        shared_store.set(_NS, name, {"hash": digest, "ts": time.time()})
        out["ingested"].append(name)
    # Fichiers disparus du dossier → leurs chunks quittent la mémoire.
    for name in set(known) - seen:
        mt.semantic_mem.delete_by_source_prefix(name)
        shared_store.delete(_NS, name)
        out["removed"].append(name)
    if out["ingested"] or out["removed"]:
        print(f"[rag_watch] ingérés: {out['ingested'] or '—'} ; retirés: {out['removed'] or '—'}")
    return out


def start():
    """Thread de fond : scan périodique du dossier surveillé. No-op si non configuré
    (relit la config à chaque tour → activable depuis l'UI sans redémarrage)."""
    interval = max(1.0, float(os.getenv("RAG_WATCH_INTERVAL_MIN", "10") or 10)) * 60

    def _loop():
        time.sleep(90)  # laisser le serveur (et Chroma) démarrer
        while True:
            try:
                scan_once()
            except Exception as e:
                print(f"[rag_watch] scan échoué : {e}")
            time.sleep(max(60.0, float(os.getenv("RAG_WATCH_INTERVAL_MIN", "10") or 10) * 60))

    threading.Thread(target=_loop, name="rag-watch", daemon=True).start()
    return interval
