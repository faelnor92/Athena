"""Sous-tâches de CODE en PARALLÈLE, chacune dans son worktree git isolé.

L'orchestrateur découpe une grosse tâche en 2-4 sous-tâches INDÉPENDANTES (fichiers
différents !) ; chacune tourne dans un worktree dédié (branche propre, arbre séparé
sous .worktrees/) avec son propre agent Codeur — en parallèle. Le rapport final
liste les branches et comment inspecter/fusionner (la fusion reste une décision
explicite : git_diff subdir=… puis merge).

S'appuie sur l'existant : git_create_worktree (isolation), le Codeur (agent),
contextvars (chaque thread hérite du run courant → les étapes remontent dans la
même timeline, l'identité utilisateur est conservée).
"""
import contextvars
import json
import os
import threading


def _run_subtask(swarm, agent, branch: str, rel_dir: str, task: str) -> str:
    """Un sous-agent Codeur, confiné à SON worktree par consigne explicite."""
    prompt = (
        f"SOUS-TÂCHE PARALLÈLE — worktree isolé « {rel_dir} » (branche {branch}).\n"
        f"RÈGLE ABSOLUE : travaille UNIQUEMENT dans ce dossier — préfixe TOUS les chemins "
        f"de fichiers par {rel_dir}/ (ex. {rel_dir}/src/app.py) et passe subdir='{rel_dir}' "
        f"aux outils git_* et run_checks. Ne touche à RIEN hors de ce dossier.\n"
        f"Quand c'est terminé, fais un git_commit(subdir='{rel_dir}') avec un message clair, "
        f"puis conclus par un résumé de ce qui a été fait.\n\nTÂCHE : {task}"
    )
    try:
        _agent, msgs, _steps = swarm.run(agent, [{"role": "user", "content": prompt}],
                                         locked=True, lock_delegation=True)
        for m in reversed(msgs):
            if m.get("role") == "assistant" and m.get("content"):
                return str(m["content"])
        return "(terminé sans réponse textuelle)"
    except Exception as e:  # noqa: BLE001 — remonte dans le rapport, jamais d'exception
        return f"ÉCHEC : {e}"


def parallel_code_tasks(tasks: str) -> str:
    """
    Lance 2 à 4 sous-tâches de CODE en PARALLÈLE, chacune dans un worktree git isolé
    (branche + dossier séparés) avec son propre agent Codeur. À utiliser pour découper
    une grosse tâche en parties INDÉPENDANTES (des fichiers différents — deux sous-tâches
    qui modifient le même fichier créeront des conflits).

    Args:
        tasks (str): JSON — liste d'objets {"branch": "nom-de-branche", "task": "consigne"}.
            Ex: [{"branch": "feat-api", "task": "ajoute l'endpoint /health"},
                 {"branch": "feat-ui", "task": "ajoute le bouton refresh dans index.html"}]

    Returns:
        str: Rapport par sous-tâche (branche, worktree, résumé) + comment inspecter/fusionner.
    """
    import server
    from tools import git_tools
    if not getattr(server, "swarm", None):
        return "Erreur : l'essaim n'est pas initialisé."
    swarm = server.swarm
    coder_name = next((n for n in swarm.agents if n.lower() in ("codeur", "coder")), None)
    if not coder_name:
        return "Erreur : aucun agent Codeur dans l'essaim."

    try:
        items = json.loads(tasks)
        assert isinstance(items, list)
    except Exception:
        return ('Erreur : `tasks` doit être un JSON liste d\'objets '
                '[{"branch": "...", "task": "..."}].')
    max_par = int(os.getenv("PARALLEL_CODE_MAX", "3") or 3)
    if not 2 <= len(items) <= max(2, max_par + 1):
        return f"Erreur : entre 2 et {max(2, max_par + 1)} sous-tâches (reçu {len(items)})."
    for it in items:
        if not (isinstance(it, dict) and (it.get("branch") or "").strip() and (it.get("task") or "").strip()):
            return "Erreur : chaque sous-tâche doit avoir 'branch' et 'task' non vides."

    # 1. Worktrees (séquentiel : git verrouille l'index pendant `worktree add`).
    prepared = []
    for it in items:
        branch = it["branch"].strip()
        res = git_tools.git_create_worktree(branch)
        if res.startswith("Erreur") and "existe déjà" not in res:
            return f"Impossible de créer le worktree « {branch} » : {res}"
        rel = os.path.join(".worktrees", git_tools._branch_slug(branch))
        prepared.append((branch, rel, it["task"].strip()))

    # 2. Sous-agents en PARALLÈLE (contexte copié : identité + run_id conservés).
    agent = swarm.agents[coder_name]
    results = [None] * len(prepared)
    threads = []
    for i, (branch, rel, task) in enumerate(prepared):
        ctx = contextvars.copy_context()

        def _worker(idx=i, b=branch, r=rel, t=task, c=ctx):
            results[idx] = c.run(_run_subtask, swarm, agent, b, r, t)

        th = threading.Thread(target=_worker, name=f"parallel-code-{branch}", daemon=True)
        threads.append(th)
        th.start()
    for th in threads:
        th.join(timeout=float(os.getenv("PARALLEL_CODE_TIMEOUT", "1800") or 1800))

    # 3. Rapport consolidé.
    out = [f"🧵 {len(prepared)} sous-tâches exécutées en parallèle (agent {coder_name}) :\n"]
    for (branch, rel, task), res in zip(prepared, results):
        status = "⏱️ TIMEOUT (toujours en cours)" if res is None else res
        out.append(f"── Branche « {branch} » (worktree {rel})\n   Tâche : {task[:120]}\n"
                   f"   Résultat : {str(status)[:600]}\n")
    out.append("Inspection : git_diff(subdir='.worktrees/<branche>') ; fusion quand c'est bon : "
               "execute via git_commit puis demande la fusion des branches à l'utilisateur "
               "(ou merge explicite). Nettoyage : git_remove_worktree('<branche>').")
    return "\n".join(out)
