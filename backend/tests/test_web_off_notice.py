"""2.8 test: web search on while StarkLLM is Offline or Confidential (an old client, a race with the switch). No web
search is made and no connection is tried, the answer says in the language of the question that it comes from the
documents only, and the answer is never an echo of the question."""
import os
import sys
import uuid

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core import netguard  # noqa: E402
from app.services import web_off_notice  # noqa: E402

QUESTIONS = [
    ("What is the capital of France?", "Web search is off in {mode} mode; answered from your documents only.", "en"),
    ("Wie hoch ist die Mehrwertsteuer in Deutschland?", "Die Websuche ist im Modus {mode} aus;", "de"),
    ("\u067e\u0627\u06cc\u062a\u062e\u062a \u0641\u0631\u0627\u0646\u0633\u0647 \u06a9\u062c\u0627\u0633\u062a\u061f", "\u062c\u0633\u062a\u062c\u0648\u06cc \u0648\u0628 \u062f\u0631 \u062d\u0627\u0644\u062a {mode} \u062e\u0627\u0645\u0648\u0634 \u0627\u0633\u062a\u061b", "fa"),
]
MODES = {"en": {"offline": "Offline", "confidential": "Confidential"},
         "de": {"offline": "Offline", "confidential": "Vertraulich"},
         "fa": {"offline": "\u0622\u0641\u0644\u0627\u06cc\u0646", "confidential": "\u0645\u062d\u0631\u0645\u0627\u0646\u0647"}}


@pytest.fixture
def env(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    monkeypatch.setattr(netguard, "DATA_DIR", str(tmp_path))
    monkeypatch.delenv("STARKLLM_OFFLINE", raising=False)
    netguard.reset_for_tests()
    name = f"weboff_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Web off", user_id=u.id)
        db.add(ws)
        db.commit()
        ws_id = ws.id
    finally:
        db.close()
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    calls = {"web": 0, "network": 0}

    class NoWeb:  # the search library: any use is a network call
        def __init__(self, *a, **k):
            calls["web"] += 1

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def text(self, *a, **k):
            calls["web"] += 1
            return []

    monkeypatch.setattr(chat_module, "DDGS", NoWeb)
    real_external = netguard.external

    def external(*a, **k):
        calls["network"] += 1
        return real_external(*a, **k)
    monkeypatch.setattr(netguard, "external", external)
    monkeypatch.setattr(chat_module, "wikipedia_search", lambda *a, **k: calls.__setitem__("web", calls["web"] + 1) or [])
    seen = []

    def model(model_name, messages, stream=False, options=None, *a, **k):
        seen.append(messages)
        text = "Paris is the capital."
        if stream:
            return iter([text[i:i + 3] for i in range(0, len(text), 3)])
        return {"message": {"content": text}}
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    yield client, headers, ws_id, calls, seen
    netguard.reset_for_tests()


@pytest.mark.parametrize("level", ["offline", "confidential"])
@pytest.mark.parametrize("question, line, code", QUESTIONS)
@pytest.mark.parametrize("stream", [False, True])
def test_web_on_while_private_gives_a_notice_makes_no_call_and_is_no_echo(env, level, question, line, code, stream):
    client, headers, ws_id, calls, seen = env
    netguard.set_level(level)
    r = client.post("/api/v1/chat/", headers=headers,
                    json={"workspace_id": ws_id, "message": question, "stream": stream, "model": "m",
                          "use_web_search": True})
    assert r.status_code == 200, r.text
    shown = r.text if stream else r.json()["response"]
    assert shown.strip().startswith(line.format(mode=MODES[code][level])), shown
    assert "Paris is the capital." in shown            # the answer itself follows the notice
    assert shown.strip() != question.strip()           # never an echo of the question
    assert calls == {"web": 0, "network": 0}           # no search, no connection tried
    assert seen, "the model answered"
    assert "Web Search Results" not in "".join(m["content"] for m in seen[-1])


def test_no_notice_when_web_search_is_off_or_connected(env):
    client, headers, ws_id, calls, seen = env
    netguard.set_level("offline")
    r = client.post("/api/v1/chat/", headers=headers, json={"workspace_id": ws_id, "message": "Hello there", "stream": False,
                                                             "model": "m", "use_web_search": False})
    assert r.json()["response"].strip() == "Paris is the capital."


def test_the_notice_is_stripped_from_history_and_has_all_ten_languages():
    from app.services import replaced_notice
    assert set(web_off_notice.TEXTS) == {"en", "de", "es", "fr", "it", "tr", "zh", "ja", "ar", "fa"}
    for code in web_off_notice.TEXTS:
        for level in ("offline", "confidential"):
            n = web_off_notice.notice(level, code)
            assert replaced_notice.strip(n + "Answer.") == "Answer."
    assert web_off_notice.notice("confidential", "xx").startswith("Web search is off in Confidential mode")


def test_a_web_search_asked_for_on_the_phone_is_made_and_marked_in_the_saved_answer(env, monkeypatch):
    """The PC's chat says that the web was asked for on the phone; an own question and an offline one are not marked."""
    client, headers, ws_id, calls, seen = env
    monkeypatch.setattr(netguard, "model_host", lambda name: None)  # the test model runs "on this PC"
    phone = {**headers, "x-starkllm-phone": "1"}

    def saved(h, web, level="connected"):
        netguard.set_level(level)
        calls["web"] = 0
        r = client.post("/api/v1/chat/", headers=h, json={"workspace_id": ws_id, "message": "Tell me about Paris", "stream": False,
                                                           "model": "m", "use_web_search": web})
        assert r.status_code == 200, r.text
        session = client.get(f"/api/v1/chat/session/{r.headers['X-Chat-ID']}", headers=h).json()
        return bool(calls["web"]), session["messages"][-1]["sources"].get("web_by_phone")

    assert saved(phone, True) == (True, True)
    assert saved(phone, False) == (False, None)
    assert saved(headers, True) == (True, None)
    assert saved(phone, True, "offline") == (False, None)
