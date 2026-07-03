"""Sous-tâches de code parallèles en worktrees + préparation de PR."""
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_parallel_code_tasks_valide_et_parallelise(monkeypatch):
    import server
    from tools import git_tools, parallel_code

    class _Agent:
        name = "Codeur"

    calls = {"prompts": [], "worktrees": []}

    class _Swarm:
        agents = {"Codeur": _Agent()}

        def run(self, agent, messages, **kw):
            calls["prompts"].append(messages[0]["content"])
            assert kw.get("locked") and kw.get("lock_delegation"), \
                "les sous-agents doivent être verrouillés sur le Codeur"
            return agent, messages + [{"role": "assistant", "content": "sous-tâche faite"}], []

    monkeypatch.setattr(server, "swarm", _Swarm(), raising=False)
    monkeypatch.setattr(git_tools, "git_create_worktree",
                        lambda b: calls["worktrees"].append(b) or f"Worktree créé : .worktrees/{b}")

    # Validation d'entrée
    assert parallel_code.parallel_code_tasks("pas du json").startswith("Erreur")
    assert parallel_code.parallel_code_tasks('[{"branch": "solo", "task": "x"}]').startswith("Erreur"), \
        "1 seule sous-tâche = pas de parallélisme, refus"
    assert "branch" in parallel_code.parallel_code_tasks('[{"branch": "a"}, {"task": "b"}]')

    out = parallel_code.parallel_code_tasks(json.dumps([
        {"branch": "feat-a", "task": "ajoute A"},
        {"branch": "feat-b", "task": "ajoute B"},
    ]))
    assert "2 sous-tâches" in out and "feat-a" in out and "feat-b" in out, out
    assert calls["worktrees"] == ["feat-a", "feat-b"]
    assert len(calls["prompts"]) == 2
    assert ".worktrees/feat-a" in calls["prompts"][0], "le sous-agent doit être confiné à SON worktree"
    assert "sous-tâche faite" in out
    print("OK: parallel_code_tasks (validation, confinement, rapport)")


def test_prepare_pull_request_bout_en_bout(monkeypatch):
    from tools import git_tools
    d = tempfile.mkdtemp(prefix="pr-test-")
    subprocess.run(["git", "-C", d, "init", "-q", "-b", "main"], check=True)
    subprocess.run(["git", "-C", d, "config", "user.email", "t@t"], check=True)
    subprocess.run(["git", "-C", d, "config", "user.name", "t"], check=True)
    with open(os.path.join(d, "a.txt"), "w") as f:
        f.write("v1")
    subprocess.run(["git", "-C", d, "add", "-A"], check=True)
    subprocess.run(["git", "-C", d, "commit", "-qm", "init"], check=True)
    monkeypatch.setattr(git_tools, "_workspace_dir", lambda: d)

    # Sur main sans branche → refus explicite.
    assert "branche cible" in git_tools.prepare_pull_request("Mon titre")

    # Modif en attente + branche → commit + description + commandes humaines.
    with open(os.path.join(d, "a.txt"), "w") as f:
        f.write("v2 corrigée")
    out = git_tools.prepare_pull_request("Corrige le bug A", branch="fix-a")
    assert out.startswith("✅"), out
    assert "### Commits" in out and "Corrige le bug A" in out
    assert "a.txt" in out, "les fichiers modifiés doivent figurer dans la description"
    assert "git push -u origin fix-a" in out, "le push doit rester une commande HUMAINE"
    # Le commit a bien eu lieu sur la branche.
    log = subprocess.run(["git", "-C", d, "log", "--oneline", "main..fix-a"],
                         capture_output=True, text=True).stdout
    assert "Corrige le bug A" in log
    print("OK: prepare_pull_request (branche, commit, description, commandes humaines)")


if __name__ == "__main__":
    class _MP:
        def setattr(self, o, n, v, raising=True): setattr(o, n, v)
    test_parallel_code_tasks_valide_et_parallelise(_MP())
    test_prepare_pull_request_bout_en_bout(_MP())
    print("\nTous les tests parallel_code/PR passent.")
