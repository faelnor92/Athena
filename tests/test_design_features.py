"""Endpoints AthenaDesign — génération multi-variantes (B) et QA design visuelle (A).

On mocke la génération LLM et le rendu Chromium/vision pour rester déterministe et hors-réseau.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _client():
    import server
    from fastapi.testclient import TestClient
    return TestClient(server.app)


def _new_project(c, name="P"):
    return c.post("/api/athenadesign/projects/new", json={"name": name}).json()["id"]


# ── B : variantes ────────────────────────────────────────────────────────────
def test_variants_genere_des_directions_distinctes(monkeypatch):
    from core import athenadesign_generator as g

    async def fake_generate_design(prompt, history, **kw):
        # Le prompt embarque le label de direction imposé → on le renvoie pour vérifier
        # que chaque variante a bien reçu une direction distincte.
        label = "?"
        for name in ("Corporate/SaaS", "Editorial/Minimal", "Tech/Futuristic"):
            if name in prompt:
                label = name
                break
        return {"type": "html", "code": f"<h1>{label}</h1>", "explanation": f"Design {label}",
                "tweaks": [], "suggestions": [], "files": [], "entry": ""}

    monkeypatch.setattr(g, "generate_design", fake_generate_design)

    c = _client()
    pid = _new_project(c, "V")
    r = c.post(f"/api/athenadesign/projects/{pid}/variants",
               json={"prompt": "une landing page", "n": 3})
    assert r.status_code == 200, r.text
    cands = r.json()["candidates"]
    labels = sorted(x["variant"] for x in cands)
    assert labels == ["Corporate/SaaS", "Editorial/Minimal", "Tech/Futuristic"], labels
    assert all(x["code"] for x in cands)
    # Rien n'a été persisté : le projet n'a pas encore de version.
    got = c.get(f"/api/athenadesign/projects/{pid}").json()
    assert not got.get("versions")


def test_variants_select_persiste_le_choix():
    c = _client()
    pid = _new_project(c, "V2")
    cand = {"variant": "Tech/Futuristic", "type": "html", "code": "<h1>Neon</h1>",
            "explanation": "Sombre néon", "tweaks": [], "files": [], "entry": ""}
    r = c.post(f"/api/athenadesign/projects/{pid}/variants/select",
               json={"candidate": cand, "prompt": "landing"})
    assert r.status_code == 200, r.text
    v = r.json()["version"]
    assert v["code"] == "<h1>Neon</h1>"
    assert "Tech/Futuristic" in v["explanation"]
    got = c.get(f"/api/athenadesign/projects/{pid}").json()
    assert got["versions"][-1]["code"] == "<h1>Neon</h1>"


def test_variants_select_refuse_sans_code():
    c = _client()
    pid = _new_project(c, "V3")
    r = c.post(f"/api/athenadesign/projects/{pid}/variants/select",
               json={"candidate": {"variant": "x", "code": ""}})
    assert r.status_code == 400


# ── A : QA visuelle ──────────────────────────────────────────────────────────
def _seed_web_version(monkeypatch, c, pid):
    """Crée une version HTML via /chat (génération mockée)."""
    from core import athenadesign_generator as g

    async def fake_gen(prompt, history, **kw):
        return {"type": "html", "code": "<h1>v1</h1>", "explanation": "v1",
                "tweaks": [], "suggestions": [], "usage": {}, "files": [], "entry": ""}

    monkeypatch.setattr(g, "generate_design", fake_gen)
    c.post("/api/athenadesign/chat", json={"project_id": pid, "prompt": "page", "provider": "athena"})


def test_visual_qa_desactivee_renvoie_503(monkeypatch):
    monkeypatch.delenv("ATHENADESIGN_VISUAL_QA", raising=False)
    c = _client()
    pid = _new_project(c, "Q0")
    r = c.post(f"/api/athenadesign/projects/{pid}/visual-qa", json={})
    assert r.status_code == 503


def test_visual_qa_applique_un_raffinement_sur_defauts(monkeypatch):
    monkeypatch.setenv("ATHENADESIGN_VISUAL_QA", "true")
    from core import athenadesign_generator as g
    import core.design_qa as dq

    c = _client()
    pid = _new_project(c, "Q1")
    _seed_web_version(monkeypatch, c, pid)

    # La QA « voit » deux défauts ; la re-génération renvoie un code amélioré.
    monkeypatch.setattr(dq, "review", lambda html, ds="": {
        "defects": ["contraste faible", "scroll horizontal mobile"], "viewports": ["desktop", "mobile"]})

    async def fake_fix(prompt, history, **kw):
        assert "contraste faible" in prompt  # le prompt cible bien les défauts
        return {"type": "html", "code": "<h1>v2 amélioré</h1>", "explanation": "corrigé",
                "tweaks": [], "suggestions": [], "files": [], "entry": ""}

    monkeypatch.setattr(g, "generate_design", fake_fix)

    r = c.post(f"/api/athenadesign/projects/{pid}/visual-qa", json={})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["improved"] is True
    assert data["defects"] == ["contraste faible", "scroll horizontal mobile"]
    assert data["latest_version"]["code"] == "<h1>v2 amélioré</h1>"


def test_visual_qa_sans_defaut_ne_cree_pas_de_version(monkeypatch):
    monkeypatch.setenv("ATHENADESIGN_VISUAL_QA", "true")
    import core.design_qa as dq

    c = _client()
    pid = _new_project(c, "Q2")
    _seed_web_version(monkeypatch, c, pid)
    nb_before = len(c.get(f"/api/athenadesign/projects/{pid}").json()["versions"])

    monkeypatch.setattr(dq, "review", lambda html, ds="": {"defects": [], "viewports": ["desktop"]})
    r = c.post(f"/api/athenadesign/projects/{pid}/visual-qa", json={})
    assert r.status_code == 200
    assert r.json()["improved"] is False
    nb_after = len(c.get(f"/api/athenadesign/projects/{pid}").json()["versions"])
    assert nb_after == nb_before, "aucune version ne doit être ajoutée si rien à corriger"
