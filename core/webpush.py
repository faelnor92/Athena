"""Notifications PUSH (Web Push / PWA) : approbations HITL et fins de tâches longues
directement sur le téléphone/PC, sans Telegram.

- Clés VAPID auto-générées au premier usage (py_vapid, livré avec pywebpush) et
  persistées dans le shared_store — rien à configurer.
- Abonnements PAR UTILISATEUR (ns « webpush_subs ») : chaque appareil s'abonne depuis
  Réglages → Messageries. Les abonnements morts (410/404) sont purgés à l'envoi.
- Nécessite un contexte sécurisé côté navigateur (HTTPS, ou localhost).

Dépendance : pywebpush (mature, implémente RFC 8291/8292 — le chiffrement Web Push
n'est pas un endroit où réimplémenter du crypto maison).
"""
import json
import os

_NS_SUBS = "webpush_subs"
_NS_KEYS = "webpush"


def available() -> bool:
    try:
        import pywebpush  # noqa: F401
        return True
    except ImportError:
        return False


def _vapid():
    """Paire de clés VAPID (générée une fois, persistée). Renvoie (private_pem, public_b64url)."""
    from core import shared_store
    keys = shared_store.get(_NS_KEYS, "vapid")
    if keys and keys.get("private_pem") and keys.get("public_key"):
        return keys["private_pem"], keys["public_key"]
    from py_vapid import Vapid02, b64urlencode
    from cryptography.hazmat.primitives import serialization
    v = Vapid02()
    v.generate_keys()
    private_pem = v.private_pem().decode() if isinstance(v.private_pem(), bytes) else v.private_pem()
    raw = v.public_key.public_bytes(serialization.Encoding.X962,
                                    serialization.PublicFormat.UncompressedPoint)
    public_key = b64urlencode(raw)
    shared_store.set(_NS_KEYS, "vapid", {"private_pem": private_pem, "public_key": public_key})
    return private_pem, public_key


def public_key() -> str:
    return _vapid()[1]


def subscribe(username: str, subscription: dict) -> int:
    """Enregistre l'abonnement d'UN appareil (dédup par endpoint). Renvoie le nb total."""
    from core import shared_store
    user = username or "local"
    subs = shared_store.get(_NS_SUBS, user) or []
    endpoint = (subscription or {}).get("endpoint", "")
    if not endpoint:
        raise ValueError("abonnement sans endpoint")
    subs = [s for s in subs if s.get("endpoint") != endpoint] + [subscription]
    shared_store.set(_NS_SUBS, user, subs)
    return len(subs)


def unsubscribe(username: str, endpoint: str) -> int:
    from core import shared_store
    user = username or "local"
    subs = [s for s in (shared_store.get(_NS_SUBS, user) or [])
            if s.get("endpoint") != endpoint]
    shared_store.set(_NS_SUBS, user, subs)
    return len(subs)


def subscriber_count() -> int:
    from core import shared_store
    return sum(len(v or []) for v in shared_store.items(_NS_SUBS).values())


def send_push(title: str, body: str, username: str = None, url: str = "/") -> int:
    """Envoie une notification aux appareils abonnés (d'un utilisateur, ou de TOUS si
    username=None — cas des notifications d'instance). Purge les abonnements morts.
    Renvoie le nombre d'envois réussis. Best-effort : ne lève jamais."""
    if not available():
        return 0
    from core import shared_store
    from pywebpush import webpush, WebPushException
    try:
        private_pem, _pub = _vapid()
    except Exception as e:
        print(f"[webpush] clés VAPID indisponibles : {e}")
        return 0
    targets = ([username] if username else list(shared_store.items(_NS_SUBS).keys()))
    payload = json.dumps({"title": (title or "Athena")[:100], "body": (body or "")[:400],
                          "url": url}, ensure_ascii=False)
    sent = 0
    for user in targets:
        subs = shared_store.get(_NS_SUBS, user) or []
        alive = []
        for sub in subs:
            try:
                webpush(subscription_info=sub, data=payload,
                        vapid_private_key=private_pem,
                        vapid_claims={"sub": "mailto:" + (os.getenv("SMTP_FROM", "").strip()
                                                          or "admin@athena.local")},
                        timeout=10)
                sent += 1
                alive.append(sub)
            except WebPushException as e:
                code = getattr(getattr(e, "response", None), "status_code", None)
                if code in (404, 410):
                    print(f"[webpush] abonnement expiré purgé ({user}).")
                    continue  # mort → pas conservé
                print(f"[webpush] échec ({user}) : {e}")
                alive.append(sub)  # transitoire → conservé
            except Exception as e:
                print(f"[webpush] échec ({user}) : {e}")
                alive.append(sub)
        if len(alive) != len(subs):
            shared_store.set(_NS_SUBS, user, alive)
    return sent
