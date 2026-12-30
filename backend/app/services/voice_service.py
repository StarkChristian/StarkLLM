import os
import re
import logging
from app.core import onnx_quiet
from app.services import piper_worker
import subprocess
import sys
import time
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Voice model registry
# Maps a voice identifier (sent by the frontend) → ONNX model path. The built-in voices sit next to this code
# (backend/app/); they are found from here, not from the working directory: the engine without Docker runs in the
# user's StarkLLM folder, the container in /app.
# ---------------------------------------------------------------------------
_APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VOICE_MODELS = {
    "en_US-mike-medium":     os.path.join(_APP_DIR, "en_US-mike-medium.onnx"),
    "de_DE-thorsten-medium": os.path.join(_APP_DIR, "de_DE-thorsten-medium.onnx"),
}
DEFAULT_VOICE = "en_US-mike-medium"
# voices of older versions that a saved request may still name, and the built-in voice that speaks instead
RENAMED_VOICES = {"en_US-lessac-medium": "en_US-mike-medium"}
# More voices: put a Piper voice (<name>.onnx and <name>.onnx.json, named like "fr_FR-siwis-medium") into the folder
# STARKLLM_VOICES_DIR; it is offered for texts in its language (docs/adding-a-language.md).
VOICES_DIR = os.getenv("STARKLLM_VOICES_DIR", "")


def packages_dir() -> str:
    """Where the voices the user fetched live (services/voice_packages.py): in the data folder, so an update keeps them."""
    return os.path.abspath(os.path.join("data", "models", "voices"))


def came_with_the_setup(voice: str) -> bool:
    return os.path.isfile(VOICE_MODELS.get(voice, ""))


class NoVoice(LookupError):
    """There is no voice for the language of the text. A voice of another language would only spell out letters."""


def _voice_language(voice_id: str) -> str:
    """"fr_FR-siwis-medium" -> "fr"."""
    return voice_id.split("_", 1)[0].lower()


def voice_models() -> dict:
    """Voice id -> model path: the built-in voices, the ones found in VOICES_DIR and the fetched packages."""
    models = {vid: path for vid, path in VOICE_MODELS.items() if os.path.exists(path)}
    for folder in (VOICES_DIR, packages_dir()):
        if not folder or not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder)):
            stem = name[:-5] if name.endswith(".onnx") else None
            if stem and re.fullmatch(r"[a-z]{2,3}_[A-Z]{2}-[\w]+-\w+", stem) and os.path.exists(os.path.join(folder, name + ".json")):
                models.setdefault(stem, os.path.join(folder, name))
    return models


def available_voices() -> list:
    """[{"id", "language"}] of the voices whose files are here, the default voice first."""
    found = [{"id": vid, "language": _voice_language(vid)} for vid in voice_models()]
    return sorted(found, key=lambda v: (v["id"] != DEFAULT_VOICE, v["id"]))


def voice_for_language(language: str) -> Optional[str]:
    """The voice for a language code ("de", "fr-FR"), or None: never a voice of another language."""
    code = (language or "").lower().split("-")[0].split("_")[0]
    return next((v["id"] for v in available_voices() if v["language"] == code), None)


# the languages language_detect.py can name, for a request that names neither a voice nor a language
_CODES = {"German": "de", "English": "en", "Turkish": "tr", "French": "fr", "Spanish": "es", "Italian": "it", "Dutch": "nl",
          "Polish": "pl", "Portuguese": "pt", "Russian": "ru", "Persian": "fa", "Arabic": "ar", "Urdu": "ur", "Chinese": "zh",
          "Japanese": "ja", "Korean": "ko", "Hebrew": "he", "Greek": "el", "Thai": "th", "Hindi": "hi", "Ukrainian": "uk"}


def voice_for_text(text: str) -> Optional[str]:
    """The voice for the language the text is written in; the default voice only when the text does not show one."""
    from app.services.language_detect import language_of
    code = _CODES.get(language_of(text[:4000]) or "")
    return voice_for_language(code) if code else DEFAULT_VOICE


def piper_command() -> list:
    """Piper through the Python that runs the engine. The `piper` program of the Docker image is the same module, but
    the engine without Docker has no Scripts folder and its Python is not on PATH."""
    return [sys.executable, "-c", onnx_quiet.RUN_QUIET, "piper_tts"]


def speak_command(model_path: str) -> list:
    """Piper for this voice. Chinese is read through speak_chinese.py, which knows how the characters are spoken; the
    Persian voice is another kind of model with a program of its own (speak_persian.py). Both take Piper's arguments."""
    name = os.path.basename(model_path)
    own = "speak_chinese.py" if _voice_language(name) == "zh" else "speak_persian.py" if name.endswith("-tinyava.onnx") else ""
    return piper_command()[:-1] + [os.path.join(os.path.dirname(os.path.abspath(__file__)), own)] if own else piper_command()


def worker_command(model_path: str, voice: str) -> Optional[list]:
    """speak_worker.py for this voice, kept running between parts (piper_worker.py); None for the Persian voice, which
    has a program of its own (speak_persian.py) and is spoken as before."""
    name = os.path.basename(model_path)
    if name.endswith("-tinyava.onnx"):
        return None
    here = os.path.dirname(os.path.abspath(__file__))
    return (piper_command()[:-1] + [os.path.join(here, "speak_worker.py"), "--model", model_path, *VOICE_SETTINGS.get(voice, [])]
            + (["--chinese"] if _voice_language(name) == "zh" else []))


# how evenly a voice speaks, where the maker's own setting is worse to understand (docs/reading-aloud.md, "Measuring")
VOICE_SETTINGS = {"tr_TR-antalia-medium": ["--noise-scale", "0.5", "--noise-w-scale", "0.333"]}
MAX_DICTATION_HOURS = 2
MAX_SPOKEN, SPEAK_SECONDS = 200_000, 1800     # characters read aloud at once (about three hours), and how long that may take

class VoiceService:
    def __init__(self):
        self._model = None     # a model given from outside (tests); else the one of speech_models
        # how the last part was spoken (tools/measure_first_sound.py): path "worker" or "process", the times in ms
        self.last_timing: dict = {}

    @property
    def model(self):
        """The speech model "base", loaded at its first use (speech_models.py): the engine must start even when the
        model cannot be fetched (offline) or its libraries cannot load."""
        if self._model is not None:
            return self._model
        from app.services import speech_models
        return speech_models.get("base")

    def transcribe(self, audio_path: str, language: Optional[str] = None) -> str:
        """Speech to text. The language is found by the model itself (the "base" model knows about 100 languages);
        a code like "de" (a hint from the user) makes short recordings safer."""
        code = (language or "").lower().split("-")[0] or None
        from app.services import recordings
        recordings.check_length(audio_path, MAX_DICTATION_HOURS * 3600, f"The recording is longer than {MAX_DICTATION_HOURS} hours.")
        segments, info = self.model.transcribe(audio_path, beam_size=5, language=code)
        text = " ".join([segment.text for segment in segments])
        return text.strip()

    def _model_for(self, voice: Optional[str], text: str):
        models = voice_models()
        voice = voice or voice_for_text(text)
        if voice not in models:  # a voice of the user's own folder with that name stays
            voice = RENAMED_VOICES.get(voice, voice)
        model_path = models.get(voice)
        if model_path is None:
            raise NoVoice("There is no voice for this language on this computer.")
        return voice, model_path

    def prepare_voice(self, voice: Optional[str]) -> bool:
        """Loads the voice in a worker before the first part is asked for (Talk mode opens). False when nothing was
        started: no such voice, workers off, or a voice spoken by a program of its own."""
        if not voice:
            return False
        try:
            voice, model_path = self._model_for(voice, "")
        except NoVoice:
            return False
        command = worker_command(model_path, voice) if piper_worker.enabled() else None
        return bool(command) and piper_worker.POOL.warm(command)

    def synthesize(self, text: str, output_path: str, voice: Optional[str] = None) -> None:
        """
        Synthesise speech using Piper TTS.

        :param text:        The text to speak.
        :param output_path: Absolute path for the output .wav file.
        :param voice:       The id of an installed voice; without it, the voice for the language of the text.
        """
        voice, model_path = self._model_for(voice, text)
        logger.info(f"TTS: voice={voice}, model={model_path}")

        # Pass text via stdin to avoid shell escaping issues (apostrophes, etc.)
        cmd = speak_command(model_path) + [
            "--model", model_path,
            "--output_file", output_path,
            *VOICE_SETTINGS.get(voice, []),
        ]
        started = time.perf_counter()
        timing: dict = {}
        command = worker_command(model_path, voice) if piper_worker.enabled() else None
        if not (command and piper_worker.POOL.speak(command, text[:MAX_SPOKEN], output_path, SPEAK_SECONDS, timing)):
            timing = {"path": "process"}
            subprocess.run(cmd, input=text[:MAX_SPOKEN].encode("utf-8"), check=True, timeout=SPEAK_SECONDS)
        timing.update(voice=voice, total_ms=round((time.perf_counter() - started) * 1000))
        self.last_timing = timing
        logger.debug("TTS timing: %s", timing)


# EU AI Act, Art. 50(2): synthetic audio is marked as AI-generated in a machine-readable way. A WAV file carries
# the mark in a RIFF LIST/INFO chunk, which players ignore and tools (exiftool, ffprobe) show.
AI_MARK = "AI-generated speech: StarkLLM text-to-speech (Piper), made on this computer"


def mark_ai_generated(path: str) -> None:
    def sub(tag: bytes, text: str) -> bytes:
        data = text.encode("utf-8") + b"\0"
        if len(data) % 2:
            data += b"\0"
        return tag + len(data).to_bytes(4, "little") + data

    with open(path, "rb") as f:
        wav = f.read()
    if len(wav) < 12 or wav[:4] != b"RIFF" or wav[8:12] != b"WAVE":
        raise ValueError("not a WAV file")
    info = b"INFO" + sub(b"ISFT", "StarkLLM") + sub(b"ICMT", AI_MARK)
    chunk = b"LIST" + len(info).to_bytes(4, "little") + info
    body = wav[12:] + chunk
    with open(path, "wb") as f:
        f.write(b"RIFF" + (len(body) + 4).to_bytes(4, "little") + b"WAVE" + body)


voice_service = VoiceService()


def _self_test() -> int:
    """`python -m app.services.voice_service`: speaks a German and an English sentence with Piper and reads them back with
    Whisper. CI runs it from the engine package for Windows (no Docker), started in another folder than the code."""
    import tempfile

    from app.services import voice_packages
    for language in ("de", "en"):      # a setup without voices (packaging/bundled_voices.py): fetched as by a user
        if voice_for_language(language) is None:
            print("fetching the voice for", language)
            voice_packages.download(language)
    print("voices:", ", ".join(v["id"] for v in available_voices()))
    failed = 0
    for language, sentence, expected in (
        ("de", "Guten Tag, hier spricht StarkLLM.", ("guten", "tag", "hier", "spricht")),
        ("en", "Good morning, the letter is on the table.", ("good", "morning", "letter", "table")),
    ):
        with tempfile.TemporaryDirectory() as tmp:
            wav = os.path.join(tmp, "sample.wav")
            voice_service.synthesize(sentence, wav, voice_for_language(language))
            mark_ai_generated(wav)
            print("speech:", voice_for_language(language), os.path.getsize(wav), "bytes")
            heard = voice_service.transcribe(wav, language)
        print("heard:", heard)
        # the small Whisper model mishears a word now and then ("Udentag hier spricht ..."): most words must come back
        failed += sum(w in heard.lower() for w in expected) < 3
    return 1 if failed else 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    raise SystemExit(_self_test())
