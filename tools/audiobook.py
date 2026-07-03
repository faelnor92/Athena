"""Livre audio MULTI-VOIX à partir d'un roman .docx (atelier d'écriture).

Chaque chapitre est découpé en segments NARRATION / DIALOGUE (heuristique française :
paragraphes ouverts par un tiret cadratin « — » ou des guillemets « … ») ; chaque
segment est synthétisé avec la voix adaptée puis le tout est assemblé en un WAV par
chapitre (fichiers « parts », reprenables) et un WAV final dans workspace/audiobooks/.

Voix (JSON, paramètre `voices` ou env AUDIOBOOK_VOICES) :
  {"narration": "af_heart", "dialogue": "am_adam"}                → 2 voix, zéro LLM
  {"narration": "af_heart", "personnages": {"Alice": "af_nova"},
   "pool": ["am_adam", "bf_emma"]}                                → voix PAR PERSONNAGE :
     le modèle utilitaire attribue chaque réplique à son locuteur ; un personnage sans
     voix attitrée en reçoit une du pool (attribution stable, mémorisée par livre).
  vide → une seule voix (celle configurée), le cache TTS travaille quand même.

S'appuie sur le cache TTS par segment (hash texte+voix) : relancer après la correction
d'un chapitre ne re-synthétise que ce qui a changé. Long → à lancer en job (onglet
Écriture) : progression par chapitre, reprise après redémarrage.
"""
import json
import os
import re
import wave

from core import projects


def _tts():
    from voice.tts import TTS
    engine = os.getenv("VOICE_TTS_ENGINE", "").strip() or (
        "http" if os.getenv("VOICE_TTS_HTTP_URL", "").strip() else "piper")
    return TTS(engine=engine,
               piper_model=os.getenv("VOICE_PIPER_MODEL", ""),
               piper_bin=os.getenv("VOICE_PIPER_BIN", "piper"))


def _out_dir() -> str:
    from core.state import get_workspace_dir
    d = os.path.join(get_workspace_dir(), "audiobooks")
    os.makedirs(d, exist_ok=True)
    return d


# --------------------------------------------------------------- segmentation
_DLG_RE = re.compile(r'^\s*(—|–|-{2}|«|")')


def split_segments(text: str) -> list:
    """Découpe un chapitre en [(kind, texte)] : kind = "narration" | "dialogue".
    Paragraphe ouvert par un tiret de dialogue ou des guillemets = réplique.
    Les paragraphes sont regroupés par type consécutif (moins d'appels TTS)."""
    segs = []
    for para in (p.strip() for p in text.split("\n")):
        if not para:
            continue
        kind = "dialogue" if _DLG_RE.match(para) else "narration"
        if segs and segs[-1][0] == kind and len(segs[-1][1]) + len(para) < 1200:
            segs[-1] = (kind, segs[-1][1] + "\n" + para)
        else:
            segs.append((kind, para))
    return segs


# ------------------------------------------------------- voix par personnage
def _voices_config(voices: str) -> dict:
    raw = (voices or "").strip() or os.getenv("AUDIOBOOK_VOICES", "").strip()
    if not raw:
        return {}
    try:
        cfg = json.loads(raw)
        return cfg if isinstance(cfg, dict) else {}
    except Exception:
        print(f"[audiobook] AUDIOBOOK_VOICES illisible (JSON attendu) : {raw[:80]}")
        return {}


def _attribute_speakers(dialogues: list, chapter_text: str, known: dict) -> list:
    """Attribue chaque réplique à son locuteur via le modèle utilitaire.
    `dialogues` : liste de textes ; renvoie une liste de noms (ou "" si inconnu).
    Best-effort : sur échec, tout le monde reste "" (voix dialogue par défaut)."""
    try:
        from core.state import swarm as _sw
        numbered = "\n".join(f"[{i}] {d[:200]}" for i, d in enumerate(dialogues))
        resp = _sw._complete(_sw._utility_model(os.getenv("DOCUMENT_MODEL", "") or "gpt-4o"), [
            {"role": "system", "content": (
                "Tu lis un chapitre de roman et une liste numérotée de RÉPLIQUES qui en sont "
                "extraites. Attribue chaque réplique à son LOCUTEUR (prénom/nom du personnage, "
                "tel qu'écrit dans le texte). Personnages déjà connus : "
                + (", ".join(known) or "(aucun)") + ". Réponds STRICTEMENT en JSON : "
                '{"0": "Alice", "1": "Bob", ...} — "" si indéterminable.')},
            {"role": "user", "content": f"CHAPITRE :\n{chapter_text[:6000]}\n\nRÉPLIQUES :\n{numbered}"},
        ], tools_schema=None)
        raw = (resp.choices[0].message.content or "").strip()
        start, end = raw.find("{"), raw.rfind("}")
        data = json.loads(raw[start:end + 1]) if start >= 0 else {}
        return [str(data.get(str(i), "") or "").strip() for i in range(len(dialogues))]
    except Exception as e:
        print(f"[audiobook] attribution des locuteurs échouée ({e}) — voix dialogue par défaut.")
        return [""] * len(dialogues)


def _voice_for(speaker: str, cfg: dict, book_key: str) -> str:
    """Voix d'un personnage : mapping explicite > attribution stable depuis le pool
    (mémorisée par livre dans le shared_store) > voix dialogue/narration par défaut."""
    chars = {k.lower(): v for k, v in (cfg.get("personnages") or {}).items()}
    if speaker and speaker.lower() in chars:
        return chars[speaker.lower()]
    pool = [v for v in (cfg.get("pool") or []) if v]
    if speaker and pool:
        from core import shared_store
        assigned = shared_store.get("audiobook_voices", book_key) or {}
        if speaker not in assigned:
            assigned[speaker] = pool[len(assigned) % len(pool)]
            shared_store.set("audiobook_voices", book_key, assigned)
        return assigned[speaker]
    return cfg.get("dialogue") or ""


# ------------------------------------------------------------- assemblage WAV
def _concat_wavs(part_paths: list, out_path: str, gap_ms: int = 350):
    """Concatène des WAV de mêmes paramètres en streaming (jamais tout en RAM),
    avec un court silence entre les parties."""
    params = None
    with wave.open(out_path, "wb") as out:
        for p in part_paths:
            with wave.open(p, "rb") as w:
                if params is None:
                    params = w.getparams()
                    out.setparams(params)
                elif (w.getframerate(), w.getsampwidth(), w.getnchannels()) != (
                        params.framerate, params.sampwidth, params.nchannels):
                    raise RuntimeError(f"paramètres audio incohérents dans {os.path.basename(p)}")
                while True:
                    frames = w.readframes(48000)
                    if not frames:
                        break
                    out.writeframes(frames)
            silence = b"\x00" * int(params.framerate * gap_ms / 1000) * params.sampwidth * params.nchannels
            out.writeframes(silence)


def _synth_chapter(tts, title: str, text: str, cfg: dict, book_key: str, part_path: str):
    """Synthétise UN chapitre (annonce du titre + segments multi-voix) → WAV."""
    segs = split_segments(text)
    narration_voice = cfg.get("narration") or ""
    speakers = [""] * len(segs)
    if cfg.get("personnages") or cfg.get("pool"):
        d_idx = [i for i, (k, _) in enumerate(segs) if k == "dialogue"]
        if d_idx:
            names = _attribute_speakers([segs[i][1] for i in d_idx], text, cfg.get("personnages") or {})
            for i, n in zip(d_idx, names):
                speakers[i] = n
    import tempfile
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False, dir=os.path.dirname(part_path)).name
    parts_bytes = []
    announce = tts.synth_wav_bytes(f"{title}.", voice=narration_voice or None)
    if announce:
        parts_bytes.append(announce)
    for (kind, seg_text), speaker in zip(segs, speakers):
        voice = narration_voice if kind == "narration" else (_voice_for(speaker, cfg, book_key) or narration_voice)
        wav = tts.synth_wav_bytes(seg_text, voice=voice or None)
        if wav:
            parts_bytes.append(wav)
    if not parts_bytes:
        raise RuntimeError(f"aucun audio produit pour « {title} »")
    # Écrit chaque bloc en fichier temporaire puis concatène (params vérifiés).
    tmp_files = []
    try:
        for b in parts_bytes:
            f = tempfile.NamedTemporaryFile(suffix=".wav", delete=False, dir=os.path.dirname(part_path))
            f.write(b)
            f.close()
            tmp_files.append(f.name)
        _concat_wavs(tmp_files, tmp, gap_ms=250)
        os.replace(tmp, part_path)
    finally:
        for f in tmp_files:
            try:
                os.remove(f)
            except OSError:
                pass


def _audiobook_run(nextcloud_path, voices="", chapter="", progress=None, checkpoint=None):
    """Cœur de la génération, avec PROGRESSION et CHECKPOINT par chapitre (les fichiers
    « parts » sur disque + le cache TTS rendent la reprise quasi gratuite)."""
    def _p(d=None, t=None, m=None):
        if progress:
            try:
                progress(d, t, m)
            except Exception:
                pass

    def _ck(data):
        if progress and hasattr(progress, "checkpoint"):
            try:
                progress.checkpoint(data)
            except Exception:
                pass

    if not projects.can_write():
        return "Erreur : écriture non autorisée (accès en lecture seule)."
    import tools.document_editor as de
    _p(0, 0, "Ouverture du document…")
    res = de.document_open(nextcloud_path)
    if "📄" not in res:
        return res
    name = de._safe_name(nextcloud_path)
    try:
        doc = de._docx()(de._local_path(name))
        chaps = de._chapters(doc)
        targets = [t for (t, a, b) in chaps]
        if chapter:
            targets = [t for t in targets if t.strip().lower() == chapter.strip().lower()] or targets[:0]
            if not targets:
                return f"Chapitre '{chapter}' introuvable."

        cfg = _voices_config(voices)
        book = os.path.splitext(name)[0]
        parts_dir = os.path.join(_out_dir(), ".parts", book)
        os.makedirs(parts_dir, exist_ok=True)
        tts = _tts()

        done = set((checkpoint or {}).get("done") or [])
        total = len(targets)
        _p(0, total, f"Livre audio : {total} chapitre(s)…"
           + (f" (reprise : {len(done)} déjà faits)" if done else ""))
        part_paths = []
        for i, title in enumerate(targets, 1):
            part = os.path.join(parts_dir, f"{i:03d}.wav")
            part_paths.append(part)
            if title in done and os.path.exists(part):
                continue
            _p(i - 1, total, f"Chapitre « {title} »")
            txt = de.document_read(name, chapter=title)
            body = "\n".join(txt.split("\n")[1:]) if txt.startswith("# ") else txt
            if not body.strip():
                with wave.open(part, "wb") as w:  # chapitre vide → part silencieuse minimale
                    w.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
                    w.writeframes(b"\x00" * 4800)
            else:
                _synth_chapter(tts, title, body, cfg, book, part)
            done.add(title)
            _ck({"done": sorted(done)})

        _p(total, total, "Assemblage du livre audio…")
        suffix = f" - {chapter}" if chapter else ""
        out_path = os.path.join(_out_dir(), f"{book}{suffix}.wav")
        _concat_wavs(part_paths, out_path)
        size_mb = os.path.getsize(out_path) / 1e6
        n_voices = 1 + len((cfg.get("personnages") or {})) + len(cfg.get("pool") or []) \
            + (1 if cfg.get("dialogue") else 0)
        rel = os.path.relpath(out_path, de._dir()) if out_path.startswith(de._dir()) else out_path
        return (f"🎧 Livre audio généré : {os.path.basename(out_path)} ({size_mb:.1f} Mo, "
                f"{total} chapitre(s), {max(1, n_voices)} voix). "
                f"Fichier : workspace/audiobooks/{os.path.basename(out_path)}")
    except Exception as e:
        return f"Erreur lors de la génération du livre audio : {e}"


def document_to_audiobook(nextcloud_path: str, voices: str = "", chapter: str = "") -> str:
    """
    Génère un LIVRE AUDIO (WAV) à partir d'un roman .docx, avec plusieurs voix :
    narration et dialogues sont détectés et peuvent être lus par des voix différentes,
    voire une voix PAR PERSONNAGE. Opération longue : préfère la lancer depuis l'onglet
    Écriture (progression + reprise) ; grâce au cache, relancer après une correction ne
    re-synthétise que ce qui a changé.

    Args:
        nextcloud_path (str): Chemin du .docx (Nextcloud ou upload), ex. "roman/MonRoman.docx".
        voices (str): JSON optionnel des voix, ex. {"narration": "af_heart", "dialogue": "am_adam"}
            ou {"narration": "...", "personnages": {"Alice": "af_nova"}, "pool": ["am_adam"]}.
            Vide = env AUDIOBOOK_VOICES, sinon la voix TTS configurée pour tout.
        chapter (str): Pour ne générer qu'un chapitre (sinon tout le livre).

    Returns:
        str: Confirmation avec le fichier généré (workspace/audiobooks/).
    """
    return _audiobook_run(nextcloud_path, voices=voices, chapter=chapter)
