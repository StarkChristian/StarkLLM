"""Dictation (services/dictation.py, api/voice.py): the language is chosen among the user's languages, recent use
never turns a clear sentence into another language, silence gives no invented text, a recording is kept in memory
only (two minutes, for "write it down in another language"), a language is proposed and never added silently, and
only language codes and counters are stored. An app from before this change still gets its text."""
import inspect
import io
import json
import os
import struct
import tempfile
import uuid
import wave
from types import SimpleNamespace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api import voice as voice_api
from app.api.auth import create_access_token, get_password_hash
from app.core.protection import ProtectedText
from app.db import models
from app.db.session import SessionLocal
from app.main import app
from app.services import dictation as D
from app.services import dictation_candidates as C
from app.services import speech_models as S
from app.services import voice_service as V

client = TestClient(app)
RATE = D.RATE


@pytest.fixture(autouse=True)
def system(monkeypatch):
    """The languages and keyboards of the machine the tests run on do not count; a test adds its own."""
    languages = []
    monkeypatch.setattr(C, "system_languages", lambda: list(languages))
    return languages


# --- the choice among the user's languages -----------------------------------------------------------------------

def test_the_language_is_chosen_among_the_users_languages():
    # the small model often hears Arabic or Urdu in a short Persian sentence
    probs = [("ar", 0.48), ("ur", 0.2), ("fa", 0.25), ("de", 0.03), ("en", 0.04)]
    pick = D.choose(probs, ["de", "fa"])
    assert pick["language"] == "fa" and not pick["uncertain"] and not pick["outside"]
    assert D.choose(probs, [])["language"] == "ar"            # no list at all: the model's own guess, as before


def test_one_language_is_fixed():
    pick = D.choose({"nl": 0.6, "de": 0.3, "en": 0.1}, ["de"])
    assert pick == {"language": "de", "uncertain": False, "alternatives": [], "outside": False}


def test_recent_use_decides_only_between_near_languages():
    near = {"de": 0.46, "en": 0.44, "nl": 0.10}
    assert D.choose(near, ["de", "en"])["language"] == "de"
    pick = D.choose(near, ["de", "en"], recent={"en": 9, "de": 1})
    assert pick["language"] == "en" and pick["uncertain"] and pick["alternatives"] == ["de"]


@pytest.mark.parametrize("p_de", [0.56, 0.6, 0.7, 0.8, 0.9, 0.99])
@pytest.mark.parametrize("recent", [{"en": 1}, {"en": 1000, "de": 0}, {"en": 50, "de": 1, "fa": 3}])
def test_a_clear_sentence_is_never_turned_into_another_language_by_recent_use(p_de, recent):
    # the share of German among the user's languages is at least PRIOR above the other: no history can flip it
    pick = D.choose({"de": p_de, "en": 1 - p_de}, ["en", "de"], recent=recent)
    assert pick["language"] == "de"
    assert D.PRIOR < D.CLOSE                                   # whatever recent use can change is also shown as uncertain


def test_near_languages_are_marked_and_the_other_one_is_offered():
    pick = D.choose({"fa": 0.5, "ar": 0.45}, ["de", "fa", "ar"])
    assert pick["language"] == "fa" and pick["uncertain"] and pick["alternatives"][0] == "ar"
    assert not D.choose({"fa": 0.9, "ar": 0.05}, ["de", "fa", "ar"])["uncertain"]


def test_a_language_the_user_did_not_name_needs_a_sure_model_and_enough_speech():
    assert D.choose({"fa": 0.95, "de": 0.01}, ["de"], speech_seconds=5)["language"] == "fa"
    assert D.choose({"fa": 0.95, "de": 0.01}, ["de"], speech_seconds=5)["outside"]
    assert D.choose({"fa": 0.95, "de": 0.01}, ["de"], speech_seconds=1.5)["language"] == "de"   # too short to be sure
    assert D.choose({"nl": 0.7, "de": 0.25}, ["de"], speech_seconds=5)["language"] == "de"      # not sure enough
    assert D.choose({"fa": 0.95, "de": 0.01}, ["de", "en"], speech_seconds=5)["language"] == "fa"


def test_language_codes():
    assert D.code_of("fa-IR") == "fa" and D.code_of("ZH_Hans") == "zh" and D.code_of("iw") == "he"
    assert D.code_of("auto") is None and D.code_of("") is None and D.code_of("xx1") is None
    assert D.codes_of("de, fa,de,??") == ["de", "fa"]


# --- silence and noise ---------------------------------------------------------------------------------------------

def test_invented_sentences_on_silence_are_dropped():
    assert D.invented("Untertitel der Amara.org-Community")
    assert D.invented("Sous-titres réalisés par la communauté d'Amara.org")
    assert D.invented("Thanks for watching!", no_speech_prob=0.5)
    assert D.invented("Vielen Dank.", avg_logprob=-0.9)
    assert D.invented("anything", no_speech_prob=0.9) and D.invented("la la la la", compression_ratio=3.0)
    assert D.invented("  ...  ")
    # what a person really says stays
    assert not D.invented("Thank you.", no_speech_prob=0.05, avg_logprob=-0.3)
    assert not D.invented("Vielen Dank für Ihren Brief vom dritten November.", no_speech_prob=0.4)


class FakeModel:
    """Detects the language from the loudness of the chunk (0.1 German, 0.2 Persian, 0.3 near), writes "<lang>:<n>"."""

    def __init__(self, segments=None):
        self.detected, self.written, self.segments = [], [], segments

    feature_extractor = staticmethod(lambda audio: np.append(audio, 0))     # the sound itself, one frame longer

    def detect_language(self, features=None, **_):
        audio = features
        level = round(float(np.median(np.abs(audio))), 1)
        self.detected.append(len(audio))
        probs = {0.1: {"de": 0.9, "fa": 0.05}, 0.2: {"fa": 0.6, "ar": 0.3, "de": 0.02},
                 0.3: {"de": 0.4, "fa": 0.38}, 0.4: {"tr": 0.97, "de": 0.01}}.get(level, {"en": 0.5})
        return max(probs, key=probs.get), max(probs.values()), list(probs.items())

    def transcribe(self, audio, beam_size=5, language=None, **kw):
        self.written.append((language, len(audio), kw))
        if self.segments is not None:
            return iter(self.segments), None
        return iter([SimpleNamespace(text=f" {language}:{len(audio) // RATE}", no_speech_prob=0.01, avg_logprob=-0.2,
                                     compression_ratio=1.2)]), None


def _sound(*parts):
    """(level, seconds) pieces -> samples; level 0 is silence."""
    return np.concatenate([np.full(int(s * RATE), level, dtype=np.float32) for level, s in parts])


def _speech(audio):
    """Where the fake sound is not silent."""
    on = np.flatnonzero(np.abs(audio) > 0.01)
    if not len(on):
        return []
    cuts = np.flatnonzero(np.diff(on) > D.PASSAGE_PAUSE * RATE)
    starts = [on[0]] + [on[c + 1] for c in cuts]
    ends = [on[c] + 1 for c in cuts] + [on[-1] + 1]
    return list(zip(map(int, starts), map(int, ends)))


def _listen(sound, languages, model=None, **kw):
    model = model or FakeModel()
    return D.listen(b"x", languages, model=model, speech=_speech, decode=lambda data: sound, **kw), model


def test_silence_gives_a_clear_answer_and_no_text():
    result, model = _listen(_sound((0, 4)), ["de", "fa"])
    assert result["empty"] and result["reason"] == "no_speech" and result["text"] == ""
    assert model.written == [] and model.detected == []       # the model is not even asked: it would invent a sentence


def test_only_invented_segments_give_no_text():
    noise = [SimpleNamespace(text=" Thanks for watching!", no_speech_prob=0.55, avg_logprob=-0.6, compression_ratio=1.0),
             SimpleNamespace(text=" Untertitel der Amara.org-Community", no_speech_prob=0.1, avg_logprob=-0.2, compression_ratio=1.0)]
    result, _ = _listen(_sound((0.1, 4)), ["de"], FakeModel(noise))
    assert result["empty"] and result["reason"] == "unclear" and result["text"] == ""


def test_a_recording_is_written_in_the_users_language():
    result, model = _listen(_sound((0.2, 4)), ["de", "fa"])
    assert result["text"] == "fa:4" and result["language"] == "fa" and not result["uncertain"] and not result["empty"]
    assert model.written[0][2]["condition_on_previous_text"] is False
    result, _ = _listen(_sound((0.3, 4)), ["de", "fa"], recent={"fa": 5})
    assert result["language"] == "fa" and result["uncertain"] and result["alternatives"] == ["de"]


def test_the_users_choice_for_a_recording_is_taken_as_given():
    result, model = _listen(_sound((0.2, 4)), ["de", "fa"], fixed="de")
    assert result["text"] == "de:4" and result["language"] == "de" and model.detected == []


def test_a_change_of_language_is_followed_passage_by_passage():
    sound = _sound((0.1, 5), (0, 1.5), (0.2, 6), (0, 1.5), (0.2, 4))
    result, model = _listen(sound, ["de", "fa"])
    assert [p["language"] for p in result["parts"]] == ["de", "fa"]
    assert result["text"] == "de:5 fa:11" and [w[0] for w in model.written] == ["de", "fa"]


def test_a_short_or_unclear_passage_does_not_change_the_language():
    # one second of something else joins its neighbour; an unclear passage keeps the language of the recording
    result, model = _listen(_sound((0.1, 6), (0, 1.5), (0.2, 1)), ["de", "fa"])
    assert result["parts"] == [] and [w[0] for w in model.written] == ["de"]
    result, model = _listen(_sound((0.1, 8), (0, 1.5), (0.3, 4)), ["de", "fa"])
    assert result["parts"] == [] and [w[0] for w in model.written] == ["de"]
    assert D.passages_of([(0, RATE), (2 * RATE, 3 * RATE)]) == [(0, 3 * RATE)]


# --- in memory only, two minutes ---------------------------------------------------------------------------------

def test_the_recording_is_held_in_memory_for_two_minutes_only():
    assert D.HOLD_SECONDS == 120
    key = D.hold(7001, b"sound", {"language": "fa", "outside": False}, ["de", "fa"], False, now=1000.0)
    assert D.held(7001, key, now=1119.0)["audio"] == b"sound"
    assert D.held(7002, key, now=1119.0) is None               # another account never gets it
    assert D.held(7001, key, now=1120.0)["audio"] is None      # the sound is gone, what was recognised stays a while
    assert D.held(7001, key, now=1000.0 + D.NOTE_SECONDS) is None


def test_a_new_recording_replaces_the_one_before_and_sending_releases_it():
    first = D.hold(7003, b"one", {"language": "de"}, ["de"], False, now=50.0)
    second = D.hold(7003, b"two", {"language": "de"}, ["de"], False, now=60.0)
    assert D.held(7003, first, now=61.0)["audio"] is None and D.held(7003, second, now=61.0)["audio"] == b"two"
    assert D.release(7004, second) is None
    assert D.release(7003, second)["audio"] is None and D.held(7003, second, now=62.0) is None


# --- what is remembered ------------------------------------------------------------------------------------------

def test_a_language_is_proposed_after_it_was_kept_a_few_times_and_never_added_silently():
    profile = D._blank()
    for _ in range(D.LEARN_AFTER - 1):
        assert D.note_kept(profile, "fa", True, ["de"]) is None
    assert D.note_kept(profile, "fa", True, ["de"]) == "fa"
    assert profile["proposed"] == ["fa"] and profile["chosen"] == []          # proposed, not added
    D.answer_proposal(profile, "fa", True, ["de"])
    assert profile["chosen"] == ["de", "fa"] and profile["proposed"] == []


def test_a_declined_language_is_not_proposed_again_and_unclear_ones_never():
    profile = D._blank()
    for _ in range(D.LEARN_AFTER):
        D.note_kept(profile, "tr", True, ["de"])
    D.answer_proposal(profile, "tr", False, ["de"])
    for _ in range(D.LEARN_AFTER + 2):
        assert D.note_kept(profile, "tr", True, ["de"]) is None
    for _ in range(D.LEARN_AFTER + 2):                                        # not heard clearly: counts for nothing
        assert D.note_kept(profile, "es", False, ["de"]) is None
    assert profile["proposed"] == [] and profile["chosen"] == [] and "es" not in profile["heard"]


def test_recent_use_fades():
    profile = D._blank()
    for _ in range(5):
        D.note_kept(profile, "de", False, ["de", "en"])
    for _ in range(60):
        D.note_kept(profile, "en", False, ["de", "en"])
    assert profile["used"]["en"] > 5 and "de" not in profile["used"]


# --- through the API ---------------------------------------------------------------------------------------------

def _user():
    name = f"dict_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        user = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(user); db.commit()
        uid = user.id
    finally:
        db.close()
    return uid, {"Authorization": f"Bearer {create_access_token({'sub': name})}"}


@pytest.fixture
def fake(monkeypatch):
    """The engine with the fake model: the uploaded bytes name the sound (b"0.2:4" = Persian, four seconds)."""
    model = FakeModel()
    monkeypatch.setattr(V.voice_service, "_model", model)
    monkeypatch.setattr(S, "here", lambda name: name == "base")
    monkeypatch.setattr(D, "_speech", _speech)

    def decode(data):
        if len(data) > D.MAX_BYTES:
            raise D.DictationError("too_large")
        level, seconds = data.decode().split(":")
        return _sound((float(level), float(seconds)))
    monkeypatch.setattr(D, "_decode", decode)
    return model


def _say(headers, sound, **fields):
    return client.post("/api/v1/voice/transcribe", headers=headers, files={"file": ("r.webm", sound, "audio/webm")}, data=fields)


def test_api_default_is_the_language_of_the_app_and_the_choice_is_stored(fake):
    uid, h = _user()
    r = _say(h, b"0.1:4", languages="auto", ui_language="de-DE").json()
    assert r["text"] == "de:4" and r["language"] == "de" and r["model"] == "base" and r["id"]
    got = client.get("/api/v1/voice/languages?ui_language=de", headers=h).json()
    assert got["languages"] == ["de"] and got["chosen"] is False and got["model"] == "auto" and got["models"]["using"] == "base"
    put = client.put("/api/v1/voice/languages", headers=h, json={"languages": ["de", "fa-IR", "nonsense"]}).json()
    assert put["languages"] == ["de", "fa"] and put["chosen"] is True
    r = _say(h, b"0.2:4", languages="auto", ui_language="de").json()
    assert r["text"] == "fa:4" and r["language"] == "fa"
    assert client.put("/api/v1/voice/languages", headers=h, json={"languages": []}).status_code == 422
    assert client.get("/api/v1/voice/languages").status_code in (401, 403)


def test_api_german_app_with_a_persian_keyboard_a_short_persian_sentence(fake, system):
    system.extend(["de", "fa"])
    _, h = _user()
    r = _say(h, b"0.2:1.5", languages="auto", ui_language="de").json()
    assert r["language"] == "fa" and r["text"].startswith("fa:") and not r["outside"]
    assert r["alternatives"] == ["de"]                         # "Change to German" is always offered
    r = client.post("/api/v1/voice/again", headers=h, json={"id": r["id"], "language": "de"}).json()
    assert r["language"] == "de"


def test_api_german_app_without_another_sign_stays_german(fake):
    _, h = _user()
    r = _say(h, b"0.2:1.5", languages="auto", ui_language="de").json()
    assert r["language"] == "de" and r["alternatives"] == [] and fake.detected == []


def test_api_arabic_phone_with_an_english_pc(fake, system, monkeypatch):
    system.append("en")
    monkeypatch.setattr(fake, "detect_language", lambda **_: ("fa", 0.5, [("fa", 0.5), ("ar", 0.4), ("en", 0.1)]))
    _, h = _user()
    r = _say(h, b"0.2:1.5", languages="auto", ui_language="en", phone_languages="ar-EG,en-US,nonsense").json()
    assert r["language"] == "ar" and r["alternatives"] == ["en"]
    r = _say(h, b"0.2:1.5", languages="auto", ui_language="ar").json()        # a phone that names only its app
    assert r["language"] == "ar"
    client.put("/api/v1/voice/languages", headers=h, json={"languages": ["en"]})   # a choice on the PC wins
    assert _say(h, b"0.2:1.5", languages="auto", ui_language="ar", phone_languages="ar").json()["language"] == "en"


def test_api_the_languages_of_the_own_chats_count_and_are_not_stored(fake):
    uid, h = _user()
    other, _ = _user()
    salam = "\u0633\u0644\u0627\u0645\u060c \u0686\u0637\u0648\u0631\u06cc\u061f"
    db = SessionLocal()
    try:
        for who, text, role in ((uid, salam, "user"), (other, "Bonjour, quand est le rendez-vous ?", "user"),
                                (other, "Merci, et quelle est la facture ?", "user"), (uid, "Bonjour, je suis une machine", "assistant")):
            chat = models.Chat(user_id=who, title="x")
            db.add(chat); db.flush()
            db.add(models.Message(chat_id=chat.id, role=role, content=text))
        db.commit()
        assert C.chat_languages(db, uid) == ["fa"] and C.chat_languages(db, other) == ["fr"]
        assert _say(h, b"0.2:1.5", languages="auto", ui_language="de").json()["language"] == "fa"
        assert db.query(models.DictationProfile).filter(models.DictationProfile.user_id == uid).count() == 0
    finally:
        db.close()


def test_one_message_in_latin_letters_or_a_pasted_text_is_no_sign():
    assert C.languages_written(["Bonjour, quand est le rendez-vous ?"]) == []
    assert C.languages_written(["\u0633\u0644\u0627\u0645 \u06a9\u06cc " * 100]) == []
    assert C.languages_written(["Was ist das?", "Wie ist die Frist?", "", "ok"]) == ["de"]


def test_keyboards_of_windows_and_the_mac():
    assert D.codes_of([C.windows_keyboard(k) or "" for k in ("00000407", "00000429", "d0010401", "junk")]) == ["de", "fa", "ar"]
    names = ["ABC", "U.S.", "German", "Persian-ISIRI 2901", "Swiss French"]
    sources = [{"KeyboardLayout Name": n} for n in names] + [{"Bundle ID": "com.apple.inputmethod.SCIM"}, {}]
    assert C.mac_keyboards(sources) == ["de", "fa", "fr", "zh"]


def test_the_system_is_only_read():
    source = inspect.getsource(C)
    assert "SetValue" not in source and "KEY_WRITE" not in source and "CreateKey" not in source and '"rb"' in source


def test_api_the_question_comes_once(fake, system):
    system.append("fa")
    _, h = _user()
    url = "/api/v1/voice/languages?ui_language=de"
    got = client.get(url, headers=h).json()
    assert got["ask"] is True and got["languages"] == ["de", "fa"] and got["chosen"] is False
    skipped = client.put(url, headers=h, json={"asked": True}).json()
    assert skipped["ask"] is False and skipped["chosen"] is False and skipped["languages"] == ["de", "fa"]
    assert client.delete(url, headers=h).json()["ask"] is False
    _, h = _user()
    assert client.put(url, headers=h, json={"languages": ["fa"]}).json()["ask"] is False
    cleared = client.delete(url, headers=h).json()
    assert cleared["ask"] is False and cleared["languages"] == ["de", "fa"] and cleared["chosen"] is False


def test_api_an_app_from_before_still_gets_its_text(fake):
    _, h = _user()
    r = _say(h, b"0.2:4", language="de-DE")                    # old phone: its own language, as given
    assert r.status_code == 200 and r.json()["text"] == "de:4"
    r = _say(h, b"0.1:4")                                      # old Windows app: nothing at all
    assert r.status_code == 200 and r.json()["text"] == "de:4"


def test_api_the_phone_may_name_the_languages_itself(fake):
    _, h = _user()
    assert _say(h, b"0.2:4", languages="de,fa", ui_language="de").json()["language"] == "fa"


def test_api_offers_a_better_speech_model_until_the_user_chose_one(fake, monkeypatch):
    _, h = _user()
    monkeypatch.setattr(S, "quick_enough", lambda name: True)
    r = _say(h, b"0.1:4", languages="auto", ui_language="de").json()
    assert [o["model"] for o in r["offers"]] == ["small"]
    assert _say(h, b"0.1:4", languages="auto", ui_language="de", model="base").json()["offers"] == []
    client.put("/api/v1/voice/languages", headers=h, json={"model": "base"})
    assert _say(h, b"0.1:4", languages="auto", ui_language="de").json()["offers"] == []
    monkeypatch.setattr(S, "quick_enough", lambda name: False)
    client.put("/api/v1/voice/languages", headers=h, json={"model": "auto"})
    assert _say(h, b"0.1:4", languages="auto", ui_language="de").json()["offers"] == []


def test_api_silence_says_so(fake):
    _, h = _user()
    r = _say(h, b"0:5", languages="auto", ui_language="de").json()
    assert r["text"] == "" and r["empty"] is True and r["reason"] == "no_speech" and "id" not in r


def test_api_write_it_down_again_in_the_other_language_until_sent(fake):
    uid, h = _user()
    client.put("/api/v1/voice/languages", headers=h, json={"languages": ["de", "fa"]})
    r = _say(h, b"0.3:4", languages="auto", ui_language="de").json()
    assert r["language"] == "de" and r["uncertain"] and r["alternatives"] == ["fa"] and r["hold_seconds"] == 120
    again = client.post("/api/v1/voice/again", headers=h, json={"id": r["id"], "language": "fa"}).json()
    assert again["text"] == "fa:4" and again["language"] == "fa" and again["id"] == r["id"]
    assert client.post("/api/v1/voice/again", headers=h, json={"id": r["id"], "language": "tr"}).status_code == 422
    _, other = _user()
    assert client.post("/api/v1/voice/again", headers=other, json={"id": r["id"], "language": "fa"}).status_code == 410
    assert client.post("/api/v1/voice/done", headers=h, json={"id": r["id"], "kept": True}).json() == {"propose": None}
    gone = client.post("/api/v1/voice/again", headers=h, json={"id": r["id"], "language": "de"})
    assert gone.status_code == 410 and gone.json()["detail"] == "gone"
    # the language the user changed to is the one that counts as used
    assert client.get("/api/v1/voice/languages", headers=h).json()["used"] == {"fa": 1.0}


def test_api_a_language_is_proposed_then_added_or_forgotten(fake):
    uid, h = _user()
    for i in range(D.LEARN_AFTER):
        r = _say(h, b"0.4:5", languages="auto", ui_language="de").json()
        assert r["language"] == "tr" and r["outside"] and r["alternatives"] == ["de"]
        answer = client.post("/api/v1/voice/done", headers=h, json={"id": r["id"]}).json()
        assert answer["propose"] == ("tr" if i == D.LEARN_AFTER - 1 else None)
    got = client.get("/api/v1/voice/languages?ui_language=de", headers=h).json()
    assert got["proposed"] == ["tr"] and got["languages"] == ["de"]
    r = client.post("/api/v1/voice/languages/proposal", headers=h, json={"language": "tr", "accept": True, "ui_language": "de"}).json()
    assert r["languages"] == ["de", "tr"] and r["proposed"] == []
    cleared = client.delete("/api/v1/voice/languages?ui_language=de", headers=h).json()
    assert cleared["languages"] == ["de"] and cleared["chosen"] is False and cleared["used"] == {}
    db = SessionLocal()
    try:
        assert db.query(models.DictationProfile).filter(models.DictationProfile.user_id == uid).count() == 0
    finally:
        db.close()


def test_api_a_thrown_away_text_counts_for_nothing(fake):
    _, h = _user()
    r = _say(h, b"0.4:5", languages="auto", ui_language="de").json()
    client.post("/api/v1/voice/done", headers=h, json={"id": r["id"], "kept": False})
    assert client.get("/api/v1/voice/languages", headers=h).json()["used"] == {}


def test_only_language_codes_and_counters_are_stored_and_nothing_goes_to_disk(fake, monkeypatch):
    uid, h = _user()

    def no_file(*a, **k):
        raise AssertionError("dictation must not write the recording to disk")
    monkeypatch.setattr(tempfile, "NamedTemporaryFile", no_file)
    monkeypatch.setattr(tempfile, "mktemp", no_file)
    r = _say(h, b"0.1:4", languages="auto", ui_language="de").json()
    client.post("/api/v1/voice/done", headers=h, json={"id": r["id"]})
    db = SessionLocal()
    try:
        row = db.query(models.DictationProfile).filter(models.DictationProfile.user_id == uid).one()
        saved = json.loads(row.data)
    finally:
        db.close()
    assert saved == {"asked": False, "chosen": [], "declined": [], "heard": {}, "model": "auto", "proposed": [], "used": {"de": 1.0}}
    assert r["text"] not in row.data
    assert isinstance(models.DictationProfile.__table__.c.data.type, ProtectedText)   # protected at rest like the profile


def test_api_too_large_and_unreadable_are_said_plainly(fake, monkeypatch):
    _, h = _user()
    monkeypatch.setattr(D, "MAX_BYTES", 10)
    r = _say(h, b"0.1:4" + b" " * 20, languages="auto")
    assert r.status_code == 413 and r.json()["detail"] == "too_large"
    monkeypatch.undo()
    r = _say(h, b"this is not sound", languages="auto", ui_language="de")
    assert r.status_code == 422 and r.json()["detail"] == "unreadable"


def test_a_larger_model_is_used_only_when_it_is_on_this_pc(fake, monkeypatch):
    _, h = _user()
    assert client.put("/api/v1/voice/languages", headers=h, json={"model": "large"}).status_code == 422
    big = FakeModel()
    monkeypatch.setattr(S, "here", lambda name: name in ("base", "large"))
    monkeypatch.setattr(S, "get", lambda name: {"large": big}[name])
    assert client.put("/api/v1/voice/languages", headers=h, json={"model": "large"}).json()["model"] == "large"
    r = _say(h, b"0.1:4", languages="auto", ui_language="de").json()
    assert r["model"] == "large" and big.written and not fake.written


def test_the_engine_stays_reachable_while_the_speech_model_works():
    # an "async def" that calls the model blocks every other call of the engine for the whole transcription
    assert not inspect.iscoroutinefunction(voice_api.transcribe) and not inspect.iscoroutinefunction(voice_api.again)


# --- the real model, when it is on this machine ------------------------------------------------------------------

def _base_here():
    try:
        from faster_whisper.utils import download_model
        download_model("base", local_files_only=True)
        return all(os.path.exists(p) for p in V.VOICE_MODELS.values())
    except Exception:
        return False


def _wav(samples):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return out.getvalue()


@pytest.mark.skipif(not _base_here(), reason="the speech model or the voices are not on this machine")
def test_real_model_german_stays_german_and_silence_stays_empty(tmp_path):
    path = str(tmp_path / "de.wav")
    V.voice_service.synthesize("Guten Tag, ich habe eine Frage zu meiner Rechnung vom dritten November.", path, "de_DE-thorsten-medium")
    with open(path, "rb") as f:
        result = D.listen(f.read(), ["en", "de", "fa"], recent={"en": 50})
    assert result["language"] == "de" and "Rechnung" in result["text"] and not result["empty"]
    rng = np.random.default_rng(1)
    for samples in ([0] * (RATE * 4), [int(x) for x in rng.normal(0, 300, RATE * 4)]):
        quiet = D.listen(_wav(samples), ["en", "de", "fa"])
        assert quiet["empty"] and quiet["text"] == ""
