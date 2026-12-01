"""Voice input without its speech model: the answer says what is missing (a code the page translates), not a fault 500."""
import sys
import types

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import voice
from app.api.auth import get_current_user
from app.core import netguard
from app.services.voice_service import SpeechModelMissing, VoiceService


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(netguard, "DATA_DIR", str(tmp_path))
    netguard.reset_for_tests()
    app = FastAPI()
    app.include_router(voice.router, prefix="/voice")
    app.dependency_overrides[get_current_user] = lambda: object()
    yield TestClient(app)
    netguard.reset_for_tests()


def whisper(monkeypatch, on_download):
    def model(*a, local_files_only=False, **k):
        if local_files_only:
            raise FileNotFoundError("not on this PC")
        return on_download()
    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=model))
    service = VoiceService()
    monkeypatch.setattr(voice, "voice_service", service)
    return service


def send(client):
    return client.post("/voice/transcribe", files={"file": ("r.webm", b"x", "audio/webm")})


def test_offline_says_that_the_model_is_missing(client, monkeypatch):
    called = []
    whisper(monkeypatch, lambda: called.append(1))
    netguard.set_offline(True)
    r = send(client)
    assert r.status_code == 409
    assert r.json()["detail"]["code"] == "speech_model_offline"
    assert called == [], "nothing is downloaded"


def test_no_internet_says_that_the_download_failed(client, monkeypatch):
    def broken():
        raise ConnectionError("no route")
    whisper(monkeypatch, broken)
    r = send(client)
    assert r.status_code == 503
    assert r.json()["detail"]["code"] == "speech_model_download_failed"


def test_another_fault_is_still_a_fault(client, monkeypatch):
    def broken():
        raise ValueError("bad model file")
    service = whisper(monkeypatch, broken)
    with pytest.raises(ValueError):
        service.model
    assert send(client).status_code == 500


def test_the_codes_the_page_knows():
    import os
    page = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "src", "components", "InputBar.jsx")
    if os.path.exists(page):
        text = open(page, encoding="utf-8").read()
        for code in ("offline", "download_failed"):
            assert f"case 'speech_model_{code}'" in text
            assert SpeechModelMissing(code).code == code
