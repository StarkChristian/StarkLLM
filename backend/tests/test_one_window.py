"""Everything the app asks the model around a chat uses the chat's own window. Another one makes Ollama load the model again:
on a test PC answers took 16 to 19 seconds instead of 1 to 3, three times in one chat, because the memory suggestions after
an answer asked for 4096 while the chat used 8192. The real routes, with the requests to Ollama noted."""
import json
import uuid

import pytest

from app.core import netguard
from app.services import context_budget, model_window

MODEL = "m:latest"
LETTER = "Please note that the delivery takes place on 4 May 2027 at 9:30 and that the meter readings are written down. " * 60


class _Reply:
    status_code = 200

    def __init__(self, data):
        self.data = data

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def raise_for_status(self):
        return None

    def json(self):
        return self.data

    def iter_lines(self):
        yield json.dumps(self.data).encode()

    def close(self):
        return None


@pytest.fixture
def account(monkeypatch):
    """(client, workspace id, the requests to the model as (what, num_ctx))"""
    from fastapi.testclient import TestClient
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services import image_question
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    asked = []

    def post(url, **k):
        if not url.endswith("/api/chat"):
            return _Reply({"models": [], "embeddings": [[0.0] * 8]})
        body = k["json"]
        first = str(body["messages"][0]["content"]).lower()
        what = ("summary" if "running summary" in first[:200] else "memory" if "personal facts" in first else
                "picture" if any(m.get("images") for m in body["messages"]) else "chat")
        assert body["model"] == MODEL, f"{what}: another model pushes the chat's one out of memory"
        asked.append((what, body["options"]["num_ctx"]))
        need = context_budget.estimate_messages(body["messages"])
        assert need <= body["options"]["num_ctx"], f"{what}: {need} tokens do not fit"
        text = "[]" if what == "memory" else "Standing instructions:\n- none" if what == "summary" else "All right."
        return _Reply({"message": {"content": text}, "done": True, "load_duration": 2_500_000_000, "prompt_eval_count": 100,
                       "eval_count": 3, "eval_duration": 10})
    monkeypatch.setattr(netguard, "post", post)
    monkeypatch.setattr(netguard, "get", lambda url, **k: _Reply({"models": []}))
    monkeypatch.setattr(context_budget, "max_context", lambda model, now=None: 32768)
    monkeypatch.setattr(memory_service, "summarize_model", "another:latest")      # the default model, not the one of this chat
    monkeypatch.setattr(memory_service, "get_suggestions", lambda *a, **k: [])
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    monkeypatch.setattr(image_question, "prepare_image", lambda data: ("aGk=", {}))
    monkeypatch.setattr(image_question, "choose_model", lambda *a, **k: MODEL)
    stores = (model_window._context_used, model_window._chosen, model_window._loaded, model_window._smallest, context_budget._no_room, model_window._last_chat)
    [s.clear() for s in stores]
    name = f"window_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    user = models.User(username=name, hashed_password=get_password_hash("x" * 12), default_model=MODEL)
    db.add(user)
    db.commit()
    ws = models.Workspace(name="Window", user_id=user.id)
    db.add(ws)
    db.commit()
    ws_id = ws.id
    db.close()
    client = TestClient(app, headers={"Authorization": f"Bearer {create_access_token({'sub': name})}"})
    # memory is off in a new workspace until the user turns it on; this test needs its requests to the model
    assert client.put(f"/api/v1/chat/memory/{ws_id}/settings", json={"memory": True}).json()["memory"] is True
    yield client, ws_id, asked
    [s.clear() for s in stores]


def _side_question(client, ws_id, chat_id):
    r = client.post("/api/v1/chat/side-question", json={"workspace_id": ws_id, "chat_id": chat_id, "selection": "meter", "question": "What is that?", "model": MODEL})
    assert r.status_code == 200, r.text


def _picture(client, ws_id, chat_id):
    r = client.post("/api/v1/chat/image", data={"workspace_id": ws_id, "chat_id": chat_id or "", "message": "What is this?"},
                    files={"image": ("a.png", b"x", "image/png")})
    assert r.status_code == 200, r.text


def _help(client, ws_id, chat_id):
    r = client.post("/api/v1/help/answer", json={"question": "How do I print?", "passages": [{"title": "Print", "text": "Press the button."}]})
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("size", [8192, None])
@pytest.mark.parametrize("first", [None, _side_question, _picture, _help])
def test_every_request_around_a_chat_uses_one_window(account, size, first):
    client, ws_id, asked = account
    if size:
        prefs = client.get("/api/v1/chat/settings").json()
        assert client.put("/api/v1/chat/settings", json={**prefs, "context_sizes": {MODEL: size}}).status_code == 200
    if first:                                  # before any chat question since the start
        first(client, ws_id, None)
    chat_id = None
    for n in range(12):
        text = f"This is letter {n}, what matters in it?\n{LETTER if n % 4 == 1 else 'Nothing much.'}"
        r = client.post("/api/v1/chat/", json={"workspace_id": ws_id, "chat_id": chat_id, "message": text, "stream": bool(n % 2), "model": MODEL})
        assert r.status_code == 200, r.text[:300]
        chat_id = chat_id or r.json()["chat_id"]
        if n == 6:
            _side_question(client, ws_id, chat_id)
            _help(client, ws_id, chat_id)
        if n == 7:
            _picture(client, ws_id, chat_id)
    assert {"chat", "memory", "summary"} <= {what for what, _ in asked}, asked
    if size:
        assert {window for _, window in asked} == {size}, asked
    else:                                      # automatic: it may grow once with the chat, and never goes back
        sizes = [window for _, window in asked]
        assert sizes == sorted(sizes) and sizes[0] == 8192 and len(set(sizes)) <= 2, asked


def test_the_loading_time_of_every_request_can_be_read(account):
    client, ws_id, asked = account
    start = client.post("/api/v1/chat/", json={"workspace_id": ws_id, "message": "Hello", "stream": False, "model": MODEL}).json()["chat_id"]
    calls = client.get(f"/api/v1/chat/{start}/context?calls_after=0").json()["model_calls"]
    assert calls[-1]["load_seconds"] == 2.5 and calls[-1]["window"] == asked[-1][1] and calls[-1]["model"] == MODEL
    assert set(calls[-1]) == {"n", "model", "window", "kind", "load_seconds", "prompt_tokens", "cached_tokens",
                              "prompt_seconds", "answer_tokens", "answer_seconds"}         # sizes and times, no text of the chat
    assert all(v is None or isinstance(v, (int, float)) for k, v in calls[-1].items() if k not in ("model", "kind"))
    assert client.get(f"/api/v1/chat/{start}/context?calls_after={calls[-1]['n']}").json()["model_calls"] == []
    assert "model_calls" not in client.get(f"/api/v1/chat/{start}/context").json()


def test_long_messages_do_not_make_the_memory_suggestions_take_a_larger_window(account):
    from app.services.memory_service import memory_service
    _, _, asked = account
    model_window.choose_window(MODEL, 8192, 8192)
    memory_service.suggest_from_conversation([("user", f"Letter {n}: {LETTER}") for n in range(10)], 1, model=MODEL)
    assert asked == [("memory", 8192)]


def test_a_figure_that_left_the_prompt_and_the_summary_stands_next_to_the_question(account, monkeypatch):
    client, ws_id, _ = account
    prompts, post = [], netguard.post

    def noted(url, **k):
        if url.endswith("/api/chat"):
            prompts.append(k["json"]["messages"])
        return post(url, **k)
    monkeypatch.setattr(netguard, "post", noted)
    monkeypatch.setattr("app.services.chat_compaction._checked", lambda text, *a, **k: text)       # a summary that lost it
    prefs = client.get("/api/v1/chat/settings").json()
    client.put("/api/v1/chat/settings", json={**prefs, "context_sizes": {MODEL: 8192}})
    chat_id = None
    for text in ["The contract says: overtime is paid with a supplement of 25 per cent.", *[f"Letter {n}: {LETTER}" for n in range(6)],
                 "What is the supplement for overtime?"]:
        chat_id = client.post("/api/v1/chat/", json={"workspace_id": ws_id, "chat_id": chat_id, "message": text, "stream": False, "model": MODEL}).json()["chat_id"]
    last = [m for m in prompts if any(x["role"] == "user" and str(x["content"]).startswith("What is the supplement") for x in m)][-1]
    assert [m["role"] for m in last if "supplement of 25 per cent" in str(m["content"])] == ["system"], last


def test_web_search_and_documents_later_in_a_chat_do_not_change_its_window(account, monkeypatch):
    from app.api import chat as chat_api
    from app.services.rag_service import rag_service
    client, ws_id, asked = account
    monkeypatch.setitem(context_budget._start, MODEL, 16384)         # this PC has the memory
    monkeypatch.setattr(context_budget, "max_context", lambda model, now=None: 16384)

    def ask(text, **k):
        r = client.post("/api/v1/chat/", json={"workspace_id": ws_id, "chat_id": chat_id, "message": text, "stream": False, "model": MODEL, **k})
        assert r.status_code == 200, r.text[:300]
        return r.json()["chat_id"]
    chat_id = None
    chat_id = ask("Hello, how are you?")
    found = [{"id": f"p{n}", "content": LETTER[:3000], "metadata": {"source": f"{n}.pdf", "file_path": f"{n}.pdf"}, "score": 0.9} for n in range(8)]
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: (found, []))
    searched = []

    class Library:
        """The search library without the network."""
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def text(self, *a, **k):
            searched.append(a)
            return [{"title": "t", "href": "https://example.com", "body": LETTER}] * 5
    monkeypatch.setattr(chat_api, "DDGS", Library)
    monkeypatch.setattr(chat_api, "wikipedia_search", lambda *a, **k: [])
    ask("What do my documents say about the delivery?")
    ask("What is the weather in Berlin today?", use_web_search=True)
    assert searched, "the stand-in answers the search, no service is asked"
    _side_question(client, ws_id, chat_id)
    assert {w for _, w in asked} == {16384}, asked


def test_the_open_chat_is_the_users_own(account):
    client, ws_id, _ = account
    assert client.post("/api/v1/chat/99999999/open").status_code == 404
    chat_id = client.post("/api/v1/chat/", json={"workspace_id": ws_id, "message": "Hello", "stream": False, "model": MODEL}).json()["chat_id"]
    assert client.post(f"/api/v1/chat/{chat_id}/open").json() == {"kept": False}        # the stand-in has no loaded model
