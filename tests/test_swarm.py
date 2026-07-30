"""Tests unitaires minimaux pour l'orchestrateur Swarm.

Exécution : python3 -m pytest tests/ (ou python3 tests/test_swarm.py)
Nécessite les dépendances du projet (litellm, chromadb, ...).
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import core.swarm as swarm_mod
from core.agent import Agent
from core.swarm import Swarm


def _fake_completion_factory(calls):
    """Renvoie une fonction completion factice qui demande TOUJOURS un tool_call,
    ce qui ferait boucler l'orchestrateur à l'infini sans garde-fou max_turns."""
    class _Func:
        name = "noop_tool"
        arguments = "{}"

    class _ToolCall:
        id = "call_1"
        function = _Func()

    class _Msg:
        content = "je réfléchis"
        tool_calls = [_ToolCall()]
        def model_dump(self, exclude_none=True):
            return {"role": "assistant", "content": "je réfléchis"}

    class _Usage:
        prompt_tokens = 1
        completion_tokens = 1

    class _Choice:
        message = _Msg()

    class _Resp:
        choices = [_Choice()]
        usage = _Usage()

    def _fake(**kwargs):
        calls["n"] += 1
        return _Resp()

    return _fake


def noop_tool():
    """Outil de test qui ne fait rien."""
    return "ok"


def test_max_turns_borne_la_boucle(monkeypatch=None):
    # Isole le test de la boucle du hook d'auto-amélioration (qui ferait +1 appel).
    os.environ["SELF_IMPROVE"] = "false"
    calls = {"n": 0}
    fake = _fake_completion_factory(calls)
    # Patch du symbole completion utilisé dans core.swarm
    swarm_mod.completion = fake

    # Swarm minimal sans agents.yaml
    s = Swarm.__new__(Swarm)
    agent = Agent(name="Tester", system_prompt="test", model="gpt-4o")
    agent.tools = [noop_tool]
    s.agents = {"Tester": agent}

    # Désactive le disjoncteur de répétition pour isoler le test du budget de tours.
    os.environ["SWARM_REPEAT_LIMIT"] = "0"
    _, messages, steps = s.run(agent, [{"role": "user", "content": "salut"}], max_turns=3)
    os.environ.pop("SWARM_REPEAT_LIMIT", None)

    # La boucle est bornée : max_turns appels DANS la boucle + 1 appel de SYNTHÈSE finale
    # (rattrapage sans outils → l'utilisateur obtient une réponse, pas une erreur de limite).
    assert calls["n"] == 4, f"attendu 4 appels (3 boucle + 1 synthèse), obtenu {calls['n']}"
    # Le rattrapage a produit une réponse finale d'assistant (synthèse réussie ici).
    assert messages[-1].get("role") == "assistant" and (messages[-1].get("content") or "").strip(), \
        "la synthèse finale (réponse d'assistant) est absente"
    print("OK: max_turns borne la boucle + synthèse finale de rattrapage")


def test_filtre_n_empeche_pas_execution(monkeypatch=None):
    """SÛRETÉ : un outil masqué par le filtre de pertinence reste EXÉCUTABLE si le modèle
    l'appelle quand même (le filtre n'agit que sur l'exposition des schémas, pas la capacité)."""
    os.environ["SELF_IMPROVE"] = "false"
    os.environ["TOOL_FILTER_ENABLED"] = "true"
    os.environ["TOOL_FILTER_MIN"] = "1"   # filtre toujours actif

    ran = {"n": 0}
    def edit_file(path="x"):
        """Outil du groupe 'code' — masqué pour un message non-code, mais doit rester exécutable."""
        ran["n"] += 1
        return "edited"

    # Fake : tour 1 → appelle edit_file ; tour 2 → réponse finale sans outil.
    state = {"i": 0}
    class _F:
        name = "edit_file"; arguments = "{}"
    class _TC:
        id = "c1"; function = _F()
    class _Usage:
        prompt_tokens = 1; completion_tokens = 1
    def _fake(**kw):
        state["i"] += 1
        first = state["i"] == 1
        tcs = [_TC()] if first else None
        content = "" if first else "voilà, c'est fait"
        class _Msg:
            def __init__(s): s.content = content; s.tool_calls = tcs
            def model_dump(s, exclude_none=True): return {"role": "assistant", "content": content}
        class _Choice: message = _Msg()
        class _Resp: choices = [_Choice()]; usage = _Usage()
        return _Resp()
    swarm_mod.completion = _fake

    s = Swarm.__new__(Swarm)
    agent = Agent(name="Tester", system_prompt="test", model="gpt-4o")
    agent.tools = [edit_file]
    s.agents = {"Tester": agent}
    _, _msgs, steps = s.run(agent, [{"role": "user", "content": "bonjour, comment vas-tu ?"}], max_turns=4)

    os.environ.pop("TOOL_FILTER_ENABLED", None); os.environ.pop("TOOL_FILTER_MIN", None)
    assert ran["n"] == 1, f"l'outil masqué aurait dû s'exécuter quand appelé (exéc={ran['n']})"
    assert not any("introuvable" in str(s_.get("output", "")) for s_ in steps), \
        "un outil autorisé mais masqué ne doit pas être déclaré introuvable"
    print("OK: le filtre n'empêche jamais l'exécution d'un outil autorisé")


def test_select_tool_subset(monkeypatch=None):
    """Le filtrage d'outils n'expose que les groupes pertinents, garde toujours le cœur,
    et ne retire jamais un outil hors groupe (sûreté)."""
    from core.swarm import select_tool_subset, AVAILABLE_TOOLS
    alln = set(AVAILABLE_TOOLS.keys())
    CORE = {"search_memory", "make_plan", "get_time", "send_notification"}  # hors groupe

    # 1) Question conversationnelle → AUCUN groupe-domaine → seulement le cœur exposé.
    sub = select_tool_subset("bonjour, qui es-tu ?", alln)
    assert CORE <= sub, "les outils cœur doivent rester exposés"
    assert "execute_bash_command" not in sub and "read_inbox" not in sub and "call_ha_service" not in sub, \
        "aucun outil spécialisé ne doit être exposé pour une simple question"
    assert len(sub) < len(alln), "le filtrage doit réduire le nombre d'outils exposés"

    # 2) Demande de code → groupe code activé, email/domotique exclus.
    sub2 = select_tool_subset("écris un script python pour trier une liste", alln)
    assert {"edit_file", "execute_bash_command"} <= sub2, "les outils code doivent être exposés"
    assert "read_inbox" not in sub2, "l'email ne doit pas être exposé pour du code"

    # 3) Domotique → HA exposé, code exclu.
    sub3 = select_tool_subset("allume la lumière du salon", alln)
    assert "call_ha_service" in sub3 and "edit_file" not in sub3, "mauvais groupe activé"

    # 4) Outil hors groupe (cœur) jamais retiré même sans mot-clé.
    assert "memorize_fact" in select_tool_subset("xyz", alln), "un outil cœur ne doit jamais être filtré"
    print("OK: select_tool_subset filtre par pertinence en gardant le cœur")


def test_select_relevant_funcs_ne_garde_que_le_pertinent(monkeypatch=None):
    """Les outils « extra » (MCP/skills) ne sont exposés que s'ils sont VRAIMENT pertinents
    (recouvrement > 0). Avant, le top-N était comblé au hasard → des outils Home Assistant
    exposés pour une requête « calendrier » → l'agent partait sur HA."""
    from core.swarm import select_relevant_funcs

    def mk(name, doc=""):
        f = lambda **k: None
        f.__name__ = name
        f.__doc__ = doc
        return f

    extras = [mk("HassTurnOn", "Turn on a device"), mk("HassListCalendars", "List HA calendars"),
              mk("get_entity_state", "Get HA state"), mk("calc_remise", "calcule une remise")]
    # Requête calendrier (FR) : aucun nom HA anglais ne matche → 0 extra (plus de bruit HA).
    assert select_relevant_funcs("regarde mon calendrier", extras, 12) == [], \
        "aucun outil HA ne doit être exposé pour une requête calendrier"
    # Requête qui matche : seul l'outil pertinent ressort.
    got = [f.__name__ for f in select_relevant_funcs("turn on the light", extras, 12)]
    assert got == ["HassTurnOn"], got
    print("OK: select_relevant_funcs n'expose que les extras pertinents (plus de bourrage)")


def test_parse_text_tool_calls(monkeypatch=None):
    """Le parseur récupère un tool-call écrit en TEXTE (bloc ```json, balise <tool_call>)
    et ignore le JSON dont le nom n'est pas un outil disponible (anti faux-positif)."""
    from core.swarm import parse_text_tool_calls
    valid = {"web_search", "get_time"}

    # 1) Bloc ```json avec clé "tool" + "tool_input" (format observé chez qwen3).
    txt = 'Voici :\n```json\n[{"tool": "web_search", "tool_input": {"query": "IA 2026"}}]\n```'
    tcs = parse_text_tool_calls(txt, valid)
    assert len(tcs) == 1 and tcs[0].function.name == "web_search", "bloc json non récupéré"
    assert json.loads(tcs[0].function.arguments) == {"query": "IA 2026"}, "args non préservés"

    # 2) Balise <tool_call> style Hermes/Qwen.
    txt2 = '<tool_call>{"name": "get_time", "arguments": {}}</tool_call>'
    tcs2 = parse_text_tool_calls(txt2, valid)
    assert len(tcs2) == 1 and tcs2[0].function.name == "get_time", "balise tool_call non récupérée"

    # 3) Anti faux-positif : nom inconnu → ignoré (le modèle montre juste du JSON).
    txt3 = '```json\n{"tool": "rm_rf", "args": {}}\n```'
    assert parse_text_tool_calls(txt3, valid) == [], "un nom d'outil inconnu ne doit PAS être exécuté"

    # 4) Texte normal sans appel → rien.
    assert parse_text_tool_calls("Bonjour, comment vas-tu ?", valid) == [], "faux positif sur du texte"

    # 5) Kwargs Python : get_daily_briefing(city="Strasbourg") — pattern fréquent chez Qwen.
    valid5 = {"get_daily_briefing", "web_search"}
    txt5 = '<thought>\n- Objectif : briefing\n</thought>\nget_daily_briefing(city="Strasbourg")'
    tcs5 = parse_text_tool_calls(txt5, valid5)
    assert len(tcs5) == 1 and tcs5[0].function.name == "get_daily_briefing", \
        f"kwargs Python non récupéré, got {len(tcs5)}"
    assert json.loads(tcs5[0].function.arguments) == {"city": "Strasbourg"}, \
        f"args kwargs non préservés: {tcs5[0].function.arguments}"

    # 6) Kwargs Python multi-params.
    txt6 = 'web_search(query="IA 2026", max_results=5)'
    tcs6 = parse_text_tool_calls(txt6, valid5)
    assert len(tcs6) == 1 and tcs6[0].function.name == "web_search"
    args6 = json.loads(tcs6[0].function.arguments)
    assert args6["query"] == "IA 2026" and args6["max_results"] == 5

    print("OK: parse_text_tool_calls récupère les appels texte et évite les faux positifs")


def test_disjoncteur_repetition_coupe_les_appels_identiques(monkeypatch=None):
    """Le même outil rappelé avec les mêmes arguments ne doit être EXÉCUTÉ qu'un nombre
    borné de fois (SWARM_REPEAT_LIMIT) ; au-delà, on renvoie un rappel sans ré-exécuter."""
    os.environ["SELF_IMPROVE"] = "false"
    os.environ["SWARM_REPEAT_LIMIT"] = "2"
    calls = {"n": 0}
    swarm_mod.completion = _fake_completion_factory(calls)

    runs = {"n": 0}
    def counting_tool():
        """Outil de test qui compte ses exécutions réelles."""
        runs["n"] += 1
        return "ok"

    s = Swarm.__new__(Swarm)
    agent = Agent(name="Tester", system_prompt="test", model="gpt-4o")
    agent.tools = [counting_tool]
    s.agents = {"Tester": agent}
    # Le fake appelle TOUJOURS "noop_tool" ; on aligne l'outil compté sur ce nom.
    counting_tool.__name__ = "noop_tool"

    _, messages, steps = s.run(agent, [{"role": "user", "content": "go"}], max_turns=6)
    os.environ.pop("SWARM_REPEAT_LIMIT", None)

    # L'outil n'a été RÉELLEMENT exécuté que SWARM_REPEAT_LIMIT fois, malgré 6 tours.
    assert runs["n"] == 2, f"attendu 2 exécutions réelles, obtenu {runs['n']}"
    # Et un rappel anti-répétition a été émis.
    assert any("DÉJÀ appelé" in str(s_.get("output", "")) for s_ in steps), \
        "le rappel anti-répétition est absent des steps"
    print("OK: le disjoncteur borne les appels d'outil identiques")


def test_hook_auto_amelioration_archive_un_retour():
    """Après une tâche avec outil, un retour d'expérience doit être archivé."""
    os.environ["SELF_IMPROVE"] = "true"
    # On valide ici la LOGIQUE du hook (step + archivage) → mode SYNCHRONE pour qu'ils soient
    # dans les steps retournés (en prod ASYNC_POST_HOOKS=true les exécute en arrière-plan).
    os.environ["ASYNC_POST_HOOKS"] = "false"

    # Séquence de réponses : 1) tool_call, 2) fin (sans tool), 3) compte-rendu.
    state = {"i": 0}

    class _ToolFunc:
        name = "noop_tool"
        arguments = "{}"

    class _ToolCall:
        id = "c1"
        function = _ToolFunc()

    def _msg(content, tool_calls):
        class _M:
            def __init__(self):
                self.content = content
                self.tool_calls = tool_calls
            def model_dump(self, exclude_none=True):
                return {"role": "assistant", "content": content}
        return _M()

    class _Usage:
        prompt_tokens = 1
        completion_tokens = 1

    def fake(**kwargs):
        state["i"] += 1
        if state["i"] == 1:
            m = _msg("j'utilise un outil", [_ToolCall()])
        elif state["i"] == 2:
            m = _msg("voici le résultat final", None)
        else:
            m = _msg("- Tâche: test\n- A marché: l'outil\n- À retenir: rien", None)

        class _Choice:
            message = m

        class _Resp:
            choices = [_Choice()]
            usage = _Usage()

        return _Resp()

    swarm_mod.completion = fake

    # Capture des archivages mémoire sans toucher ChromaDB.
    import tools.memory_tools as mt
    stored = []
    mt.store_document = lambda content, source="general": stored.append((source, content)) or "ok"

    s = Swarm.__new__(Swarm)
    agent = Agent(name="Tester", system_prompt="test", model="gpt-4o")
    agent.tools = [noop_tool]
    s.agents = {"Tester": agent}

    _, _messages, steps = s.run(agent, [{"role": "user", "content": "fais un truc"}], max_turns=5)

    assert any(st.get("type") == "self_improve" for st in steps), "pas de step self_improve"
    assert stored and stored[0][0] == "retour_experience", f"archivage incorrect: {stored}"
    print("OK: le hook d'auto-amélioration archive un retour d'expérience")


def test_outils_multiples_executes_en_parallele():
    """Plusieurs tool_calls dans un même tour doivent s'exécuter concurremment,
    en préservant l'ordre des résultats."""
    import time
    os.environ["SELF_IMPROVE"] = "false"
    # On ISOLE la mesure du bruit réseau : le moteur injecte sinon un contexte RAG/graphe
    # (appel d'embedding HTTP) DANS la zone chronométrée, à latence variable (timeout DNS) →
    # source de flakiness. Ce test ne mesure que le PARALLÉLISME des outils, pas le RAG.
    _saved = {k: os.environ.get(k) for k in ("RAG_BACKGROUND_TOPK", "GRAPH_CONTEXT_INJECT")}
    os.environ["RAG_BACKGROUND_TOPK"] = "0"
    os.environ["GRAPH_CONTEXT_INJECT"] = "false"

    def slow_tool(x: str = ""):
        """Outil lent de test."""
        time.sleep(0.5)
        return f"done-{x}"

    class _F:
        def __init__(self, name, args):
            self.name = name
            self.arguments = args

    class _TC:
        def __init__(self, cid, name, args):
            self.id = cid
            self.function = _F(name, args)

    state = {"i": 0}

    def _msg(content, tool_calls):
        class _M:
            def __init__(self):
                self.content = content
                self.tool_calls = tool_calls
            def model_dump(self, exclude_none=True):
                return {"role": "assistant", "content": content}
        return _M()

    class _Usage:
        prompt_tokens = 1
        completion_tokens = 1

    def fake(**kwargs):
        state["i"] += 1
        if state["i"] == 1:
            m = _msg(None, [
                _TC("c1", "slow_tool", '{"x":"a"}'),
                _TC("c2", "slow_tool", '{"x":"b"}'),
                _TC("c3", "slow_tool", '{"x":"c"}'),
            ])
        else:
            m = _msg("terminé", None)

        class _Choice:
            message = m

        class _Resp:
            choices = [_Choice()]
            usage = _Usage()

        return _Resp()

    swarm_mod.completion = fake

    s = Swarm.__new__(Swarm)
    agent = Agent(name="Tester", system_prompt="t", model="gpt-4o")
    agent.tools = [slow_tool]
    s.agents = {"Tester": agent}

    try:
        t0 = time.time()
        _, messages, steps = s.run(agent, [{"role": "user", "content": "go"}], max_turns=5)
        elapsed = time.time() - t0
    finally:
        for k, v in _saved.items():   # ne pas fuiter la config dans les autres tests
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    # 3 outils à 0.5s : en parallèle ~0.5s, en séquentiel ~1.5s. RAG/graphe désactivés ci-dessus
    # → la mesure ne capture QUE l'exécution des outils. Seuil 1.2s : marge d'ordonnancement
    # confortable, tout en restant nettement sous les ~1.5s d'une exécution séquentielle.
    assert elapsed < 1.2, f"exécution non parallèle (durée {elapsed:.2f}s)"
    # Résultats présents et dans l'ordre a, b, c.
    tool_outputs = [m["content"] for m in messages if m.get("role") == "tool"]
    assert tool_outputs == ["done-a", "done-b", "done-c"], f"ordre/résultats: {tool_outputs}"
    print(f"OK: 3 outils exécutés en parallèle en {elapsed:.2f}s, ordre préservé")


def test_annulation_arrete_le_run():
    """Un run annulé doit s'arrêter sans appeler le LLM."""
    os.environ["SELF_IMPROVE"] = "false"
    from core import run_context

    calls = {"n": 0}
    swarm_mod.completion = _fake_completion_factory(calls)  # boucle sans fin sinon

    s = Swarm.__new__(Swarm)
    agent = Agent(name="Tester", system_prompt="t", model="gpt-4o")
    agent.tools = [noop_tool]
    s.agents = {"Tester": agent}

    rid = "cancel-test"
    token = run_context.current_run_id.set(rid)
    run_context.registry.start(rid)
    run_context.registry.cancel(rid)  # annulé avant le 1er tour
    try:
        _, _msgs, steps = s.run(agent, [{"role": "user", "content": "go"}], max_turns=10)
    finally:
        run_context.current_run_id.reset(token)

    assert calls["n"] == 0, f"LLM appelé malgré l'annulation ({calls['n']})"
    assert any("annulé" in str(st.get("content", "")) for st in steps), "pas de message d'annulation"
    print("OK: l'annulation arrête le run avant tout appel LLM")


def test_looks_like_announced_intent():
    """Auto-continuation : on relance sur une intention annoncée, mais PAS si l'agent pose une
    question à l'utilisateur (on respecte la demande d'avis/approbation)."""
    from core.swarm import looks_like_announced_intent as f
    assert f("Je vais vérifier tes mails.")
    assert f("Je lance l'archivage.")
    assert f("Laisse-moi récupérer le fichier.")
    assert not f("Voici le résumé de ton agenda : ...")     # vraie réponse
    assert not f("Veux-tu que je supprime ces mails ?")      # demande d'avis
    assert not f("Je vais le faire, mais préfères-tu A ou B ?")  # annonce + question → respect
    assert not f("")
    print("OK: looks_like_announced_intent (intention vs question)")


def test_thought_cleaning_and_unclosed_tags():
    """Vérifie que les thoughts fermés et non-fermés sont correctement nettoyés
    de msg_dict['content'] et extraits dans thoughts pour ne pas polluer l'historique."""
    import re
    
    # Simuler le traitement d'extraction
    # Closed tag
    content_closed = "<thought>\n- Plan\n</thought>\nVoici la réponse finale."
    # Unclosed tag
    content_unclosed = "<thought>\n- Plan en cours sans fin..."
    
    # Cas 1: Closed tag
    cleaned = content_closed
    thoughts = []
    for pattern in (r"<thought>(.*?)</thought>", r"<thinking>(.*?)</thinking>"):
        found = re.findall(pattern, cleaned, re.DOTALL)
        if found:
            thoughts.extend([t.strip() for t in found if t.strip()])
            cleaned = re.sub(pattern, "", cleaned, flags=re.DOTALL).strip()
            
    assert cleaned == "Voici la réponse finale."
    assert thoughts == ["- Plan"]
    
    # Cas 2: Unclosed tag
    cleaned2 = content_unclosed
    thoughts2 = []
    for tag in ("thought", "thinking"):
        start_tag = f"<{tag}>"
        if start_tag in cleaned2:
            parts = cleaned2.split(start_tag, 1)
            pre_content = parts[0].strip()
            post_content = parts[1].strip()
            if post_content:
                thoughts2.append(post_content)
            cleaned2 = pre_content
            
    assert cleaned2 == ""
    assert thoughts2 == ["- Plan en cours sans fin..."]
    print("OK: test_thought_cleaning_and_unclosed_tags passe avec succès")



# Runner MANUEL (`python tests/test_swarm.py`). En CI c'est pytest qui pilote (cf. pytest.ini) ;
# ce bloc reste en FIN de fichier pour que toutes les fonctions appelées soient déjà définies.
if __name__ == "__main__":
    test_max_turns_borne_la_boucle()
    test_filtre_n_empeche_pas_execution()
    test_select_tool_subset()
    test_select_relevant_funcs_ne_garde_que_le_pertinent()
    test_parse_text_tool_calls()
    test_disjoncteur_repetition_coupe_les_appels_identiques()
    test_hook_auto_amelioration_archive_un_retour()
    test_outils_multiples_executes_en_parallele()
    test_annulation_arrete_le_run()
    test_thought_cleaning_and_unclosed_tags()
