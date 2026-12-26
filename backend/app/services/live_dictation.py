"""Live text while speaking (docs/design/live-voice.md section 9). One session keeps the last seconds of sound in
memory, decodes the part that is not written down yet about once a second, and writes a word down for good
("committed") when two passes in a row agree on it or when the speaker pauses. Committed words never change: only the
user may change them later. The rest is "partial" and may still change. The language is chosen once, on the first two
seconds of speech, and then stays. The sound is kept in memory only and let go when the session ends.

The engine (live_engines.py) gives words with their times; everything here is plain logic and tested with scripted
passes (tests/test_live_dictation.py)."""
import re
import threading
import unicodedata
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional

import numpy as np

from app.services import dictation, dictation_names, turn_text

RATE = dictation.RATE
TICK_SECONDS = 1.0          # how often the part not written down yet is decoded
WINDOW_SECONDS = 30.0       # the most sound kept (what the speech model reads at once)
TRIM_SECONDS = 15.0         # above this, the sound before the last committed sentence is let go
LAG_SECONDS = 3.0           # sound waiting longer than this: the page hears "lagging" and the partial text is skipped
LANGUAGE_SECONDS = 2.0      # speech heard before the language is chosen
PROMPT_CHARS = 200          # the end of the committed text the model reads before the next pass
MAX_SECONDS = 15 * 60       # one session at most this long
MAX_SILENCE_KEPT = 1.0      # seconds of sound kept while nobody speaks
SENTENCE_END = ".!?\u2026\u3002\uff01\uff1f\u061f"


@dataclass
class Word:
    w: str          # as the model wrote it, with its leading space (none in Chinese and Japanese)
    t0: float       # seconds since the session began
    t1: float
    p: float = 1.0


def _plain(word: str) -> str:
    text = unicodedata.normalize("NFKC", word or "").casefold()
    plain = re.sub(r"[^\w]", "", text)
    return plain or text.strip()


def same(a: str, b: str) -> bool:
    """The same word in two passes; case and punctuation do not count ("Hello," == "hello")."""
    return _plain(a) == _plain(b)


class Agreement:
    """LocalAgreement-2 (as in whisper_streaming): a word is committed when two passes in a row begin with it."""

    def __init__(self):
        self.until = 0.0                  # end of the last committed word
        self.recent: List[Word] = []      # the last committed words (a pass may repeat them at its start)
        self.previous: List[Word] = []    # the last pass after the committed words: the partial text

    def _new_part(self, words: List[Word]) -> List[Word]:
        new = [w for w in words if w.t0 > self.until - 0.1]
        if new and abs(new[0].t0 - self.until) < 1.0:
            for n in range(min(len(self.recent), len(new), 5), 0, -1):
                if all(same(a.w, b.w) for a, b in zip(self.recent[-n:], new[:n])):
                    return new[n:]
        return new

    def _took(self, words: List[Word]) -> List[Word]:
        if words:
            self.until = words[-1].t1
            self.recent = (self.recent + words)[-5:]
        return words

    def offer(self, words: List[Word]) -> List[Word]:
        """One pass (session times). Returns the words committed now."""
        new = self._new_part(words)
        agreed: List[Word] = []
        while new and self.previous and same(new[0].w, self.previous[0].w):
            agreed.append(new.pop(0))
            self.previous.pop(0)
        self.previous = new
        return self._took(agreed)

    def take_all(self) -> List[Word]:
        """A pause or the end: the partial words are committed as they are."""
        words, self.previous = self.previous, []
        return self._took(words)


class LiveSession:
    """engine: words(audio, language, prompt, names) -> [Word] (times from the start of `audio`) and
    language(audio, languages, recent, seconds) -> dictation.choose's answer. speech: where somebody speaks
    (dictation._speech, for tests a function)."""

    def __init__(self, engine, languages: List[str], recent: Optional[Dict[str, float]] = None,
                 fixed: Optional[str] = None, names: str = "", speech: Optional[Callable] = None,
                 turns=None):
        self.engine = engine
        self.languages = list(languages)
        self.recent = recent
        self.names = names
        self.language = fixed or (self.languages[0] if len(self.languages) == 1 else None)
        self.agreement = Agreement()
        self.text = ""                    # the committed text so far (its end is the prompt)
        self.seg = 0                      # the number of the next committed piece; the partial text has it too
        self._speech = speech or dictation._speech
        self._audio = np.zeros(0, dtype=np.float32)
        self._start = 0.0                 # session time of the first sample kept
        self._heard = 0                   # samples received
        self._decoded = 0                 # samples received when the last pass began
        self._sentences: List[float] = [] # where committed sentences end
        self._lock = threading.Lock()     # the sound (feed runs while a pass decodes)
        self._work = threading.Lock()     # one pass at a time
        self.turns = turns                # turn_detection.TurnTracker: where speech starts and a turn ends (or None)
        if turns is not None and turns.ender is None:
            # no end-of-turn model: the live text tells whether the sentence looks finished (turn_text.py)
            turns.ender = lambda audio: turn_text.finished(self.heard_text(), self.language)
        self._closed = False              # the session ended: no pass starts any more

    # ------------------------------------------------------------------------------------------- sound in

    def feed(self, pcm: bytes) -> List[Dict]:
        """16 kHz mono PCM16 (little endian), as the page sends it. Returns the speech start / turn end events these
        samples led to (none without `turns`)."""
        samples = np.frombuffer(pcm[: len(pcm) // 2 * 2], dtype="<i2").astype(np.float32) / 32768.0
        with self._lock:
            if self._closed:              # a late message after the end: its sound is not kept
                return []
            self._audio = np.concatenate([self._audio, samples])
            self._heard += len(samples)
        if self.turns is None:
            return []
        self.turns.end_pause = turn_text.end_pause(self.language)
        return self.turns.feed(samples)

    def heard_text(self) -> str:
        """What was heard so far: the committed text and the partial words after it."""
        partial = "".join(w.w for w in self.agreement.previous)
        return (self.text + partial).strip()

    def has_new(self) -> bool:
        return not self._closed and self._heard > self._decoded

    def too_long(self) -> bool:
        return self._heard / RATE > MAX_SECONDS

    def kept_seconds(self) -> float:
        return len(self._audio) / RATE

    def close(self) -> None:
        """The sound goes, and no pass starts after this (one already decoding cannot be stopped inside the model;
        it ends without its words being decoded when it has only chosen the language so far)."""
        with self._lock:
            self._closed = True
            self._audio = np.zeros(0, dtype=np.float32)

    # ------------------------------------------------------------------------------------------- passes

    def tick(self) -> List[Dict]:
        """One pass over the part not written down yet. Returns the messages for the page."""
        with self._work:
            if self._closed:
                return []
            with self._lock:
                audio, start = self._audio.copy(), self._start
                behind = (self._heard - self._decoded) / RATE
                self._decoded = self._heard
            events: List[Dict] = [{"type": "lagging"}] if behind > LAG_SECONDS else []
            events += self._pass(audio, start, final=False, show=behind <= LAG_SECONDS)
            events += self._trim()
            return events

    def finish(self) -> List[Dict]:
        """The speaker is done: the rest is decoded once and committed, and the sound goes."""
        with self._work:
            if self._closed:
                return []
            with self._lock:
                audio, start = self._audio.copy(), self._start
                self._decoded = self._heard
            try:
                return self._pass(audio, start, final=True, show=False)
            finally:
                self.close()

    def _pass(self, audio, start: float, final: bool, show: bool) -> List[Dict]:
        events: List[Dict] = []
        parts = self._speech(audio) if len(audio) else []
        if not parts:
            # nobody speaks: nothing is decoded (the model invents sentences in silence); what was partial is said
            events += self._commit(self.agreement.take_all())
            if not final:
                self._cut(start + len(audio) / RATE - MAX_SILENCE_KEPT)
            return events
        if self.language is None:
            spoken = sum(b - a for a, b in parts) / RATE
            if spoken < LANGUAGE_SECONDS and not final:
                return events
            heard = np.concatenate([audio[a:b] for a, b in parts])
            choice = self.engine.language(heard, self.languages, self.recent, spoken)
            self.language = choice["language"]
            events.append({"type": "language", "language": choice["language"],
                           "uncertain": bool(choice.get("uncertain")), "alternatives": list(choice.get("alternatives") or [])})
        if self._closed:                  # the page left while the language was being chosen
            return events
        words = self.engine.words(audio, self.language, self.text[-PROMPT_CHARS:], self.names)
        words = [Word(w.w, w.t0 + start, w.t1 + start, w.p) for w in words]
        paused = final or (len(audio) - parts[-1][1]) / RATE >= dictation.PASSAGE_PAUSE
        agreed = self.agreement.offer(words)
        if paused:
            agreed += self.agreement.take_all()
        events += self._commit(agreed)
        if show:
            events.append({"type": "partial", "seg": self.seg, "text": "".join(w.w for w in self.agreement.previous).strip(),
                           "lang": self.language})
        return events

    def _commit(self, words: List[Word]) -> List[Dict]:
        if not words:
            return []
        text = dictation_names.own_name("".join(w.w for w in words).strip())
        if not text:
            return []
        space = words[0].w[:1].isspace()
        self.text = (self.text + (" " if space and self.text else "") + text)[-4 * PROMPT_CHARS:]
        self._sentences += [w.t1 for w in words if w.w.strip()[-1:] in SENTENCE_END]
        event = {"type": "commit", "seg": self.seg, "text": text, "space": space, "lang": self.language,
                 "words": [{"w": w.w.strip(), "t0": round(w.t0, 2), "t1": round(w.t1, 2), "p": round(w.p, 2)} for w in words]}
        self.seg += 1
        return [event]

    # ------------------------------------------------------------------------------------------- memory

    def _cut(self, at: float) -> None:
        """The sound before `at` (session time) goes."""
        with self._lock:
            n = min(int((at - self._start) * RATE), len(self._audio))
            if n > 0:
                self._audio = self._audio[n:]
                self._start += n / RATE

    def _trim(self) -> List[Dict]:
        events: List[Dict] = []
        if self.kept_seconds() <= TRIM_SECONDS:
            return events
        ends = [t for t in self._sentences if t > self._start]
        if ends:
            self._cut(ends[-1])
        elif self.kept_seconds() > WINDOW_SECONDS - 2 * TICK_SECONDS:
            if self.agreement.until <= self._start:
                events += self._commit(self.agreement.take_all())   # no agreement for a whole window: keep what was heard
            self._cut(max(self.agreement.until, self._start + self.kept_seconds() - (WINDOW_SECONDS - 2 * TICK_SECONDS)))
        self._sentences = [t for t in self._sentences if t > self._start]
        return events
