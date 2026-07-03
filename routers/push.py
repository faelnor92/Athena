"""Notifications push PWA : abonnement des appareils (par utilisateur) et test.
Le canal « push » est ensuite servi par core.notifications.notify (HITL, fins de
runs longs, alertes) — cf. core/webpush.py."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from core import webpush
from core.state import _current_username

router = APIRouter(tags=["Push"])


def _user() -> str:
    return _current_username.get() or "local"


@router.get("/api/push/vapid-public")
async def vapid_public():
    if not webpush.available():
        raise HTTPException(status_code=501, detail="pywebpush non installé (pip install pywebpush).")
    return {"key": webpush.public_key()}


class SubscribeRequest(BaseModel):
    subscription: dict


@router.post("/api/push/subscribe")
async def push_subscribe(req: SubscribeRequest):
    try:
        n = webpush.subscribe(_user(), req.subscription)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"ok": True, "devices": n}


class UnsubscribeRequest(BaseModel):
    endpoint: str


@router.post("/api/push/unsubscribe")
async def push_unsubscribe(req: UnsubscribeRequest):
    n = webpush.unsubscribe(_user(), req.endpoint)
    return {"ok": True, "devices": n}


@router.post("/api/push/test")
async def push_test():
    sent = webpush.send_push("Athena", "🔔 Notification de test — ça marche !",
                             username=_user())
    if not sent:
        raise HTTPException(status_code=400, detail="Aucun envoi réussi (appareil abonné ?).")
    return {"ok": True, "sent": sent}
