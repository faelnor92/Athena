"""Détection de fin de parole (endpointing) — logique PURE, sans audio ni dépendance.

Sépare la DÉCISION (« l'utilisateur a-t-il fini ? / une pause coupe-t-elle un segment ? ») de
la capture matérielle (sounddevice), pour la rendre testable et robuste :

  • Seuil ADAPTATIF : on calibre le bruit ambiant sur les premiers blocs → seuil = max(plancher,
    bruit × marge). Fini le seuil FIXE qui sur-enregistre en pièce bruyante ou coupe une pause
    naturelle dans le silence.
  • Durée MINIMALE de parole avant de pouvoir clôturer (un claquement bref ne termine pas).
  • Frontières de SEGMENT (pauses courtes) pour le STT incrémental « commit-on-pause » : on
    transcrit chaque segment pendant que l'utilisateur continue.

On alimente `feed(rms)` bloc par bloc ; il renvoie une action.
"""

CALIBRATING = "calibrating"   # phase de mesure du bruit ambiant
RECORDING = "recording"       # capture en cours, rien à faire
SEGMENT = "segment"           # une pause COURTE clôt un segment (STT incrémental)
END = "end"                   # fin d'énoncé (silence long après assez de parole)


class EndpointDetector:
    def __init__(self, block_ms: int, silence_ms: int, min_speech_ms: int = 300,
                 floor_rms: float = 0.012, margin: float = 1.8, calibrate_ms: int = 300,
                 segment_pause_ms: int = 0, adaptive: bool = True):
        self.block_ms = max(1, int(block_ms))
        self.silence_blocks = max(1, int(silence_ms / self.block_ms))
        self.min_speech_blocks = max(1, int(min_speech_ms / self.block_ms))
        self.floor = float(floor_rms)
        self.margin = float(margin)
        self.calibrate_blocks = max(0, int(calibrate_ms / self.block_ms)) if adaptive else 0
        # Pause de SEGMENT : plus courte que la fin d'énoncé ; 0 = pas de découpage.
        self.segment_blocks = int(segment_pause_ms / self.block_ms) if segment_pause_ms else 0
        self.threshold = self.floor

        self._calib = []
        self._silent_run = 0
        self._speech_blocks = 0          # total de parole depuis le début
        self._seg_speech_blocks = 0      # parole dans le segment courant
        self._seg_emitted_for_pause = False

    def feed(self, rms: float) -> str:
        # 1) Calibration du bruit ambiant (n'inclut pas les blocs de parole évidente).
        if len(self._calib) < self.calibrate_blocks:
            self._calib.append(rms)
            if len(self._calib) == self.calibrate_blocks:
                ambient = sum(self._calib) / len(self._calib)
                self.threshold = max(self.floor, ambient * self.margin)
            return CALIBRATING

        is_speech = rms >= self.threshold
        if is_speech:
            self._silent_run = 0
            self._speech_blocks += 1
            self._seg_speech_blocks += 1
            self._seg_emitted_for_pause = False
            return RECORDING

        # Silence.
        self._silent_run += 1

        # 2) Fin d'énoncé : silence long ET on a eu assez de parole.
        if self._silent_run >= self.silence_blocks and self._speech_blocks >= self.min_speech_blocks:
            return END

        # 3) Frontière de segment : pause COURTE, un segment non vide, une seule fois par pause.
        if (self.segment_blocks and not self._seg_emitted_for_pause
                and self._silent_run >= self.segment_blocks
                and self._seg_speech_blocks >= self.min_speech_blocks):
            self._seg_emitted_for_pause = True
            self._seg_speech_blocks = 0
            return SEGMENT

        return RECORDING

    @property
    def calibrating(self) -> bool:
        return len(self._calib) < self.calibrate_blocks
