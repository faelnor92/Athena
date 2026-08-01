"""Intégration des worktrees/branches parallèles : merge propre, conflit détecté + annulé,
garde arbre-non-propre. Utilise un vrai dépôt git temporaire."""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tools.git_tools as gt  # noqa: E402


def _git(d, *args):
    return subprocess.run(["git", "-C", d, *args], capture_output=True, text=True)


def _repo():
    d = tempfile.mkdtemp(prefix="integ_")
    _git(d, "init", "-q", "-b", "main")
    _git(d, "config", "user.email", "t@t.t")
    _git(d, "config", "user.name", "t")
    with open(os.path.join(d, "base.txt"), "w") as f:
        f.write("base\n")
    _git(d, "add", "-A")
    _git(d, "commit", "-qm", "init")
    return d


def _branch_with_file(d, branch, fname, content):
    _git(d, "checkout", "-q", "-b", branch)
    with open(os.path.join(d, fname), "w") as f:
        f.write(content)
    _git(d, "add", "-A")
    _git(d, "commit", "-qm", f"work {branch}")
    _git(d, "checkout", "-q", "main")


def test_merge_propre_de_branches_independantes(monkeypatch):
    d = _repo()
    _branch_with_file(d, "feat-a", "a.txt", "A\n")
    _branch_with_file(d, "feat-b", "b.txt", "B\n")
    monkeypatch.setattr(gt, "_workspace_dir", lambda: d)
    monkeypatch.setattr("core.projects.can_write", lambda: True, raising=False)

    out = gt.integrate_branches(["feat-a", "feat-b"])
    assert "Fusionnées" in out and "feat-a" in out and "feat-b" in out
    # Les deux fichiers sont bien présents sur main après intégration.
    assert os.path.isfile(os.path.join(d, "a.txt"))
    assert os.path.isfile(os.path.join(d, "b.txt"))


def test_conflit_detecte_et_annule(monkeypatch):
    d = _repo()
    # Deux branches modifient le MÊME fichier différemment → conflit.
    _branch_with_file(d, "feat-x", "shared.txt", "version X\n")
    _branch_with_file(d, "feat-y", "shared.txt", "version Y\n")
    monkeypatch.setattr(gt, "_workspace_dir", lambda: d)
    monkeypatch.setattr("core.projects.can_write", lambda: True, raising=False)

    out = gt.integrate_branches("feat-x, feat-y")
    assert "feat-x" in out and "CONFLIT" in out and "shared.txt" in out
    # La fusion en conflit a été ANNULÉE → arbre propre, pas de marqueurs de conflit.
    status = _git(d, "status", "--porcelain").stdout
    assert status.strip() == "", f"l'arbre devrait être propre après --abort : {status!r}"


def test_refuse_arbre_non_propre(monkeypatch):
    d = _repo()
    _branch_with_file(d, "feat-a", "a.txt", "A\n")
    with open(os.path.join(d, "dirty.txt"), "w") as f:
        f.write("uncommitted\n")
    monkeypatch.setattr(gt, "_workspace_dir", lambda: d)
    monkeypatch.setattr("core.projects.can_write", lambda: True, raising=False)
    out = gt.integrate_branches(["feat-a"])
    assert "n'est pas propre" in out


def test_branche_introuvable(monkeypatch):
    d = _repo()
    monkeypatch.setattr(gt, "_workspace_dir", lambda: d)
    monkeypatch.setattr("core.projects.can_write", lambda: True, raising=False)
    out = gt.integrate_branches(["nexiste-pas"])
    assert "introuvables" in out and "nexiste-pas" in out
