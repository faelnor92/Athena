import os
import re
import json
import time
import uuid
import shlex
import tempfile
import secrets
import asyncio
import threading
import contextvars
from fastapi import FastAPI, HTTPException, File, UploadFile, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Dict, Any
from dotenv import load_dotenv

# Chargement du .env
load_dotenv()

# Confiner par défaut l'espace de travail des agents (explorateur de fichiers,
# sandbox, outils shell/code) au sous-dossier workspace/ — évite d'exposer le
# code source et le .env de l'installation. Surchargeable via ACTIVE_WORKSPACE_DIR.
if not os.environ.get("ACTIVE_WORKSPACE_DIR", "").strip():
    _default_ws = os.path.join(os.path.dirname(os.path.abspath(__file__)), "workspace")
    os.makedirs(_default_ws, exist_ok=True)
    os.environ["ACTIVE_WORKSPACE_DIR"] = _default_ws

from core.logging_config import setup_logging, get_logger
setup_logging()
logger = get_logger("athena.server")

# Observabilité LLM optionnelle (OpenInference → OTLP/Phoenix) — no-op si désactivée.
try:
    from core import observability
    observability.setup()
except Exception as e:
    logger.debug("Observabilité non initialisée (normal si désactivée) : %s", e)

from core.swarm import Swarm
from core.tracing import run_store
from core.run_context import registry as run_registry, current_run_id
from core import channels, approvals
from core.routines import routine_store, start_scheduler as start_routine_scheduler
from core.users import user_store
from tools.memory_tools import core_mem

app = FastAPI(title="Athena Multi-Agent Dashboard")

# Restriction stricte du CORS (sécurité VPS / CSRF)
allowed_origins_env = os.getenv("ALLOWED_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000,http://localhost:3000")
allowed_origins = [o.strip() for o in allowed_origins_env.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from core.state import ACTIVE_SESSIONS, _current_username, _scope_cid
_SESSION_TTL = int(os.getenv("SESSION_TTL_HOURS", "168") or 168) * 3600  # défaut 7 jours

from routers import auth as _auth_router
app.include_router(_auth_router.router)
from routers.auth import auth_middleware, _enforce_network_security
_enforce_network_security()
app.middleware("http")(auth_middleware)

# --- En-têtes HTTP de sécurité (anti-clickjacking / sniffing / XSS) -----------
_SECURITY_HEADERS = os.getenv("SECURITY_HEADERS", "true").lower() not in ("false", "0", "no")
# CSP STRICTE par défaut pour TOUTE l'application. Le studio AthenaDesign reçoit une CSP
# permissive distincte (_CSP_ATHENADESIGN) uniquement sur /athenadesign — voir plus bas.
# (Régression v0.25.0 : ce défaut avait été vidé, ce qui supprimait la CSP de toute l'app.)
_DEFAULT_CSP = (
    "default-src 'self'; "
    # PAS de 'unsafe-inline' pour script-src : tout le JS de l'app est externalisé
    # (boot.js, bindings.js, ide.js, oo_editor.js) et le HTML généré passe par la
    # délégation data-act (bindings.js) — c'est LA défense principale anti-XSS avec
    # le token en localStorage (un innerHTML non échappé ne peut plus exécuter de
    # script). Ne pas réintroduire d'onclick=/onload= ni de <script> inline.
    "script-src 'self' https://cdnjs.cloudflare.com; "
    "style-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com https://fonts.googleapis.com; "
    "font-src 'self' data: https://fonts.gstatic.com https://cdnjs.cloudflare.com; "
    "img-src 'self' data: blob:; connect-src 'self'; "
    "media-src 'self' blob: data:; "  # lecture TTS (chat/aperçu voix) via Blob/object URL
    "frame-src 'self' blob:; "  # aperçu PDF (object URL) + studio AthenaDesign en iframe
    # 'self' (et non 'none') : Athena peut embarquer ses PROPRES pages (ex. AthenaDesign
    # Studio à /athenadesign/) ; un site externe ne peut toujours pas framer Athena.
    "frame-ancestors 'self'; base-uri 'self'; object-src 'none'; form-action 'self'"
)
_CSP = os.getenv("CONTENT_SECURITY_POLICY", _DEFAULT_CSP)

# CSP PERMISSIVE réservée au studio AthenaDesign (/athenadesign et /api/athenadesign).
# Les aperçus générés (React/Babel, Tailwind, Chart.js, images placeholder…) chargent des
# scripts/styles/images depuis des CDN arbitraires et Babel a besoin de 'unsafe-eval' : la CSP
# stricte de l'app les bloque → écran blanc. On l'élargit donc UNIQUEMENT pour le bac à sable
# de prototypage (l'iframe srcdoc d'aperçu hérite de la CSP de la page /athenadesign). Le reste
# de l'application garde la CSP stricte. (Bac à sable de designs PERSO sur instance auto-hébergée.)
_CSP_ATHENADESIGN = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' 'unsafe-eval' https:; "
    "style-src 'self' 'unsafe-inline' https:; "
    "font-src 'self' data: https:; "
    "img-src 'self' data: blob: https:; "
    "connect-src 'self' https:; "
    "media-src 'self' blob: data: https:; "
    "frame-src 'self' blob: https:; "
    "frame-ancestors 'self'; base-uri 'self'; object-src 'none'; form-action 'self'"
)


def _csp_with_onlyoffice(base_csp: str) -> str:
    """Autorise l'origine du Document Server OnlyOffice (configurée par l'utilisateur) dans les
    directives script/frame/connect/img — sinon l'éditeur embarqué est bloqué par la CSP."""
    url = (os.getenv("ONLYOFFICE_URL", "") or "").strip()
    if not url:
        return base_csp
    try:
        from urllib.parse import urlparse
        u = urlparse(url)
        origin = f"{u.scheme}://{u.netloc}"
    except Exception:
        return base_csp
    out = []
    for directive in base_csp.split(";"):
        d = directive.strip()
        if not d:
            continue
        key = d.split(" ", 1)[0]
        if key in ("script-src", "frame-src", "connect-src", "img-src") and origin not in d:
            d = d + " " + origin
        out.append(d)
    return "; ".join(out)


@app.middleware("http")
async def security_headers(request, call_next):
    resp = await call_next(request)
    if _SECURITY_HEADERS:
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        # SAMEORIGIN (et non DENY) : autorise l'embarquement same-origin (AthenaDesign Studio
        # en iframe) tout en bloquant le framing par un site externe (anti-clickjacking).
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        # Suppression de X-Frame-Options quand frame-ancestors est présent (doublon ignoré par les navigateurs).
        # On le garde quand même pour les vieux navigateurs, le warning est sans conséquence.
        if _CSP:
            _path = request.url.path
            if _path.startswith("/athenadesign") or _path.startswith("/api/athenadesign"):
                # Studio de prototypage : CSP permissive (CDN + unsafe-eval pour Babel).
                resp.headers["Content-Security-Policy"] = _csp_with_onlyoffice(_CSP_ATHENADESIGN)
            else:
                resp.headers.setdefault("Content-Security-Policy", _csp_with_onlyoffice(_CSP))
        # HSTS seulement derrière HTTPS (sinon casserait l'accès HTTP local).
        proto = request.headers.get("x-forwarded-proto", request.url.scheme)
        if proto == "https":
            resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return resp


# --- Rate-limiting général par IP (anti-abus / boucles emballées) -------------
# Fenêtre fixe d'une minute, en mémoire par-process (rapide, sans contention DB) :
# avec N workers la limite effective est ~N×, ce qui reste un garde-fou utile. 0 = off.
# Rate-limiting PAR WORKER (en mémoire). Avec N workers uvicorn, la limite effective par IP
# est ~N × RATE_LIMIT_PER_MIN. Pour une vraie limite globale en multi-worker, applique le
# rate-limiting au REVERSE-PROXY (Nginx/Traefik/Caddy) — recommandé en prod exposée.
_RATE_LIMIT_PER_MIN = int(os.getenv("RATE_LIMIT_PER_MIN", "300") or 0)
_rl_state = {}
_rl_lock = threading.Lock()
_rl_last_purge = [0]


@app.middleware("http")
async def rate_limit(request, call_next):
    if _RATE_LIMIT_PER_MIN > 0 and request.method != "OPTIONS" and request.url.path.startswith("/api/"):
        xff = request.headers.get("x-forwarded-for", "")
        ip = (xff.split(",")[0].strip() if xff else (request.client.host if request.client else "?"))
        bucket = int(time.time() // 60)
        with _rl_lock:
            # Purge GLOBALE une fois par minute : toute entrée d'une minute écoulée est jetée
            # (anti-fuite mémoire — indépendant du nombre d'IP, plus du seuil à 5000).
            if bucket > _rl_last_purge[0]:
                for k in [k for k, v in _rl_state.items() if v[0] < bucket]:
                    _rl_state.pop(k, None)
                _rl_last_purge[0] = bucket
            st = _rl_state.get(ip)
            if not st or st[0] != bucket:
                st = [bucket, 0]
                _rl_state[ip] = st
            st[1] += 1
            count = st[1]
        if count > _RATE_LIMIT_PER_MIN:
            return JSONResponse(status_code=429,
                                content={"detail": "Trop de requêtes, réessayez dans une minute."})
    return await call_next(request)
from core.state import swarm, _orch_name, _app_name, _orch_agent, ConversationManager, _session_file, ChatSession, SessionManager, sessions, session, TELEMETRY, CODER_CWD, get_coder_cwd, set_coder_cwd, get_model_cost

from routers import config_agents as _config_agents_router
app.include_router(_config_agents_router.router)
from routers import onboarding as _onboarding_router
app.include_router(_onboarding_router.router)
from routers import push as _push_router
app.include_router(_push_router.router)
from routers import config_skills as _config_skills_router
app.include_router(_config_skills_router.router)
from routers import config_voice as _config_voice_router
app.include_router(_config_voice_router.router)
from routers import config_system as _config_system_router
app.include_router(_config_system_router.router)
from routers import config_metrics as _config_metrics_router
app.include_router(_config_metrics_router.router)
from routers import config_agenda as _config_agenda_router
app.include_router(_config_agenda_router.router)
from routers import config_nextcloud as _config_nextcloud_router
app.include_router(_config_nextcloud_router.router)
from routers import redaction as _redaction_router
app.include_router(_redaction_router.router)
from routers import config_onlyoffice as _config_onlyoffice_router
app.include_router(_config_onlyoffice_router.router)
from routers import config_routines as _config_routines_router
app.include_router(_config_routines_router.router)
from routers import system as _system_router
app.include_router(_system_router.router)
from routers import workspace as _workspace_router
app.include_router(_workspace_router.router)
from routers import chat as _chat_router
app.include_router(_chat_router.router)
from routers import memory as _memory_router
app.include_router(_memory_router.router)
from routers import agenda as _agenda_router
app.include_router(_agenda_router.router)
from routers import lists as _lists_router
app.include_router(_lists_router.router)
from routers import plan as _plan_router
app.include_router(_plan_router.router)
from routers import logs as _logs_router
app.include_router(_logs_router.router)
from routers import user_settings as _user_settings_router
app.include_router(_user_settings_router.router)
from routers import projects as _projects_router
app.include_router(_projects_router.router)
from routers import pipelines as _pipelines_router
app.include_router(_pipelines_router.router)
from routers import ssh_hosts as _ssh_hosts_router
app.include_router(_ssh_hosts_router.router)
from routers import athenadesign as _athenadesign_router
app.include_router(_athenadesign_router.router)
from routers import plugins as _plugins_router
app.include_router(_plugins_router.router)
from routers import config_events as _config_events_router
app.include_router(_config_events_router.router)
from routers import config_proxmox as _config_proxmox_router
app.include_router(_config_proxmox_router.router)


# Serveurs MCP (Home Assistant, GitHub, …) : à démarrer ICI car le service systemd lance
# server.py (et non main.py). Sans ça, mcp_manager.tool_functions() reste vide → l'essaim
# n'a AUCUN outil MCP (ex. les 77 outils HA), et le panneau MCP de l'UI affiche tout en rouge.
# (Régression : le démarrage avait disparu lors du refactoring de server.py.)
try:
    from tools.mcp_manager import mcp_manager
    mcp_manager.start()
except Exception as e:
    logger.warning("Démarrage des serveurs MCP ignoré : %s", e, exc_info=True)

# Bot Telegram ENTRANT (long-polling) — démarre seulement si TELEGRAM_BOT_TOKEN est défini.
try:
    from core import telegram_bot
    telegram_bot.start()
except Exception as e:
    logger.warning("Démarrage du bot Telegram ignoré : %s", e, exc_info=True)

# Moniteur Proxmox (poll léger → événements Vigie). Inactif tant que la Vigie + le moniteur
# ne sont pas activés (le thread dort sinon) ; aucun coût au repos.
try:
    from core import proxmox_monitor
    proxmox_monitor.start()
except Exception as e:
    logger.warning("Démarrage du moniteur Proxmox ignoré : %s", e, exc_info=True)

# Hygiène de la mémoire-graphe (Chronos) : consolidation périodique (décroissance des
# faits non re-confirmés, fusion des doublons, purge des archivés) — toutes les bases
# utilisateurs. GRAPH_CONSOLIDATE_HOURS=0 pour désactiver.
try:
    from core import graph_memory
    graph_memory.start_consolidation_thread()
except Exception as e:
    logger.warning("Consolidation mémoire-graphe non démarrée : %s", e, exc_info=True)

# Dossier de connaissances surveillé (RAG_WATCH_DIR) : tout fichier texte posé dedans
# est ingéré automatiquement dans la mémoire sémantique. No-op tant que non configuré.
try:
    from core import rag_watch
    rag_watch.start()
except Exception as e:
    logger.warning("Surveillance du dossier de connaissances non démarrée : %s", e, exc_info=True)

# Bus d'événements (core.event_bus) : réacteurs DÉCOUPLÉS. On branche ici des réactions aux
# événements de cycle de vie sans toucher aux producteurs. NB : HITL→Telegram et Vigie→Telegram
# sont DÉJÀ câblés en direct (engine._push_approval_notice, _run_vigie) → on ne les redouble pas.
try:
    from core import event_bus, audit

    # 1) AUDIT centralisé : trace des décisions HITL + événements Vigie + objectifs atteints.
    def _audit_approval(_topic, p):
        audit.log(f"approval_{p.get('phase', '?')}", actor=str(p.get("agent") or "?"),
                  target=str(p.get("tool") or ""),
                  detail=f"id={p.get('id')} channel={p.get('channel')} approved={p.get('approved')}")
    event_bus.subscribe("approval", _audit_approval)

    def _audit_vigie(_topic, p):
        audit.log("vigie_event", actor="vigie", target=str(p.get("type") or ""),
                  detail=f"source={p.get('source')} severity={p.get('severity')} {p.get('message')}")
    event_bus.subscribe("vigie.event", _audit_vigie)

    def _audit_goal(_topic, p):
        audit.log("goal_completed", actor="athena", target=str(p.get("id") or ""),
                  detail=str(p.get("title") or ""))
    event_bus.subscribe("goal.completed", _audit_goal)

    # 2) NOTIFICATION (Telegram + canaux configurés) quand un OBJECTIF est ATTEINT — valeur
    #    nouvelle (auparavant la complétion d'objectif était silencieuse).
    def _notify_goal(_topic, p):
        try:
            from core import notifications
            title = (p.get("title") or "").strip()
            notifications.notify(f"✅ Objectif atteint{(' : ' + title) if title else ''}.",
                                 title="Athena — objectif")
        except Exception as _e:
            logger.debug("notif objectif atteint ignorée : %s", _e)
    event_bus.subscribe("goal.completed", _notify_goal)

    # 3) NOTIFICATION de fin de run HORS chat direct (routines, API/webhooks/n8n, client
    #    web déconnecté, vocal long). Gating dans notifications.run_completed_reactor —
    #    le chat en direct (web/CLI/Telegram) n'est JAMAIS notifié (réponse déjà visible).
    from core import notifications as _notifs
    _notifs.wire_event_bus()
except Exception as e:
    logger.warning("Abonnement des réacteurs event_bus ignoré : %s", e, exc_info=True)


# Sert index.html avec le NOM D'APP injecté côté serveur (évite le flash « Athena →
# Athena » au rafraîchissement : le HTML statique contenait le nom en dur).
def _render_index():
    from fastapi.responses import HTMLResponse
    name = (os.getenv("APP_NAME", "").strip() or "Athena")
    try:
        with open("static/index.html", "r", encoding="utf-8") as f:
            html = f.read()
    except Exception:
        return HTMLResponse("<h1>Interface introuvable</h1>", status_code=500)
    html = html.replace("__APP_NAME_UPPER__", name.upper()).replace("__APP_NAME__", name)
    return HTMLResponse(html)


@app.get("/", include_in_schema=False)
async def _index():
    return _render_index()


@app.get("/index.html", include_in_schema=False)
async def _index_html():
    return _render_index()


# AthenaDesign : les fichiers générés (.pptx, plots) sont servis par l'endpoint AUTHENTIFIÉ
# GET /api/athenadesign/file/{project_id}/{filename} (ownership + anti-traversal) — PLUS de
# mount statique /sandbox public (cf. multi-utilisateur, DEV_NOTES AthenaDesign).
os.makedirs("sandbox", exist_ok=True)

# Sert les fichiers statiques de l'interface Web (le reste : assets, app.js, /index.html…)
app.mount("/", StaticFiles(directory="static", html=True), name="static")


if __name__ == "__main__":
    import sys
    import uvicorn

    host = os.getenv("HOST", "0.0.0.0").strip()
    port = int(os.getenv("PORT", "8000"))
    admin_password = os.getenv("ADMIN_PASSWORD", "").strip()

    # Note : le garde-fou réseau (_enforce_network_security) s'exécute déjà au
    # CHARGEMENT du module — il couvre aussi `uvicorn server:app`. Ici on ne fait
    # qu'un message d'avertissement convivial en mode local sans mot de passe.
    if not admin_password:
        print("\033[93m[AVERTISSEMENT] ADMIN_PASSWORD vide : authentification désactivée "
              "(autorisé uniquement car bind local).\033[0m")

    from core.platform_info import get_version
    version = get_version()
    print(f"\n🚀 Lancement du serveur {_app_name()} Dashboard (v{version})...")
    print(f"👉 Accède à l'application ici : http://{'localhost' if host == '0.0.0.0' else host}:{port}\n")
    # reload=True est une feature de DÉVELOPPEMENT (rechargement auto sur édition .py) :
    # son surveillant de fichiers scanne tout l'arbre (.venv, .chroma_db, athena_projects…)
    # → CPU élevé EN PERMANENCE sur un déploiement. Désactivé par défaut ; active-le en dev
    # via RELOAD=true (en limitant la surveillance au code pour ne pas pomper le CPU).
    _reload = os.getenv("RELOAD", "false").lower() in ("true", "1", "yes")
    if _reload:
        uvicorn.run("server:app", host=host, port=port, reload=True,
                    reload_dirs=["core", "routers", "tools", "voice"],
                    reload_includes=["*.py"])
    else:
        uvicorn.run("server:app", host=host, port=port, reload=False)
