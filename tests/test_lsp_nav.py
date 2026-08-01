"""Navigation sémantique LSP : client (definition/references/symbols) + intégration code_nav
(LSP d'abord, repli grep). Le test bout-en-bout est SKIP si aucun serveur LSP n'est présent."""
import os
import sys
import tempfile
from unittest import mock

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tools.code_nav as nav  # noqa: E402
import tools.lsp_client as lsp  # noqa: E402

_SRC = ("class Widget:\n"
        "    def render(self):\n"
        "        return 'x'\n\n\n"
        "def main():\n"
        "    w = Widget()\n"
        "    return w.render()\n")


def _py_project():
    d = tempfile.mkdtemp(prefix="lsp_nav_")
    open(os.path.join(d, "pyproject.toml"), "w").close()
    p = os.path.join(d, "app.py")
    with open(p, "w") as f:
        f.write(_SRC)
    return d, p


# ── Client LSP réel (corrélation id→réponse) ─────────────────────────────────
@pytest.mark.skipif(not lsp.has_lsp(), reason="aucun serveur LSP (basedpyright) sur le PATH")
def test_lsp_client_navigation_reelle():
    _d, p = _py_project()
    syms = lsp.document_symbols(p, _SRC) or []
    names = {s["name"]: s["kind"] for s in syms}
    assert names.get("Widget") == "class"
    assert names.get("render") == "method"
    # definition de Widget utilisé ligne 7 → pointe la ligne 1 (la classe).
    defn = lsp.definition(p, 7, "Widget", _SRC) or []
    assert any(loc["line"] == 1 for loc in defn), defn
    # references de render (défini ligne 2) → au moins la déclaration + l'appel w.render() l.8.
    refs = lsp.references(p, 2, "render", _SRC) or []
    assert {loc["line"] for loc in refs} >= {2, 8}, refs


# ── Intégration code_nav : LSP d'abord ───────────────────────────────────────
class _FakeLsp:
    def workspace_symbols(self, q):
        return [{"name": "Widget", "kind": "class", "file": "app.py", "line": 1, "container": ""}]

    def document_symbols(self, path, content=None):
        return [{"name": "Widget", "kind": "class", "file": "app.py", "line": 1, "container": ""},
                {"name": "render", "kind": "method", "file": "app.py", "line": 2, "container": "Widget"}]

    def references(self, path, line, symbol, content=None):
        return [{"file": "app.py", "line": 2, "col": 9}, {"file": "app.py", "line": 8, "col": 14}]


def test_find_definition_prefere_le_lsp(monkeypatch):
    monkeypatch.setattr(nav, "_lsp", lambda: _FakeLsp())
    out = nav.find_definition("Widget")
    assert "LSP, sémantique" in out and "app.py:1" in out and "[class] Widget" in out


def test_file_outline_prefere_le_lsp(monkeypatch):
    d, p = _py_project()
    monkeypatch.setattr(nav, "_lsp", lambda: _FakeLsp())
    monkeypatch.setattr(nav, "_ws", lambda: d)
    out = nav.file_outline("app.py")
    assert "LSP, sémantique" in out and "[method] render" in out


def test_find_references_lsp_puis_format(monkeypatch):
    d, p = _py_project()
    monkeypatch.setattr(nav, "_lsp", lambda: _FakeLsp())
    monkeypatch.setattr(nav, "_lsp_symbol_pos", lambda lsp_, sym: (p, 2, _SRC))
    out = nav.find_references("render")
    assert "LSP, sémantique" in out and "app.py:8:14" in out


def test_fallback_grep_si_pas_de_lsp(monkeypatch):
    """Sans serveur LSP, les outils retombent sur grep sans planter."""
    d, p = _py_project()
    monkeypatch.setattr(nav, "_lsp", lambda: None)
    monkeypatch.setattr(nav, "_ws", lambda: d)
    out = nav.file_outline("app.py")
    assert "Widget" in out and "LSP" not in out  # sortie grep, pas LSP
