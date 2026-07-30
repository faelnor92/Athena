"""Couche de notifications multi-canaux.

Envoie un message sur tous les canaux configurés (via variables d'environnement) :
Discord (webhook), Slack (webhook), webhook générique, Telegram (chat_id explicite),
et email (SMTP). Utilisée par les routines, l'agenda, et l'outil agent
`send_notification`.

Aucun canal configuré => no-op silencieux.
"""
import os
import smtplib
from email.mime.text import MIMEText

import requests


def _csv(env_name: str):
    return [x.strip() for x in os.getenv(env_name, "").split(",") if x.strip()]


def _csv_user(env_name: str):
    """Cible PERSONNELLE (Telegram chat / email) de l'utilisateur courant si définie
    dans user_config, sinon repli sur le global .env. L'infra (token/SMTP) reste globale."""
    try:
        from core import user_config
        v = user_config.get(env_name)
        if v:
            return [x.strip() for x in str(v).split(",") if x.strip()]
    except Exception:
        pass
    return _csv(env_name)


def configured_channels() -> list:
    """Liste des canaux actuellement configurés (pour l'UI/diagnostic)."""
    chans = []
    if os.getenv("DISCORD_WEBHOOK_URL", "").strip():
        chans.append("discord")
    if os.getenv("SLACK_WEBHOOK_URL", "").strip():
        chans.append("slack")
    if os.getenv("NOTIFY_WEBHOOK_URL", "").strip():
        chans.append("webhook")
    if os.getenv("TELEGRAM_BOT_TOKEN", "").strip() and _csv_user("TELEGRAM_CHAT_ID"):
        chans.append("telegram")
    if os.getenv("SMTP_HOST", "").strip() and _csv_user("NOTIFY_EMAIL_TO"):
        chans.append("email")
    try:
        from core import webpush
        if webpush.available() and webpush.subscriber_count() > 0:
            chans.append("push")
    except Exception:
        pass
    return chans


def _send_email(host, to_list, subject, body):
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER", "").strip()
    pwd = os.getenv("SMTP_PASSWORD", "")
    sender = os.getenv("SMTP_FROM", "").strip() or user or "athena@localhost"
    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = ", ".join(to_list)
    if os.getenv("SMTP_SSL", "false").lower() in ("true", "1", "yes"):
        server = smtplib.SMTP_SSL(host, port, timeout=10)
    else:
        server = smtplib.SMTP(host, port, timeout=10)
        try:
            server.starttls()
        except Exception:
            pass
    try:
        if user:
            server.login(user, pwd)
        server.sendmail(sender, to_list, msg.as_string())
    finally:
        server.quit()


def notify(message: str, title: str = None, channel: str = None,
           push_url: str = "/", user: str = None) -> list:
    """Diffuse `message` sur les canaux configurés. Si `channel` est précisé
    (discord|slack|webhook|telegram|email|push), n'envoie QUE sur celui-ci.
    `push_url` : deep-link ouvert au clic sur la notification PUSH (PWA). Défaut « / ».
    `user`     : cible le PUSH sur les appareils de CE compte (None = tous — notif d'instance).
    Renvoie la liste des canaux ayant réussi."""
    sent = []
    plain = f"{title}\n{message}" if title else message
    want = (channel or "").strip().lower() or None

    def _wanted(c):
        return want is None or want == c

    url = os.getenv("DISCORD_WEBHOOK_URL", "").strip()
    if url and _wanted("discord"):
        try:
            content = (f"**{title}**\n{message}" if title else message)[:1900]
            requests.post(url, json={"content": content}, timeout=8)
            sent.append("discord")
        except Exception as e:
            print(f"[notif discord] {e}")

    url = os.getenv("SLACK_WEBHOOK_URL", "").strip()
    if url and _wanted("slack"):
        try:
            requests.post(url, json={"text": plain}, timeout=8)
            sent.append("slack")
        except Exception as e:
            print(f"[notif slack] {e}")

    url = os.getenv("NOTIFY_WEBHOOK_URL", "").strip()
    if url and _wanted("webhook"):
        try:
            requests.post(url, json={"title": title or "Athena", "message": message}, timeout=8)
            sent.append("webhook")
        except Exception as e:
            print(f"[notif webhook] {e}")

    # Push PWA (Web Push) : appareils abonnés depuis Réglages → Messageries.
    # `url` rend la notif ACTIONNABLE (deep-link) ; `user` la cible sur un compte.
    if _wanted("push"):
        try:
            from core import webpush
            if webpush.available() and webpush.send_push(
                    title or "Athena", message, username=user, url=push_url) > 0:
                sent.append("push")
        except Exception as e:
            print(f"[notif push] {e}")

    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_ids = _csv_user("TELEGRAM_CHAT_ID")
    if token and chat_ids and _wanted("telegram"):
        ok = False
        for cid in chat_ids:
            try:
                requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                              json={"chat_id": cid, "text": plain}, timeout=8)
                ok = True
            except Exception as e:
                print(f"[notif telegram] {e}")
        if ok:
            sent.append("telegram")

    host = os.getenv("SMTP_HOST", "").strip()
    to_list = _csv_user("NOTIFY_EMAIL_TO")
    if host and to_list and _wanted("email"):
        try:
            _send_email(host, to_list, title or "Notification Athena", message)
            sent.append("email")
        except Exception as e:
            print(f"[notif email] {e}")

    return sent


# --- Réacteur `run.completed` (bus d'événements) -----------------------------
# Notifie la fin d'un run UNIQUEMENT là où l'utilisateur ne regarde pas la surface
# d'origine : routines planifiées, runs API/webhook/n8n/pipeline, monitoring (Vigie
# sans chat Telegram), run web dont le client s'est déconnecté, et runs VOCAUX longs
# (l'utilisateur est parti pendant la synthèse). JAMAIS le chat en direct
# (web/CLI/Telegram) : la réponse y est déjà visible → sinon spam.
_NOTIFY_CHANNEL_BASES = {"routine", "api", "events", "hook", "n8n", "pipeline"}


def run_completed_reactor(topic, payload):
    if (os.getenv("RUN_COMPLETED_NOTIFY", "true").lower() not in ("true", "1", "yes")):
        return
    p = payload or {}
    if p.get("cancelled"):
        return  # annulé par l'utilisateur : il le sait déjà
    chan = (p.get("channel") or "").strip()
    base = chan.split(":", 1)[0].lower()
    voice_min = int(os.getenv("RUN_COMPLETED_VOICE_MIN_S", "120") or 120)
    wanted = (
        bool(p.get("detached"))                       # client web parti avant la fin
        or base in _NOTIFY_CHANNEL_BASES              # surfaces non interactives
        or (base == "voice" and (p.get("duration_s") or 0) >= voice_min)  # vocal long
    )
    if not wanted:
        return
    agent = p.get("agent") or "?"
    who = f" · {p['user']}" if p.get("user") else ""
    body = (p.get("error") or p.get("response") or "").strip()
    if len(body) > 400:
        body = body[:400] + " …"
    head = "❌ Run en échec" if p.get("error") else "✅ Run terminé"
    notify(f"{head} — {agent} (canal {chan or '?'}{who}, {p.get('duration_s', '?')} s)\n{body}")


# --- Réacteur `goal.completed` : PROACTIVITÉ ---------------------------------
# Un objectif atteint ne déclenchait RIEN (juste le suivi). On félicite + on suggère la
# SUITE (prochain objectif actif), poussé sur le compte du propriétaire. Payload : {id,
# title, user}. Le `user` est capturé au publish (le bus dispatch en thread).
def goal_completed_reactor(topic, payload):
    if os.getenv("GOAL_COMPLETED_NOTIFY", "true").lower() not in ("true", "1", "yes"):
        return
    p = payload or {}
    title = (p.get("title") or "").strip() or "objectif"
    user = (p.get("user") or "").strip() or None
    msg = f"🎯 Objectif atteint : {title}"
    try:
        from core import goals
        actifs = [g for g in (goals.list_goals("active", user=user) or [])
                  if g.get("id") != p.get("id")]
        if actifs:
            nxt = actifs[0]
            msg += f"\nProchain objectif : {nxt.get('title', '')}".rstrip()
    except Exception:
        pass
    try:
        notify(msg, title="Objectif atteint", user=user)
    except Exception:
        pass


# --- Suggestion d'HABITUDES → routine (opt-in, throttlé) ----------------------
# mine_habits() détecte des récurrences mais ne les proposait jamais. On le branche sur
# run.completed (surface où l'utilisateur vient d'interagir), AU PLUS une fois par jour et
# par compte, gaté OFF par défaut (HABITS_SUGGEST) pour éviter tout spam.
_HABIT_SUGGEST_NS = "habit_suggest"


def _habit_suggested_today(user: str) -> bool:
    import datetime
    from core import shared_store
    today = datetime.date.today().isoformat()
    last = shared_store.get(_HABIT_SUGGEST_NS, user or "local")
    if last == today:
        return True
    shared_store.set(_HABIT_SUGGEST_NS, user or "local", today)
    return False


def habits_suggest_reactor(topic, payload):
    if os.getenv("HABITS_SUGGEST", "false").lower() not in ("true", "1", "yes"):
        return
    p = payload or {}
    user = (p.get("user") or "").strip() or None
    try:
        from core import habits
        if not habits.enabled():
            return
        if _habit_suggested_today(user or "local"):
            return  # au plus une suggestion par jour et par compte
        found = habits.mine_habits(user=user) or []
        min_days = int(os.getenv("HABITS_SUGGEST_MIN_DAYS", "4") or 4)
        strong = next((h for h in found if int(h.get("days", 0)) >= min_days), None)
        if not strong:
            return
        ex = (strong.get("example") or "").strip()
        hour = strong.get("hour")
        quand = f" vers {hour}h" if hour is not None else ""
        notify(f"💡 Habitude repérée : tu fais souvent « {ex[:80]} »{quand}. "
               f"Veux-tu que j'en crée une routine automatique ?",
               title="Suggestion de routine", user=user)
    except Exception:
        pass


def wire_event_bus():
    """Abonne les réacteurs au bus (appelé au démarrage du serveur)."""
    from core import event_bus
    event_bus.subscribe("run.completed", run_completed_reactor)
    event_bus.subscribe("goal.completed", goal_completed_reactor)
    event_bus.subscribe("run.completed", habits_suggest_reactor)
