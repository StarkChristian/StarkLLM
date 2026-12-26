"""Talk mode's engines behind one interface (services/speech_engines.py, docs/design/live-voice.md). No model, no network."""
import dataclasses
import uuid

import pytest
from fastapi.testclient import TestClient

from app.api.auth import create_access_token, get_password_hash
from app.db import models
from app.db.session import SessionLocal
from app.main import app
from app.services import model_fit, speech_engines as E, speech_models, voice_packages, voice_service

GB = 1024 ** 3
client = TestClient(app)


@pytest.fixture
def pc(monkeypatch):
    """Whisper "small" is the dictation's choice; no engine beyond the shipped ones is here."""
    monkeypatch.setattr(speech_models, "pick", lambda choice, languages=(): choice if choice in ("base", "large") else "small")
    monkeypatch.setattr(E, "_present", {})
    monkeypatch.setattr(voice_service, "voice_for_language", lambda c: {"de": "de_DE-thorsten-medium", "en": "en_US-mike-medium"}.get(c))
    monkeypatch.setattr(voice_packages, "overview", lambda: [
        {"language": "fr", "installed": False, "size": 63_000_000},
        {"language": "de", "installed": True, "size": 63_000_000}])


def _ready(monkeypatch, engine_id, here=True):
    monkeypatch.setitem(E.ENGINES, engine_id, dataclasses.replace(E.ENGINES[engine_id], ready=True))
    monkeypatch.setitem(E._present, engine_id, lambda: here)


@pytest.mark.parametrize("hw, cores, expected", [
    ({"gpus": [{"kind": "unified", "vram_total": 12 * GB}], "ram_total": 16 * GB}, 8, "mac"),
    ({"gpus": [{"kind": "discrete", "vram_total": 12 * GB}], "ram_total": 32 * GB}, 16, "gpu"),
    ({"gpus": [{"kind": "discrete", "vram_total": 2 * GB}], "ram_total": 16 * GB}, 8, "strong"),
    ({"gpus": [{"kind": "integrated", "vram_total": 2 * GB}], "ram_total": 15.6 * GB}, 8, "strong"),
    ({"gpus": [], "ram_total": 8 * GB}, 4, "weak"),
    ({}, 16, "weak"),
    (None, 2, "weak"),
])
def test_the_kind_of_pc_decides_the_time_aimed_at(hw, cores, expected):
    assert E.pc_class(hw, cores) == expected
    assert E.TARGET_SECONDS[expected] > 0


def test_whisper_hears_every_language_as_the_dictation_chooses(pc):
    for code in E.APP_LANGUAGES:
        chosen = E.pick_stt(code, "strong")
        assert chosen["engine"] == "whisper" and chosen["model"] == "small" and not chosen["streaming"]
    # the model writes Persian with many mistakes: the page can say so
    assert E.pick_stt("fa", "strong")["poor"] == "fa"
    assert E.pick_stt("de", "strong")["poor"] is None


def test_the_users_own_choice_of_speech_model_stays(pc):
    assert E.pick_stt("de", "weak", choice="large")["model"] == "large"


def test_engines_without_their_adapter_are_never_used(pc, monkeypatch):
    monkeypatch.setitem(E._present, "nemotron", lambda: True)
    monkeypatch.setitem(E._present, "vosk", lambda: True)
    assert not E.present("nemotron") and not E.present("vosk")
    assert E.pick_stt("de", "weak")["engine"] == "whisper"


def test_nemotron_for_its_languages_once_fetched_and_never_for_persian(pc, monkeypatch):
    _ready(monkeypatch, "nemotron")
    assert E.pick_stt("ar", "strong") == {"engine": "nemotron", "model": "nemotron", "streaming": True, "poor": None}
    assert E.pick_stt("fa", "strong")["engine"] == "whisper"
    assert E.pick_stt("ja", "strong")["engine"] == "whisper"        # not one of its languages
    assert E.pick_stt("ar", "strong", choice="small")["engine"] == "whisper"     # the user chose a Whisper model
    monkeypatch.setitem(E._present, "nemotron", lambda: False)
    assert E.pick_stt("ar", "strong")["engine"] == "whisper"        # not fetched


def test_vosk_only_on_a_weak_pc(pc, monkeypatch):
    _ready(monkeypatch, "vosk")
    assert E.pick_stt("fa", "weak")["engine"] == "vosk"
    assert E.pick_stt("fa", "weak")["model"] == "vosk-fa"
    assert E.pick_stt("fa", "strong")["engine"] == "whisper"


def test_a_broken_check_counts_as_not_here(pc, monkeypatch):
    _ready(monkeypatch, "vosk")
    monkeypatch.setitem(E._present, "vosk", lambda: 1 / 0)
    assert E.present("vosk") is False


def test_the_voice_for_a_language_or_the_computers_voice_with_what_could_be_fetched(pc):
    assert E.pick_tts("de") == {"engine": "piper", "voice": "de_DE-thorsten-medium", "offer": None}
    assert E.pick_tts("fr") == {"engine": "system", "voice": None, "offer": {"language": "fr", "size": 63_000_000}}
    # Japanese: no voice of StarkLLM's own, nothing to fetch; the page uses the computer's voice or shows the text
    assert E.pick_tts("ja") == {"engine": "system", "voice": None, "offer": None}


def test_capabilities_name_what_talk_mode_would_use(pc):
    hw = {"gpus": [{"kind": "discrete", "vram_total": 12 * GB}], "ram_total": 32 * GB}
    found = E.capabilities(["de", "xx", "fr"], hw, cores=16)
    assert found["conversation"] == "chain" and found["pc"] == "gpu" and found["target_seconds"] == 2.5
    assert [entry["language"] for entry in found["languages"]] == ["de", "fr"]     # a language the app has not is left out
    assert found["languages"][1]["tts"]["engine"] == "system"
    ids = {e["id"] for e in found["engines"]}
    assert {"whisper", "piper", "system"} <= ids and not ids & {"nemotron", "vosk"}
    assert E.capabilities([], {}, cores=2)["languages"][0]["language"] == "en"


def test_whisper_engine_writes_down_with_the_dictation(monkeypatch):
    seen = {}

    def listen(data, languages, recent=None, fixed=None, model=None, names="", **kw):
        seen.update(data=data, languages=languages, fixed=fixed, names=names, model=model())
        return {"text": "Guten Tag", "language": "de", "empty": False, "reason": None, "alternatives": ["fa"], "seconds": 2.0}
    from app.services import dictation
    monkeypatch.setattr(dictation, "listen", listen)
    heard = E.WhisperEngine("small", model="the model").transcribe(b"pcm", ["de", "fa"], names="Stark")
    assert heard == E.Heard("Guten Tag", "de", False, "", {"alternatives": ["fa"], "seconds": 2.0})
    assert seen == {"data": b"pcm", "languages": ["de", "fa"], "fixed": None, "names": "Stark", "model": "the model"}


def test_piper_engine_gives_marked_speech_and_leaves_no_file(monkeypatch, tmp_path):
    import wave
    from app.services import vault
    monkeypatch.setattr(vault, "temp_dir", lambda: str(tmp_path))
    monkeypatch.setattr(voice_service, "voice_for_language", lambda c: "de_DE-thorsten-medium" if c == "de" else None)

    def synthesize(text, path, voice=None):
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(b"\0\0" * 160)
    monkeypatch.setattr(voice_service.voice_service, "synthesize", synthesize)
    wav = E.PiperEngine().synthesize("Hallo", "de")
    assert wav[:4] == b"RIFF" and voice_service.AI_MARK.encode() in wav
    assert list(tmp_path.iterdir()) == []
    with pytest.raises(voice_service.NoVoice):
        E.PiperEngine().synthesize("こんにちは", "ja")


def _user():
    name = f"talk_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        db.add(models.User(username=name, hashed_password=get_password_hash("x" * 12)))
        db.commit()
    finally:
        db.close()
    return {"Authorization": f"Bearer {create_access_token({'sub': name})}"}


def test_the_engines_route_needs_a_user_and_loads_nothing(pc, monkeypatch):
    assert client.get("/api/v1/voice/engines").status_code == 401
    monkeypatch.setattr(model_fit, "detect_hardware", lambda *a, **k: {"gpus": [], "ram_total": 8 * GB})
    monkeypatch.setattr(speech_models, "get", lambda *a, **k: pytest.fail("no model is loaded"))
    response = client.get("/api/v1/voice/engines?ui_language=de", headers=_user())
    assert response.status_code == 200
    body = response.json()
    assert body["conversation"] == "chain" and body["pc"] in E.TARGET_SECONDS
    assert body["languages"][0]["language"] == "de"
    assert body["languages"][0]["tts"]["voice"] == "de_DE-thorsten-medium"
