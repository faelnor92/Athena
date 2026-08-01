"""QA design VISUELLE — « l'outil regarde son propre rendu ».

Le générateur AthenaDesign produit du code qui TOURNE ; ça ne garantit pas que ça REND BIEN.
Ici on ferme la boucle : on rend l'artefact web headless (Chromium, même moteur que l'export
PDF), on capture DESKTOP + MOBILE, on envoie les captures à un modèle VISION avec la grille de
qualité, et on renvoie une liste de défauts VISUELS concrets (contraste/lisibilité AA,
débordement, scroll horizontal mobile, zones vides/cassées, hiérarchie molle, alignement).
L'appelant (routers/athenadesign) transforme ces défauts en un prompt de raffinement ciblé.

Tout est DÉFENSIF et OPT-IN (flag ATHENADESIGN_VISUAL_QA) : sans Chromium ni vision, on renvoie
simplement « aucun défaut » (0 régression). Réutilise l'infra existante :
  - rendu   : tools.browser_tools._find_chromium (+ flag --screenshot)
  - vision  : core.state.swarm._complete avec un modèle multimodal (images en base64, cf.
              [[modeles-endpoint]] : l'endpoint exige des data-URL, pas des URL distantes).
"""
import base64
import json
import os
import re
import subprocess
import tempfile

# Points de rendu : desktop large + mobile étroit (vérifie la promesse « responsive sans
# scroll horizontal » que le prompt demande mais que rien ne contrôlait).
VIEWPORTS = (("desktop", 1440, 900), ("mobile", 390, 844))


def enabled() -> bool:
    return os.getenv("ATHENADESIGN_VISUAL_QA", "false").strip().lower() in ("true", "1", "yes")


def render_screenshot(html: str, width: int, height: int = 900, timeout: int = 45):
    """Rend `html` headless et renvoie un PNG (bytes) à la largeur donnée, ou None si indispo."""
    from tools import browser_tools
    chrome = browser_tools._find_chromium()
    if not chrome or not (html or "").strip():
        return None
    d = tempfile.mkdtemp(prefix="ad-shot-")
    html_path = os.path.join(d, "design.html")
    png_path = os.path.join(d, "shot.png")
    try:
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html)
        subprocess.run(
            [chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--no-first-run",
             "--disable-extensions", "--hide-scrollbars",
             f"--user-data-dir={os.path.join(d, 'profile')}",
             f"--window-size={int(width)},{int(height)}",
             "--virtual-time-budget=8000",
             f"--screenshot={png_path}", f"file://{html_path}"],
            capture_output=True, timeout=timeout,
        )
        if os.path.isfile(png_path):
            with open(png_path, "rb") as f:
                return f.read()
    except Exception:
        return None
    return None


_RUBRIC = (
    "Tu es directeur artistique et tu passes une revue QUALITÉ sur des captures d'écran d'une "
    "page web (rendu réel). Deux vues : DESKTOP (1440px) et MOBILE (390px). Repère UNIQUEMENT "
    "des défauts VISUELS concrets et corrigeables :\n"
    "- contraste/lisibilité insuffisants (texte peu lisible, viser WCAG AA) ;\n"
    "- éléments qui débordent, se chevauchent, sont coupés, ou SCROLL HORIZONTAL en mobile ;\n"
    "- zones vides/cassées, images/icônes manquantes, écran quasi blanc ;\n"
    "- hiérarchie visuelle molle (titres pas assez dominants), alignements/espacements incohérents ;\n"
    "- palette criarde ou plate (aplats de couleur primaire brute).\n"
    "Réponds STRICTEMENT par un tableau JSON de 0 à 4 chaînes, chacune = UN défaut précis et "
    "actionnable (ex. \"Le sous-titre gris #999 sur fond blanc manque de contraste (AA)\"). "
    "Si le rendu est déjà de grande qualité, renvoie []. AUCUN autre texte que le tableau JSON."
)


def _parse_defects(text: str) -> list:
    """Extrait la liste de défauts d'une réponse LLM (tolère le bavardage autour du JSON)."""
    text = (text or "").strip()
    if not text:
        return []
    m = re.search(r"\[.*\]", text, re.DOTALL)
    if m:
        try:
            arr = json.loads(m.group(0))
            return [str(x).strip() for x in arr if str(x).strip()][:4]
        except Exception:
            pass
    return []


def critique(shots: list, design_system: str = "") -> list:
    """Envoie les captures (liste de (label, png_bytes)) au modèle vision. Renvoie les défauts.

    Défensif : renvoie [] si pas de modèle vision, pas d'images, ou toute erreur."""
    shots = [(lbl, png) for (lbl, png) in (shots or []) if png]
    if not shots:
        return []
    try:
        from core.state import swarm as _sw
        from core.athenadesign_generator import _athena_default_model, _model_supports_vision
    except Exception:
        return []
    model = _athena_default_model()
    if not _model_supports_vision(model):
        return []  # sans vision on ne juge pas au pif (0 régression)

    content = [{"type": "text", "text": _RUBRIC
                + (f"\n\nCharte à respecter :\n{design_system}" if design_system else "")}]
    for label, png in shots:
        content.append({"type": "text", "text": f"Vue {label} :"})
        b64 = base64.b64encode(png).decode("ascii")
        content.append({"type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{b64}"}})
    try:
        resp = _sw._complete(model, [{"role": "user", "content": content}],
                             tools_schema=None, allow_continuation=False,
                             allow_fallback=True, max_tokens=500)
        return _parse_defects(resp.choices[0].message.content or "")
    except Exception:
        return []


def review(html: str, design_system: str = "") -> dict:
    """Rend desktop+mobile, critique, renvoie {"defects": [...], "viewports": [labels rendus]}.

    Boucle de QA COMPLÈTE et défensive. Sans Chromium/vision → {"defects": [], ...} (no-op)."""
    shots, rendered = [], []
    for label, w, h in VIEWPORTS:
        png = render_screenshot(html, w, h)
        if png:
            shots.append((label, png))
            rendered.append(label)
    return {"defects": critique(shots, design_system), "viewports": rendered}


def defects_to_prompt(defects: list) -> str:
    """Transforme les défauts en consigne de raffinement CIBLÉE (conserve l'intention/le style)."""
    lines = "\n".join(f"- {d}" for d in defects)
    return (
        "REVUE QUALITÉ VISUELLE du rendu actuel : les défauts suivants ont été repérés sur des "
        "captures d'écran réelles (desktop + mobile). CORRIGE-LES en conservant STRICTEMENT "
        "l'intention, le contenu, la structure et le style d'ensemble — améliore, ne réécris pas "
        "tout. Renvoie le code COMPLET de la page.\n\n"
        f"DÉFAUTS À CORRIGER :\n{lines}"
    )
