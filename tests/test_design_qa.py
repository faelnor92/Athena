"""QA design visuelle (core/design_qa) : parsing des défauts, critique vision (mockée),
boucle review, et prompt de raffinement. Le rendu Chromium réel n'est pas exercé ici
(pas de navigateur en CI) — on mocke render_screenshot/critique."""
from unittest import mock

import core.design_qa as dq


def test_parse_defects_tolere_le_bavardage_et_borne_a_4():
    txt = 'Voici la revue : ["contraste faible", "débordement mobile", "titre trop petit"] merci'
    assert dq._parse_defects(txt) == ["contraste faible", "débordement mobile", "titre trop petit"]
    # Rendu parfait → []
    assert dq._parse_defects("[]") == []
    # Bruit sans JSON → []
    assert dq._parse_defects("tout va bien, rien à signaler") == []
    # Borne à 4.
    assert dq._parse_defects('["a","b","c","d","e","f"]') == ["a", "b", "c", "d"]


def test_critique_sans_image_ou_sans_vision_renvoie_vide():
    assert dq.critique([]) == []
    with mock.patch("core.athenadesign_generator._model_supports_vision", return_value=False), \
         mock.patch("core.athenadesign_generator._athena_default_model", return_value="m"):
        assert dq.critique([("desktop", b"PNG")]) == []


def test_critique_appelle_la_vision_et_renvoie_les_defauts():
    class _Msg:
        content = '["Le sous-titre gris manque de contraste (AA)", "Scroll horizontal en mobile"]'

    class _Choice:
        message = _Msg()

    class _Resp:
        choices = [_Choice()]

    captured = {}

    def fake_complete(model, messages, **kw):
        captured["messages"] = messages
        return _Resp()

    with mock.patch("core.athenadesign_generator._model_supports_vision", return_value=True), \
         mock.patch("core.athenadesign_generator._athena_default_model", return_value="m"), \
         mock.patch("core.state.swarm._complete", side_effect=fake_complete):
        defects = dq.critique([("desktop", b"\x89PNG"), ("mobile", b"\x89PNG")],
                              design_system="Palette indigo")

    assert defects == ["Le sous-titre gris manque de contraste (AA)", "Scroll horizontal en mobile"]
    # Les images sont bien passées en data-URL base64 (exigence de l'endpoint multimodal).
    content = captured["messages"][0]["content"]
    data_urls = [p for p in content if p.get("type") == "image_url"]
    assert len(data_urls) == 2
    assert data_urls[0]["image_url"]["url"].startswith("data:image/png;base64,")
    # La charte est injectée dans la consigne.
    assert "Palette indigo" in content[0]["text"]


def test_review_rend_les_viewports_et_agrege_les_defauts():
    with mock.patch("core.design_qa.render_screenshot", return_value=b"\x89PNG"), \
         mock.patch("core.design_qa.critique", return_value=["défaut X"]) as mcrit:
        out = dq.review("<html></html>", design_system="charte")

    assert out["defects"] == ["défaut X"]
    assert out["viewports"] == ["desktop", "mobile"]
    # critique reçoit bien les deux captures.
    shots = mcrit.call_args[0][0]
    assert [lbl for lbl, _ in shots] == ["desktop", "mobile"]


def test_review_sans_chromium_est_un_noop():
    with mock.patch("core.design_qa.render_screenshot", return_value=None):
        out = dq.review("<html></html>")
    assert out == {"defects": [], "viewports": []}


def test_defects_to_prompt_liste_les_defauts():
    p = dq.defects_to_prompt(["contraste", "overflow"])
    assert "- contraste" in p and "- overflow" in p
    assert "conserv" in p.lower()  # consigne : ne pas tout réécrire
