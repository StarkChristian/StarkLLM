"""The speech engines of live text (docs/design/live-voice.md section 9). An engine gives, for a piece of sound, the
words with their times, and chooses the language once. Phase 1 has one engine, WhisperWindow: the faster-whisper
models already used for dictation (speech_models.py), run in the engine on the processor. Engines that stream by
themselves (whisper.cpp on the graphics card, NVIDIA's model for some languages) come later behind the same two
methods."""
from typing import Dict, List, Optional

from app.services import dictation, dictation_names, speech_models
from app.services.live_dictation import Word

BEAM = 1        # one guess per word: a pass runs every second, and two passes in a row must agree anyway


def live_model(name: str) -> str:
    """The model live text uses when dictation would use `name`. The large one writes slower than people speak on a
    processor, so live text takes "small" when it is here, else "base"."""
    if name != "large":
        return name
    return "small" if speech_models.here("small") else "base"


class WhisperWindow:
    def __init__(self, name: str = "base"):
        self.name = name

    def model(self):
        """Loaded at first use; "base" comes through voice_service like every dictation (tests give their own)."""
        if self.name == "base":
            from app.services.voice_service import voice_service
            return voice_service.model
        return speech_models.get(self.name)

    def words(self, audio, language: Optional[str], prompt: str = "", names: str = "") -> List[Word]:
        segments, _info = self.model().transcribe(
            audio, language=language, beam_size=BEAM, word_timestamps=True, condition_on_previous_text=False,
            initial_prompt=prompt or None, hotwords=names or None, vad_filter=False)
        out: List[Word] = []
        for s in segments:          # a generator: the work happens here
            if dictation.invented(s.text, getattr(s, "no_speech_prob", 0.0), getattr(s, "avg_logprob", 0.0),
                                  getattr(s, "compression_ratio", 1.0)) or (names and dictation_names.echo(s.text, names)):
                continue
            for w in getattr(s, "words", None) or []:
                out.append(Word(w.word, float(w.start), float(w.end), float(getattr(w, "probability", 1.0))))
        return out

    def language(self, audio, languages: List[str], recent: Optional[Dict[str, float]] = None, seconds: float = 0.0) -> Dict:
        return dictation.choose(dictation._probabilities(self.model(), audio), languages, recent, seconds)
