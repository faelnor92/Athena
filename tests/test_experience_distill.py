"""Distillation des rapports d'expérience en leçons consolidées (anti-bloat RAG)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _mk_swarm():
    import core.swarm as cs
    from core.agent import Agent
    s = cs.Swarm.__new__(cs.Swarm)
    agent = Agent(name="Athena", system_prompt="x", model="gpt-4o")
    return s, agent


def _resp(content):
    class _M: pass
    m = _M(); m.content = content
    class _C: pass
    c = _C(); c.message = m
    class _R: pass
    r = _R(); r.choices = [c]
    return r


def test_distillation_fusionne_et_nettoie(monkeypatch):
    import tools.memory_tools as mt
    s, agent = _mk_swarm()
    monkeypatch.setenv("EXPERIENCE_DISTILL_AT", "5")
    monkeypatch.setenv("EXPERIENCE_DISTILL_KEEP", "2")

    store = {"docs": [], "deleted": [], "stored": []}
    reports = [{"id": f"r{i}", "ts": i, "content": f"- Tâche: t{i}\n- À retenir: leçon {i}"}
               for i in range(6)]
    lessons_doc = [{"id": "L0", "ts": 0, "content": "1. Ancienne leçon."}]

    monkeypatch.setattr(mt.semantic_mem, "get_by_source",
                        lambda src: reports if src == "retour_experience" else lessons_doc)
    monkeypatch.setattr(mt.semantic_mem, "delete_ids",
                        lambda ids: store["deleted"].extend(ids) or len(ids))
    monkeypatch.setattr(mt, "store_document",
                        lambda content, source="": store["stored"].append((source, content)))
    s._complete = lambda model, msgs, tools_schema=None: _resp("1. Leçon fusionnée.\n2. Autre leçon.")
    s._utility_model = lambda m: m

    s._distill_experiences(agent)
    assert ("lecons_experience" in dict(store["stored"])), store
    assert "Leçon fusionnée" in dict(store["stored"])["lecons_experience"]
    # Les 4 vieux rapports (6 - keep 2) ET l'ancien doc de leçons sont supprimés.
    assert set(store["deleted"]) == {"r0", "r1", "r2", "r3", "L0"}, store["deleted"]
    print("OK: distillation → leçons fusionnées, vieux rapports + anciennes leçons purgés")


def test_distillation_ne_detruit_rien_si_llm_muet(monkeypatch):
    import tools.memory_tools as mt
    s, agent = _mk_swarm()
    monkeypatch.setenv("EXPERIENCE_DISTILL_AT", "3")
    monkeypatch.setenv("EXPERIENCE_DISTILL_KEEP", "1")
    deleted = []
    monkeypatch.setattr(mt.semantic_mem, "get_by_source",
                        lambda src: [{"id": f"r{i}", "ts": i, "content": "x"} for i in range(4)]
                        if src == "retour_experience" else [])
    monkeypatch.setattr(mt.semantic_mem, "delete_ids", lambda ids: deleted.extend(ids))
    monkeypatch.setattr(mt, "store_document", lambda *a, **k: (_ for _ in ()).throw(AssertionError("ne doit pas stocker")))
    s._complete = lambda model, msgs, tools_schema=None: _resp("")  # LLM muet
    s._utility_model = lambda m: m
    s._distill_experiences(agent)
    assert not deleted, "un échec de distillation ne doit RIEN détruire"
    print("OK: LLM muet → aucune destruction")


def test_distillation_sous_le_seuil(monkeypatch):
    import tools.memory_tools as mt
    s, agent = _mk_swarm()
    monkeypatch.setenv("EXPERIENCE_DISTILL_AT", "30")
    called = {"n": 0}
    monkeypatch.setattr(mt.semantic_mem, "get_by_source",
                        lambda src: [{"id": "r1", "ts": 1, "content": "x"}])
    s._complete = lambda *a, **k: called.update(n=called["n"] + 1) or _resp("x")
    s._utility_model = lambda m: m
    s._distill_experiences(agent)
    assert called["n"] == 0, "sous le seuil → aucun appel LLM"
    print("OK: sous le seuil → no-op")


if __name__ == "__main__":
    class _MP:
        def setenv(self, k, v): os.environ[k] = v
        def setattr(self, o, n, v): setattr(o, n, v)
    for fn in (test_distillation_fusionne_et_nettoie, test_distillation_ne_detruit_rien_si_llm_muet,
               test_distillation_sous_le_seuil):
        fn(_MP())
    print("\nTous les tests de distillation passent.")
