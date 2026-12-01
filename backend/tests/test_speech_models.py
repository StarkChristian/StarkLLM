"""Downloading the speech models ahead (Settings > Privacy & network > Prepare)."""
import os
import sys
import threading
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.api import voice  # noqa: E402
from app.api.auth import get_current_user  # noqa: E402
from app.core import netguard  # noqa: E402
from app.services import speech_models as sm  # noqa: E402
from app.services import what_works as ww  # noqa: E402


@pytest.fixture
def here(tmp_path, monkeypatch):
    monkeypatch.setattr(netguard, "DATA_DIR", str(tmp_path))
    monkeypatch.delenv("STARKLLM_OFFLINE", raising=False)
    monkeypatch.delenv("STARKLLM_NETWORK", raising=False)
    netguard.reset_for_tests()
    models = set()
    monkeypatch.setattr(sm, "speech_model_here", lambda name: name in models)
    monkeypatch.setattr(sm, "_jobs", {})
    yield models
    netguard.reset_for_tests()


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(voice.router, prefix="/voice")
    app.dependency_overrides[get_current_user] = lambda: object()
    return TestClient(app)


def until(fn):
    end = time.monotonic() + 5
    while not fn() and time.monotonic() < end:
        time.sleep(0.02)
    assert fn()


def test_a_download_runs_once_and_says_when_it_is_here(here, client, monkeypatch):
    go, asked = threading.Event(), []

    def fetch(name):
        asked.append(name)
        go.wait(5)
        here.add(name)
    monkeypatch.setattr(sm, "_fetch", fetch)
    assert client.get("/voice/models").json()["speech_small"] == {"present": False, "state": "idle", "error": ""}
    assert client.post("/voice/models/speech_small/install").json()["speech_small"]["state"] == "downloading"
    client.post("/voice/models/speech_small/install")
    go.set()
    until(lambda: client.get("/voice/models").json()["speech_small"] == {"present": True, "state": "idle", "error": ""})
    client.post("/voice/models/speech_small/install")
    assert asked == ["base"], "not twice at the same time, and not when it is here"
    entry = netguard.entries(1)[0]
    assert (entry["feature"], entry["host"]) == ("speech_model_download", "huggingface.co")


def test_the_large_model_is_the_one_for_recordings(here):
    from app.services import recordings
    asked = []
    sm.download("speech_large", fetch=asked.append)
    assert asked == ["large-v3-turbo"] and ww.SPEECH["speech_large"][0] == "large-v3-turbo"
    assert recordings.RECORDING_MODEL in ("large-v3-turbo", os.environ.get("STARKLLM_RECORDING_MODEL"))


def test_a_failed_download_is_said_and_can_be_tried_again(here):
    def broken(name):
        raise OSError("no route")
    sm.download("speech_small", fetch=broken)
    assert sm.status()["speech_small"] == {"present": False, "state": "failed", "error": "download_failed"}
    assert sm.start("speech_small", fetch=lambda name: here.add(name)) is True
    until(lambda: sm.status()["speech_small"]["present"])


@pytest.mark.parametrize("level", ["home", "confidential"])
def test_closed_nothing_is_downloaded(here, client, level, monkeypatch):
    asked = []
    monkeypatch.setattr(sm, "_fetch", asked.append)
    netguard.set_level(level)
    r = client.post("/voice/models/speech_small/install")
    assert r.status_code == 409 and r.json()["detail"]["code"] == "offline"
    sm.download("speech_small")
    assert sm.status()["speech_small"]["error"] == "offline" and asked == []


def test_closing_while_it_downloads_is_said(here):
    def closed(name):
        netguard.set_level("confidential")
        raise OSError("connection lost")
    sm.download("speech_small", fetch=closed)
    assert sm.status()["speech_small"] == {"present": False, "state": "failed", "error": "offline"}


def test_only_the_offered_models(here, client):
    assert client.post("/voice/models/base/install").status_code == 404


def test_the_plan_names_models_for_this_pc(monkeypatch):
    from app.services import model_fit
    monkeypatch.setattr(model_fit, "detect_hardware", lambda: {"ram_bytes": 16e9, "vram_bytes": 0, "disk_free": 5e10})
    plan = ww.plan({})
    assert plan["chat_model"]["name"] and plan["chat_model"]["bytes"] > 1e9
    assert plan["image_model"]["name"] and plan["disk_free"] == 5e10
