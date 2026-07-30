"""Code-Test-Fix : après un run de l'agent Codeur, lance les vérifications du projet ; en cas
d'échec, on renvoie les erreurs au codeur pour qu'il corrige, puis on revérifie (boucle bornée).

Équivalent « code » de l'auto-correction d'AthenaDesign. La boucle elle-même vit dans le flux
console (routers/chat.py) ; ce module fournit les briques TESTABLES : détection de la commande
de vérification, lecture du verdict, et garde-fous (activation, budget).

Variables :
  CODER_AUTOFIX       "true" (défaut) | "false"
  CODER_AUTOFIX_MAX   nb max de corrections (défaut 2)
  CODER_CHECK_CMD     commande de vérif forcée (sinon auto-détection)
"""
import os
import json


def enabled() -> bool:
    return os.getenv("CODER_AUTOFIX", "true").lower() in ("true", "1", "yes")


def max_attempts() -> int:
    try:
        return max(0, int(os.getenv("CODER_AUTOFIX_MAX", "2") or 2))
    except ValueError:
        return 2


def checks_passed(output: str) -> bool:
    """Vrai si le verdict de run_checks est PASS (run_checks préfixe '✅ PASS' / '❌ FAIL')."""
    return (output or "").lstrip().startswith("✅ PASS")


def _make_has_target(cwd: str) -> str:
    """Renvoie 'test' ou 'check' si le Makefile déclare une de ces cibles, sinon ''."""
    mk = os.path.join(cwd, "Makefile")
    if not os.path.isfile(mk):
        return ""
    try:
        import re as _re
        with open(mk, "r", encoding="utf-8", errors="ignore") as f:
            body = f.read(60000)
        for target in ("test", "check"):
            if _re.search(rf"(?m)^{target}\s*:", body):
                return target
    except Exception:
        pass
    return ""


def detect_check_command(cwd: str) -> str:
    """Commande de vérification du projet. CODER_CHECK_CMD prime ; sinon auto-détection
    multi-langage (JS, Python, Go, Rust, Make, Gradle, Maven). '' → pas d'auto-fix (on ne
    devine pas au hasard)."""
    forced = os.getenv("CODER_CHECK_CMD", "").strip()
    if forced:
        return forced
    if not cwd or not os.path.isdir(cwd):
        return ""

    def _has(name: str) -> bool:
        return os.path.exists(os.path.join(cwd, name))

    # JS/TS : package.json avec un script `test` explicite.
    pj = os.path.join(cwd, "package.json")
    if os.path.isfile(pj):
        try:
            with open(pj, "r", encoding="utf-8") as f:
                if ((json.load(f).get("scripts") or {}).get("test")):
                    return "npm test --silent"
        except Exception:
            pass

    # Go / Rust : marqueurs de projet sans ambiguïté.
    if _has("go.mod"):
        return "go test ./..."
    if _has("Cargo.toml"):
        return "cargo test --quiet"

    # Python : configs, dossiers ou fichiers de test à la racine.
    for marker in ("pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini", "tests", "test"):
        if _has(marker):
            return "pytest -q"
    try:
        import glob as _glob
        if (_glob.glob(os.path.join(cwd, "test_*.py")) or _glob.glob(os.path.join(cwd, "*_test.py"))):
            return "pytest -q"
    except Exception:
        pass

    # JVM : Gradle (wrapper prioritaire), puis Maven.
    if _has("gradlew"):
        return "./gradlew test -q"
    if _has("build.gradle") or _has("build.gradle.kts"):
        return "gradle test -q"
    if _has("pom.xml"):
        return "mvn -q test"

    # Make : uniquement si une cible test/check EXISTE (sinon `make` échoue tout seul).
    target = _make_has_target(cwd)
    if target:
        return f"make {target}"

    return ""
