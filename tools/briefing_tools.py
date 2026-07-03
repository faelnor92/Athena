import os
import json
from datetime import datetime, timedelta
from tools.agenda_tools import load_agenda
from tools.list_tools import get_list_items

def _resolve_city() -> str:
    """Ville de l'utilisateur depuis sa config (par-compte) puis l'environnement. PAS de
    « Paris » en dur : si rien n'est configuré, on renvoie "" (la météo le signalera)."""
    try:
        from core import user_config
        cfg = user_config.get_all() or {}
        for k in ("WEATHER_CITY", "CITY", "LOCATION", "VILLE"):
            v = (cfg.get(k) or "").strip()
            if v:
                return v
    except Exception:
        pass
    for k in ("WEATHER_CITY", "DEFAULT_CITY", "CITY"):
        v = os.getenv(k, "").strip()
        if v:
            return v
    return ""


def _resolve_home() -> str:
    """Adresse de DÉPART (domicile) pour les alertes de départ : HOME_ADDRESS de la config du
    compte, puis l'env, sinon la ville météo en repli."""
    try:
        from core import user_config
        cfg = user_config.get_all() or {}
        for k in ("HOME_ADDRESS", "HOME", "DOMICILE"):
            v = (cfg.get(k) or "").strip()
            if v:
                return v
    except Exception:
        pass
    v = os.getenv("HOME_ADDRESS", "").strip()
    return v or _resolve_city()


def _departure_buffer_min() -> int:
    """Marge (min) ajoutée au trajet : temps pour se préparer/se garer. Défaut 10."""
    try:
        from core import user_config
        v = (user_config.get_all() or {}).get("DEPARTURE_BUFFER_MIN")
        if v:
            return max(0, int(v))
    except Exception:
        pass
    try:
        return max(0, int(os.getenv("DEPARTURE_BUFFER_MIN", "10")))
    except Exception:
        return 10


def _briefing_sections() -> dict:
    """Sections cochées par l'utilisateur (Réglages → Utilisateurs → Mon briefing).
    Défaut : tout activé. Clés : meteo, agenda, departs, taches, courses, mails,
    infra, vigie — cf. routers/user_settings.BRIEFING_SECTIONS."""
    defaults = {k: True for k in ("meteo", "agenda", "departs", "taches", "courses",
                                  "mails", "infra", "vigie")}
    try:
        from core import user_config
        cfg = user_config.get("BRIEFING_SECTIONS") or {}
        if isinstance(cfg, dict):
            defaults.update({k: bool(v) for k, v in cfg.items() if k in defaults})
    except Exception:
        pass
    return defaults


def get_departure_alerts(when: str = "today") -> str:
    """À QUELLE HEURE PARTIR : pour chaque RENDEZ-VOUS AYANT UN LIEU, calcule l'HEURE DE DÉPART à
    partir du trajet voiture en temps réel (trafic inclus) depuis le DOMICILE (config HOME_ADDRESS)
    + une marge → « pars à 14h15 pour ton RDV de 15h ». APPELLE cet outil quand on te demande quand
    partir / l'heure de départ d'un rendez-vous — n'invente PAS le lieu de départ ni les durées.

    when : "today" (défaut), "tomorrow"/"demain", ou une date "AAAA-MM-JJ".
    Renvoie une liste de lignes, ou "" si rien (pas de clé TomTom, pas de domicile configuré, ou
    aucun RDV avec lieu ce jour-là)."""
    from tools.traffic_tools import driving_minutes
    home = _resolve_home()
    if not home:
        return ""
    now = datetime.now()
    # Date cible : "today" (défaut), "tomorrow"/"demain", ou une date "AAAA-MM-JJ".
    w = (when or "today").strip().lower()
    if w in ("tomorrow", "demain"):
        target = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    elif w in ("today", "aujourd'hui", "aujourdhui", ""):
        target = now.strftime("%Y-%m-%d")
    else:
        target = w  # supposé AAAA-MM-JJ
    is_today = (target == now.strftime("%Y-%m-%d"))
    try:
        events = [e for e in load_agenda()
                  if e.get("datetime", "").startswith(target) and (e.get("location") or "").strip()]
    except Exception:
        return ""
    if not events:
        return ""
    buf = _departure_buffer_min()
    out = []
    for e in sorted(events, key=lambda x: x["datetime"]):
        try:
            start = datetime.strptime(e["datetime"], "%Y-%m-%d %H:%M")
        except Exception:
            continue
        if is_today and start < now:
            continue  # RDV déjà passé (seulement pertinent pour aujourd'hui)
        res = driving_minutes(home, e["location"])
        if not res:
            continue
        mins, delay = res
        leave = start - timedelta(minutes=mins + buf)
        line = (f"- 🚗 **{leave.strftime('%H:%M')}** : pars pour « {e['title']} » "
                f"à {e['location']} (trajet ~{mins} min")
        if delay >= 2:
            line += f", +{delay} min de trafic"
        line += f" → RDV {start.strftime('%H:%M')})"
        out.append(line)
    return "\n".join(out)


def get_daily_briefing(city: str = "") -> str:
    """
    Génère un bulletin quotidien : météo, agenda du jour, tâches & courses, et — si Proxmox
    est configuré — un point INFRASTRUCTURE (VM en marche/arrêt, stockages élevés) ainsi que
    les alertes Vigie des dernières 24 h. Idéal en routine matinale (livrée sur Telegram).
    city: ville de l'utilisateur pour la météo. Si tu la connais (mémoire/profil), PASSE-LA ;
    sinon laisse vide → elle est déduite de la config du compte (jamais « Paris » par défaut).
    """
    today_str = datetime.now().strftime("%Y-%m-%d")
    readable_today = datetime.now().strftime("%A %d %B %Y")

    briefing = f"☀️ **BRIEFING DU JOUR - {readable_today}** ☀️\n\n"
    _sec = _briefing_sections()

    # 1. METEO — ville fournie par le modèle, sinon config du compte (pas de Paris codé en dur).
    if _sec["meteo"]:
        if not (city or "").strip():
            city = _resolve_city()
        # Météo HYPERLOCALE (Open-Meteo, par coordonnées) — marche même sans ville si
        # WEATHER_LAT/LON est configuré. Ligne « conditions actuelles » + prévision du jour.
        print(f"☀️ [Briefing] Récupération de la météo (ville={city or 'auto'})")
        try:
            from tools.basic_tools import get_weather
            w = (get_weather(city or "") or "").strip()
            if w.lower().startswith("erreur") or "indisponible" in w.lower():
                briefing += ("🌡️ **Météo** : indisponible (configure ta ville ou WEATHER_LAT/WEATHER_LON).\n\n")
            else:
                w_lines = w.splitlines()
                current = w_lines[0] if w_lines else w
                forecast = next((l for l in w_lines if l.strip().startswith("- ")), "")
                briefing += f"🌡️ **{current}**\n" + (f"> {forecast.strip()[2:]}\n\n" if forecast else "\n")
        except Exception as e:  # noqa: BLE001
            briefing += f"🌡️ **Météo** : échec de la récupération ({e}).\n\n"

    # 2. AGENDA DU JOUR (agenda de l'utilisateur courant)
    if _sec["agenda"]:
        today_events = []
        try:
            events = load_agenda()
            today_events = [e for e in events if e.get("datetime", "").startswith(today_str)]
        except Exception as err:
            print(f"📅 [Briefing Erreur Agenda] {err}")

        briefing += "📅 **Vos Rendez-vous d'aujourd'hui** :\n"
        if today_events:
            for e in sorted(today_events, key=lambda x: x["datetime"]):
                time_part = e["datetime"].split(" ")[1]
                desc = f" - *{e['description']}*" if e.get("description") else ""
                briefing += f"- **{time_part}** : {e['title']} ({e['duration_minutes']} min){desc}\n"
        else:
            briefing += "- *Aucun événement planifié pour aujourd'hui. Profitez de votre journée libre !* 🎉\n"
        briefing += "\n"

    # 2bis. HEURES DE DÉPART (trafic temps réel) — pour les RDV du jour ayant un lieu.
    if _sec["departs"]:
        try:
            dep = get_departure_alerts()
            if dep:
                briefing += "🚗 **Heures de départ (trafic temps réel)** :\n" + dep + "\n\n"
        except Exception as e:  # noqa: BLE001
            print(f"🚗 [Briefing Erreur Départs] {e}")

    # 3. LISTE DE TACHES & COURSES PENDANTES
    if _sec["taches"]:
        todos = [t for t in get_list_items("taches") if not t.get("completed", False)]
        briefing += "📝 **Tâches prioritaires à faire** :\n"
        if todos:
            for t in todos[:5]:  # Top 5 tâches
                briefing += f"- [ ] {t['text']}\n"
        else:
            briefing += "- *Aucune tâche en attente.* ✅\n"
        briefing += "\n"

    if _sec["courses"]:
        shopping = [s for s in get_list_items("courses") if not s.get("completed", False)]
        briefing += "🛒 **Liste de courses (Rappel)** :\n"
        if shopping:
            items_str = ", ".join([s['text'] for s in shopping[:8]])
            briefing += f"- *À acheter aujourd'hui :* {items_str}\n"
        else:
            briefing += "- *Rien à acheter de prévu.* 🛒\n"

    # 3bis. MAILS NON LUS — uniquement si l'IMAP est configuré (digest unifié). Zéro LLM.
    if _sec["mails"]:
        try:
            from tools import email_tools
            if email_tools.is_configured():
                inbox = (email_tools.read_inbox(limit=8, unread_only=True) or "").strip()
                briefing += "\n📧 **Mails non lus** :\n"
                if inbox and not inbox.lower().startswith("erreur"):
                    mail_lines = [l for l in inbox.splitlines() if l.strip().startswith("[id")]
                    if mail_lines:
                        for l in mail_lines[:6]:
                            # « [id 42] De: x | Sujet: y | Date: z » → compact (sans id ni date).
                            compact = l.split("]", 1)[-1].strip()
                            compact = compact.split("| Date:")[0].strip(" |")
                            briefing += f"- {compact[:110]}\n"
                        if len(mail_lines) > 6:
                            briefing += f"- *… et {len(mail_lines) - 6} autre(s).*\n"
                    else:
                        briefing += "- *Boîte à jour, rien de non lu.* ✅\n"
                else:
                    briefing += "- *Boîte à jour, rien de non lu.* ✅\n"
        except Exception as e:  # noqa: BLE001
            print(f"📧 [Briefing Erreur Mails] {e}")

    # 4. INFRASTRUCTURE (Proxmox) — uniquement si configuré pour l'utilisateur courant.
    if _sec["infra"]:
        try:
            from core import proxmox
            if proxmox.is_configured():
                from tools import proxmox_tools as _px
                data, err = _px._get("/cluster/resources")
                if not err and isinstance(data, list):
                    vms = [r for r in data if r.get("type") in ("qemu", "lxc")]
                    running = sum(1 for v in vms if v.get("status") == "running")
                    stopped = [v for v in vms if v.get("status") != "running"]
                    briefing += "\n🖧 **Infrastructure (Proxmox)** :\n"
                    briefing += f"- {running}/{len(vms)} VM/conteneurs en marche.\n"
                    if stopped:
                        noms = ", ".join(f"{v.get('name','?')} ({v.get('vmid')})" for v in stopped[:6])
                        briefing += f"- ⚠️ À l'arrêt : {noms}\n"
                    seen, full = set(), []
                    for st in data:
                        if st.get("type") != "storage" or not st.get("maxdisk"):
                            continue
                        k = st.get("storage")
                        if k in seen:
                            continue
                        seen.add(k)
                        pct = (st.get("disk") or 0) / st["maxdisk"] * 100
                        if pct >= 90:
                            full.append(f"{k} ({pct:.0f}%)")
                    if full:
                        briefing += f"- 💽 Stockage élevé (alloué) : {', '.join(full)}\n"
        except Exception as e:
            print(f"🖧 [Briefing Erreur Proxmox] {e}")

    # 5. ALERTES VIGIE récentes (dernières 24 h).
    if _sec["vigie"]:
        try:
            import time as _t
            from core import events
            alerts = [e for e in events.recent() if (_t.time() - e.get("ts", 0)) < 86400]
            if alerts:
                briefing += "\n👁️ **Alertes récentes (Vigie)** :\n"
                for e in alerts[:5]:
                    briefing += f"- [{e.get('severity', '?')}] {(e.get('message') or '')[:120]}\n"
        except Exception:
            pass


    try:
        from core.state import _app_name
        app_name = _app_name()
    except Exception:
        app_name = os.getenv("APP_NAME", "").strip() or "Athena"
    briefing += f"\n*Passez une excellente journée ! {app_name} reste à votre entière disposition.* 🚀"

    return briefing
