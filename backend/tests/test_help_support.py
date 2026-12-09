"""The help of 2.8.1: Lucy answers from the help text with the local model only, and the support / suggestion form sends
exactly what it showed, through the network layer, never in Offline or Confidential (services/help_support.py)."""
import json
import os
import sys
import types

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core import netguard  # noqa: E402
from app.services import help_support  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app.api.auth import get_current_user
    from app.main import app
    monkeypatch.setattr(netguard, "DATA_DIR", str(tmp_path))
    monkeypatch.delenv("STARKLLM_OFFLINE", raising=False)
    netguard.reset_for_tests()
    help_support.release_slot()
    user = types.SimpleNamespace(id=1, username="u", default_model="qwen3:8b", max_tokens=None)
    app.dependency_overrides[get_current_user] = lambda: user
    try:
        yield TestClient(app), user
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        help_support.release_slot()
        netguard.reset_for_tests()


@pytest.fixture
def site(monkeypatch):
    """The website's endpoint: what reached it (nothing really leaves the test)."""
    import requests

    class Sent(list):
        status = 200
    got = Sent()

    def post(url, **kw):
        got.append({"url": url, **kw})
        return types.SimpleNamespace(status_code=got.status, headers={"Content-Length": "11"}, content=b'{"ok":true}',
                                     history=[])
    monkeypatch.setattr(requests, "post", post)
    return got


QUESTION = {"kind": "question", "message": "How can I move my documents to a new PC?", "email": "me@example.org",
            "language": "de"}


def test_the_payload_is_checked_and_kept_as_shown():
    p = help_support.support_payload("question", "  How do I do it?  ", "a@b.de", "de",
                                     {"platform": "Windows", "app_version": "2.8.1"})
    assert list(p) == ["kind", "message", "email", "language", "diagnostics"]
    assert p["message"] == "How do I do it?"
    assert list(p["diagnostics"]) == ["app_version", "platform"]
    assert "email" not in help_support.support_payload("suggestion", "A dark theme for the help.", "", "fa")
    for bad in [("question", "Help me with this", "", "en"),             # a question needs an address
                ("question", "short", "a@b.de", "en"),
                ("question", "x" * 4001, "a@b.de", "en"),
                ("question", "Help me with this", "not-an-address", "en"),
                ("question", "Help me with this", "a@b.de", "english"),
                ("complaint", "Help me with this", "a@b.de", "en")]:
        with pytest.raises(help_support.SupportInvalid):
            help_support.support_payload(*bad)
    with pytest.raises(help_support.SupportInvalid):   # only the listed technical details, nothing else
        help_support.support_payload("suggestion", "More themes please", "", "en", {"documents": "all of them"})


def test_sent_exactly_as_shown_and_recorded(client, site):
    c, _ = client
    r = c.post("/api/v1/help/support", json={**QUESTION, "diagnostics": {"app_version": "2.8.1", "platform": "Windows"}})
    assert r.status_code == 200, r.text
    assert len(site) == 1 and site[0]["url"] == help_support.SUPPORT_URL
    assert site[0]["json"] == {**QUESTION, "diagnostics": {"app_version": "2.8.1", "platform": "Windows"}}
    assert site[0]["allow_redirects"] is False
    log = [e for e in netguard.entries() if e.get("feature") == "support_request"]
    assert log and log[-1]["host"] == "www.starkllm.com"
    assert "me@example.org" not in json.dumps(netguard.entries())     # the log holds the host, never the message
    # one message every 30 seconds from this PC
    r = c.post("/api/v1/help/support", json=QUESTION)
    assert r.status_code == 429 and len(site) == 1


def test_no_diagnostics_unless_ticked(client, site):
    c, _ = client
    assert c.post("/api/v1/help/support", json=QUESTION).status_code == 200
    assert "diagnostics" not in site[0]["json"]


@pytest.mark.parametrize("level", ["offline", "confidential"])
def test_nothing_is_sent_in_offline_or_confidential(client, site, level):
    c, _ = client
    netguard.set_level(level)
    r = c.post("/api/v1/help/support", json=QUESTION)
    assert r.status_code == 409 and r.json()["detail"] == level
    assert site == []


def test_invalid_or_refused_messages_send_nothing_more(client, site):
    c, _ = client
    assert c.post("/api/v1/help/support", json={**QUESTION, "email": ""}).status_code == 422
    assert c.post("/api/v1/help/support", json={**QUESTION, "diagnostics": {"files": "x"}}).status_code == 422
    assert site == []
    site.status = 500                    # the website failed: not counted, the user may try again at once
    assert c.post("/api/v1/help/support", json=QUESTION).status_code == 502
    site.status = 200
    assert c.post("/api/v1/help/support", json=QUESTION).status_code == 200
    assert len(site) == 2


PASSAGES = [{"topic": "backup#backup", "title": "Backup: Make a backup",
             "text": "Open Settings > Data and backup > Backup and choose Create backup."}]


def test_lucy_answers_with_the_local_model_from_the_passages_only(client, monkeypatch):
    from app.services.llm_service import llm_service
    c, _ = client
    seen = []

    def model(name, messages, stream=False, options=None, provider="ollama", **k):
        seen.append({"name": name, "messages": messages, "provider": provider})
        return iter(["Open **Settings** > ", "Backup and choose **Create backup**."])
    monkeypatch.setattr(llm_service, "generate_chat", model)
    monkeypatch.setattr(netguard, "model_host", lambda name, ask_now=False: "")
    r = c.post("/api/v1/help/answer", json={"question": "How do I make a backup?", "passages": PASSAGES, "language": "en"})
    assert r.status_code == 200 and "Create backup" in r.text
    assert seen[0]["provider"] == "ollama" and seen[0]["name"] == "qwen3:8b"
    system = seen[0]["messages"][0]["content"]
    assert "Create backup" in system and help_support.NO_ANSWER in system and "English" in system


def test_no_answer_from_a_model_that_runs_elsewhere(client, monkeypatch):
    from app.services.llm_service import llm_service
    c, _ = client
    monkeypatch.setattr(llm_service, "generate_chat", lambda *a, **k: pytest.fail("a model elsewhere was asked"))
    monkeypatch.setattr(netguard, "model_host", lambda name, ask_now=False: "ollama.com")
    r = c.post("/api/v1/help/answer", json={"question": "How?", "passages": PASSAGES, "language": "de"})
    assert r.status_code == 409 and r.json()["detail"] == "not_local"


def test_no_model_means_no_answer_not_an_error(client, monkeypatch):
    from app.services.llm_service import llm_service, LLMBackendError
    c, _ = client

    def broken(*a, **k):
        raise LLMBackendError("Ollama is not running")
    monkeypatch.setattr(llm_service, "generate_chat", broken)
    monkeypatch.setattr(netguard, "model_host", lambda name, ask_now=False: "")
    r = c.post("/api/v1/help/answer", json={"question": "How?", "passages": PASSAGES, "language": "fa"})
    assert r.status_code == 200 and help_support.is_no_answer(r.text)


def test_no_answer_marker():
    assert help_support.is_no_answer("NO_ANSWER") and help_support.is_no_answer('"NO ANSWER."')
    assert not help_support.is_no_answer("Open Settings and choose Backup.")
