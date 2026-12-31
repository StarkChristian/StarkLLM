"""The speech models of dictation (services/speech_models.py) and the names it is told (services/dictation_names.py):
loaded while the user still speaks, listened to once, a larger one fetched only after a yes, StarkLLM's own name."""
import os
import threading
import time
import uuid

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api.auth import create_access_token, get_password_hash
from app.core import netguard
from app.db import models
from app.db.session import SessionLocal
from app.main import app
from app.services import dictation as D
from app.services import dictation_names as N
from app.services import speech_models as S
from app.services import voice_service as V

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_system_languages(monkeypatch):
    """The keyboards of the machine the tests run on do not count."""
    from app.services import dictation_candidates
    monkeypatch.setattr(dictation_candidates, "system_languages", lambda: [])



@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for box in (S._loaded, S._failed, S._download):
        box.clear()
    monkeypatch.setattr(V.voice_service, "_model", None)
    monkeypatch.setattr(S, "here", lambda name: name == "base")     # not what this machine happens to have
    yield
    for box in (S._loaded, S._failed, S._download):
        box.clear()


def _user():
    name = f"speech_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        user = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(user)
        db.commit()
        uid = user.id
    finally:
        db.close()
    return uid, {"Authorization": f"Bearer {create_access_token({'sub': name})}"}


def _wait(condition, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.01)
    return False


# --- which model --------------------------------------------------------------------------------------------------

def _pc(monkeypatch, cores, memory, here=("base",)):
    monkeypatch.setattr(S, "cores", lambda: cores)
    monkeypatch.setattr(S, "memory_gb", lambda: memory)
    monkeypatch.setattr(S, "here", lambda name: name in here)


def _offered(languages=("de",), choice="auto"):
    return [o["model"] for o in S.offers(choice, languages)]


def test_a_small_pc_keeps_the_small_model_and_is_offered_nothing(monkeypatch):
    _pc(monkeypatch, 2, 4)
    assert S.pick("auto", ["de"]) == "base" and _offered() == []


def test_an_ordinary_pc_is_offered_a_better_model_with_its_size_and_uses_it_once_it_is_here(monkeypatch):
    _pc(monkeypatch, 8, 15.8)
    assert S.pick("auto", ["de"]) == "base"
    assert S.offers("auto", ["de"]) == [{"model": "small", "size_mb": S.CATALOG["small"]["size_mb"], "poor": None, "slower": False}]
    _pc(monkeypatch, 8, 15.8, here=("base", "small"))
    assert S.pick("auto", ["de"]) == "small" and _offered() == []
    # the large one is often here for recordings: on a processor it is too slow to be taken or offered by itself
    _pc(monkeypatch, 24, 64, here=("base", "large"))
    assert S.pick("auto", ["de"]) == "base" and _offered() == ["small"]


def test_the_choice_of_the_user_counts_and_a_model_that_is_gone_is_replaced(monkeypatch):
    _pc(monkeypatch, 2, 4, here=("base", "large"))
    assert S.pick("large") == "large" and S.pick("base", ["fa"]) == "base"
    assert S.pick("auto") == "base"            # here for recordings, but too slow for a dictation on this PC
    _pc(monkeypatch, 8, 16)
    assert S.pick("large") == "base"
    assert _offered(["fa"], choice="base") == [] and _offered(["fa"], choice="small") == []


# what a PC sold with 8, 16 or 32 GB reports, and its processor threads
@pytest.mark.parametrize("memory, cores, german, persian", [
    (7.7, 8, ["small"], ["small"]),
    (15.4, 8, ["small"], ["large", "small"]),
    (31.2, 16, ["small"], ["large", "small"]),
    (31.2, 4, ["small"], ["small"]),       # much memory, but too few cores for the large one
    (7.7, 2, [], ["small"]),               # slow is better than wrong
    (3.8, 2, [], ["small"]),
    (0.0, 8, [], ["small"]),               # the memory could not be read
])
def test_persian_arabic_and_hindi_are_offered_the_best_model_the_pc_can_run(monkeypatch, memory, cores, german, persian):
    _pc(monkeypatch, cores, memory)
    assert _offered(["de"]) == german
    for languages in (["fa"], ["ar"], ["hi"], ["de", "fa"], ["en", "hi"]):
        assert _offered(languages) == persian, languages
        assert S.summary("auto", languages)["poor"] == languages[-1]      # said before the first dictation
        for best in persian:                                             # used by itself once it was fetched
            _pc(monkeypatch, cores, memory, here=("base", best))
            assert S.pick("auto", languages) == best
        _pc(monkeypatch, cores, memory)


def test_hindi_is_poor_with_the_standard_model_and_said_before_the_first_dictation(monkeypatch):
    """"base" writes Hindi in Urdu letters: the user hears of it, and of the better model, before speaking."""
    _pc(monkeypatch, 4, 8)
    assert S.poor("base", ["en", "hi"]) == "hi" and S.pick("auto", ["hi"]) == "base"
    said = S.summary("auto", ["hi"])
    assert said["poor"] == "hi" and [o["model"] for o in said["offers"]] == ["small"]
    _pc(monkeypatch, 4, 8, here=("base", "small"))
    assert S.pick("auto", ["hi"]) == "small" and S.summary("auto", ["hi"])["poor"] is None


def test_the_offer_says_that_it_is_slower_and_where_it_still_makes_many_mistakes(monkeypatch):
    _pc(monkeypatch, 8, 16)
    large, small = S.offers("auto", ["fa"])
    assert large["slower"] and large["poor"] is None and large["size_mb"] == 1620
    assert not small["slower"] and small["poor"] == "fa"
    assert S.offers("auto", ["ar"])[1]["poor"] is None
    _pc(monkeypatch, 2, 4)
    assert S.offers("auto", ["ar"])[0]["slower"]


def test_a_better_model_that_is_here_or_comes_in_is_not_offered_again(monkeypatch):
    _pc(monkeypatch, 8, 16, here=("base", "small"))
    assert _offered(["fa"]) == ["large"] and S.pick("auto", ["fa"]) == "small"
    _pc(monkeypatch, 8, 16, here=("base", "large"))
    assert _offered(["fa"]) == [] and S.summary("auto", ["fa"])["poor"] is None
    _pc(monkeypatch, 8, 16)
    S._download["large"] = {"state": "running", "error": None, "since": 1.0}
    assert _offered(["fa"]) == []


def test_two_downloads_are_told_apart():
    S._download["large"] = {"state": "running", "error": None, "since": 1.0}
    S._download["base"] = {"state": "done", "error": None, "since": 2.0}       # for the dictation in between
    assert S.downloading()["model"] == "large" and S.downloading()["state"] == "running"
    S._download["large"]["state"] = "done"
    assert S.downloading()["state"] == "done"


def test_the_language_of_the_user_reaches_the_choice_of_the_model(monkeypatch):
    _pc(monkeypatch, 8, 16, here=("base", "large"))
    monkeypatch.setattr(S, "prepare", lambda name: "loading")
    _, h = _user()

    def ask(ui):
        return client.post(f"/api/v1/voice/prepare?ui_language={ui}", headers=h).json()["model"]
    assert ask("de") == "base" and ask("fa") == "large"
    assert client.get("/api/v1/voice/languages?ui_language=fa", headers=h).json()["models"]["using"] == "large"
    client.put("/api/v1/voice/languages?ui_language=de", headers=h, json={"languages": ["de", "ar"]})
    assert ask("de") == "large"


def test_threads_leave_the_pc_usable(monkeypatch):
    for cores, threads in ((1, 1), (2, 2), (4, 4), (8, 4), (12, 6), (32, 8)):
        monkeypatch.setattr(S, "cores", lambda c=cores: c)
        assert S.threads() == threads


# --- loading -----------------------------------------------------------------------------------------------------

def test_pressing_the_microphone_loads_the_model_once_and_the_dictation_waits_for_it(monkeypatch):
    started, go = [], threading.Event()

    def load(name):
        started.append(name)
        go.wait(5)
        return f"model {name}"
    monkeypatch.setattr(S, "_load", load)
    _, h = _user()
    first = client.post("/api/v1/voice/prepare", headers=h).json()
    assert first["model"] == "base" and first["state"] == "loading"
    assert _wait(lambda: started)
    assert client.post("/api/v1/voice/prepare", headers=h).json()["state"] == "loading"
    go.set()
    assert V.voice_service.model == "model base" and started == ["base"]
    assert client.post("/api/v1/voice/prepare", headers=h).json()["state"] == "ready"
    assert client.post("/api/v1/voice/prepare").status_code in (401, 403)


def test_an_unused_model_leaves_memory_and_a_used_one_stays(monkeypatch):
    monkeypatch.setattr(S, "_load", lambda name: object())
    S.get("base")
    used = S._loaded["base"]["used"]
    assert S.release_unused(used + S.KEEP_SECONDS - 1) == [] and "base" in S._loaded
    assert S.release_unused(used + S.KEEP_SECONDS + 1) == ["base"] and "base" not in S._loaded


def test_only_the_standard_model_is_fetched_by_itself(monkeypatch):
    class NotHere:
        def __init__(self, name, local_files_only=False, **kw):
            assert local_files_only
            raise OSError("not on this PC")
    fetched = []
    monkeypatch.setattr(S, "_whisper", lambda: NotHere)
    monkeypatch.setattr(S, "fetch", lambda name, purpose: fetched.append(name))
    with pytest.raises(S.NoModel):
        S.get("small")
    assert fetched == []
    with pytest.raises(OSError):
        S.get("base")
    assert fetched == ["base"]


def test_the_same_sound_is_listened_to_once(monkeypatch):
    fw = pytest.importorskip("faster_whisper")
    runs = []
    monkeypatch.setattr(fw.WhisperModel, "__init__", lambda self: None)
    monkeypatch.setattr(fw.WhisperModel, "encode", lambda self, features: runs.append(1) or ("heard", len(runs)))
    model = S._whisper()()
    sound = np.ones((80, 3000), dtype=np.float32)
    assert model.encode(sound) == model.encode(sound.copy()) == ("heard", 1)      # the language, then the text
    assert model.encode(sound * 2) == ("heard", 2) and len(runs) == 2


def test_finding_the_language_and_writing_prepare_the_sound_alike():
    """With the library itself: what detect_language and transcribe hand to the encoder is the same array, so the
    second run is saved. Fails when an update of faster-whisper prepares one of them differently."""
    fw = pytest.importorskip("faster_whisper")
    from faster_whisper.feature_extractor import FeatureExtractor
    from faster_whisper.transcribe import pad_or_trim
    source = __import__("inspect").getsource(fw.WhisperModel.generate_segments)
    assert "content_frames = features.shape[-1] - 1" in source and "segment = pad_or_trim(segment)" in source
    extractor = FeatureExtractor()
    sound = np.random.default_rng(1).normal(0, 0.1, 16000 * 4).astype(np.float32)
    for_language = pad_or_trim(extractor(sound)[..., :-1][..., :extractor.nb_max_frames])
    features = extractor(sound)
    for_text = pad_or_trim(features[:, 0:min(extractor.nb_max_frames, features.shape[-1] - 1)])
    assert np.array_equal(for_language, for_text)


# --- a larger model, after a yes --------------------------------------------------------------------------------

def test_a_download_is_started_by_the_user_followed_and_refused_offline(monkeypatch):
    _, h = _user()
    go = threading.Event()

    def fetch(name, purpose):
        assert go.wait(5)
        S._download[name].update(state="done")
    monkeypatch.setattr(S, "fetch", fetch)
    monkeypatch.setattr(S, "_cache_bytes", lambda whisper, since=0.0: 100_000_000)
    assert client.post("/api/v1/voice/model/download", headers=h, json={"model": "nonsense"}).status_code == 422
    monkeypatch.setattr(netguard, "is_offline", lambda: True)
    assert client.post("/api/v1/voice/model/download", headers=h, json={"model": "small"}).json()["detail"] == "offline"
    monkeypatch.setattr(netguard, "is_offline", lambda: False)
    r = client.post("/api/v1/voice/model/download", headers=h, json={"model": "small"}).json()["download"]
    assert r == {"model": "small", "state": "running", "error": None, "received_mb": 100, "size_mb": S.CATALOG["small"]["size_mb"]}
    go.set()
    assert _wait(lambda: client.get("/api/v1/voice/progress", headers=h).json()["download"]["state"] == "done")
    assert client.get("/api/v1/voice/progress").status_code in (401, 403)


def test_the_network_guard_sees_every_download_of_a_speech_model(monkeypatch):
    import faster_whisper.utils as u
    monkeypatch.setattr(u, "download_model", lambda *a, **k: pytest.fail("offline: nothing may be fetched"))
    monkeypatch.setattr(netguard, "is_offline", lambda: True)
    with pytest.raises(netguard.OfflineBlocked):
        S.fetch("small", "test")
    assert S.downloading()["state"] == "failed" and S.downloading()["error"] == "offline"


# --- names ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("heard, written", [
    ("der Webseite starken Kom auf", "der Webseite StarkLLM.com auf"),
    ("open starken.com", "open StarkLLM.com"),
    ("Stark L.L.M", "StarkLLM"),
    ("mach stark LLM punkt com auf", "mach StarkLLM.com auf"),
    ("abre stark elle elle emme punto com", "abre StarkLLM.com"),
    ("\u0627\u0633\u062a\u0627\u0631\u06a9 \u0627\u0644 \u0627\u0644 \u0627\u0645 \u062f\u0627\u062a \u06a9\u0627\u0645 \u0631\u0627 \u0628\u0627\u0632 \u06a9\u0646",
     "StarkLLM.com \u0631\u0627 \u0628\u0627\u0632 \u06a9\u0646"),
    ("\u30b9\u30bf\u30fc\u30afLLM\u30c9\u30c3\u30c8\u30b3\u30e0\u3092\u958b\u3044\u3066", "StarkLLM.com\u3092\u958b\u3044\u3066"),
])
def test_the_own_name_is_written_as_the_name(heard, written):
    assert N.own_name(heard) == written


@pytest.mark.parametrize("text", [
    "die starken Kommunen", "ein starker Kommentar", "stark.com", "Es regnet stark. Komm bitte.", "a stark contrast",
    "der starke Kommissar", "stark and llm", "Die Starken kommen",
])
def test_other_words_stay_as_they_are(text):
    assert N.own_name(text) == text


def test_the_hint_is_short_and_holds_only_names():
    given = N.hint(["Haushalt", "2025-11-03_Vertrag_Lindenallee.pdf", "scan_0001.pdf", "haushalt", "9f3a1c2b4d5e.pdf"])
    assert given == "StarkLLM, StarkLLM.com, Haushalt, Vertrag Lindenallee"
    assert len(N.hint([f"Document number {chr(97 + i) * 5}" for i in range(50)])) <= N.MAX_CHARS
    assert N.echo("StarkLLM, StarkLLM.com, Haushalt.", given)
    assert not N.echo("StarkLLM.com", given) and not N.echo("StarkLLM, StarkLLM.com und Haushalt", given)


def test_names_come_only_from_a_workspace_the_account_may_see():
    uid, _ = _user()
    other, _ = _user()
    db = SessionLocal()
    try:
        ws = models.Workspace(user_id=uid, name="Haushalt")
        db.add(ws)
        db.commit()
        db.add(models.Document(workspace_id=ws.id, filename="Vertrag_Lindenallee.pdf", filepath="x", file_type="pdf"))
        db.commit()
        assert N.workspace_names(db, uid, ws.id) == ["Haushalt", "Vertrag_Lindenallee.pdf"]
        assert N.workspace_names(db, other, ws.id) == [] and N.workspace_names(db, uid, None) == []
    finally:
        db.close()


class Writer:
    """Writes what it is given, and remembers what it was told."""

    def __init__(self, *texts):
        self.texts, self.told = texts, []

    feature_extractor = staticmethod(lambda audio: np.append(audio, 0))

    def detect_language(self, features=None):
        return "en", 0.95, [("en", 0.95), ("de", 0.03)]

    def transcribe(self, audio, language=None, hotwords=None, **kw):
        from types import SimpleNamespace
        self.told.append((language, hotwords))
        return iter([SimpleNamespace(text=t, end=i + 1.0, no_speech_prob=0.01, avg_logprob=-0.2, compression_ratio=1.0)
                     for i, t in enumerate(self.texts)]), None


def _listen(model, seconds, languages, **kw):
    sound = np.full(int(seconds * D.RATE), 0.1, dtype=np.float32)
    return D.listen(b"x", languages, model=model, speech=lambda a: [(0, len(a))], decode=lambda d: sound, **kw)


def test_the_list_read_back_is_not_a_text_and_the_progress_is_told():
    given, told = N.hint(["Haushalt"]), []
    model = Writer("Guten Tag.", "StarkLLM, StarkLLM.com, Haushalt.")
    r = _listen(model, 4, ["de"], names=given, fixed="de", tell=lambda *a: told.append(a))
    assert r["text"] == "Guten Tag." and model.told == [("de", given)]
    assert [t[0] for t in told] == ["loading", "writing", "writing", "writing"] and told[-1] == ("writing", 2.0, 4.0)


def test_the_language_of_the_app_is_the_default_and_another_language_still_gets_through():
    assert _listen(Writer("Hi"), 2, ["de"])["language"] == "de"          # short: the language of the app
    r = _listen(Writer("Good morning everybody"), 5, ["de"])              # longer and clear: what was spoken
    assert r["language"] == "en" and r["outside"] and r["alternatives"] == ["de"]


def test_no_test_downloads_a_model_or_leaves_a_speech_thread_running():
    import conftest
    assert os.environ.get("HF_HUB_OFFLINE") == "1"
    from huggingface_hub import constants
    assert constants.HF_HUB_OFFLINE
    go = threading.Event()
    t = threading.Thread(target=go.wait, args=(5,), name="speech-test", daemon=True)
    t.start()
    threading.Timer(0.2, go.set).start()
    assert conftest.wait_for_speech_threads(timeout=5) == ["speech-test"] and not t.is_alive()
