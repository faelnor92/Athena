"""Pipeline vocal (hors audio matériel) : seuil wake word, STT incrémental, beam_size.
On ne touche jamais sounddevice/faster-whisper réels — tout est mocké."""
import os
import sys
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

from voice.wakeword import WakeWord  # noqa: E402
from voice.stt import STT  # noqa: E402
from voice.assistant import VoiceAssistant  # noqa: E402
from voice.config import voice_config  # noqa: E402


# ── C : seuil wake word configurable ─────────────────────────────────────────
def test_wake_threshold_respecte():
    class _FakeOww:
        def __init__(self, score):
            self._s = score

        def predict(self, frame):
            return {"kw": self._s}

    w = WakeWord(engine="openwakeword", threshold=0.8)
    w._impl = ("oww", _FakeOww(0.6))
    assert w.detect(np.zeros(1)) is False    # 0.6 < 0.8 → pas déclenché
    w._impl = ("oww", _FakeOww(0.9))
    assert w.detect(np.zeros(1)) is True     # 0.9 > 0.8


# ── D2 : beam_size passé à faster-whisper ────────────────────────────────────
def test_stt_beam_size_transmis():
    captured = {}

    class _FakeModel:
        def transcribe(self, audio, **kw):
            captured.update(kw)
            class _S:
                text = "bonjour"
            return [_S()], None

    s = STT(beam_size=3)
    s._model = _FakeModel()  # court-circuite le chargement du vrai modèle
    assert s.transcribe(np.zeros(4)) == "bonjour"
    assert captured.get("beam_size") == 3
    assert captured.get("vad_filter") is True


# ── D1 : assemblage incrémental commit-on-pause ──────────────────────────────
def _assistant(**overrides):
    cfg = voice_config()
    cfg.update(overrides)
    return VoiceAssistant(cfg=cfg)


def test_incremental_recolle_les_segments_dans_l_ordre():
    a = _assistant(incremental_stt=True)
    seg_audio = [np.array([1.0], "float32"), np.array([2.0], "float32"), np.array([3.0], "float32")]

    def fake_record(on_segment=None):
        for s in seg_audio:
            on_segment(s)
        return np.concatenate(seg_audio)

    texts = {1.0: "bonjour", 2.0: "comment", 3.0: "ça va"}
    a.record_utterance = fake_record
    a.stt = mock.Mock()
    a.stt.transcribe = lambda seg: texts[float(seg[0])]

    audio, text = a.record_and_transcribe()
    assert text == "bonjour comment ça va"
    assert len(audio) == 3


def test_non_incremental_transcrit_une_fois():
    a = _assistant(incremental_stt=False)
    a.record_utterance = lambda on_segment=None: np.zeros(8, "float32")
    calls = {"n": 0}

    def fake_tr(audio):
        calls["n"] += 1
        return "phrase complète"

    a.stt = mock.Mock()
    a.stt.transcribe = fake_tr
    audio, text = a.record_and_transcribe()
    assert text == "phrase complète" and calls["n"] == 1
