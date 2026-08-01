"""Producteurs branchés sur le bus d'événements : Vigie (events.submit → 'vigie.event') et
objectifs (update_goal_status('done') → 'goal.completed'). Les réacteurs (audit, notifications)
sont enregistrés côté serveur ; ici on vérifie l'ÉMISSION."""
import os
import sys
import threading

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import event_bus  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_bus():
    event_bus.reset()
    yield
    event_bus.reset()
    # events.submit alimente une file MODULE globale (events._q) + un cache de dédup : on les
    # vide pour ne pas polluer test_events (worker Vigie) qui s'exécute ensuite.
    try:
        from core import events
        while not events._q.empty():
            events._q.get_nowait()
        events._dedup.clear()
    except Exception:
        pass


def test_events_submit_publie_vigie_event():
    from core import events
    # Neutralise le callback du worker Vigie : en suite complète, l'import de `server` l'a
    # démarré avec _run_vigie (→ swarm.run/réseau). Ici on teste la PUBLICATION sur le bus,
    # pas l'agent Vigie — on évite donc de déclencher un vrai run (qui bloquerait le worker).
    events.start_worker(lambda rec: None)
    events.set_config({"enabled": True, "min_severity": "info", "dedup_window": 0})
    got = threading.Event()
    cap = {}
    event_bus.subscribe("vigie.event", lambda t, p: (cap.update(p), got.set()))
    r = events.submit({"type": "unit_test", "source": "u", "severity": "critical", "message": "boom"})
    assert r["status"] == "queued"
    assert got.wait(timeout=3), "vigie.event non publié sur le bus"
    assert cap["type"] == "unit_test" and cap["severity"] == "critical"


def test_goal_done_publie_goal_completed():
    from core import goals
    from tools import goal_tools
    g = goals.create("Livrer la v1", detail="MVP")
    cap = []
    event_bus.subscribe("goal.completed", lambda t, p: cap.append(p))
    # Un changement de statut NON terminal ne publie pas.
    goal_tools.update_goal_status(g["id"], "paused")
    assert cap == []
    # « done » → publication avec id + titre + user.
    out = goal_tools.update_goal_status(g["id"], "done")
    assert "ATTEINT" in out
    assert cap and cap[0]["id"] == g["id"] and cap[0]["title"] == "Livrer la v1"
    assert "user" in cap[0]


# --- Réacteurs PROACTIFS (côté notifications) --------------------------------
def test_goal_completed_reactor_notifie_et_suggere_la_suite(monkeypatch):
    from core import notifications, goals
    sent = {}
    monkeypatch.setenv("GOAL_COMPLETED_NOTIFY", "true")
    monkeypatch.setattr(notifications, "notify",
                        lambda msg, title=None, user=None, **k: sent.update(msg=msg, user=user))
    monkeypatch.setattr(goals, "list_goals",
                        lambda status=None, user=None: [{"id": "G2", "title": "Écrire la doc"}])

    notifications.goal_completed_reactor("goal.completed",
                                         {"id": "G1", "title": "Livrer la v1", "user": "alice"})
    assert "Objectif atteint : Livrer la v1" in sent["msg"]
    assert "Écrire la doc" in sent["msg"]      # suggestion du prochain objectif
    assert sent["user"] == "alice"             # push ciblé sur le compte


def test_goal_completed_reactor_desactivable(monkeypatch):
    from core import notifications
    called = {"n": 0}
    monkeypatch.setenv("GOAL_COMPLETED_NOTIFY", "false")
    monkeypatch.setattr(notifications, "notify", lambda *a, **k: called.update(n=called["n"] + 1))
    notifications.goal_completed_reactor("goal.completed", {"title": "X", "user": "a"})
    assert called["n"] == 0


def test_habits_suggest_off_par_defaut(monkeypatch):
    from core import notifications
    called = {"n": 0}
    monkeypatch.delenv("HABITS_SUGGEST", raising=False)
    monkeypatch.setattr(notifications, "notify", lambda *a, **k: called.update(n=called["n"] + 1))
    notifications.habits_suggest_reactor("run.completed", {"user": "a"})
    assert called["n"] == 0


def test_habits_suggest_opt_in_et_throttle(monkeypatch):
    from core import notifications, habits
    sent = []
    monkeypatch.setenv("HABITS_SUGGEST", "true")
    monkeypatch.setattr(habits, "enabled", lambda: True)
    monkeypatch.setattr(habits, "mine_habits",
                        lambda user=None: [{"days": 5, "hour": 8, "example": "donne le briefing"}])
    monkeypatch.setattr(notifications, "notify",
                        lambda msg, title=None, user=None, **k: sent.append(msg))

    notifications.habits_suggest_reactor("run.completed", {"user": "bob"})
    notifications.habits_suggest_reactor("run.completed", {"user": "bob"})  # même jour → throttle
    assert len(sent) == 1, "au plus une suggestion par jour et par compte"
    assert "Habitude repérée" in sent[0] and "briefing" in sent[0]


def test_habits_suggest_ignore_les_motifs_faibles(monkeypatch):
    from core import notifications, habits
    called = {"n": 0}
    monkeypatch.setenv("HABITS_SUGGEST", "true")
    monkeypatch.setattr(habits, "enabled", lambda: True)
    monkeypatch.setattr(habits, "mine_habits",
                        lambda user=None: [{"days": 2, "hour": 8, "example": "x"}])  # < min 4 jours
    monkeypatch.setattr(notifications, "notify", lambda *a, **k: called.update(n=called["n"] + 1))
    notifications.habits_suggest_reactor("run.completed", {"user": "bob"})
    assert called["n"] == 0
