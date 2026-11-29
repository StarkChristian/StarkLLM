"""An answer is written to the end although its asker left (services/answer_runs.py, docs/phone-answer-api.md).

The phone loses its connection, the user leaves the app, iOS gives ~30 s in the background: the model goes on, the
whole answer is saved once and the chat fetch shows it (meanwhile, the growing answer with status "generating"). Only
an explicit stop ends the answer early. The request goes through the real ASGI app; the client "leaves" by sending
http.disconnect after the first pieces, as a server does when the connection is gone."""
import asyncio
import json
import threading
import time
import uuid

import pytest

# whole lines: the sanitizer holds back an unfinished sentence
PIECES = [f"Line {i} of the answer.\n" for i in range(12)]


@pytest.fixture
def env(monkeypatch):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    name = f"disc_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Disconnect", user_id=u.id)
        db.add(ws)
        db.commit()
        ws_id = ws.id
    finally:
        db.close()
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))

    model = {"delay": 0.05, "given": 0, "closed": False, "gate": None}

    def generate_chat(model_name, messages, stream=False, options=None, *a, **k):
        if not stream:
            return {"message": {"content": "".join(PIECES).strip()}}

        def gen():
            try:
                for p in PIECES:
                    if model["gate"] is not None:
                        model["gate"].wait(10)
                    time.sleep(model["delay"])
                    model["given"] += 1
                    yield p
            finally:
                model["closed"] = True
        return gen()
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", generate_chat)
    token = create_access_token({"sub": name})
    headers = {"Authorization": f"Bearer {token}"}
    client = TestClient(app)
    return {"app": app, "client": client, "headers": headers, "token": token, "ws_id": ws_id, "model": model}


async def _ask(env, body, leave_after=None, on_piece=None):
    """POST /api/v1/chat/ through the ASGI app; leave_after pieces, the client goes away (http.disconnect)."""
    raw = json.dumps(body).encode()
    scope = {
        "type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"}, "http_version": "1.1",
        "method": "POST", "scheme": "http", "path": "/api/v1/chat/", "raw_path": b"/api/v1/chat/",
        "root_path": "", "query_string": b"", "server": ("testserver", 80), "client": ("127.0.0.1", 5000),
        "headers": [(b"host", b"testserver"), (b"content-type", b"application/json"),
                    (b"content-length", str(len(raw)).encode()),
                    (b"authorization", f"Bearer {env['token']}".encode())],
    }
    gone = asyncio.Event()
    state = {"sent": False, "pieces": [], "headers": {}}

    async def receive():
        if not state["sent"]:
            state["sent"] = True
            return {"type": "http.request", "body": raw, "more_body": False}
        await gone.wait()
        return {"type": "http.disconnect"}

    async def send(msg):
        if gone.is_set():
            raise OSError("the client is gone")
        if msg["type"] == "http.response.start":
            state["headers"] = {k.decode().lower(): v.decode() for k, v in msg.get("headers", [])}
            state["status"] = msg["status"]
        elif msg["type"] == "http.response.body" and msg.get("body"):
            state["pieces"].append(msg["body"].decode())
            if on_piece:
                await on_piece(state)
            if leave_after is not None and len(state["pieces"]) >= leave_after:
                gone.set()

    try:
        await asyncio.wait_for(env["app"](scope, receive, send), 15)
    except OSError:
        pass
    return state


def _ask_sync(env, body, **kw):
    return asyncio.run(_ask(env, body, **kw))


def _session(env, chat_id):
    r = env["client"].get(f"/api/v1/chat/session/{chat_id}", headers=env["headers"])
    assert r.status_code == 200, r.text
    return r.json()


def _wait_done(chat_id, timeout=10):
    from app.services import answer_runs
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not answer_runs.active(chat_id):
            return
        time.sleep(0.02)
    raise AssertionError("the answer is still being written")


def _assistants(env, chat_id):
    return [m for m in _session(env, chat_id)["messages"] if m["role"] == "assistant"]


FULL = "".join(PIECES).rstrip()  # the sanitizer drops the last line break


def test_the_whole_answer_is_saved_when_the_client_leaves(env):
    st = _ask_sync(env, {"workspace_id": env["ws_id"], "message": "Tell me a long story.", "stream": True},
                   leave_after=2)
    chat_id = int(st["headers"]["x-chat-id"])
    assert len(st["pieces"]) <= 3, st["pieces"]        # the client got only the start
    _wait_done(chat_id)
    assert env["model"]["given"] == len(PIECES)       # the model was read to the end
    answers = _assistants(env, chat_id)
    assert [a["content"].strip() for a in answers] == [FULL.strip()]
    assert answers[0]["status"] == "complete" and answers[0]["id"]
    s = _session(env, chat_id)
    assert s["generating"] is False and s["answer_status"] == "complete"


def test_a_client_that_stays_gets_the_whole_answer_saved_once(env):
    st = _ask_sync(env, {"workspace_id": env["ws_id"], "message": "Short one.", "stream": True})
    chat_id = int(st["headers"]["x-chat-id"])
    assert "".join(st["pieces"]) == FULL               # the response format is unchanged: the plain text
    _wait_done(chat_id)
    assert [a["content"] for a in _assistants(env, chat_id)] == [FULL]


def test_the_chat_fetch_shows_the_answer_while_it_is_written(env):
    from app.services import answer_runs
    env["model"]["gate"] = gate = threading.Event()
    gate.set()
    seen = {}

    async def on_piece(state):
        if len(state["pieces"]) == 3 and not seen:
            gate.clear()                                 # the model pauses after the third piece
            chat_id = int(state["headers"]["x-chat-id"])
            seen["s"] = await asyncio.to_thread(_session, env, chat_id)
            gate.set()

    st = _ask_sync(env, {"workspace_id": env["ws_id"], "message": "Slow answer please.", "stream": True},
                   leave_after=3, on_piece=on_piece)
    chat_id = int(st["headers"]["x-chat-id"])
    s = seen["s"]
    assert s["generating"] is True and s["answer_status"] == "generating"
    last = s["messages"][-1]
    assert last["role"] == "assistant" and last["status"] == "generating" and last["id"] is None
    assert last["content"].startswith("Line 0 of the answer.\nLine 1 of the answer.\n")
    assert [m["role"] for m in s["messages"]] == ["user", "assistant"]
    _wait_done(chat_id)
    s = _session(env, chat_id)
    assert s["generating"] is False
    assert [(m["role"], m["status"]) for m in s["messages"]] == [("user", "complete"), ("assistant", "complete")]
    assert s["messages"][-1]["content"] == FULL
    assert answer_runs.latest(chat_id).message_id == s["messages"][-1]["id"]


def test_the_explicit_stop_still_stops_the_answer(env):
    env["model"]["delay"] = 0.1
    result = {}

    async def on_piece(state):
        if len(state["pieces"]) == 2 and not result:
            chat_id = int(state["headers"]["x-chat-id"])
            r = await asyncio.to_thread(env["client"].post, f"/api/v1/chat/session/{chat_id}/stop",
                                        headers=env["headers"])
            result["r"] = r

    st = _ask_sync(env, {"workspace_id": env["ws_id"], "message": "Stop me.", "stream": True}, on_piece=on_piece)
    chat_id = int(st["headers"]["x-chat-id"])
    r = result["r"]
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["stopped"] is True and body["generating"] is False and body["answer_status"] == "stopped"
    _wait_done(chat_id)
    assert env["model"]["given"] < len(PIECES)         # the model was not read to the end
    assert env["model"]["closed"] is True              # and its stream was closed (Ollama stops too)
    answers = _assistants(env, chat_id)
    assert len(answers) == 1 and answers[0]["status"] == "stopped"
    assert answers[0]["id"] == body["message_id"]
    assert answers[0]["content"].startswith("Line 0 of the answer.\nLine 1") and answers[0]["content"].strip() != FULL.strip()


def test_stop_without_an_answer_being_written_is_no_error_and_needs_the_own_chat(env):
    st = _ask_sync(env, {"workspace_id": env["ws_id"], "message": "Hi.", "stream": True})
    chat_id = int(st["headers"]["x-chat-id"])
    _wait_done(chat_id)
    r = env["client"].post(f"/api/v1/chat/session/{chat_id}/stop", headers=env["headers"])
    assert r.status_code == 200 and r.json()["stopped"] is False
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    other = f"disc_o_{uuid.uuid4().hex[:6]}"
    db = SessionLocal()
    try:
        db.add(models.User(username=other, hashed_password=get_password_hash("y" * 12)))
        db.commit()
    finally:
        db.close()
    r = env["client"].post(f"/api/v1/chat/session/{chat_id}/stop",
                           headers={"Authorization": f"Bearer {create_access_token({'sub': other})}"})
    assert r.status_code == 404


def test_the_desktop_stop_with_save_partial_saves_once_and_stops(env):
    """The desktop's Stop: the fetch is aborted (a disconnect), then /save-partial with the text the user saw."""
    env["model"]["delay"] = 0.1
    st = _ask_sync(env, {"workspace_id": env["ws_id"], "message": "Desktop stop.", "stream": True}, leave_after=2)
    chat_id = int(st["headers"]["x-chat-id"])
    shown = "".join(st["pieces"])
    r = env["client"].post("/api/v1/chat/save-partial", headers=env["headers"],
                           json={"chat_id": chat_id, "content": shown})
    assert r.status_code == 200, r.text
    _wait_done(chat_id)
    assert env["model"]["given"] < len(PIECES)
    answers = _assistants(env, chat_id)
    assert [(a["content"], a["status"]) for a in answers] == [(shown.strip(), "stopped")]


def test_save_partial_after_the_answer_was_saved_adds_no_second_answer(env):
    st = _ask_sync(env, {"workspace_id": env["ws_id"], "message": "Quick.", "stream": True}, leave_after=1)
    chat_id = int(st["headers"]["x-chat-id"])
    _wait_done(chat_id)
    r = env["client"].post("/api/v1/chat/save-partial", headers=env["headers"],
                           json={"chat_id": chat_id, "content": "Line 0 of the answer."})
    assert r.status_code == 200
    answers = _assistants(env, chat_id)
    assert [a["content"] for a in answers] == [FULL] and r.json()["message_id"] == answers[0]["id"]


def test_a_compared_answer_is_written_but_not_saved_after_a_disconnect(env):
    first = env["client"].post("/api/v1/chat/", headers=env["headers"],
                               json={"workspace_id": env["ws_id"], "message": "Capital of Italy?", "stream": False})
    chat_id = int(first.headers["X-Chat-ID"])
    before = _assistants(env, chat_id)
    st = _ask_sync(env, {"workspace_id": env["ws_id"], "chat_id": chat_id, "message": "Capital of Italy?",
                         "stream": True, "compare": True, "model": "model-b"}, leave_after=2)
    _wait_done(chat_id)
    assert env["model"]["given"] == len(PIECES)
    assert [(a["id"], a["content"]) for a in _assistants(env, chat_id)] == [(b["id"], b["content"]) for b in before]
    s = _session(env, chat_id)
    assert s["generating"] is False


def test_a_new_question_ends_the_answer_left_behind_and_keeps_the_order(env):
    env["model"]["delay"] = 0.1
    st = _ask_sync(env, {"workspace_id": env["ws_id"], "message": "First question.", "stream": True}, leave_after=2)
    chat_id = int(st["headers"]["x-chat-id"])
    env["model"]["delay"] = 0.0
    st2 = _ask_sync(env, {"workspace_id": env["ws_id"], "chat_id": chat_id, "message": "Second question.",
                          "stream": True})
    _wait_done(chat_id)
    msgs = [(m["role"], m["status"]) for m in _session(env, chat_id)["messages"]]
    assert msgs == [("user", "complete"), ("assistant", "stopped"), ("user", "complete"), ("assistant", "complete")]
    assert "".join(st2["pieces"]) == FULL


def test_the_time_limit_ends_an_endless_answer(env, monkeypatch):
    from app.services import answer_runs
    monkeypatch.setattr(answer_runs, "ANSWER_MAX_SECONDS", 0.15)
    env["model"]["delay"] = 0.05
    st = _ask_sync(env, {"workspace_id": env["ws_id"], "message": "Endless.", "stream": True}, leave_after=1)
    chat_id = int(st["headers"]["x-chat-id"])
    _wait_done(chat_id)
    assert env["model"]["given"] < len(PIECES)
    answers = _assistants(env, chat_id)
    assert len(answers) == 1 and answers[0]["status"] == "stopped"


def test_an_error_of_the_model_is_shown_but_not_saved_as_the_answer(env, monkeypatch):
    from app.api import chat as chat_module

    def broken(*a, **k):
        def gen():
            yield "Half an "
            raise RuntimeError("Ollama went away")
        return gen()
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", broken)
    st = _ask_sync(env, {"workspace_id": env["ws_id"], "message": "Break.", "stream": True})
    chat_id = int(st["headers"]["x-chat-id"])
    _wait_done(chat_id)
    assert "Error generating response: Ollama went away" in "".join(st["pieces"])
    answers = _assistants(env, chat_id)
    assert len(answers) == 1 and answers[0]["status"] == "error"
    assert "Error generating" not in answers[0]["content"]
    s = _session(env, chat_id)
    assert s["answer_status"] == "error" and "Ollama went away" in s["answer_error"]


def test_the_messages_route_has_the_status_too(env):
    st = _ask_sync(env, {"workspace_id": env["ws_id"], "message": "Status?", "stream": True})
    chat_id = int(st["headers"]["x-chat-id"])
    _wait_done(chat_id)
    r = env["client"].get(f"/api/v1/chat/messages/{chat_id}", headers=env["headers"])
    assert [m["status"] for m in r.json()] == ["complete", "complete"]
