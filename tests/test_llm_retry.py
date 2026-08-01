"""Classification des erreurs de retry LLM + sauvetage sur contexte trop long.

On mocke `core.swarm.completion` (l'appel litellm) et `time.sleep` pour rester rapide et
déterministe. On appelle _complete avec allow_fallback=False → on cible la SEULE boucle de
retry d'un modèle (la cascade multi-modèle est testée ailleurs)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import core.swarm as swarm_mod  # noqa: E402
from core.swarm import Swarm  # noqa: E402
import core.swarm.llm as llm  # noqa: E402


class _ApiErr(Exception):
    def __init__(self, msg, status_code=None):
        super().__init__(msg)
        self.status_code = status_code


def _resp(text="ok"):
    class _M:
        content = text
        tool_calls = None
    class _C:
        message = _M()
        finish_reason = "stop"
    class _R:
        choices = [_C()]
    return _R()


def _swarm():
    return Swarm.__new__(Swarm)


def test_erreur_non_retryable_echoue_immediatement(monkeypatch):
    monkeypatch.setenv("LLM_MAX_RETRIES", "3")
    monkeypatch.setattr(llm.time, "sleep", lambda *_: None)
    calls = {"n": 0}

    def fake(**kw):
        calls["n"] += 1
        raise _ApiErr("bad request", status_code=400)

    monkeypatch.setattr(swarm_mod, "completion", fake)
    s = _swarm()
    try:
        s._complete("qwen3", [{"role": "user", "content": "x"}],
                    allow_fallback=False, allow_continuation=False)
        assert False, "devrait lever"
    except _ApiErr:
        pass
    assert calls["n"] == 1, f"une 400 ne doit PAS être retentée (appels={calls['n']})"


def test_erreur_transitoire_est_retentee(monkeypatch):
    monkeypatch.setenv("LLM_MAX_RETRIES", "2")
    monkeypatch.setattr(llm.time, "sleep", lambda *_: None)
    calls = {"n": 0}

    def fake(**kw):
        calls["n"] += 1
        raise _ApiErr("service unavailable", status_code=503)

    monkeypatch.setattr(swarm_mod, "completion", fake)
    s = _swarm()
    try:
        s._complete("qwen3", [{"role": "user", "content": "x"}],
                    allow_fallback=False, allow_continuation=False)
        assert False
    except _ApiErr:
        pass
    assert calls["n"] == 3, f"503 doit être retentée (1 + 2) → 3 appels, obtenu {calls['n']}"


def test_contexte_trop_long_tronque_puis_reussit(monkeypatch):
    monkeypatch.setenv("LLM_MAX_RETRIES", "2")
    monkeypatch.setenv("LLM_TRIM_MAX_CHARS", "100")
    monkeypatch.setattr(llm.time, "sleep", lambda *_: None)
    seen = []

    def fake(**kw):
        seen.append(kw["messages"])
        if len(seen) == 1:
            raise _ApiErr("This model's maximum context length is 8192 tokens")
        return _resp("ok après troncature")

    monkeypatch.setattr(swarm_mod, "completion", fake)
    s = _swarm()
    big = "A" * 5000
    r = s._complete("qwen3", [{"role": "tool", "content": big}],
                    allow_fallback=False, allow_continuation=False)
    assert r.choices[0].message.content == "ok après troncature"
    assert len(seen) == 2, "un seul sauvetage attendu"
    # Le 2e appel a reçu un contenu TRONQUÉ.
    assert len(seen[1][0]["content"]) < len(big)
    assert "tronqué" in seen[1][0]["content"]


def test_contexte_trop_long_ne_boucle_pas(monkeypatch):
    """Si même tronqué ça dépasse, on ne tronque qu'une fois puis on abandonne (pas de boucle)."""
    monkeypatch.setenv("LLM_MAX_RETRIES", "2")
    monkeypatch.setattr(llm.time, "sleep", lambda *_: None)
    calls = {"n": 0}

    def fake(**kw):
        calls["n"] += 1
        raise _ApiErr("maximum context length exceeded")

    monkeypatch.setattr(swarm_mod, "completion", fake)
    s = _swarm()
    try:
        s._complete("qwen3", [{"role": "user", "content": "x" * 5000}],
                    allow_fallback=False, allow_continuation=False)
        assert False
    except _ApiErr:
        pass
    # 1er appel (échoue) + 1 seul retry après troncature = 2 (pas de retry transitoire en plus,
    # car « contexte trop long » n'est PAS retryable).
    assert calls["n"] == 2, f"troncature unique attendue (appels={calls['n']})"
