"""Where speech starts and where a turn ends, while the sound comes in (docs/design/live-voice.md, J10).

A live session (live_dictation.py) feeds the sound here in 16 kHz frames of 512 samples (32 ms). A detector says how
likely each frame is speech; TurnTracker turns that into two events for the page:

    {"type": "speech", "state": "start", "at": 1.25}     somebody started to speak (after MIN_SPEECH of speech)
    {"type": "speech", "state": "end",   "at": 4.80}     the turn is over: a pause of END_PAUSE after speech

`at` is seconds from the start of the session. With an `ender` (a model that tells the end of a turn from a pause in
the middle of a sentence, such as smart-turn), a turn may already end after SHORT_PAUSE when the ender is sure; without
one, or when it is not sure, only the longer END_PAUSE ends it (end_pause: per language, turn_text.end_pause). A
turn never ends before SHORT_PAUSE.

Detectors: Silero VAD, the small model that faster-whisper brings with it (assets/silero_vad_v6.onnx, already on every
computer with StarkLLM; nothing is downloaded), run with onnxruntime one frame at a time; and, if that cannot load, the
loudness of the frame against the room's own level. The sound is only read here and never kept or written.
"""
import importlib.util
import logging
import os
from collections import deque
from typing import Callable, Dict, List, Optional

import numpy as np

logger = logging.getLogger(__name__)

RATE = 16000
FRAME = 512                 # samples per decision (what Silero VAD reads at 16 kHz)
CONTEXT = 64                # samples of the frame before that Silero VAD reads too
THRESHOLD = 0.5             # speech above this ...
RELEASE = 0.35              # ... and only below this counts as a pause again
MIN_SPEECH = 0.25           # seconds of speech before "start" (a cough or a click does not count)
SHORT_PAUSE = 0.3           # an ender may end the turn after this pause
# this pause always ends the turn. 1.2 s since 2.10 (owner's choice, 31 Dec 2026): measured on 672 recordings in 14
# languages with a thinking pause of 0.4 to 1.0 s inside the sentence, 0.8 s plus the text check sent 69 % of them
# early (0.56 s after a real end on average); 1.2 s with no text check sends 5 % early, 1.2 s after a real end.
END_PAUSE = 1.2
ENDER_SECONDS = 8.0         # the end of the turn an ender reads


class EnergyDetector:
    """Loudness against the room: the quietest recent level is the room, a frame well above it is speech."""

    def __init__(self, floor: float = 0.003):
        self.room = None
        self.floor = floor

    def __call__(self, frame: np.ndarray) -> float:
        level = float(np.sqrt(np.mean(frame * frame))) if len(frame) else 0.0
        if self.room is None:
            self.room = max(level, self.floor)
        # the room follows quiet frames quickly and loud ones very slowly
        self.room += (level - self.room) * (0.2 if level < self.room else 0.002)
        self.room = max(self.room, self.floor)
        return float(min(1.0, max(0.0, (level / self.room - 2.0) / 4.0)))


class SileroDetector:
    """Silero VAD from faster-whisper's own folder, one frame at a time, its memory (h, c) kept between frames."""

    def __init__(self, path: str):
        from app.core import onnx_quiet
        onnx_quiet.quiet()
        import onnxruntime
        options = onnxruntime.SessionOptions()
        options.inter_op_num_threads = 1
        options.intra_op_num_threads = 1
        options.log_severity_level = 4
        self.session = onnxruntime.InferenceSession(path, providers=["CPUExecutionProvider"], sess_options=options)
        self.h = np.zeros((1, 1, 128), dtype=np.float32)
        self.c = np.zeros((1, 1, 128), dtype=np.float32)
        self.context = np.zeros(CONTEXT, dtype=np.float32)

    def __call__(self, frame: np.ndarray) -> float:
        x = np.concatenate([self.context, frame.astype(np.float32)])[None, :]
        out, self.h, self.c = self.session.run(None, {"input": x, "h": self.h, "c": self.c})
        self.context = frame[-CONTEXT:].astype(np.float32)
        return float(np.ravel(out)[-1])


def silero_path() -> Optional[str]:
    """The Silero VAD file that comes with faster-whisper, found without loading faster-whisper itself."""
    spec = importlib.util.find_spec("faster_whisper")
    if not spec or not spec.origin:
        return None
    assets = os.path.join(os.path.dirname(spec.origin), "assets")
    for name in ("silero_vad_v6.onnx", "silero_vad.onnx"):
        if os.path.isfile(os.path.join(assets, name)):
            return os.path.join(assets, name)
    return None


def make_detector() -> Callable[[np.ndarray], float]:
    path = silero_path()
    if path:
        try:
            return SileroDetector(path)
        except Exception as error:      # an older or damaged file: the loudness still works
            logger.warning("Turn detection: Silero VAD could not load (%s); loudness is used", type(error).__name__)
    return EnergyDetector()


class TurnTracker:
    """detector(frame) -> probability of speech; ender(audio) -> probability that the turn is over (optional)."""

    def __init__(self, detector: Optional[Callable] = None, ender: Optional[Callable] = None,
                 end_pause: float = END_PAUSE):
        self.detector = detector or make_detector()
        self.ender = ender
        self.end_pause = end_pause  # may change once the language is known (live_dictation.LiveSession)
        self._rest = np.zeros(0, dtype=np.float32)
        self._recent = deque(maxlen=int(ENDER_SECONDS * RATE / FRAME))   # the last frames, for the ender only
        self._frames = 0            # frames decided so far
        self._speech = 0            # frames of speech in a row (before "start")
        self._silence = 0           # frames of pause in a row (after "start")
        self._asked = False         # the ender was asked during this pause
        self.speaking = False

    def _at(self, frames: int) -> float:
        return round(frames * FRAME / RATE, 3)

    def feed(self, samples: np.ndarray) -> List[Dict]:
        """Float samples in [-1, 1]. Returns the events these samples led to."""
        audio = np.concatenate([self._rest, samples.astype(np.float32)])
        whole = len(audio) // FRAME * FRAME
        self._rest = audio[whole:]
        events = []
        for start in range(0, whole, FRAME):
            frame = audio[start:start + FRAME]
            if self.ender is not None:
                self._recent.append(frame)
            event = self._decide(self.detector(frame))
            if event:
                events.append(event)
        return events

    def _decide(self, p: float) -> Optional[Dict]:
        self._frames += 1
        frames_for = lambda seconds: max(1, round(seconds * RATE / FRAME))
        if not self.speaking:
            self._speech = self._speech + 1 if p >= THRESHOLD else 0
            if self._speech >= frames_for(MIN_SPEECH):
                self.speaking, self._silence, self._asked = True, 0, False
                return {"type": "speech", "state": "start", "at": self._at(self._frames - self._speech)}
            return None
        if p >= RELEASE:
            self._silence, self._asked = 0, False
            return None
        self._silence += 1
        over = self._silence >= frames_for(max(SHORT_PAUSE, self.end_pause))
        if not over and self.ender is not None and not self._asked and self._silence >= frames_for(SHORT_PAUSE):
            self._asked = True
            try:
                over = self.ender(np.concatenate(self._recent)) >= 0.5
            except Exception as error:
                logger.warning("Turn detection: the end-of-turn model failed (%s)", type(error).__name__)
                self.ender = None
        if over:
            self.speaking, self._speech = False, 0
            return {"type": "speech", "state": "end", "at": self._at(self._frames - self._silence)}
        return None
