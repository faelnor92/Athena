"""Outil format_code : formatage déterministe par langage + gardes de sûreté."""
import os
import shutil
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tools.dev_tools as dev  # noqa: E402


def _ws(monkeypatch):
    d = tempfile.mkdtemp(prefix="fmt_")
    monkeypatch.setattr("core.state.get_workspace_dir", lambda: d)
    return d


@pytest.mark.skipif(not shutil.which("ruff"), reason="ruff absent du PATH")
def test_format_python_avec_ruff(monkeypatch):
    d = _ws(monkeypatch)
    p = os.path.join(d, "m.py")
    with open(p, "w") as f:
        f.write("x=[1,2,3]\ndef  f( a ):return a\n")  # mal formaté
    out = dev.format_code("m.py")
    assert "formaté avec ruff" in out, out
    body = open(p).read()
    assert "x = [1, 2, 3]" in body  # ruff format a normalisé
    # 2e passe : déjà propre.
    assert "déjà bien formaté" in dev.format_code("m.py")


def test_extension_non_supportee(monkeypatch):
    d = _ws(monkeypatch)
    open(os.path.join(d, "data.xyz"), "w").close()
    assert "Aucun formateur standard" in dev.format_code("data.xyz")


def test_hors_workspace_refuse(monkeypatch):
    _ws(monkeypatch)
    assert "hors du workspace" in dev.format_code("/etc/hosts")


def test_fichier_absent(monkeypatch):
    _ws(monkeypatch)
    assert "introuvable" in dev.format_code("nope.py")


def test_chemin_vide(monkeypatch):
    _ws(monkeypatch)
    assert "vide" in dev.format_code("   ")
