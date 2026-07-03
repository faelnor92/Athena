"""Livre audio multi-voix : segmentation narration/dialogue, attribution stable des
voix du pool, concaténation WAV en streaming, run complet (TTS et docx mockés)."""
import io
import os
import sys
import wave

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools import audiobook


def _wav_bytes(freq_marker: int, ms: int = 40, rate: int = 24000) -> bytes:
    """Petit WAV PCM16 mono reconnaissable (amplitude constante = marqueur)."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        n = int(rate * ms / 1000)
        w.writeframes(int(freq_marker).to_bytes(2, "little", signed=True) * n)
    return buf.getvalue()


def test_split_segments_narration_vs_dialogue():
    text = ("Il faisait froid ce matin-là.\n"
            "— Tu viens ? demanda Alice.\n"
            "— J'arrive, répondit Bob.\n"
            "Ils partirent ensemble.\n"
            "« Quelle aventure », pensa-t-elle.")
    segs = audiobook.split_segments(text)
    kinds = [k for k, _ in segs]
    assert kinds == ["narration", "dialogue", "narration", "dialogue"], segs
    assert "Tu viens" in segs[1][1] and "J'arrive" in segs[1][1], "répliques consécutives regroupées"
    print("OK: segmentation narration/dialogue (tirets + guillemets, regroupement)")


def test_voice_for_pool_stable(monkeypatch):
    from core import shared_store
    shared_store.delete("audiobook_voices", "livre-test")
    cfg = {"narration": "n", "personnages": {"Alice": "voix_alice"}, "pool": ["p1", "p2"]}
    try:
        assert audiobook._voice_for("Alice", cfg, "livre-test") == "voix_alice"
        v_bob = audiobook._voice_for("Bob", cfg, "livre-test")
        v_carol = audiobook._voice_for("Carol", cfg, "livre-test")
        assert {v_bob, v_carol} == {"p1", "p2"}, "pool distribué en round-robin"
        assert audiobook._voice_for("Bob", cfg, "livre-test") == v_bob, "attribution STABLE entre appels"
        assert audiobook._voice_for("", cfg, "livre-test") == "", "locuteur inconnu → voix dialogue/défaut"
    finally:
        shared_store.delete("audiobook_voices", "livre-test")
    print("OK: voix par personnage (mapping explicite, pool stable)")


def test_concat_wavs(tmp_path):
    p1, p2 = str(tmp_path / "a.wav"), str(tmp_path / "b.wav")
    open(p1, "wb").write(_wav_bytes(100, ms=40))
    open(p2, "wb").write(_wav_bytes(200, ms=40))
    out = str(tmp_path / "out.wav")
    audiobook._concat_wavs([p1, p2], out, gap_ms=100)
    with wave.open(out, "rb") as w:
        assert w.getnchannels() == 1 and w.getframerate() == 24000
        # 40ms + 100ms + 40ms + 100ms de silence final = 280ms
        assert abs(w.getnframes() / w.getframerate() - 0.28) < 0.02
    print("OK: concaténation WAV en streaming avec silences")


def test_audiobook_run_complet(monkeypatch, tmp_path):
    import tools.document_editor as de
    from core import projects

    calls = {"voices": []}

    class _FakeTTS:
        def synth_wav_bytes(self, text, voice=None):
            calls["voices"].append(voice)
            return _wav_bytes(50)

    monkeypatch.setattr(audiobook, "_tts", lambda: _FakeTTS())
    monkeypatch.setattr(audiobook, "_out_dir", lambda: str(tmp_path))
    monkeypatch.setattr(projects, "can_write", lambda: True)
    monkeypatch.setattr(de, "document_open", lambda p: "📄 ouvert")
    monkeypatch.setattr(de, "_safe_name", lambda p: "Roman.docx")
    monkeypatch.setattr(de, "_local_path", lambda n: "ignore")
    monkeypatch.setattr(de, "_docx", lambda: (lambda path: "doc"))
    monkeypatch.setattr(de, "_chapters", lambda doc: [("Chapitre 1", 0, 5), ("Chapitre 2", 5, 9)])
    monkeypatch.setattr(de, "_dir", lambda: str(tmp_path))
    monkeypatch.setattr(de, "document_read", lambda n, chapter="": (
        "# " + chapter + "\nIl marchait.\n— Bonjour, dit Alice.\nFin du chapitre."))

    class _Prog:
        def __init__(self): self.ck = None
        def __call__(self, d=None, t=None, m=None): pass
        def checkpoint(self, data=None):
            if data is not None: self.ck = data
            return self.ck

    prog = _Prog()
    res = audiobook._audiobook_run("roman/Roman.docx",
                                   voices='{"narration": "voix_n", "dialogue": "voix_d"}',
                                   progress=prog)
    assert res.startswith("🎧"), res
    assert "2 chapitre(s)" in res
    assert os.path.exists(str(tmp_path / "Roman.wav")), "WAV final produit"
    assert prog.ck == {"done": ["Chapitre 1", "Chapitre 2"]}, prog.ck
    assert "voix_n" in calls["voices"] and "voix_d" in calls["voices"], \
        f"narration ET dialogue doivent utiliser leur voix : {set(calls['voices'])}"
    # Reprise : checkpoint complet → aucun nouvel appel TTS (parts déjà sur disque).
    calls["voices"].clear()
    res2 = audiobook._audiobook_run("roman/Roman.docx", voices="{}",
                                    progress=prog, checkpoint=prog.ck)
    assert res2.startswith("🎧") and not calls["voices"], \
        f"reprise avec tout fait → zéro synthèse, obtenu {len(calls['voices'])} appels"
    print("OK: run complet multi-voix + reprise sans resynthèse")


if __name__ == "__main__":
    import tempfile
    from pathlib import Path

    class _MP:
        def setenv(self, k, v): os.environ[k] = v
        def setattr(self, o, n, v): setattr(o, n, v)
    test_split_segments_narration_vs_dialogue()
    test_voice_for_pool_stable(_MP())
    test_concat_wavs(Path(tempfile.mkdtemp()))
    test_audiobook_run_complet(_MP(), Path(tempfile.mkdtemp()))
    print("\nTous les tests du livre audio passent.")
