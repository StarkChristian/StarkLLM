"""Dictation: which language is being spoken, and what was said.

The speech model (Whisper) guesses among about 100 languages; for a short sentence that guess is often wrong. People
speak a few languages, so the guess is made among *their* languages:

* "Languages I speak" belong to an account and are stored only in the engine's database on this PC: the languages the
  user chose (until then: the language of the app), how often each was used lately, and how often another language
  was heard clearly. Language codes and counters, never sound or text.
* The model's probabilities are compared among the user's languages only (`choose`). What the user dictated lately
  counts a little (at most PRIOR); it can decide between two languages that are near each other and can never turn a
  clear sentence into another language.
* When the two best are near each other, the better one is written down and the answer says so (`uncertain`): the app
  offers the other language, and the same recording is written down again (`again`). For that the recording stays in
  memory, never on disk, until the text is sent or HOLD_SECONDS have passed.
* A language the user did not name is taken only when the model is very sure and there is enough speech. After the
  user kept such a text LEARN_AFTER times the language is proposed, never added silently.
* Silence and noise give no text: no speech found (voice detection), or only doubtful segments, or one of the
  sentences the model is known to invent on silence.
* A recording in which the language changes is written down passage by passage (a passage ends at a pause). A change
  in the middle of a sentence is not found: the passage is written in its main language.
"""
import io
import json
import logging
import re
import threading
import time
import unicodedata
import uuid
from typing import Callable, Dict, List, Optional, Tuple

from app.services import dictation_names, speech_models

logger = logging.getLogger(__name__)

RATE = 16000
PRIOR = 0.10            # the most that recent use adds to a language's share
CLOSE = 0.15            # the two best nearer than this: the user is offered the other language
OUTSIDE = 0.90          # a language the user did not name: only when the model is this sure
OUTSIDE_SECONDS = 3.0   # ... and at least this much speech
LEARN_AFTER = 3         # kept texts in a language the user did not name before it is proposed
HOLD_SECONDS = 120      # the recording stays in memory this long for "write it down in another language"
NOTE_SECONDS = 1800     # what was recognised (language only) is remembered this long for "the text was kept"
MIN_SPEECH = 0.3        # seconds of speech below which nothing was said
PASSAGE_SECONDS = 3.0   # a passage shorter than this never changes the language on its own
PASSAGE_PAUSE = 0.7     # seconds of silence that end a passage
MAX_BYTES = 25 * 1024 * 1024
LONG_SILENCE = 2.0      # seconds of silence that are left out
MODELS = speech_models.CHOICES


class DictationError(ValueError):
    """code: unreadable (not a sound file), too_large, gone (the recording is no longer in memory), no_model."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# ------------------------------------------------------------------------------------------------ language codes

_ALIASES = {"iw": "he", "jv": "jw", "nb": "no", "in": "id", "cmn": "zh"}


def known_languages() -> List[str]:
    try:
        from app.core import onnx_quiet
        onnx_quiet.quiet()
        from faster_whisper.tokenizer import _LANGUAGE_CODES
        return list(_LANGUAGE_CODES)
    except Exception:
        return []


def code_of(value: Optional[str]) -> Optional[str]:
    """"fa-IR", "FA", "zh-Hans" -> "fa", "fa", "zh"; None for anything that is not a language of the model."""
    code = re.split(r"[-_]", (value or "").strip().lower())[0]
    code = _ALIASES.get(code, code)
    if not re.fullmatch(r"[a-z]{2,3}", code):
        return None
    known = known_languages()
    return code if (not known or code in known) else None


def codes_of(values) -> List[str]:
    """A list or "de, fa" -> the valid codes, in order, each once."""
    if isinstance(values, str):
        values = values.split(",")
    out: List[str] = []
    for v in values or []:
        c = code_of(v)
        if c and c not in out:
            out.append(c)
    return out


# ------------------------------------------------------------------------------------------------ the choice

def choose(probs, languages: List[str], recent: Optional[Dict[str, float]] = None,
           speech_seconds: Optional[float] = None) -> Dict:
    """The language of a recording. probs: the model's probability per language (pairs or a dict), languages: the
    user's languages, recent: how often each was used lately. Returns {"language", "uncertain", "alternatives",
    "outside"}; outside: a language the user did not name, heard clearly."""
    probs = {k: float(v) for k, v in (probs.items() if isinstance(probs, dict) else probs)}
    languages = list(languages or [])
    ranked_all = sorted(probs, key=lambda k: -probs[k])
    top = ranked_all[0] if ranked_all else None
    if not languages:  # no list at all: the model's own guess
        second = probs.get(ranked_all[1], 0.0) if len(ranked_all) > 1 else 0.0
        return {"language": top, "uncertain": bool(top) and probs[top] - second < CLOSE,
                "alternatives": ranked_all[1:3], "outside": False}
    if top and top not in languages and probs[top] >= OUTSIDE and (speech_seconds is None or speech_seconds >= OUTSIDE_SECONDS):
        return {"language": top, "uncertain": False, "alternatives": languages, "outside": True}
    if len(languages) == 1:
        return {"language": languages[0], "uncertain": False, "alternatives": [], "outside": False}
    mass = sum(probs.get(l, 0.0) for l in languages)
    used = sum(max(0.0, (recent or {}).get(l, 0.0)) for l in languages)
    score = {}
    for l in languages:
        share = probs.get(l, 0.0) / mass if mass > 0 else 1.0 / len(languages)
        score[l] = share + (PRIOR * max(0.0, (recent or {}).get(l, 0.0)) / used if used > 0 else 0.0)
    ranked = sorted(languages, key=lambda l: -score[l])  # equal scores: the order of the user's list
    best = ranked[0]
    return {"language": best, "uncertain": score[best] - score[ranked[1]] < CLOSE,
            "alternatives": ranked[1:], "outside": False}


# ------------------------------------------------------------------------------------------------ silence and noise

# subtitle credits the model writes on silence or music: never something a person dictates
_CREDITS = (
    "amara org", "untertitel im auftrag des zdf", "untertitelung des zdf", "untertitel von stephanie geiges",
    "sous titrage st 501", "sous titrage societe radio canada", "sottotitoli e revisione a cura di qtss",
    "subtitles by the amara", "subtitulos por la comunidad", "altyazi m k", "transcribed by", "copyright wdr",
    "swr 20", "subtitles made by",
)
# short sentences it also invents on silence, but which a person may really say: dropped only when the model itself
# doubts the segment
_FILLERS = {
    "thanks for watching", "thank you for watching", "thank you", "thank you very much", "you", "bye", "bye bye",
    "vielen dank", "vielen dank furs zuschauen", "danke furs zuschauen", "tschuss", "bis zum nachsten mal",
    "merci d avoir regarde cette video", "merci", "a bientot", "gracias por ver el video", "gracias",
    "grazie a tutti", "grazie per la visione", "grazie", "izlediginiz icin tesekkur ederim", "tesekkurler",
}


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", (text or "").lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]|_", " ", text)).strip()


def invented(text: str, no_speech_prob: float = 0.0, avg_logprob: float = 0.0, compression_ratio: float = 1.0) -> bool:
    """Whether a segment is something the model made up rather than heard."""
    plain = _plain(text)
    if not plain:
        return True
    if any(c in plain for c in _CREDITS):
        return True
    if no_speech_prob > 0.8 or compression_ratio > 2.4:
        return True
    if no_speech_prob > 0.6 and avg_logprob < -1.0:
        return True
    doubtful = no_speech_prob > 0.3 or avg_logprob < -0.7
    return doubtful and plain in _FILLERS


# ------------------------------------------------------------------------------------------------ listening

def _speech(audio) -> List[Tuple[int, int]]:
    """Where somebody speaks: [(first sample, last sample)]."""
    from app.core import onnx_quiet
    onnx_quiet.quiet()
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    parts = get_speech_timestamps(audio, VadOptions(min_silence_duration_ms=int(PASSAGE_PAUSE * 1000)))
    return [(int(p["start"]), int(p["end"])) for p in parts]


def passages_of(speech: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
    """Speech parts -> passages of at least PASSAGE_SECONDS of speech (shorter ones join their neighbour)."""
    out: List[List[int]] = []
    for a, b in speech:
        if out and out[-1][2] < PASSAGE_SECONDS * RATE:
            out[-1][1] = b
            out[-1][2] += b - a
        else:
            out.append([a, b, b - a])
    if len(out) > 1 and out[-1][2] < PASSAGE_SECONDS * RATE:
        last = out.pop()
        out[-1][1] = last[1]
        out[-1][2] += last[2]
    return [(a, b) for a, b, _ in out]


def _decode(data: bytes):
    if len(data) > MAX_BYTES:
        raise DictationError("too_large")
    try:
        from app.core import onnx_quiet
        onnx_quiet.quiet()
        from faster_whisper.audio import decode_audio
        audio = decode_audio(io.BytesIO(data), sampling_rate=RATE)
    except Exception as e:
        logger.info(f"Dictation: the recording could not be read ({type(e).__name__})")
        raise DictationError("unreadable")
    return audio


def _without_silence(audio, parts: List[Tuple[int, int]]):
    """The recording without its long silences (the model invents sentences there)."""
    import numpy as np
    kept: List[List[int]] = []
    for a, b in parts:
        if kept and a - kept[-1][1] < LONG_SILENCE * RATE:
            kept[-1][1] = b
        else:
            kept.append([a, b])
    return np.concatenate([audio[a:b] for a, b in kept]) if kept else audio[:0]


def _probabilities(model, audio):
    """The model's probability per language. The sound is prepared exactly as `transcribe` does it, so that a model that
    remembers its last sound (speech_models.Whisper) listens only once."""
    features = model.feature_extractor(audio)
    return model.detect_language(features=features[..., :-1])[2]


def _write(model, audio, language: Optional[str], names: str = "", tell: Optional[Callable] = None) -> str:
    segments, _info = model.transcribe(audio, beam_size=5, language=language, condition_on_previous_text=False,
                                       hotwords=names or None)
    kept = []
    for s in segments:      # a generator: the work happens here
        if tell:
            tell(getattr(s, "end", 0.0) or 0.0)
        if invented(s.text, getattr(s, "no_speech_prob", 0.0), getattr(s, "avg_logprob", 0.0),
                    getattr(s, "compression_ratio", 1.0)) or (names and dictation_names.echo(s.text, names)):
            continue
        kept.append(s.text.strip())
    return dictation_names.own_name(" ".join(t for t in kept if t).strip())


def _empty(reason: str, seconds: float) -> Dict:
    return {"text": "", "empty": True, "reason": reason, "language": None, "uncertain": False, "alternatives": [],
            "outside": False, "parts": [], "seconds": round(seconds, 1)}


def listen(data: bytes, languages: List[str], recent: Optional[Dict[str, float]] = None, fixed: Optional[str] = None,
           model=None, speech: Optional[Callable] = None, decode: Optional[Callable] = None, names: str = "",
           tell: Optional[Callable] = None) -> Dict:
    """A recording -> {"text", "empty", "reason", "language", "uncertain", "alternatives", "outside", "parts",
    "seconds"}. fixed: the language is given (the user's choice for this recording). model: the speech model or a function that
    gives it; names: what the model is told beforehand (dictation_names.hint); tell(stage, seconds written, seconds):
    how far it is. speech, decode: for tests."""
    audio = (decode or _decode)(data)
    seconds = len(audio) / RATE
    parts = (speech or _speech)(audio)
    spoken = sum(b - a for a, b in parts) / RATE
    if spoken < MIN_SPEECH:
        return _empty("no_speech", seconds)
    if tell:
        tell("loading", 0.0, seconds)
    if model is None:
        from app.services.voice_service import voice_service
        model = voice_service.model
    elif callable(model) and not hasattr(model, "transcribe"):
        model = model()
    if tell:
        tell("writing", 0.0, seconds)

    def pick(chunk, secs):
        return choose(_probabilities(model, chunk), languages, recent, secs)

    if fixed:
        overall = {"language": fixed, "uncertain": False, "alternatives": [l for l in languages if l != fixed], "outside": False}
        runs = [(fixed, 0, len(audio))]
    elif len(languages) == 1 and spoken < OUTSIDE_SECONDS:
        # too short to take another language than the only one the user speaks: the question is not asked
        overall = choose({}, languages)
        runs = [(overall["language"], 0, len(audio))]
    else:
        overall = pick(_without_silence(audio, parts), spoken)
        runs = [(overall["language"], 0, len(audio))]
        passages = passages_of(parts)
        if len(passages) > 1 and (len(languages) != 1 or overall["outside"]):
            found = []
            for a, b in passages:
                p = pick(audio[a:b], (b - a) / RATE)
                # a passage changes the language only when it is clear about it
                found.append((overall["language"] if p["uncertain"] else p["language"], a, b))
            merged: List[List] = []
            for lang, a, b in found:
                if merged and merged[-1][0] == lang:
                    merged[-1][2] = b
                else:
                    merged.append([lang, a, b])
            if len(merged) > 1:
                runs = [tuple(m) for m in merged]
    written = []
    for lang, a, b in runs:
        inside = [(max(p, a), min(q, b)) for p, q in parts if q > a and p < b]
        text = _write(model, _without_silence(audio, inside), lang, names,
                      (lambda done, at=a / RATE: tell("writing", min(at + done, seconds), seconds)) if tell else None)
        if text:
            written.append({"language": lang, "text": text})
    if not written:
        return _empty("unclear", seconds)
    mixed = len({w["language"] for w in written}) > 1
    return {"text": " ".join(w["text"] for w in written), "empty": False, "reason": None,
            "language": overall["language"] if not mixed else written[0]["language"],
            "uncertain": bool(overall["uncertain"]) and not mixed,
            "alternatives": [l for l in overall["alternatives"] if l != overall["language"]],
            "outside": bool(overall["outside"]), "parts": written if mixed else [], "seconds": round(seconds, 1)}


# ------------------------------------------------------------------------------------------------ what is remembered

def _blank() -> Dict:
    return {"chosen": [], "used": {}, "heard": {}, "proposed": [], "declined": [], "model": "auto"}


def read_profile(db, user_id: int) -> Dict:
    from app.db import models
    row = db.query(models.DictationProfile).filter(models.DictationProfile.user_id == user_id).first()
    out = _blank()
    try:
        saved = json.loads(row.data) if row and row.data else {}
    except Exception:
        saved = {}
    if isinstance(saved, dict):
        out["chosen"] = codes_of(saved.get("chosen") or [])
        out["proposed"] = codes_of(saved.get("proposed") or [])
        out["declined"] = codes_of(saved.get("declined") or [])
        for key in ("used", "heard"):
            if isinstance(saved.get(key), dict):
                out[key] = {c: float(n) for c, n in saved[key].items() if code_of(c) == c and isinstance(n, (int, float))}
        out["model"] = saved.get("model") if saved.get("model") in MODELS else "auto"
    return out


def write_profile(db, user_id: int, profile: Dict) -> None:
    from app.db import models
    row = db.query(models.DictationProfile).filter(models.DictationProfile.user_id == user_id).first()
    if not row:
        row = models.DictationProfile(user_id=user_id)
        db.add(row)
    row.data = json.dumps({k: profile[k] for k in _blank()}, sort_keys=True)
    db.commit()


def forget(db, user_id: int) -> None:
    """Everything remembered about the user's languages goes, and any recording still in memory."""
    from app.db import models
    db.query(models.DictationProfile).filter(models.DictationProfile.user_id == user_id).delete()
    db.commit()
    with _lock:
        for key in [k for k, e in _held.items() if e["user"] == user_id]:
            _held.pop(key, None)


def languages_of(profile: Dict, app_language: Optional[str]) -> List[str]:
    """The user's languages: the chosen ones; until a choice was made, the language of the app."""
    if profile["chosen"]:
        return list(profile["chosen"])
    code = code_of(app_language)
    return [code] if code else []


def summary(profile: Dict, app_language: Optional[str] = None) -> Dict:
    mine = languages_of(profile, app_language)
    return {"languages": mine, "chosen": bool(profile["chosen"]),
            "proposed": [c for c in profile["proposed"] if c not in profile["chosen"]],
            "used": {c: round(n, 2) for c, n in profile["used"].items()},
            "model": profile["model"], "models": speech_models.summary(profile["model"], mine), "learn_after": LEARN_AFTER, "hold_seconds": HOLD_SECONDS,
            "supported": sorted(known_languages())}


def note_kept(profile: Dict, language: str, outside: bool, languages: List[str]) -> Optional[str]:
    """The user kept a dictated text in this language. Returns the language to propose now, or None."""
    profile["used"] = {c: round(n * 0.9, 4) for c, n in profile["used"].items() if n * 0.9 >= 0.05}
    profile["used"][language] = round(profile["used"].get(language, 0.0) + 1.0, 4)
    if language in languages or not outside or language in profile["declined"]:
        return None
    profile["heard"][language] = profile["heard"].get(language, 0) + 1
    if profile["heard"][language] >= LEARN_AFTER and language not in profile["proposed"]:
        profile["proposed"].append(language)
        return language
    return language if language in profile["proposed"] else None


def answer_proposal(profile: Dict, language: str, accept: bool, app_language: Optional[str]) -> None:
    profile["proposed"] = [c for c in profile["proposed"] if c != language]
    profile["heard"].pop(language, None)
    if accept:
        chosen = languages_of(profile, app_language)
        profile["chosen"] = chosen + ([language] if language not in chosen else [])
    elif language not in profile["declined"]:
        profile["declined"].append(language)


# ------------------------------------------------------------------------------------------------ in memory only

_held: Dict[str, Dict] = {}
_lock = threading.Lock()


def _purge(now: Optional[float] = None) -> None:
    now = time.time() if now is None else now
    with _lock:
        for key, e in list(_held.items()):
            if now - e["at"] >= NOTE_SECONDS:
                _held.pop(key, None)
            elif now - e["at"] >= HOLD_SECONDS:
                e["audio"] = None


def hold(user_id: int, audio: bytes, result: Dict, languages: List[str], model: str, now: Optional[float] = None,
         names: str = "") -> str:
    """Keep a recording in memory for HOLD_SECONDS (one per user: an older one goes). Returns its id."""
    _purge(now)
    key = uuid.uuid4().hex
    with _lock:
        for e in _held.values():
            if e["user"] == user_id:
                e["audio"] = None
        _held[key] = {"user": user_id, "audio": audio, "at": time.time() if now is None else now, "model": model, "names": names,
                      "language": result.get("language"), "outside": bool(result.get("outside")), "languages": list(languages)}
    if now is None:  # the sound leaves memory on time even when nothing else is asked
        timer = threading.Timer(HOLD_SECONDS + 1, _purge)
        timer.daemon = True
        timer.start()
    return key


def held(user_id: int, key: str, now: Optional[float] = None) -> Optional[Dict]:
    _purge(now)
    with _lock:
        e = _held.get(key)
        return e if e and e["user"] == user_id else None


def release(user_id: int, key: str) -> Optional[Dict]:
    """The text was sent or thrown away: the recording goes. Returns what was recognised (no sound)."""
    with _lock:
        e = _held.get(key)
        if not e or e["user"] != user_id:
            return None
        _held.pop(key, None)
        e["audio"] = None
        return e
