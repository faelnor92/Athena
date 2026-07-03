"""Réglages PROPRES à l'utilisateur courant (chacun gère les siens — pas admin).

Aujourd'hui : configuration LLM par-utilisateur (modèle préféré + clés API perso) avec
repli sur la config de base si non renseigné. Demain : autres préférences perso.
"""
from fastapi import APIRouter
from pydantic import BaseModel

from core import user_config

router = APIRouter(tags=["User Settings"])

# Champs LLM gérables par utilisateur (mêmes noms que les variables d'env globales).
_LLM_KEYS = ["OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY",
             "CUSTOM_LLM_API_BASE", "CUSTOM_LLM_API_KEY"]


def _mask(v: str) -> str:
    v = (v or "").strip()
    if not v:
        return ""
    return f"{v[:4]}...{v[-4:]}" if len(v) > 8 else "***"


@router.get("/api/me/llm")
async def get_my_llm():
    """Config LLM de l'utilisateur courant (clés masquées). Champs vides = repli sur la base."""
    cfg = user_config.get_all()
    out = {"model": cfg.get("LLM_MODEL", "") or "", "using_base": not any(cfg.get(k) for k in _LLM_KEYS + ["LLM_MODEL"])}
    # Modèles SPÉCIALISÉS (optionnels) : vide = la feature suit le modèle du chat (LLM_MODEL).
    out["design_model"] = cfg.get("DESIGN_MODEL", "") or ""
    out["code_model"] = cfg.get("CODE_MODEL", "") or ""
    for k in _LLM_KEYS:
        out[k] = _mask(cfg.get(k, ""))
    return out


class MyLlmRequest(BaseModel):
    model: str | None = None
    design_model: str | None = None  # modèle dédié AthenaDesign (vide = suit le chat)
    code_model: str | None = None    # modèle dédié console code (vide = suit le chat)
    keys: dict = None  # {OPENAI_API_KEY: "...", ...} ; valeur masquée/vide = inchangée


@router.post("/api/me/llm")
async def set_my_llm(req: MyLlmRequest):
    """Met à jour la config LLM de l'utilisateur courant. Une valeur masquée ('...') ou
    absente laisse la clé inchangée ; une chaîne vide explicite efface (repli sur la base)."""
    updates = {}
    if req.model is not None:
        updates["LLM_MODEL"] = req.model.strip()
    if req.design_model is not None:
        updates["DESIGN_MODEL"] = req.design_model.strip()
    if req.code_model is not None:
        updates["CODE_MODEL"] = req.code_model.strip()
    for k, v in (req.keys or {}).items():
        if k not in _LLM_KEYS:
            continue
        if v is None or "..." in str(v) or v == "***":
            continue  # masqué → inchangé
        updates[k] = str(v).strip()
    if updates:
        user_config.set_many(updates)
    return {"status": "success"}


# --- Mon briefing quotidien : sections à la carte (par compte) ----------------
BRIEFING_SECTIONS = ("meteo", "agenda", "departs", "taches", "courses", "mails", "infra", "vigie")


@router.get("/api/me/briefing")
async def get_my_briefing():
    """Sections cochées du briefing quotidien de l'utilisateur courant (défaut : tout)."""
    cfg = user_config.get("BRIEFING_SECTIONS") or {}
    if not isinstance(cfg, dict):
        cfg = {}
    return {"sections": {k: bool(cfg.get(k, True)) for k in BRIEFING_SECTIONS}}


class MyBriefingRequest(BaseModel):
    sections: dict


@router.post("/api/me/briefing")
async def set_my_briefing(req: MyBriefingRequest):
    """Enregistre les sections voulues ({meteo: true, mails: false, …})."""
    clean = {k: bool((req.sections or {}).get(k, True)) for k in BRIEFING_SECTIONS}
    user_config.set("BRIEFING_SECTIONS", clean)
    return {"status": "success", "sections": clean}


@router.get("/api/me/usage")
async def my_usage():
    """Usage (requêtes, tokens, coût) du compte courant : aujourd'hui, 30 j, total."""
    import time
    from core.tracing import run_store
    from core.user_config import current_user_key
    u = current_user_key()
    day = time.time() - 86400
    month = time.time() - 30 * 86400
    return {
        "user": u,
        "today": run_store.usage_for(u, day),
        "month": run_store.usage_for(u, month),
        "total": run_store.usage_for(u),
    }


@router.get("/api/usage")
async def all_usage():
    """Usage agrégé PAR UTILISATEUR (admin) : 30 j et total."""
    import time
    from core.tracing import run_store
    return {"month": run_store.usage_by_user(time.time() - 30 * 86400),
            "total": run_store.usage_by_user()}
