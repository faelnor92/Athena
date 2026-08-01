"""Outils git agentiques, confinés au dépôt du workspace.

Permettent à un agent codeur d'inspecter et de versionner son travail : statut, diff,
log, création de branche, commit. Exécution SANS shell (liste d'arguments → pas
d'injection), via `git -C <workspace>` (confiné au dépôt du workspace). Le PUSH n'est
volontairement PAS exposé : pousser vers un distant reste une action humaine.
"""
import os
import re
import subprocess


def _workspace_dir():
    try:
        from core.state import get_workspace_dir
        return os.path.realpath(get_workspace_dir())
    except Exception:
        base = os.getenv("ACTIVE_WORKSPACE_DIR", "").strip() or os.path.join(os.getcwd(), "workspace")
        return os.path.realpath(base)


def _resolve_dir(subdir: str = ""):
    """Répertoire cible (workspace ou un sous-dossier, ex. un worktree), confiné au
    workspace. Renvoie (abspath, None) ou (None, err)."""
    ws = _workspace_dir()
    sub = (subdir or "").strip().strip("/")
    if not sub:
        return ws, None
    real = os.path.realpath(os.path.join(ws, sub))
    if os.path.commonpath([real, ws]) != ws:
        return None, "Erreur : chemin hors du workspace refusé."
    return real, None


def _run_git(args, timeout: int = 30, subdir: str = ""):
    target, err = _resolve_dir(subdir)
    if err:
        return 1, "", err
    try:
        res = subprocess.run(["git", "-C", target] + args, capture_output=True, text=True, timeout=timeout)
        return res.returncode, res.stdout, res.stderr
    except FileNotFoundError:
        return 127, "", "git n'est pas installé sur l'hôte."
    except subprocess.TimeoutExpired:
        return 124, "", f"git a dépassé le délai de {timeout}s."
    except Exception as e:
        return 1, "", str(e)


def _is_repo(subdir: str = "") -> bool:
    rc, out, _ = _run_git(["rev-parse", "--is-inside-work-tree"], subdir=subdir)
    return rc == 0 and out.strip() == "true"


def _need_repo(subdir: str = ""):
    if not _is_repo(subdir):
        return "Erreur : le workspace n'est pas un dépôt git (utilise « git init » via execute_bash_command si voulu)."
    return None


def _ro_guard():
    """Bloque les opérations git d'écriture si le projet actif est en lecture seule (viewer)."""
    try:
        from core import projects
        if not projects.can_write():
            return "Erreur : projet en LECTURE SEULE (rôle lecteur) — opération git d'écriture refusée."
    except Exception:
        pass
    return None


def git_status(subdir: str = "") -> str:
    """Affiche l'état du dépôt git (branche courante + fichiers modifiés).
    subdir: sous-dossier du workspace (ex. un worktree '.worktrees/feature-x')."""
    err = _need_repo(subdir)
    if err:
        return err
    rc, branch, _ = _run_git(["rev-parse", "--abbrev-ref", "HEAD"], subdir=subdir)
    rc2, out, errout = _run_git(["status", "--short"], subdir=subdir)
    if rc2 != 0:
        return f"Erreur git status : {errout.strip()}"
    body = out.strip() or "(arbre de travail propre)"
    return f"[branche : {branch.strip()}]\n{body}"


def git_diff(path: str = "", staged: bool = False, subdir: str = "") -> str:
    """Affiche le diff. path: limiter à un fichier. staged=True pour les modifs indexées.
    subdir: sous-dossier du workspace (ex. un worktree)."""
    err = _need_repo(subdir)
    if err:
        return err
    args = ["diff"]
    if staged:
        args.append("--cached")
    if path:
        args += ["--", path]
    rc, out, errout = _run_git(args, timeout=30, subdir=subdir)
    if rc != 0:
        return f"Erreur git diff : {errout.strip()}"
    out = out.strip()
    if not out:
        return "(aucune différence)"
    if len(out) > 8000:
        out = out[:8000] + "\n… [diff tronqué]"
    return out


def git_log(count: int = 10, subdir: str = "") -> str:
    """Affiche les derniers commits (hash court + message). count: nombre de commits.
    subdir: sous-dossier du workspace (ex. un worktree)."""
    err = _need_repo(subdir)
    if err:
        return err
    count = max(1, min(int(count or 10), 100))
    rc, out, errout = _run_git(["log", f"-{count}", "--pretty=format:%h %ad %s", "--date=short"], subdir=subdir)
    if rc != 0:
        return f"Erreur git log : {errout.strip()}"
    return out.strip() or "(aucun commit)"


def git_create_branch(name: str, subdir: str = "") -> str:
    """Crée une nouvelle branche et bascule dessus (git checkout -b). name: nom de branche.
    subdir: sous-dossier du workspace (ex. un worktree)."""
    _g = _ro_guard()
    if _g:
        return _g
    err = _need_repo(subdir)
    if err:
        return err
    name = (name or "").strip()
    if not re.match(r"^[A-Za-z0-9._/-]+$", name) or name.startswith("-"):
        return "Erreur : nom de branche invalide (lettres, chiffres, . _ / - uniquement)."
    rc, out, errout = _run_git(["checkout", "-b", name], subdir=subdir)
    if rc != 0:
        return f"Erreur création de branche : {(errout or out).strip()}"
    return f"Branche créée et active : {name}"


def git_commit(message: str, all_changes: bool = True, subdir: str = "") -> str:
    """
    Indexe les modifications puis crée un commit. message: message de commit (sémantique).
    all_changes=True indexe tout le suivi modifié (git add -A) ; sinon ne commite que ce
    qui est déjà indexé. subdir: sous-dossier du workspace (ex. un worktree). Ne POUSSE pas.
    """
    _g = _ro_guard()
    if _g:
        return _g
    err = _need_repo(subdir)
    if err:
        return err
    message = (message or "").strip()
    if not message:
        return "Erreur : message de commit vide."
    if all_changes:
        rc, _o, e = _run_git(["add", "-A"], subdir=subdir)
        if rc != 0:
            return f"Erreur git add : {e.strip()}"
    rc, out, errout = _run_git(["commit", "-m", message], subdir=subdir)
    combined = (out + "\n" + errout).strip()
    if rc != 0:
        if "nothing to commit" in combined.lower():
            return "Rien à committer (arbre de travail propre)."
        if "Please tell me who you are" in combined or "user.email" in combined:
            return ("Erreur : identité git non configurée. Configure user.name/user.email "
                    "dans le dépôt avant de committer.")
        return f"Erreur git commit : {combined}"
    rc2, short, _ = _run_git(["rev-parse", "--short", "HEAD"], subdir=subdir)
    return f"Commit créé ({short.strip()}) : {message}"


# --- Worktrees : répertoires de travail isolés (branches en parallèle) ------
def _branch_slug(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-") or "wt"


def git_create_worktree(branch: str) -> str:
    """
    Crée un WORKTREE isolé (répertoire de travail séparé sur une nouvelle branche) sous
    .worktrees/ DANS le workspace, pour bosser une feature sans toucher l'arbre principal.
    Renvoie le sous-dossier à passer aux autres outils (read_file/edit_file/git_* via subdir).
    branch: nom de la branche (créée si absente).
    """
    _g = _ro_guard()
    if _g:
        return _g
    err = _need_repo()
    if err:
        return err
    branch = (branch or "").strip()
    if not re.match(r"^[A-Za-z0-9._/-]+$", branch) or branch.startswith("-"):
        return "Erreur : nom de branche invalide."
    rel = os.path.join(".worktrees", _branch_slug(branch))
    target, derr = _resolve_dir(rel)
    if derr:
        return derr
    if os.path.exists(target):
        return f"Un worktree existe déjà : {rel}"
    # -B : crée ou réinitialise la branche sur HEAD courant.
    rc, out, errout = _run_git(["worktree", "add", "-B", branch, target])
    if rc != 0:
        return f"Erreur worktree : {(errout or out).strip()}"
    return (f"Worktree créé : {rel} (branche « {branch} »). Utilise subdir='{rel}' sur "
            "read_file/edit_file/run_checks/git_* pour y travailler.")


def git_list_worktrees() -> str:
    """Liste les worktrees du dépôt (chemin + branche)."""
    err = _need_repo()
    if err:
        return err
    rc, out, errout = _run_git(["worktree", "list"])
    if rc != 0:
        return f"Erreur : {errout.strip()}"
    ws = _workspace_dir()
    lines = []
    for l in (out or "").splitlines():
        lines.append(l.replace(ws + os.sep, "").replace(ws, "."))
    return "\n".join(lines) or "(aucun worktree)"


def git_remove_worktree(subdir: str) -> str:
    """Supprime un worktree (par son sous-dossier, ex. '.worktrees/feature-x'). La branche
    associée est conservée. subdir: le sous-dossier renvoyé par git_create_worktree."""
    err = _need_repo()
    if err:
        return err
    target, derr = _resolve_dir(subdir)
    if derr:
        return derr
    if target == _workspace_dir():
        return "Erreur : refuse de supprimer le workspace principal."
    rc, out, errout = _run_git(["worktree", "remove", "--force", target])
    if rc != 0:
        return f"Erreur : {(errout or out).strip()}"
    return f"Worktree supprimé : {subdir}"


def prepare_pull_request(title: str, branch: str = "", base: str = "", subdir: str = "") -> str:
    """
    PRÉPARE une Pull Request : bascule/crée la branche si demandé, committe les
    modifications en attente, et rédige la description (résumé des commits + fichiers
    touchés). Le PUSH et la création de la PR restent des actions HUMAINES : l'outil
    renvoie les commandes exactes à exécuter (sécurité : Athena ne pousse jamais).

    Args:
        title (str): Titre de la PR (sert aussi de message de commit si besoin).
        branch (str): Branche de travail (créée depuis HEAD si absente). Vide = branche courante.
        base (str): Branche cible de la PR (défaut : main, sinon master).
        subdir (str): Travailler dans un worktree (ex. '.worktrees/feat-x').

    Returns:
        str: Description de PR prête à coller + commandes push/gh à exécuter.
    """
    _g = _ro_guard()
    if _g:
        return _g
    err = _need_repo(subdir)
    if err:
        return err
    if not (title or "").strip():
        return "Erreur : donne un titre à la PR."

    # Branche cible (base) : main, sinon master, sinon celle fournie.
    if not (base or "").strip():
        rc, _, _ = _run_git(["rev-parse", "--verify", "main"], subdir=subdir)
        base = "main" if rc == 0 else "master"

    # Branche de travail : bascule/création si demandée.
    rc, cur, _ = _run_git(["rev-parse", "--abbrev-ref", "HEAD"], subdir=subdir)
    cur = (cur or "").strip()
    if (branch or "").strip() and branch.strip() != cur:
        b = branch.strip()
        if not re.match(r"^[A-Za-z0-9._/-]+$", b) or b.startswith("-"):
            return "Erreur : nom de branche invalide."
        rc, out, errout = _run_git(["checkout", "-B", b], subdir=subdir)
        if rc != 0:
            return f"Erreur checkout : {(errout or out).strip()}"
        cur = b
    if cur == base:
        return (f"Erreur : tu es sur « {base} » (la branche cible). Donne un nom de "
                "branche de travail (paramètre `branch`).")

    # Commit des modifications en attente (message = titre).
    rc, status, _ = _run_git(["status", "--porcelain"], subdir=subdir)
    if (status or "").strip():
        _run_git(["add", "-A"], subdir=subdir)
        rc, out, errout = _run_git(["commit", "-m", title.strip()], subdir=subdir)
        if rc != 0:
            return f"Erreur commit : {(errout or out).strip()}"

    # Description : commits + fichiers touchés depuis la base.
    _, log, _ = _run_git(["log", "--oneline", f"{base}..HEAD"], subdir=subdir)
    _, stat, _ = _run_git(["diff", "--stat", f"{base}...HEAD"], subdir=subdir)
    if not (log or "").strip():
        return f"Erreur : aucun commit d'écart avec « {base} » — rien à proposer en PR."
    body = (f"## {title.strip()}\n\n### Commits\n"
            + "\n".join(f"- {l}" for l in log.splitlines())
            + "\n\n### Fichiers modifiés\n```\n" + (stat or "").strip() + "\n```\n")
    return (f"✅ PR prête sur la branche « {cur} » (cible : {base}).\n\n"
            f"--- DESCRIPTION (à coller) ---\n{body}\n"
            f"--- COMMANDES À EXÉCUTER (humain) ---\n"
            f"git push -u origin {cur}\n"
            f"gh pr create --base {base} --title \"{title.strip()}\" --body-file <(cat <<'PRBODY'\n{body}\nPRBODY\n)\n"
            f"(le push n'est volontairement pas fait par Athena)")


def _parse_branch_list(branches) -> list:
    """Accepte un JSON liste, une liste Python, ou une chaîne séparée par virgules/espaces."""
    import json as _json
    if isinstance(branches, list):
        items = branches
    else:
        s = (branches or "").strip()
        try:
            parsed = _json.loads(s)
            items = parsed if isinstance(parsed, list) else [s]
        except Exception:
            items = re.split(r"[,\s]+", s)
    out = []
    for b in items:
        b = str(b or "").strip()
        if b and re.match(r"^[A-Za-z0-9._/-]+$", b) and not b.startswith("-"):
            out.append(b)
    return out


def integrate_branches(branches, base: str = "") -> str:
    """
    INTÈGRE des branches de code (issues de parallel_code_tasks) dans la branche courante en
    les fusionnant une par une. Une fusion en CONFLIT est ANNULÉE (git merge --abort) et
    signalée avec les fichiers concernés — les branches propres, elles, restent fusionnées.
    Sûr : refuse si l'arbre de travail n'est pas propre (commite d'abord).

    Args:
        branches: branches à intégrer — JSON liste, ou chaîne « feat-a, feat-b ».
        base (str): branche cible d'accueil. Vide = branche COURANTE.

    Returns:
        str: rapport (fusionnées / en conflit + fichiers) et étapes suivantes.
    """
    _g = _ro_guard()
    if _g:
        return _g
    err = _need_repo()
    if err:
        return err
    todo = _parse_branch_list(branches)
    if not todo:
        return "Erreur : donne au moins une branche (ex. [\"feat-api\", \"feat-ui\"])."

    # Arbre propre requis : une fusion par-dessus des modifs non commitées est dangereuse.
    _, status, _ = _run_git(["status", "--porcelain"])
    if (status or "").strip():
        return ("Erreur : l'arbre de travail n'est pas propre. Committe ou remise tes "
                "changements avant d'intégrer (git_commit).")

    # Branche d'accueil.
    if (base or "").strip():
        rc, out, errout = _run_git(["checkout", base.strip()])
        if rc != 0:
            return f"Erreur : impossible de basculer sur « {base.strip()} » : {(errout or out).strip()}"
    _, cur, _ = _run_git(["rev-parse", "--abbrev-ref", "HEAD"])
    cur = (cur or "").strip()

    merged, conflicts, missing = [], [], []
    for b in todo:
        if b == cur:
            continue  # on n'intègre pas la branche d'accueil dans elle-même
        rc, _, _ = _run_git(["rev-parse", "--verify", b])
        if rc != 0:
            missing.append(b)
            continue
        rc, out, errout = _run_git(["merge", "--no-ff", "--no-edit", b], timeout=60)
        if rc == 0:
            merged.append(b)
        else:
            # Conflit (ou autre échec) → on relève les fichiers en conflit puis on ANNULE.
            _, uo, _ = _run_git(["diff", "--name-only", "--diff-filter=U"])
            files = [f for f in (uo or "").splitlines() if f.strip()]
            _run_git(["merge", "--abort"])
            conflicts.append((b, files or [(errout or out).strip()[:200]]))

    lines = [f"🔀 Intégration dans « {cur} » :"]
    if merged:
        lines.append("✅ Fusionnées : " + ", ".join(merged))
    for b, files in conflicts:
        lines.append(f"⚠️ CONFLIT sur « {b} » (fusion annulée) — fichiers : " + ", ".join(map(str, files)))
    if missing:
        lines.append("❓ Branches introuvables : " + ", ".join(missing))
    if conflicts:
        lines.append("Pour un conflit : ouvre la branche (git_diff), résous à la main, ou "
                     "re-découpe la sous-tâche sur des fichiers distincts.")
    if merged:
        lines.append("Nettoyage des worktrees fusionnés : git_remove_worktree('<branche>').")
    return "\n".join(lines)
