"""Live voice: the speech engines behind one interface (docs/design/live-voice.md, section 2.1).

Talk mode is a chain today: speech to text, the chat model, text to speech. A full-duplex speech-to-speech model may
replace the whole chain one day, so the page asks the engine what it would use (`capabilities`, `GET /voice/engines`)
instead of knowing the engines itself, and every engine is one entry of ENGINES behind a small interface.

Nothing here downloads or loads a model. An engine that is not shipped is only used once the user fetched it, after a
yes (services/speech_models.py, services/voice_packages.py); Vosk and nemotron are listed with what they will be for,
and are not available until their adapters arrive.
"""
import logging
import os
from dataclasses import dataclass, field
from typing import Callable, Dict, FrozenSet, List, Optional, Protocol

logger = logging.getLogger(__name__)

# the languages of the app (frontend/src/i18n)
APP_LANGUAGES = ("en", "de", "fa", "ar", "tr", "zh", "ja", "es", "fr", "it", "pt")
CONVERSATION = "chain"      # "duplex" once a speech-to-speech model can take over the three steps


@dataclass
class Heard:
    """What a speech-to-text engine wrote down."""
    text: str
    language: str = ""
    empty: bool = False
    reason: str = ""                # "no_speech", "unclear" when empty
    extra: Dict = field(default_factory=dict)       # what the engine knows beyond that (dictation: alternatives, parts)


class SpeechToText(Protocol):
    id: str

    def transcribe(self, audio: bytes, languages: List[str], language: Optional[str] = None, names: str = "") -> Heard:
        ...


class TextToSpeech(Protocol):
    id: str

    def synthesize(self, text: str, language: str, voice: Optional[str] = None) -> bytes:
        """A WAV file, marked as AI-generated speech."""
        ...


@dataclass(frozen=True)
class Engine:
    id: str
    kind: str                           # "stt" or "tts"
    languages: Optional[FrozenSet[str]]  # None: every language the app has
    licence: str
    streaming: bool                     # gives text while the audio still arrives
    shipped: bool                       # comes with the setup (models may still be fetched once, after a yes)
    ready: bool = True                  # its adapter exists in this version
    note: str = ""

    def speaks(self, language: str) -> bool:
        return self.languages is None or language in self.languages


ENGINES: Dict[str, Engine] = {e.id: e for e in (
    Engine("whisper", "stt", None, "MIT", streaming=False, shipped=True,
           note="faster-whisper on the processor; base, small, large (services/speech_models.py)"),
    Engine("nemotron", "stt", frozenset({"en", "de", "ar", "tr", "zh"}), "OpenMDW-1.1 (to be read in full before use)",
           streaming=True, shipped=False, ready=False, note="never for Persian"),
    Engine("vosk", "stt", frozenset({"en", "de", "fa", "ar", "tr", "zh", "ja", "es", "fr", "it", "pt"}), "Apache-2.0",
           streaming=True, shipped=False, ready=False, note="for a PC without a graphics card; a Whisper pass at the end"),
    Engine("piper", "tts", frozenset({"en", "de", "es", "fr", "it", "zh", "ar", "tr", "fa"}), "MIT (each voice: its own)",
           streaming=False, shipped=True, note="one voice per language (services/voice_packages.py)"),
    Engine("system", "tts", None, "the computer's own", streaming=False, shipped=True,
           note="the voice of the computer, played by the page; not every computer has one for every language"),
)}

# speech-to-text engines the user fetched (filled by their adapters when they arrive); tests set it
_present: Dict[str, Callable[[], bool]] = {}


def present(engine_id: str) -> bool:
    """Whether an engine that is not shipped is on this PC and may be used. Never downloads."""
    engine = ENGINES.get(engine_id)
    if engine is None or not engine.ready:
        return False
    if engine.shipped:
        return True
    check = _present.get(engine_id)
    try:
        return bool(check and check())
    except Exception:
        logger.warning("could not check the speech engine %s", engine_id, exc_info=True)
        return False


# ------------------------------------------------------------------------------------------------ this PC

GB = 1024 ** 3
# speech end -> first sound of the answer, in seconds: what Talk mode aims at on each kind of PC (plan, section 7)
TARGET_SECONDS = {"gpu": 2.5, "strong": 5.0, "weak": 9.0, "mac": 3.5}


def pc_class(hw: Optional[dict], cores: Optional[int] = None) -> str:
    """"gpu" (a graphics card with 6 GB or more), "mac" (Apple chip), "strong" (8 threads and 15 GB, what a PC sold
    with 16 GB reports), else "weak"."""
    from app.services import model_fit
    hw = hw or {}
    cores = cores if cores is not None else (os.cpu_count() or 1)
    if model_fit.unified_graphics(hw):
        return "mac"
    card = model_fit.graphics_card(hw)
    if card and (card.get("vram_total") or 0) >= 6 * GB:
        return "gpu"
    ram = hw.get("ram_total") or 0
    return "strong" if cores >= 8 and ram >= 15 * GB else "weak"


# ------------------------------------------------------------------------------------------------ choosing

def pick_stt(language: str, pc: str, choice: str = "auto", languages: Optional[List[str]] = None) -> Dict:
    """The speech-to-text engine for a language on this kind of PC: {"engine", "model", "streaming", "poor"}.
    Rules in the plan, section 4.1: the user's choice of Whisper model stays; nemotron for its languages once fetched
    (never Persian); Vosk on a weak PC once fetched; else Whisper as the dictation chooses it."""
    from app.services import speech_models
    wanted = languages or [language]
    if choice == "auto" and language != "fa" and ENGINES["nemotron"].speaks(language) and present("nemotron"):
        return {"engine": "nemotron", "model": "nemotron", "streaming": True, "poor": None}
    if choice == "auto" and pc == "weak" and present("vosk"):
        return {"engine": "vosk", "model": f"vosk-{language}", "streaming": True, "poor": None}
    name = speech_models.pick(choice, wanted)
    return {"engine": "whisper", "model": name, "streaming": False, "poor": speech_models.poor(name, [language])}


def pick_tts(language: str) -> Dict:
    """The voice for answers in this language: {"engine": "piper", "voice"} when StarkLLM has one here; else
    {"engine": "system"} (the page uses the computer's voice if it has one, else shows the text only), with the
    package that could be fetched ("offer": {"language", "size"}) when there is one."""
    from app.services import voice_packages, voice_service
    voice = voice_service.voice_for_language(language)
    if voice:
        return {"engine": "piper", "voice": voice, "offer": None}
    offer = next(({"language": p["language"], "size": p["size"]} for p in voice_packages.overview()
                  if p["language"] == language and not p["installed"]), None)
    return {"engine": "system", "voice": None, "offer": offer}


def capabilities(languages: List[str], hw: Optional[dict], choice: str = "auto", cores: Optional[int] = None) -> Dict:
    """What Talk mode would use for each of the user's languages on this PC. The page shows it and never guesses."""
    pc = pc_class(hw, cores)
    wanted = [c for c in languages if c in APP_LANGUAGES] or ["en"]
    return {
        "conversation": CONVERSATION,
        "pc": pc,
        "target_seconds": TARGET_SECONDS[pc],
        "languages": [{"language": c, "stt": pick_stt(c, pc, choice, wanted), "tts": pick_tts(c)} for c in wanted],
        "engines": [{"id": e.id, "kind": e.kind, "licence": e.licence, "streaming": e.streaming, "here": present(e.id),
                     "languages": sorted(e.languages) if e.languages is not None else list(APP_LANGUAGES)}
                    for e in ENGINES.values() if e.ready],
    }


# ------------------------------------------------------------------------------------------------ the engines of 2.10

class WhisperEngine:
    """Speech to text with the dictation of 2.9: the language among the user's languages, the filters, the names."""
    id = "whisper"

    def __init__(self, model_name: str = "base", model=None):
        self.model_name = model_name
        self._model = model         # tests

    def _load(self):
        if self._model is not None:
            return self._model
        from app.services import speech_models
        from app.services.voice_service import voice_service
        return voice_service.model if self.model_name == "base" else speech_models.get(self.model_name)

    def transcribe(self, audio: bytes, languages: List[str], language: Optional[str] = None, names: str = "") -> Heard:
        from app.services import dictation
        result = dictation.listen(audio, languages, fixed=language, model=self._load, names=names)
        extra = {k: v for k, v in result.items() if k not in ("text", "language", "empty", "reason")}
        return Heard(text=result.get("text", ""), language=result.get("language") or "", empty=bool(result.get("empty")),
                     reason=result.get("reason") or "", extra=extra)


class PiperEngine:
    """Text to speech with the voice for the language (services/voice_service.py), marked as AI-generated."""
    id = "piper"

    def synthesize(self, text: str, language: str, voice: Optional[str] = None) -> bytes:
        import tempfile
        from app.services import vault, voice_service
        voice = voice or voice_service.voice_for_language(language)
        if not voice:
            raise voice_service.NoVoice("There is no voice for this language on this PC.")
        fd, path = tempfile.mkstemp(suffix=".wav", dir=vault.temp_dir())
        os.close(fd)
        try:
            voice_service.voice_service.synthesize(text, path, voice)
            voice_service.mark_ai_generated(path)
            with open(path, "rb") as f:
                return f.read()
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass
