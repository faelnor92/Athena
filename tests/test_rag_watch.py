"""Dossier de connaissances surveillé : ingestion auto des nouveaux/modifiés,
oubli des supprimés, dédup par hash, refus des dossiers hors projet."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import rag_watch, shared_store


def _fake_mt(monkeypatch, log):
    import tools.memory_tools as mt
    monkeypatch.setattr(mt.semantic_mem, "delete_by_source_prefix",
                        lambda p: log.setdefault("purged", []).append(p) or 0)
    monkeypatch.setattr(mt, "ingest_file",
                        lambda p, **k: log.setdefault("ingested", []).append(p) or "Indexé : 3 segments.")


def _cleanup_ns():
    for k in list(shared_store.items("rag_watch")):
        shared_store.delete("rag_watch", k)


def test_scan_ingere_modifie_et_oublie(monkeypatch, tmp_path=None):
    import tempfile
    _cleanup_ns()
    d = tempfile.mkdtemp(dir="workspace") if os.path.isdir("workspace") else tempfile.mkdtemp(dir=".")
    rel = os.path.relpath(d)
    monkeypatch.setenv("RAG_WATCH_DIR", rel)
    log = {}
    _fake_mt(monkeypatch, log)
    try:
        with open(os.path.join(d, "notes.md"), "w") as f:
            f.write("connaissance v1")
        with open(os.path.join(d, "image.png"), "w") as f:
            f.write("pas un texte")  # extension ignorée

        r1 = rag_watch.scan_once()
        assert r1["ingested"] == ["notes.md"], r1
        # 2e scan : rien n'a changé → aucun ré-appel.
        r2 = rag_watch.scan_once()
        assert r2["unchanged"] == 1 and not r2["ingested"], r2
        # Modification → purge des anciens chunks + ré-ingestion.
        with open(os.path.join(d, "notes.md"), "w") as f:
            f.write("connaissance v2, plus complète")
        r3 = rag_watch.scan_once()
        assert r3["ingested"] == ["notes.md"] and "notes.md" in log["purged"], (r3, log)
        # Suppression → chunks retirés + oubli du hash.
        os.remove(os.path.join(d, "notes.md"))
        r4 = rag_watch.scan_once()
        assert r4["removed"] == ["notes.md"], r4
        assert shared_store.get("rag_watch", "notes.md") is None
    finally:
        _cleanup_ns()
        import shutil
        shutil.rmtree(d, ignore_errors=True)
    print("OK: scan (nouveau/inchangé/modifié/supprimé) avec dédup par hash")


def test_dossier_hors_projet_refuse(monkeypatch):
    monkeypatch.setenv("RAG_WATCH_DIR", "/etc")
    log = {}
    _fake_mt(monkeypatch, log)
    r = rag_watch.scan_once()
    assert not r["ingested"] and not log.get("ingested"), "un dossier hors projet doit être refusé"
    print("OK: dossier hors projet refusé")


def test_desactive_par_defaut(monkeypatch):
    monkeypatch.setenv("RAG_WATCH_DIR", "")
    r = rag_watch.scan_once()
    assert r == {"ingested": [], "removed": [], "unchanged": 0}
    print("OK: non configuré = no-op")


if __name__ == "__main__":
    class _MP:
        def setenv(self, k, v): os.environ[k] = v
        def setattr(self, o, n, v): setattr(o, n, v)
    test_scan_ingere_modifie_et_oublie(_MP())
    test_dossier_hors_projet_refuse(_MP())
    test_desactive_par_defaut(_MP())
    print("\nTous les tests rag_watch passent.")
