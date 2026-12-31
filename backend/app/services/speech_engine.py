"""Which engine writes a dictation down (2.11, docs/tinyasr.md): TinyASR when the pack of the language is here, whisper
otherwise, and whisper for English or German in a noisy room when a model that is better there is already here.

* `pick(choice, languages, fixed)`: "tinyasr" while the user has not chosen a whisper model ("auto"), the library
  loads and a pack for one of the languages is here; otherwise the whisper model speech_models.pick gives. With a pack
  here, whisper "base" is therefore never fetched for these languages (owner, 31 Dec 2026).
* `listen(...)`: like dictation.listen, one language per recording. The language: given, the only one, or tinylid
  among the user's languages. When it has no pack, NoPack: the caller uses whisper as before.
* The noise fallback (measured, J-tinyasr run 4): the room is read before the speech starts (the microphone opens
  first). Below FALLBACK_DB of speech above the room, English is written by whisper large-v3-turbo or small, German by
  large-v3-turbo only (small and base were worse than TinyASR there), and only when that model is already here:
  nothing is fetched for it. Other languages stay with TinyASR (it was as good or better in noise).
"""
import logging
import math
from typing import Callable, Dict, List, Optional, Tuple

from app.services import dictation, dictation_names, speech_models, speech_packs, tinyasr

logger = logging.getLogger(__name__)

ENGINE = "tinyasr"
RATE = dictation.RATE
FALLBACK_DB = 15.0          # speech above the room in dB below which the room counts as noisy
MIN_ROOM = 0.1              # seconds of room before the first speech part (which starts PAD before the speech)
PAD = 0.4                   # the speech finder's margin around speech (faster-whisper's speech_pad_ms)
FALLBACK_MODELS: Dict[str, Tuple[str, ...]] = {"en": ("large", "small"), "de": ("large",)}   # most exact first
SURE = 0.6                  # tinylid below this: the language counts as uncertain


class NoPack(RuntimeError):
    """TinyASR cannot write this recording (no pack for its language, or the library failed): use whisper."""


def engine_for(choice: str, languages: List[str], fixed: Optional[str] = None) -> Optional[str]:
    if choice != "auto" or not tinyasr.available():
        return None
    wanted = [fixed] if fixed else list(languages)
    return ENGINE if any(speech_packs.pack_for(code) for code in wanted) else None


def pick(choice: str, languages: List[str], fixed: Optional[str] = None) -> str:
    return engine_for(choice, languages, fixed) or speech_models.pick(choice, languages)


def offer(language: Optional[str]) -> Optional[Dict]:
    """The pack worth fetching for a recording whisper wrote in this language, with its size; None when the library is
    not here or the pack is (the app asks, nothing is fetched by itself)."""
    if not language or not tinyasr.available():
        return None
    pack = speech_packs.offered_for(language)
    return {"pack": pack, "size": speech_packs.size_of(pack)} if pack else None


# ------------------------------------------------------------------------------------------------ the room

def _power(samples) -> float:
    import numpy as np
    return float(np.mean(np.square(samples, dtype=np.float64))) if len(samples) else 0.0


def room_db(audio, parts: List[Tuple[int, int]]) -> Optional[float]:
    """dB of the speech above the room heard before it, or None when there is too little room before the speech."""
    import numpy as np
    if not parts or parts[0][0] < MIN_ROOM * RATE:
        return None
    room = _power(audio[: parts[0][0]])
    pad = int(PAD * RATE)
    inner = [(a + pad, b - pad) if b - a > 3 * pad else (a, b) for a, b in parts]
    speech = _power(np.concatenate([audio[a:b] for a, b in inner]))
    if room <= 0 or speech <= 0:
        return None
    return round(10 * math.log10(speech / room), 1)


def fallback_model(language: str, db: Optional[float]) -> Optional[str]:
    """The whisper model that writes this language better in this room, if it is here; else None (TinyASR)."""
    if db is None or db >= FALLBACK_DB:
        return None
    for name in FALLBACK_MODELS.get(language, ()):
        if speech_models.whisper_name(name) and speech_models.here(name):
            return name
    return None


# ------------------------------------------------------------------------------------------------ listening

def _language(audio, parts, languages: List[str], recent: Optional[Dict[str, float]], fixed: Optional[str]):
    """(language, uncertain)."""
    if fixed:
        return fixed, False
    if len(languages) == 1:
        return languages[0], False
    found = tinyasr.language_of(dictation._without_silence(audio, parts), languages)
    if found is None:
        used = recent or {}
        return max(languages, key=lambda c: used.get(c, 0.0)), True
    return found[0], found[1] < SURE


def listen(data: bytes, languages: List[str], recent: Optional[Dict[str, float]] = None, fixed: Optional[str] = None,
           names: str = "", tell: Optional[Callable] = None, speech: Optional[Callable] = None,
           decode: Optional[Callable] = None, whisper: Optional[Callable] = None) -> Dict:
    """A recording -> the fields of dictation.listen, plus "engine" (tinyasr or the whisper model) and "noise_db".
    whisper(name): the model (tests give their own). Raises NoPack when TinyASR cannot write it."""
    audio = (decode or dictation._decode)(data)
    seconds = len(audio) / RATE
    parts = (speech or dictation._speech)(audio)
    if sum(b - a for a, b in parts) / RATE < dictation.MIN_SPEECH:
        return {**dictation._empty("no_speech", seconds), "engine": ENGINE, "noise_db": None}
    if tell:
        tell("loading", 0.0, seconds)
    try:
        language, uncertain = _language(audio, parts, languages, recent, fixed)
    except tinyasr.TinyAsrError as e:
        raise NoPack(str(e))
    if not speech_packs.pack_for(language):
        raise NoPack(f"no pack for {language}")
    db = room_db(audio, parts)
    backup = fallback_model(language, db)
    spoken = dictation._without_silence(audio, parts)
    if tell:
        tell("writing", 0.0, seconds)
    if backup:
        model = (whisper or speech_models.get)(backup)
        text, engine = dictation._write(model, spoken, language, names), backup
    else:
        try:
            text, engine = dictation_names.own_name(tinyasr.write(spoken, language)), ENGINE
        except tinyasr.TinyAsrError as e:
            raise NoPack(str(e))
    if not text:
        return {**dictation._empty("unclear", seconds), "engine": engine, "noise_db": db}
    return {"text": text, "empty": False, "reason": None, "language": language, "uncertain": uncertain,
            "alternatives": [c for c in languages if c != language], "outside": False, "parts": [],
            "seconds": round(seconds, 1), "engine": engine, "noise_db": db,
            "credits": speech_packs.CREDITS if engine == ENGINE else None}


def prepare(languages: List[str]) -> str:
    """The microphone button was pressed: the pack of the first language that has one is loaded in the background."""
    import threading
    pack = next((speech_packs.pack_for(c) for c in languages if speech_packs.pack_for(c)), None)
    if not pack:
        return "idle"

    def work():
        try:
            tinyasr.pack_handle(pack)
        except Exception as e:
            logger.info("TinyASR: pack %s not loaded ahead (%s)", pack, type(e).__name__)
    threading.Thread(target=work, name=f"tinyasr-{pack}", daemon=True).start()
    return "loading"
