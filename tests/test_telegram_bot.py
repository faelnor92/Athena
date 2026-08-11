"""Bot Telegram entrant : routage des messages, pairing, commandes — réseau et essaim mockés."""
import os
import sys
import threading
import time
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import core.telegram_bot as tg          # noqa: E402
import core.telegram_pairing as pair    # noqa: E402


def _msg(chat_id, text):
    return {"chat": {"id": chat_id}, "text": text}


def test_disabled_without_token():
    with mock.patch.dict(os.environ, {}, clear=False):
        os.environ.pop("TELEGRAM_BOT_TOKEN", None)
        assert tg.is_enabled() is False
        assert tg.status()["enabled"] is False


def test_unknown_chat_gets_pairing_code():
    sent = []
    with mock.patch.object(tg, "send_message", lambda cid, txt: sent.append((str(cid), txt))), \
         mock.patch.object(pair, "is_allowed", return_value=False), \
         mock.patch.object(pair, "maybe_bootstrap", return_value=False), \
         mock.patch.object(pair, "required", return_value=True), \
         mock.patch.object(pair, "request_pairing", return_value="ABC123"), \
         mock.patch.object(pair, "allowed_chats", return_value=[]), \
         mock.patch.object(tg, "_respond") as resp:
        tg._handle_message(_msg(999, "bonjour"))
        # Un code est envoyé, l'essaim N'est PAS lancé pour un inconnu.
        assert any("ABC123" in t for _, t in sent), sent
        resp.assert_not_called()


def _attendre(predicat, timeout=5.0):
    """Le traitement est ASYNCHRONE (worker par chat) : on attend la condition."""
    fin = time.time() + timeout
    while time.time() < fin:
        if predicat():
            return True
        time.sleep(0.02)
    return False


def test_allowed_chat_runs_swarm():
    sent = []
    with mock.patch.object(tg, "send_message", lambda cid, txt: sent.append((str(cid), txt))), \
         mock.patch.object(pair, "is_allowed", return_value=True), \
         mock.patch.object(tg, "_respond", return_value="réponse d'Athena") as resp:
        tg._handle_message(_msg(42, "quelle heure est-il ?"))
        assert _attendre(lambda: sent), "aucune réponse envoyée"
        resp.assert_called_once()
        assert any("réponse d'Athena" in t for _, t in sent), sent


def test_run_bloque_sur_approbation_ne_gele_pas_le_polling():
    """RÉGRESSION : un run figé en attente d'approbation HITL tournait DANS le thread de
    long-polling → le « /allow » (et les boutons) n'étaient jamais reçus, interblocage
    jusqu'au timeout. Le traitement doit être asynchrone et les commandes rester servies."""
    from core import approval_queue

    sent = []
    liberer = threading.Event()
    dans_le_run = threading.Event()

    def _respond_bloquant(chat_id, text):
        aid = approval_queue.request("execute_bash_command", {"cmd": "x"}, "Athena",
                                     f"telegram:{chat_id}")
        sent.append((str(chat_id), f"🔐 Validation requise — /allow {aid}"))
        dans_le_run.set()
        decision = approval_queue.wait(aid, timeout=10)
        liberer.set()
        return f"décision : {decision}"

    with mock.patch.object(tg, "send_message", lambda cid, txt: sent.append((str(cid), txt))), \
         mock.patch.object(pair, "is_allowed", return_value=True), \
         mock.patch.object(tg, "_call", lambda *a, **k: {"ok": True}), \
         mock.patch.object(tg, "_respond", _respond_bloquant):
        debut = time.time()
        tg._handle_message(_msg(77, "lance la commande"))
        # Le thread de polling doit être rendu IMMÉDIATEMENT (avant même la fin du run).
        assert time.time() - debut < 1.0, "le message a été traité dans le thread de polling"
        assert dans_le_run.wait(5), "le run n'a pas démarré dans un worker"

        # …et pendant que le run est figé, la commande d'approbation est bien traitée.
        aid = [t for _, t in sent if "/allow" in t][0].split("/allow ")[1].strip()
        tg._handle_message(_msg(77, f"/allow {aid}"))
        assert liberer.wait(5), "l'approbation n'a pas débloqué le run"
        assert _attendre(lambda: any("décision : approved" in t for _, t in sent)), sent


def test_reset_clears_history():
    sent = []
    tg._HISTORY["7"] = [{"role": "user", "content": "x"}]
    with mock.patch.object(tg, "send_message", lambda cid, txt: sent.append((str(cid), txt))):
        tg._handle_message(_msg(7, "/reset"))
    assert "7" not in tg._HISTORY
    assert any("oublié" in t.lower() for _, t in sent), sent


def test_approve_requires_authorized_chat():
    sent = []
    with mock.patch.object(tg, "send_message", lambda cid, txt: sent.append((str(cid), txt))), \
         mock.patch.object(pair, "is_allowed", return_value=False):
        tg._handle_message(_msg(13, "/approve ABC123"))
    assert any("réservé" in t.lower() or "⛔" in t for _, t in sent), sent


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"OK {name}")
    print("\nTous les tests telegram_bot passent.")
