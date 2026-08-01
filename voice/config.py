"""Configuration du pipeline vocal (pilotée par variables d'environnement)."""
import os


def voice_config() -> dict:
    return {
        # Serveur Athena à interroger (réutilise l'API de streaming + sessions/permissions).
        "server_url": os.getenv("VOICE_SERVER_URL", "http://127.0.0.1:8000").rstrip("/"),
        "client_id": os.getenv("VOICE_CLIENT_ID", "voice"),
        "auth_token": os.getenv("VOICE_AUTH_TOKEN", ""),  # si ADMIN_PASSWORD activé

        # Capture audio
        "sample_rate": int(os.getenv("VOICE_SAMPLE_RATE", "16000")),
        "block_ms": int(os.getenv("VOICE_BLOCK_MS", "30")),
        "silence_rms": float(os.getenv("VOICE_SILENCE_RMS", "0.012")),  # plancher (seuil mini)
        "silence_ms": int(os.getenv("VOICE_SILENCE_MS", "500")),
        "max_record_s": float(os.getenv("VOICE_MAX_RECORD_S", "15")),
        # Endpointing ADAPTATIF : calibre le bruit ambiant → seuil = max(plancher, bruit×marge).
        "vad_adaptive": os.getenv("VOICE_VAD_ADAPTIVE", "true").lower() in ("true", "1", "yes"),
        "vad_calibrate_ms": int(os.getenv("VOICE_VAD_CALIBRATE_MS", "300")),
        "vad_margin": float(os.getenv("VOICE_VAD_MARGIN", "1.8")),
        "min_speech_ms": int(os.getenv("VOICE_MIN_SPEECH_MS", "300")),

        # STT (faster-whisper)
        "stt_model": os.getenv("VOICE_STT_MODEL", "base"),
        "stt_device": os.getenv("VOICE_STT_DEVICE", "cpu"),
        "stt_compute": os.getenv("VOICE_STT_COMPUTE", "int8"),
        "stt_language": os.getenv("VOICE_STT_LANGUAGE", "fr"),
        "stt_beam": int(os.getenv("VOICE_STT_BEAM", "1")),  # 1 = greedy (rapide) ; 5 = qualité
        # STT INCRÉMENTAL « commit-on-pause » : transcrit chaque segment (pause courte) en
        # tâche de fond → à la fin, seul le dernier court segment reste à transcrire.
        "incremental_stt": os.getenv("VOICE_INCREMENTAL_STT", "false").lower() in ("true", "1", "yes"),
        "segment_pause_ms": int(os.getenv("VOICE_SEGMENT_PAUSE_MS", "350")),

        # TTS : "http" (Kokoro/OpenAI), "piper" (local), ou "pyttsx3" (repli système)
        "tts_engine": os.getenv("VOICE_TTS_ENGINE", "http"),
        "piper_model": os.getenv("VOICE_PIPER_MODEL", ""),   # chemin .onnx
        "piper_bin": os.getenv("VOICE_PIPER_BIN", "piper"),

        # Wake word : "stt" (DÉFAUT — mot custom ex. « athena » détecté par transcription,
        # aucun modèle requis), "openwakeword" (efficace mais mots PRÉ-ENTRAÎNÉS uniquement,
        # pas « athena »), "porcupine", ou "none" (push-to-talk Entrée).
        "wake_engine": os.getenv("VOICE_WAKE_ENGINE", "stt"),
        "wake_word": os.getenv("VOICE_WAKE_WORD", "athena"),
        "porcupine_key": os.getenv("VOICE_PORCUPINE_KEY", ""),
        "wake_threshold": float(os.getenv("VOICE_WAKE_THRESHOLD", "0.5")),  # openWakeWord

        # Barge-in (couper Athena quand l'utilisateur reprend la parole) :
        #   "wake" (DÉFAUT, sûr) = re-dire le mot d'activation ;
        #   "vad"  = dès que l'utilisateur parle (énergie soutenue) — plus naturel mais
        #            sensible à l'ÉCHO du TTS capté par le micro (à réserver au casque/AEC) ;
        #   "off"  = pas d'interruption.
        "barge_in": os.getenv("VOICE_BARGE_IN", "wake").strip().lower(),
        "barge_in_rms": float(os.getenv("VOICE_BARGE_IN_RMS", "0.05")),
        "barge_in_ms": int(os.getenv("VOICE_BARGE_IN_MS", "300")),
    }
