"""Push PWA ACTIONNABLE pour les approbations HITL.

Vérifie que :
1. notify(url=…, user=…) propage bien le deep-link et le ciblage au Web Push.
2. _push_approval_notice pousse une notif deep-linkée /?approval=<id> ciblée sur le compte
   du run — c'est ce qui rend l'approbation cliquable depuis le téléphone (verrou HITL async).
"""
from unittest import mock

import core.notifications as notifications
from core.swarm.engine import _push_approval_notice


def test_notify_propage_url_et_user_au_push():
    captured = {}

    def fake_send_push(title, body, username=None, url="/"):
        captured.update(title=title, body=body, username=username, url=url)
        return 1

    with mock.patch("core.webpush.available", return_value=True), \
         mock.patch("core.webpush.send_push", side_effect=fake_send_push):
        sent = notifications.notify("corps", title="Titre", channel="push",
                                    push_url="/?approval=ABC123", user="alice")

    assert "push" in sent
    assert captured["url"] == "/?approval=ABC123"
    assert captured["username"] == "alice"


def test_push_approval_notice_deep_link_cible_utilisateur():
    captured = {}

    def fake_send_push(title, body, username=None, url="/"):
        captured.update(url=url, username=username, body=body)
        return 1

    from core.state import _current_username
    tok = _current_username.set("bob")
    try:
        with mock.patch("core.webpush.available", return_value=True), \
             mock.patch("core.webpush.send_push", side_effect=fake_send_push):
            # Canal non-Telegram (web async) → diffusion générale, push deep-linké inclus.
            _push_approval_notice("DEAD42", "execute_bash_command",
                                  "commande sensible", channel="web")
    finally:
        _current_username.reset(tok)

    assert captured.get("url") == "/?approval=DEAD42", captured
    assert captured.get("username") == "bob", captured


def test_push_approval_notice_telegram_pousse_aussi_le_mobile():
    """Sur un run Telegram : boutons inline Telegram ET push PWA deep-linké (pas que Telegram)."""
    captured = {}
    tg_called = {"n": 0}

    def fake_send_push(title, body, username=None, url="/"):
        captured.update(url=url)
        return 1

    with mock.patch("core.webpush.available", return_value=True), \
         mock.patch("core.webpush.send_push", side_effect=fake_send_push), \
         mock.patch("core.telegram_bot.send_approval_request",
                    side_effect=lambda *a, **k: tg_called.update(n=tg_called["n"] + 1)):
        _push_approval_notice("F00D99", "send_email", "envoi de mail",
                              channel="telegram:12345")

    assert tg_called["n"] == 1, "les boutons inline Telegram doivent être envoyés"
    assert captured.get("url") == "/?approval=F00D99", captured
