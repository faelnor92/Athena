"""Tests du gate human-in-the-loop (approbation des outils sensibles)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import core.swarm as swarm_mod
from core import approvals
from core.agent import Agent
from core.swarm import Swarm


def danger(x: str = ""):
    """Outil dangereux de test."""
    return f"BOOM-{x}"


danger._requires_approval = True


def _one_shot_completion(tool_args_json):
    """1er tour : appelle danger(args) ; 2e tour : termine."""
    state = {"i": 0}

    class _F:
        name = "danger"
        arguments = tool_args_json

    class _TC:
        id = "c1"
        function = _F()

    def _msg(content, tool_calls):
        class _M:
            def __init__(self):
                self.content = content
                self.tool_calls = tool_calls
            def model_dump(self, exclude_none=True):
                return {"role": "assistant", "content": content}
        return _M()

    class _U:
        prompt_tokens = 1
        completion_tokens = 1

    def fake(**kwargs):
        state["i"] += 1
        m = _msg(None, [_TC()]) if state["i"] == 1 else _msg("fini", None)
        class _C:
            message = m
        class _R:
            choices = [_C()]
            usage = _U()
        return _R()
    return fake


def _make_swarm():
    s = Swarm.__new__(Swarm)
    agent = Agent(name="T", system_prompt="t", model="gpt-4o")
    agent.tools = [danger]
    s.agents = {"T": agent}
    return s, agent


def test_outil_sensible_bloque_sans_confirmation():
    os.environ["SELF_IMPROVE"] = "false"
    os.environ["AUTO_APPROVE_SENSITIVE"] = "false"
    swarm_mod.completion = _one_shot_completion('{"x":"a"}')
    s, agent = _make_swarm()
    _, messages, steps = s.run(agent, [{"role": "user", "content": "go"}], max_turns=3)

    assert any(st.get("type") == "approval_required" for st in steps), "pas de demande d'approbation"
    tool_msgs = [m["content"] for m in messages if m.get("role") == "tool"]
    assert not any("BOOM" in c for c in tool_msgs), "l'outil sensible a été exécuté sans accord !"
    print("OK: outil sensible bloqué sans confirmation")


def test_outil_sensible_execute_si_confirme():
    os.environ["SELF_IMPROVE"] = "false"
    os.environ["AUTO_APPROVE_SENSITIVE"] = "false"
    swarm_mod.completion = _one_shot_completion('{"x":"a","user_confirmed":true}')
    s, agent = _make_swarm()
    _, messages, _steps = s.run(agent, [{"role": "user", "content": "go"}], max_turns=3)
    tool_msgs = [m["content"] for m in messages if m.get("role") == "tool"]
    assert any("BOOM-a" in c for c in tool_msgs), f"l'outil n'a pas été exécuté: {tool_msgs}"
    print("OK: outil sensible exécuté après user_confirmed=True")


def test_auto_approve_bypass():
    os.environ["SELF_IMPROVE"] = "false"
    swarm_mod.completion = _one_shot_completion('{"x":"z"}')
    token = approvals.auto_approve_var.set(True)
    try:
        s, agent = _make_swarm()
        _, messages, _steps = s.run(agent, [{"role": "user", "content": "go"}], max_turns=3)
        tool_msgs = [m["content"] for m in messages if m.get("role") == "tool"]
        assert any("BOOM-z" in c for c in tool_msgs), "auto-approve n'a pas exécuté l'outil"
    finally:
        approvals.auto_approve_var.reset(token)
    print("OK: canal auto-approuvé exécute sans confirmation")


def test_refus_async_non_redemande_dans_le_meme_run():
    """RÉGRESSION : sur un canal ASYNC (Telegram), un refus (ou une expiration) ne doit pas
    relancer une demande d'approbation au tour suivant — sinon le run se re-fige à chaque
    tour le temps du timeout (« ça tourne en boucle »)."""
    import core.channels as channels
    from core import approval_queue

    os.environ["SELF_IMPROVE"] = "false"
    os.environ["AUTO_APPROVE_SENSITIVE"] = "false"
    os.environ["APPROVAL_TIMEOUT"] = "0.2"          # expiration immédiate
    demandes = {"n": 0}
    _vraie_request = approval_queue.request

    def _compter(tool, args, agent, channel):
        demandes["n"] += 1
        return _vraie_request(tool, args, agent, channel)

    # Le modèle re-tente le MÊME outil à chaque tour (comportement observé des petits modèles).
    def _toujours_danger(**kwargs):
        class _F:
            name = "danger"
            arguments = '{"x":"a"}'
        class _TC:
            id = "c1"
            function = _F()
        class _M:
            content = None
            tool_calls = [_TC()]
            def model_dump(self, exclude_none=True):
                return {"role": "assistant", "content": None}
        class _C:
            message = _M()
        class _U:
            prompt_tokens = completion_tokens = 1
        class _R:
            choices = [_C()]
            usage = _U()
        return _R()

    swarm_mod.completion = _toujours_danger
    approval_queue.request = _compter
    tok = channels.current_channel.set("telegram:42")
    try:
        s, agent = _make_swarm()
        _next, messages, steps = s.run(agent, [{"role": "user", "content": "go"}], max_turns=4)
    finally:
        channels.current_channel.reset(tok)
        approval_queue.request = _vraie_request
        os.environ.pop("APPROVAL_TIMEOUT", None)

    assert demandes["n"] == 1, f"{demandes['n']} demandes d'approbation pour le même appel"
    tool_msgs = [m["content"] for m in messages if m.get("role") == "tool"]
    assert not any("BOOM" in c for c in tool_msgs), "l'outil refusé a été exécuté"
    assert any("déjà" in c and "délai dépassé" in c for c in tool_msgs), tool_msgs
    print("OK: un refus/expiration ne relance pas la demande dans le même run")


def test_sensitive_tools_vide_ne_desactive_pas_le_hitl():
    """SENSITIVE_TOOLS="" (ligne vide oubliée dans .env) = défaut, PAS « aucun outil
    sensible » (faille de l'audit 2026-06-22). Désactivation explicite = "none"."""
    old = os.environ.get("SENSITIVE_TOOLS")
    try:
        os.environ["SENSITIVE_TOOLS"] = ""
        names = approvals.sensitive_tool_names()
        assert "execute_bash_command" in names and "write_file" in names, names
        os.environ["SENSITIVE_TOOLS"] = "none"
        assert approvals.sensitive_tool_names() == set()
        os.environ["SENSITIVE_TOOLS"] = "write_file, edit_file"
        assert approvals.sensitive_tool_names() == {"write_file", "edit_file"}
    finally:
        if old is None:
            os.environ.pop("SENSITIVE_TOOLS", None)
        else:
            os.environ["SENSITIVE_TOOLS"] = old
    print("OK: SENSITIVE_TOOLS vide = défaut ; 'none' = désactivation explicite")


if __name__ == "__main__":
    test_outil_sensible_bloque_sans_confirmation()
    test_outil_sensible_execute_si_confirme()
    test_auto_approve_bypass()
    test_refus_async_non_redemande_dans_le_meme_run()
    test_sensitive_tools_vide_ne_desactive_pas_le_hitl()
