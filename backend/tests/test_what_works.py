"""Settings > Privacy & network > "What works now": the table of features, levels and parts on this PC."""
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core import netguard, netlevel  # noqa: E402
from app.services import what_works as ww  # noqa: E402

PARTS = ("chat_model", "search_model", "image_model", "ocr", "ocr_language", "speech_small", "speech_large", "reranker")


def having(*names, unknown=()):
    return {p: {"present": None if p in unknown else p in names} for p in PARTS}


ALL = having(*PARTS)


@pytest.fixture
def net(tmp_path, monkeypatch):
    monkeypatch.setattr(netguard, "DATA_DIR", str(tmp_path))
    monkeypatch.delenv("STARKLLM_OFFLINE", raising=False)
    monkeypatch.delenv("STARKLLM_NETWORK", raising=False)
    netguard.reset_for_tests()
    yield netguard
    netguard.reset_for_tests()


def states(level, have, **k):
    return {r["key"]: r["state"] for r in ww.rows(level, have, **k)}


def test_the_matrix_with_everything_on_this_pc():
    """A snapshot: whoever changes what a level does changes this too."""
    works = ["ask", "documents", "scans", "pictures", "dates", "dictation", "meetings", "backup", "other_apps"]
    assert states("connected", ALL) == {k: "works" for k, *_ in ww.ROWS}
    for level in ("home", "confidential"):
        assert states(level, ALL) == {
            **{k: "works" for k in works}, "terminal": "partly", "phone_home": "off", "phone_away": "off", "tools": "waits",
            "mail": "waits", "web_schedule": "waits", "links": "off", "downloads": "off", "web": "off"}


@pytest.mark.parametrize("level", netlevel.LEVELS)
def test_what_needs_the_internet_is_never_shown_as_working_when_the_level_refuses_it(level):
    network = {"mail": "mail_import", "links": "web_import", "downloads": "model_download", "web": "web_search", "phone_away": "phone_relay"}
    for key, feature in network.items():
        assert (states(level, ALL)[key] == "works") is netlevel.allows(level, "internet", feature), (level, key)


def test_home_shows_the_phone_only_in_a_confirmed_home_network(net):
    assert states("home", ALL)["phone_home"] == "off"
    assert states("home", ALL, home=True)["phone_home"] == "works"
    assert states("home", ALL, home=True)["tools"] == "partly"
    assert states("home", ALL, home=True)["phone_away"] == "off"
    assert states("confidential", ALL, home=True) == states("confidential", ALL)


@pytest.mark.parametrize("level", netlevel.LEVELS)
@pytest.mark.parametrize("part,row,state", [
    ("chat_model", "ask", "missing"), ("search_model", "ask", "partly"), ("search_model", "documents", "partly"),
    ("ocr", "scans", "missing"), ("ocr_language", "scans", "partly"), ("image_model", "pictures", "missing"),
    ("speech_small", "dictation", "missing"), ("speech_large", "meetings", "partly"),
])
def test_a_missing_part_is_named(level, part, row, state):
    have = having(*[p for p in PARTS if p != part])
    r = {x["key"]: x for x in ww.rows(level, have)}[row]
    assert r["state"] == state
    assert part in r["missing"] + r["better"]
    others = {x["key"]: x["state"] for x in ww.rows(level, having(*PARTS))}
    assert others[row] == "works"


def test_a_meeting_needs_one_of_the_two_speech_models():
    assert states("confidential", having("speech_large"))["meetings"] == "works"
    assert states("confidential", having("speech_small"))["meetings"] == "partly"
    assert states("confidential", having())["meetings"] == "missing"
    assert states("confidential", having())["dates"] == "works"


def test_models_that_could_not_be_listed_are_not_called_missing():
    have = having(*[p for p in PARTS if not p.endswith("_model")], unknown=("chat_model", "search_model", "image_model"))
    s = states("confidential", have)
    assert (s["ask"], s["pictures"]) == ("unknown", "unknown")


def test_a_browser_does_not_list_what_only_the_desktop_app_has():
    assert not set(ww.DESKTOP_ONLY) & set(states("connected", ALL, desktop=False))
    assert set(ww.DESKTOP_ONLY) <= set(states("connected", ALL))


class FakeOcr:
    def __init__(self, **s):
        self.s = s

    def status(self):
        return self.s


def test_the_parts_on_this_pc(monkeypatch, tmp_path):
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path))
    monkeypatch.setattr(ww, "ocr_service", FakeOcr(available=True, installed=["eng", "deu"]))
    monkeypatch.setattr(ww.reranker, "installed", lambda: False)
    models = [{"name": "qwen3:4b", "details": {"families": ["qwen3"]}}, {"name": "nomic-embed-text:latest", "details": {"families": ["nomic-bert"]}}]
    have = ww.parts("fa-IR", models)
    assert {k: v["present"] for k, v in have.items()} == {
        "chat_model": True, "search_model": True, "image_model": False, "ocr": True, "ocr_language": False,
        "speech_small": False, "speech_large": False, "reranker": False}
    assert have["ocr_language"]["code"] == "fas"
    assert ww.parts("de", models)["ocr_language"]["present"] is True
    folder = tmp_path / "models--Systran--faster-whisper-base" / "snapshots" / "abc"
    folder.mkdir(parents=True)
    assert ww.parts("de", models)["speech_small"]["present"] is False, "a folder without the model"
    (folder / "model.bin").write_bytes(b"x")
    have = ww.parts("de", models)
    assert (have["speech_small"]["present"], have["speech_large"]["present"]) == (True, False)
    assert ww.parts("de", [{"name": "nomic-embed-text"}])["chat_model"]["present"] is False, "the search model cannot chat"
    assert ww.parts("de", [{"name": "llava:7b", "details": {"families": ["llama", "clip"]}}])["image_model"]["present"] is True


def test_every_language_of_the_interface_has_a_scan_language():
    assert set(ww.SCAN_LANGUAGE) == {"en", "de", "fr", "es", "it", "tr", "ar", "fa", "zh", "ja"}
    assert all(code in ww.ocr_languages.CATALOG for code in ww.SCAN_LANGUAGE.values())


def test_a_cloud_model_is_not_on_this_pc_and_no_answer_is_not_an_empty_list(net, monkeypatch):
    class R:
        def raise_for_status(self):
            pass

        def json(self):
            return {"models": [{"name": "big:cloud"}, {"name": "qwen3:4b"}]}
    monkeypatch.setattr(ww.netguard, "get", lambda *a, **k: R())
    assert [m["name"] for m in ww.ollama_models()] == ["qwen3:4b"]

    def down(*a, **k):
        raise ConnectionError("no")
    monkeypatch.setattr(ww.netguard, "get", down)
    assert ww.ollama_models() is None


def test_the_route_shows_the_level_in_force_or_another_one(net, monkeypatch):
    monkeypatch.setattr(ww, "parts", lambda language: {**ALL, "asked": {"present": None, "language": language}})
    netguard.set_level("home")
    r = ww.overview(None, "fa")
    assert (r["level"], r["shown"], r["ollama"]) == ("home", "home", True)
    assert r["parts"]["asked"]["language"] == "fa"
    r = ww.overview("connected", "fa")
    assert (r["level"], r["shown"]) == ("home", "connected")
    assert netguard.level() == "home", "looking changes nothing"
    from fastapi.testclient import TestClient
    from app.main import app
    assert TestClient(app).get("/api/v1/privacy/what-works").status_code == 401


def test_the_page_has_a_text_for_every_row_and_part():
    page = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "src", "components", "WhatWorks.jsx")
    text = open(page, encoding="utf-8").read()
    for key, *_ in ww.ROWS:
        assert f"case '{key}': return [t(" in text, key
    for part in PARTS:
        assert f"case '{part}': return t(" in text, part
    for state in [*ww.STATES.values(), "missing", "unknown"]:
        assert f"  {state}: [" in text, state
