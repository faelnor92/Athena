"""Endpointing vocal (voice/vad.EndpointDetector) — logique pure, sans audio."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voice.vad import EndpointDetector, CALIBRATING, RECORDING, SEGMENT, END  # noqa: E402


def _run(det, rms_seq):
    """Renvoie la liste des actions pour une séquence de RMS."""
    return [det.feed(r) for r in rms_seq]


def test_calibration_puis_seuil_adaptatif():
    # block 20ms, calibration 100ms = 5 blocs de bruit ambiant à 0.02.
    det = EndpointDetector(block_ms=20, silence_ms=200, min_speech_ms=40,
                           floor_rms=0.005, margin=2.0, calibrate_ms=100)
    acts = _run(det, [0.02] * 5)
    assert acts == [CALIBRATING] * 5
    # seuil = max(0.005, 0.02*2) = 0.04 → 0.02 est désormais du SILENCE.
    assert abs(det.threshold - 0.04) < 1e-9
    assert det.feed(0.02) == RECORDING  # sous le seuil → silence, mais pas encore de fin


def test_seuil_plancher_si_ambiant_faible():
    det = EndpointDetector(block_ms=20, silence_ms=200, min_speech_ms=40,
                           floor_rms=0.012, margin=2.0, calibrate_ms=40)
    _run(det, [0.001, 0.001])  # ambiant très faible
    assert det.threshold == 0.012  # le plancher l'emporte


def test_fin_denonce_apres_parole_et_silence():
    det = EndpointDetector(block_ms=20, silence_ms=100, min_speech_ms=40,
                           floor_rms=0.01, margin=2.0, calibrate_ms=0)  # pas de calibration
    # 3 blocs de parole (≥ min 40ms=2 blocs), puis silence.
    acts = _run(det, [0.5, 0.5, 0.5])
    assert acts == [RECORDING, RECORDING, RECORDING]
    # silence_ms=100 / 20 = 5 blocs de silence requis.
    silence = _run(det, [0.001] * 5)
    assert silence[-1] == END
    assert silence[:-1] == [RECORDING] * 4


def test_pas_de_fin_sans_parole_suffisante():
    det = EndpointDetector(block_ms=20, silence_ms=60, min_speech_ms=100,
                           floor_rms=0.01, margin=2.0, calibrate_ms=0)
    # 1 seul bloc de parole (20ms < min 100ms) puis long silence → JAMAIS de fin.
    acts = _run(det, [0.5] + [0.001] * 20)
    assert END not in acts


def test_frontiere_de_segment_puis_fin():
    # Pause de segment 60ms (3 blocs), fin d'énoncé 200ms (10 blocs).
    det = EndpointDetector(block_ms=20, silence_ms=200, min_speech_ms=40,
                           floor_rms=0.01, margin=2.0, calibrate_ms=0, segment_pause_ms=60)
    # segment 1 : parole puis pause courte → SEGMENT
    acts = _run(det, [0.5, 0.5, 0.5])           # parole
    acts += _run(det, [0.001, 0.001, 0.001])    # pause courte de 3 blocs
    assert SEGMENT in acts
    assert acts.count(SEGMENT) == 1             # une seule émission par pause
    # reprise de parole, puis long silence → END
    acts2 = _run(det, [0.5, 0.5])
    acts2 += _run(det, [0.001] * 10)
    assert acts2[-1] == END


def test_segment_ne_se_repete_pas_pendant_une_meme_pause():
    det = EndpointDetector(block_ms=20, silence_ms=400, min_speech_ms=40,
                           floor_rms=0.01, margin=2.0, calibrate_ms=0, segment_pause_ms=40)
    acts = _run(det, [0.5, 0.5])          # parole
    acts += _run(det, [0.001] * 8)        # longue pause (mais < fin d'énoncé)
    assert acts.count(SEGMENT) == 1       # un seul segment malgré 8 blocs de silence
