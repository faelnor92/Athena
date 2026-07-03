"""Assistant de PREMIER LANCEMENT (onboarding) : au premier démarrage, rien n'est
configuré et l'UI échoue silencieusement (« le modèle ne répond pas »). Le wizard
guide les 2 étapes vitales — connecter une IA (avec TEST réel), sécuriser l'accès —
puis laisse la main.

GET  /api/onboarding/status    → {needed, llm_configured, auth_configured}
POST /api/onboarding/test-llm  → teste une config LLM (1 vrai appel court) SANS la sauver
POST /api/onboarding/complete  → marque l'assistant comme terminé (ONBOARDING_DONE)

La SAUVEGARDE passe par l'endpoint existant /api/config/env (aucune logique dupliquée).
Protection : accessible au premier boot (aucune auth encore) ; dès qu'une auth existe,
les POST sont réservés à l'admin (listes _ADMIN_EXACT du middleware).
"""
import os

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["Onboarding"])

_LLM_KEYS = ("CUSTOM_LLM_API_BASE", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY",
             "GROQ_API_KEY", "MISTRAL_API_KEY", "OPENROUTER_API_KEY", "DASHSCOPE_API_KEY")


def _llm_configured() -> bool:
    return any(os.getenv(k, "").strip() for k in _LLM_KEYS)


def _auth_configured() -> bool:
    from core.users import user_store
    return bool(os.getenv("ADMIN_PASSWORD", "").strip()) or user_store.count() > 0


@router.get("/api/onboarding/status")
async def onboarding_status():
    done = os.getenv("ONBOARDING_DONE", "").lower() in ("true", "1", "yes")
    return {
        "needed": not done and not _llm_configured(),
        "llm_configured": _llm_configured(),
        "auth_configured": _auth_configured(),
    }


class TestLlmRequest(BaseModel):
    model: str = ""
    api_base: str = ""
    api_key: str = ""


@router.post("/api/onboarding/test-llm")
async def onboarding_test_llm(req: TestLlmRequest):
    """UN vrai appel court à la config proposée — le wizard ne sauvegarde que si ça répond."""
    import asyncio
    from core.swarm.llm import _completion

    model = (req.model or "").strip()
    if not model:
        return {"ok": False, "detail": "Indique un nom de modèle."}
    kwargs = {"messages": [{"role": "user", "content": "Réponds juste : ok"}],
              "max_tokens": 5, "timeout": 20}
    if (req.api_base or "").strip():
        base = req.api_base.strip()
        if "/v1" in base and "/api" not in base:
            base = base.replace("/v1", "/api/v1")  # même auto-correction Open WebUI que _complete
        kwargs["api_base"] = base
        kwargs["api_key"] = (req.api_key or "").strip() or "placeholder-key"
        kwargs["model"] = model if "/" in model else f"openai/{model}"
    else:
        kwargs["model"] = model
        if (req.api_key or "").strip():
            kwargs["api_key"] = req.api_key.strip()
    try:
        resp = await asyncio.to_thread(lambda: _completion(**kwargs))
        text = (resp.choices[0].message.content or "").strip()
        return {"ok": True, "detail": f"Le modèle répond ({text[:40] or 'réponse vide mais joignable'})."}
    except Exception as e:
        return {"ok": False, "detail": f"Échec : {str(e)[:220]}"}


@router.post("/api/onboarding/complete")
async def onboarding_complete():
    """Marque l'assistant terminé (il ne réapparaîtra plus, même sans LLM configuré)."""
    from routers.config_system import save_config_env, SaveEnvRequest
    await save_config_env(SaveEnvRequest(env={"ONBOARDING_DONE": "true"}))
    return {"ok": True}
