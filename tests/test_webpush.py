"""Notifications push : abonnements par utilisateur, envoi avec purge des morts,
canal « push » branché dans notifications.notify."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import shared_store, webpush


def _cleanup():
    for k in list(shared_store.items("webpush_subs")):
        shared_store.delete("webpush_subs", k)
    shared_store.delete("webpush", "vapid")


def test_subscribe_dedup_et_unsubscribe():
    _cleanup()
    try:
        s1 = {"endpoint": "https://push/e1", "keys": {"p256dh": "x", "auth": "y"}}
        assert webpush.subscribe("alice", s1) == 1
        assert webpush.subscribe("alice", s1) == 1, "même endpoint = dédup"
        assert webpush.subscribe("alice", {"endpoint": "https://push/e2", "keys": {}}) == 2
        assert webpush.subscriber_count() == 2
        assert webpush.unsubscribe("alice", "https://push/e1") == 1
        try:
            webpush.subscribe("alice", {"keys": {}})
            assert False, "abonnement sans endpoint doit être refusé"
        except ValueError:
            pass
    finally:
        _cleanup()
    print("OK: abonnements (dédup, désabonnement, validation)")


def test_send_push_purge_les_morts(monkeypatch):
    _cleanup()
    import pywebpush

    class _Resp:
        status_code = 410

    def fake_webpush(subscription_info=None, **kw):
        if "mort" in subscription_info["endpoint"]:
            raise pywebpush.WebPushException("Gone", response=_Resp())
        return True

    monkeypatch.setattr("pywebpush.webpush", fake_webpush)
    monkeypatch.setattr(webpush, "_vapid", lambda: ("PEM", "PUB"))
    try:
        webpush.subscribe("bob", {"endpoint": "https://push/vivant", "keys": {}})
        webpush.subscribe("bob", {"endpoint": "https://push/mort", "keys": {}})
        sent = webpush.send_push("Titre", "Corps", username="bob")
        assert sent == 1, sent
        subs = shared_store.get("webpush_subs", "bob")
        assert len(subs) == 1 and "vivant" in subs[0]["endpoint"], \
            "l'abonnement 410 doit être purgé, le vivant conservé"
    finally:
        _cleanup()
    print("OK: envoi + purge des abonnements expirés (410)")


def test_canal_push_dans_notify(monkeypatch):
    _cleanup()
    from core import notifications
    calls = {"n": 0}
    monkeypatch.setattr(webpush, "send_push", lambda *a, **k: calls.update(n=calls["n"] + 1) or 1)
    try:
        webpush.subscribe("carol", {"endpoint": "https://push/c", "keys": {}})
        assert "push" in notifications.configured_channels()
        sent = notifications.notify("hello", title="Test", channel="push")
        assert sent == ["push"] and calls["n"] == 1, (sent, calls)
    finally:
        _cleanup()
    print("OK: canal push dans configured_channels + notify")


if __name__ == "__main__":
    class _MP:
        def setattr(self, *a):
            if len(a) == 2 and isinstance(a[0], str):
                import importlib
                mod, name = a[0].rsplit(".", 1)
                setattr(importlib.import_module(mod), name, a[1])
            else:
                setattr(*a)
    test_subscribe_dedup_et_unsubscribe()
    test_send_push_purge_les_morts(_MP())
    test_canal_push_dans_notify(_MP())
    print("\nTous les tests webpush passent.")
