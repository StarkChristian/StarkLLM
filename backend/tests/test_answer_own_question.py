"""Every answer is stored with its own question, and Stop really ends the model (services/answer_runs.py).

MSI, 2.7.1-t1 (B16): a long answer runs, Stop, at once a new question. Stored were the first question with
"[Generation stopped]" and the second question with the partial answer to the first; the answer to the second was lost.

Everything here goes over real connections: the engine in uvicorn, and a stand-in for Ollama that notices when its
client closes the connection (that is what makes the real Ollama stop computing)."""
import json
import re
import selectors
import socket
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
import requests

LINES = 60


def line(q, i):
    return f"Line {i} of the answer to {q}.\n"


def whole(q, n=LINES):
    return "".join(line(q, i) for i in range(n)).strip()


def _chunk(data: bytes) -> bytes:
    """one piece of a chunked HTTP body"""
    return f"{len(data):x}\r\n".encode() + data + b"\r\n"


class FakeOllama:
    """Streams LINES lines per question. The question's name ("Q-first") selects the pace: gates[name] is an Event the
    answer waits for before its first byte, pace[name] the seconds between two lines."""

    def __init__(self):
        self.pace, self.gates, self.lines = {}, {}, {}
        self.closed, self.asked, self.finished, self.prompts = {}, [], [], {}
        fake = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def do_GET(self):
                self._json({"models": []})

            def _json(self, obj):
                raw = json.dumps(obj).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def gone(self):
                with selectors.DefaultSelector() as sel:   # not select(): more than 1024 files are open in the whole suite
                    sel.register(self.connection, selectors.EVENT_READ)
                    if not sel.select(0):
                        return False
                try:
                    return self.connection.recv(1, socket.MSG_PEEK) == b""
                except OSError:
                    return True

            def pause(self, name, seconds=0.0, gate=None):
                end = time.monotonic() + seconds
                while True:
                    if self.gone():
                        fake.closed.setdefault(name, time.monotonic())
                        return False
                    if gate is not None:
                        if gate.wait(0.02):
                            return True
                    else:
                        left = end - time.monotonic()
                        if left <= 0:
                            return True
                        time.sleep(min(left, 0.02))

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path != "/api/chat" or not body.get("stream"):
                    return self._json({"message": {"content": "ok"}, "embedding": [0.0] * 8})
                users = [m["content"] for m in body["messages"] if m["role"] == "user"]
                name = re.findall(r"Q-\w+", users[-1])[0]
                fake.asked.append(name)
                fake.prompts[name] = body["messages"]
                if not self.pause(name, gate=fake.gates.get(name)) if name in fake.gates else False:
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/x-ndjson")
                # chunked like Ollama itself: without it the client read the stream in 512-byte bursts of about 8
                # lines, so whether a save in between saw one line or eight depended on where a burst began
                self.send_header("Transfer-Encoding", "chunked")
                self.send_header("Connection", "close")
                self.end_headers()
                try:
                    for i in range(fake.lines.get(name, LINES)):
                        self.wfile.write(_chunk((json.dumps({"message": {"content": line(name, i)}}) + "\n").encode()))
                        self.wfile.flush()
                        if not self.pause(name, fake.pace.get(name, 0.0)):
                            return
                    self.wfile.write(_chunk(b'{"done": true, "message": {"content": ""}}\n') + b"0\r\n\r\n")
                    fake.finished.append(name)
                except OSError:
                    fake.closed.setdefault(name, time.monotonic())

        class Server(ThreadingHTTPServer):
            daemon_threads = True
            block_on_close = False
        self.server = Server(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def wait_asked(self, name, seconds=5.0):
        end = time.monotonic() + seconds
        while name not in self.asked and time.monotonic() < end:
            time.sleep(0.02)
        return name in self.asked

    def wait_closed(self, name, seconds=3.0):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if name in self.closed:
                return True
            time.sleep(0.02)
        return False


@pytest.fixture(scope="module")
def engine():
    """The engine as it runs on the PC: the whole app (with its middleware) in uvicorn."""
    import uvicorn
    from app.main import app
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", lifespan="off"))
    t = threading.Thread(target=lambda: server.run(sockets=[sock]), daemon=True)
    t.start()
    end = time.monotonic() + 20
    while not server.started and time.monotonic() < end:
        time.sleep(0.05)
    assert server.started
    yield f"http://127.0.0.1:{sock.getsockname()[1]}"
    server.should_exit = True
    t.join(5)


class Env:
    def __init__(self, url, fake, headers, ws_id):
        self.url, self.fake, self.headers, self.ws_id = url + "/api/v1/chat", fake, headers, ws_id
        self.open = []

    def ask(self, text, chat_id=None, **extra):
        """The response with its body still to be read (as the page and the phone do)."""
        r = requests.post(self.url + "/", headers=self.headers, stream=True, timeout=30, json={
            "workspace_id": self.ws_id, "chat_id": chat_id, "message": text, "stream": True, "model": "m", **extra})
        assert r.status_code == 200, r.text
        return r

    def read_lines(self, r, n):
        """At least n lines of the answer have arrived."""
        got = ""
        pieces = r.iter_content(None)
        self.open.append(pieces)   # a generator that is thrown away closes the connection
        for piece in pieces:
            got += piece.decode()
            if got.count("\n") >= n:
                return got
        return got

    def post(self, path, body, headers=None):
        return requests.post(self.url + path, headers=headers or self.headers, json=body, timeout=30)

    def messages(self, chat_id):
        r = requests.get(f"{self.url}/session/{chat_id}", headers=self.headers, timeout=10)
        assert r.status_code == 200, r.text
        return r.json()["messages"]

    def new_chat(self):
        return requests.post(f"{self.url}/sessions/{self.ws_id}", headers=self.headers, timeout=10).json()["id"]

    def until(self, chat_id, what, seconds=8.0):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            msgs = self.messages(chat_id)
            if what(msgs):
                return msgs
            time.sleep(0.1)
        return self.messages(chat_id)


def _account():
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    name = f"own_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Own question", user_id=u.id)
        db.add(ws)
        db.commit()
        return {"Authorization": f"Bearer {create_access_token({'sub': name})}"}, ws.id
    finally:
        db.close()


@pytest.fixture
def env(engine, monkeypatch):
    from app.api import chat as chat_module
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    fake = FakeOllama()
    monkeypatch.setattr(chat_module.llm_service, "base_url", fake.url)
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(memory_service, "suggest_from_conversation", lambda *a, **k: None)
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    headers, ws_id = _account()
    yield Env(engine, fake, headers, ws_id)
    for g in fake.gates.values():
        g.set()
    fake.server.shutdown()
    fake.server.server_close()


def pairs(msgs):
    """[(question name, what its answer is about)] in the order of the chat; None where there is no answer."""
    out = []
    for m in msgs:
        if m["role"] == "user":
            out.append([re.findall(r"Q-\w+", m["content"])[0], None])
        else:
            about = set(re.findall(r"Q-\w+", m["content"])) or {m["content"]}
            out[-1][1] = about if out[-1][1] is None else out[-1][1] | about | {"SECOND ANSWER"}
    return [tuple(p) for p in out]


# ---------------------------------------------------------------------------------------------------------------
# B16
# ---------------------------------------------------------------------------------------------------------------
def test_stop_then_at_once_a_new_question_as_the_page_of_2_7_does_it(env):
    """Abort, save-partial with what the page had (often only the mark), the next question at once."""
    env.fake.pace["Q-first"] = 0.2
    r = env.ask("Tell me about Q-first.")
    chat = int(r.headers["X-Chat-ID"])
    env.read_lines(r, 2)
    r.close()
    assert env.post("/save-partial", {"chat_id": chat, "content": "*[Generation stopped]*"}).status_code == 200
    second = env.ask("Tell me about Q-second.", chat).text
    time.sleep(1.5)  # the first answer had time to be written under the second question
    msgs = env.messages(chat)
    assert pairs(msgs) == [("Q-first", {"Q-first"}), ("Q-second", {"Q-second"})]
    assert msgs[-1]["content"].strip() == second.strip() == whole("Q-second")
    assert 2 <= msgs[1]["content"].count("Line") < LINES


def test_a_closed_connection_and_at_once_a_new_question_as_the_phone_does_it(env):
    env.fake.pace["Q-first"] = 1.0
    r = env.ask("Tell me about Q-first.")
    chat = int(r.headers["X-Chat-ID"])
    env.read_lines(r, 1)
    r.close()
    env.ask("Tell me about Q-second.", chat).text
    msgs = env.until(chat, lambda m: len(m) == 4)
    assert pairs(msgs) == [("Q-first", {"Q-first"}), ("Q-second", {"Q-second"})]
    assert msgs[-1]["content"].strip() == whole("Q-second")


def test_stop_and_a_new_question_many_times(env):
    chat = None
    for k in range(8):
        env.fake.pace[f"Q-long{k}"] = 0.05
        env.fake.lines[f"Q-short{k}"] = 3
        r = env.ask(f"Tell me about Q-long{k}.", chat, request_id=f"long{k}")
        chat = int(r.headers["X-Chat-ID"])
        env.read_lines(r, 1 + k % 3)
        if k % 2:
            env.post("/stop", {"request_id": f"long{k}"})
            r.close()
        else:
            r.close()
            env.post("/save-partial", {"chat_id": chat, "content": "x"})
        env.ask(f"Tell me about Q-short{k}.", chat).text
    time.sleep(1)
    want = []
    for k in range(8):
        want += [(f"Q-long{k}", {f"Q-long{k}"}), (f"Q-short{k}", {f"Q-short{k}"})]
    msgs = env.messages(chat)
    assert pairs(msgs) == want
    for q, a in zip(msgs[::2], msgs[1::2]):
        assert a["question_id"] == q["id"]


def test_the_new_question_waits_until_the_stopped_answer_is_saved(env, monkeypatch):
    """Stop from one place, the question at the same moment: the prompt of the second has the first's part, in order."""
    env.fake.pace["Q-first"] = 0.1
    r = env.ask("Tell me about Q-first.", request_id="a")
    chat = int(r.headers["X-Chat-ID"])
    env.read_lines(r, 3)
    from app.services import answer_runs
    real = answer_runs.save
    monkeypatch.setattr(answer_runs, "save", lambda *a, **k: (time.sleep(0.8), real(*a, **k))[1])
    t = threading.Thread(target=env.post, args=("/stop", {"request_id": "a"}))
    t.start()
    time.sleep(0.2)
    env.ask("Tell me about Q-second.", chat).text
    t.join()
    roles = [m["role"] for m in env.fake.prompts["Q-second"] if m["role"] != "system"]
    assert roles == ["user", "assistant", "user"]


# ---------------------------------------------------------------------------------------------------------------
# Stop ends the model
# ---------------------------------------------------------------------------------------------------------------
def test_stop_ends_the_models_request_and_saves_what_there_is(env):
    env.fake.pace["Q-first"] = 0.2
    r = env.ask("Tell me about Q-first.", request_id="a")
    chat = int(r.headers["X-Chat-ID"])
    seen = env.read_lines(r, 3)
    t0 = time.monotonic()
    s = env.post("/stop", {"request_id": "a"}).json()
    assert time.monotonic() - t0 < 2
    assert s["stopped"] and s["ended"] and s["chat_id"] == chat
    assert s["question_id"] == int(r.headers["X-Question-ID"])
    assert env.fake.wait_closed("Q-first", 2) and "Q-first" not in env.fake.finished
    msgs = env.messages(chat)
    assert [m["role"] for m in msgs] == ["user", "assistant"]
    assert msgs[1]["id"] == s["message_id"] and msgs[1]["content"] == s["content"]
    assert msgs[1]["content"].startswith(seen.strip())     # nothing the user saw is lost
    assert msgs[1]["question_id"] == msgs[0]["id"] == s["question_id"]


def test_stop_while_the_model_has_not_written_a_word(env):
    """Ollama reads a long prompt: it has not even sent its headers. Stop closes the connection all the same."""
    env.fake.gates["Q-first"] = threading.Event()
    chat = env.new_chat()
    r = env.ask("Tell me about Q-first.", chat, request_id="a")
    end = time.monotonic() + 5
    while "Q-first" not in env.fake.asked and time.monotonic() < end:
        time.sleep(0.02)
    t0 = time.monotonic()
    s = env.post("/stop", {"request_id": "a"}).json()
    assert time.monotonic() - t0 < 2 and s["ended"]
    assert env.fake.wait_closed("Q-first", 2)
    assert "Error" not in r.text                           # a stop is no error
    msgs = env.messages(chat)
    assert [m["content"] for m in msgs][1:] == ["*[Generation stopped]*"]


def test_the_closed_connection_is_seen_before_the_stop(env):
    """The page sends Stop and closes its connection; the closed connection may arrive first."""
    env.fake.pace["Q-first"] = 0.2
    r = env.ask("Tell me about Q-first.", request_id="a")
    chat = int(r.headers["X-Chat-ID"])
    env.read_lines(r, 2)
    r.close()
    env.until(chat, lambda m: len(m) == 2)
    s = env.post("/stop", {"request_id": "a"}).json()
    assert s["stopped"] and s["content"].startswith("Line 0") and s["message_id"] == env.messages(chat)[1]["id"]
    env.fake.gates["Q-second"] = threading.Event()       # ... and before its first word: the mark is stored
    r = env.ask("Tell me about Q-second.", chat, request_id="b")
    assert env.fake.wait_asked("Q-second")
    r.close()
    assert env.fake.wait_closed("Q-second", 2)
    time.sleep(0.3)
    assert env.post("/stop", {"request_id": "b"}).json()["content"] == "*[Generation stopped]*"
    assert len(env.messages(chat)) == 4


def test_stop_does_not_wait_for_a_model_that_cannot_be_woken(env, monkeypatch):
    """Windows: a thread that waits for data does not wake up when its own connection is shut down."""
    from app.api import chat as chat_module
    started = threading.Event()

    def stuck(*a, **k):
        yield line("Q-first", 0)
        started.set()
        time.sleep(8)
        yield line("Q-first", 1)
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", stuck)
    r = env.ask("Tell me about Q-first.", request_id="a")
    assert started.wait(5)
    t0 = time.monotonic()
    s = env.post("/stop", {"request_id": "a"}).json()
    assert time.monotonic() - t0 < 1.5 and s["ended"] and s["content"].strip() == line("Q-first", 0).strip()
    assert r.text.strip() == line("Q-first", 0).strip()


def test_a_client_that_leaves_ends_the_model_also_before_its_first_word(env):
    env.fake.gates["Q-first"] = threading.Event()
    r = env.ask("Tell me about Q-first.")
    chat = int(r.headers["X-Chat-ID"])
    assert env.fake.wait_asked("Q-first")
    r.close()
    assert env.fake.wait_closed("Q-first", 2)
    time.sleep(0.5)
    assert [m["role"] for m in env.messages(chat)] == ["user"]   # nothing written, nobody pressed Stop: nothing saved


def test_a_client_that_leaves_ends_a_model_that_writes_fast(env):
    env.fake.pace["Q-first"] = 0.03
    env.fake.lines["Q-first"] = 400
    r = env.ask("Tell me about Q-first.")
    chat = int(r.headers["X-Chat-ID"])
    env.read_lines(r, 1)
    r.close()
    assert env.fake.wait_closed("Q-first", 4) and "Q-first" not in env.fake.finished
    msgs = env.until(chat, lambda m: len(m) == 2)
    assert pairs(msgs) == [("Q-first", {"Q-first"})]


def test_a_stop_that_comes_before_its_question(env):
    chat = env.new_chat()
    s = env.post("/stop", {"request_id": "early"}).json()
    assert s["stopped"] is False
    assert env.ask("Tell me about Q-first.", chat, request_id="early").text == ""
    assert env.fake.asked == []
    assert [m["content"] for m in env.messages(chat)][1:] == ["*[Generation stopped]*"]
    # the same id again is a new question (the early stop was used up)
    assert env.ask("Tell me about Q-second.", chat, request_id="early").text.strip() == whole("Q-second")


def test_stop_after_the_whole_answer_changes_nothing(env):
    r = env.ask("Tell me about Q-first.", request_id="a")
    chat = int(r.headers["X-Chat-ID"])
    assert r.text.strip() == whole("Q-first")
    env.until(chat, lambda m: len(m) == 2)
    s = env.post("/stop", {"request_id": "a"}).json()
    assert s["stopped"] is False and s["content"].strip() == whole("Q-first")
    env.post("/save-partial", {"chat_id": chat, "content": "Line 0 of"})   # the page's abort came too late
    msgs = env.messages(chat)
    assert len(msgs) == 2 and msgs[1]["content"].strip() == whole("Q-first")


def test_nobody_stops_the_answer_of_another_account(env):
    env.fake.pace["Q-first"] = 0.05
    r = env.ask("Tell me about Q-first.", request_id="a")
    chat = int(r.headers["X-Chat-ID"])
    other, _ = _account()
    assert env.post("/stop", {"request_id": "a"}, other).json()["stopped"] is False
    assert env.post("/save-partial", {"chat_id": chat, "content": "x"}, other).status_code == 404
    assert r.text.strip() == whole("Q-first")


# ---------------------------------------------------------------------------------------------------------------
# two windows, a reload, deleted questions
# ---------------------------------------------------------------------------------------------------------------
def test_two_windows_ask_in_the_same_chat(env):
    """Both answers are whole and stand under their own question, whichever is ready first."""
    env.fake.pace["Q-slow"] = 0.04
    chat = env.new_chat()
    out = {}
    slow = threading.Thread(target=lambda: out.update(slow=env.ask("Tell me about Q-slow.", chat).text))
    slow.start()
    end = time.monotonic() + 5
    while "Q-slow" not in env.fake.asked and time.monotonic() < end:
        time.sleep(0.02)
    out["fast"] = env.ask("Tell me about Q-fast.", chat).text
    slow.join(20)
    msgs = env.until(chat, lambda m: len(m) == 4)
    assert pairs(msgs) == [("Q-slow", {"Q-slow"}), ("Q-fast", {"Q-fast"})]
    assert msgs[1]["content"].strip() == out["slow"].strip() == whole("Q-slow")
    assert msgs[3]["content"].strip() == out["fast"].strip() == whole("Q-fast")


def test_a_question_asked_while_the_first_is_prepared_is_not_answered_twice(env, monkeypatch):
    """The first question is still searched in the documents when the second comes: its prompt ends with itself."""
    from app.services import chat_recall
    hold = threading.Event()
    chat = env.new_chat()
    real_memory = chat_recall.for_answer
    first = threading.Event()

    def slow_memory(*a, **k):
        if not first.is_set():
            first.set()
            hold.wait(5)
        return real_memory(*a, **k)
    monkeypatch.setattr(chat_recall, "for_answer", slow_memory)
    out = {}
    t = threading.Thread(target=lambda: out.update(a=env.ask("Tell me about Q-first.", chat).text))
    t.start()
    assert first.wait(5) or pytest.skip("the memory is not asked for this question")
    # the second question is saved meanwhile, as another worker's request would
    from app.db import models
    from app.db.session import SessionLocal
    db = SessionLocal()
    db.add(models.Message(chat_id=chat, role="user", content="Tell me about Q-second."))
    db.commit()
    db.close()
    hold.set()
    t.join(20)
    assert out["a"].strip() == whole("Q-first")
    msgs = env.until(chat, lambda m: len(m) == 3)
    assert pairs(msgs) == [("Q-first", {"Q-first"}), ("Q-second", None)]


def test_the_page_is_reloaded_while_an_answer_is_written(env):
    env.fake.pace["Q-first"] = 0.1
    r = env.ask("Tell me about Q-first.")
    chat = int(r.headers["X-Chat-ID"])
    seen = env.read_lines(r, 3)
    r.close()                                   # the reload
    # the first line is stored at once (B17): the row is the whole of what was written only when the answer has ended
    msgs = env.until(chat, lambda m: len(m) == 2 and m[1]["status"] != "generating", 4)
    assert pairs(msgs) == [("Q-first", {"Q-first"})] and msgs[1]["content"].startswith(seen.strip())
    env.ask("Tell me about Q-second.", chat).text
    assert pairs(env.messages(chat)) == [("Q-first", {"Q-first"}), ("Q-second", {"Q-second"})]


def test_the_answer_to_a_deleted_question_is_not_put_under_the_next_one(env):
    """"Try again" and "Edit" delete the question; SQLite gives its id to the next message."""
    env.fake.pace["Q-first"] = 0.05
    r = env.ask("Tell me about Q-first.")
    chat = int(r.headers["X-Chat-ID"])
    env.read_lines(r, 2)
    assert env.post("/truncate", {"chat_id": chat, "keep_count": 0}).status_code == 200
    second = env.ask("Tell me about Q-second.", chat).text
    assert second.strip() == whole("Q-second")
    assert env.fake.wait_closed("Q-first", 2)
    time.sleep(0.5)
    assert pairs(env.messages(chat)) == [("Q-second", {"Q-second"})]


def test_a_comparison_is_stopped_and_never_saved(env):
    chat_r = env.ask("Tell me about Q-first.")
    chat = int(chat_r.headers["X-Chat-ID"])
    assert chat_r.text.strip() == whole("Q-first")
    env.until(chat, lambda m: len(m) == 2)
    env.fake.pace["Q-first"] = 0.1
    r = env.ask("Tell me about Q-first.", chat, compare=True, request_id="c")
    seen = env.read_lines(r, 2)
    assert env.post("/stop", {"request_id": "c"}).json()["stopped"], seen
    assert env.fake.wait_closed("Q-first", 2)
    assert len(env.messages(chat)) == 2


def test_save_partial_names_its_question(env):
    env.fake.lines["Q-first"] = env.fake.lines["Q-second"] = 2
    chat = env.new_chat()
    q1 = int(env.ask("Tell me about Q-first.", chat).headers["X-Question-ID"])
    env.ask("Tell me about Q-second.", chat).text
    time.sleep(0.3)
    env.post("/save-partial", {"chat_id": chat, "content": "late part of Q-first", "question_id": q1})
    assert pairs(env.until(chat, lambda m: len(m) == 4)) == [("Q-first", {"Q-first"}), ("Q-second", {"Q-second"})]
    assert env.post("/save-partial", {"chat_id": chat, "content": "x", "question_id": 10 ** 9}).status_code == 404


def test_the_note_of_the_page_is_added_to_the_stopped_answer(env):
    env.fake.pace["Q-first"] = 0.2
    r = env.ask("Tell me about Q-first.", request_id="a")
    chat = int(r.headers["X-Chat-ID"])
    env.read_lines(r, 2)
    s = env.post("/stop", {"request_id": "a"}).json()
    env.post("/save-partial", {"chat_id": chat, "question_id": s["question_id"],
                               "content": s["content"] + "\n\n*[Response timed out]*"})
    msgs = env.messages(chat)
    assert len(msgs) == 2 and msgs[1]["content"].endswith("*[Response timed out]*")
    assert msgs[1]["status"] == "stopped"


def test_an_answer_the_page_ended_as_too_slow_is_stored_as_slow_and_not_as_stopped_by_the_user(env):
    # after a reload the chat said "You stopped this answer." under an answer that took too long (slow_answer.py)
    from app.services import slow_answer
    env.fake.pace["Q-first"] = 0.2
    r = env.ask("Tell me about Q-first.", request_id="a")
    chat = int(r.headers["X-Chat-ID"])
    env.read_lines(r, 2)
    s = env.post("/stop", {"request_id": "a"}).json()
    note = slow_answer.note("en", cut=True)
    assert env.post("/save-partial", {"chat_id": chat, "question_id": s["question_id"], "reason": "slow",
                                      "content": s["content"] + "\n\n" + note}).status_code == 200
    msgs = env.messages(chat)
    assert len(msgs) == 2 and msgs[1]["status"] == "slow" and msgs[1]["content"].endswith(note)
    # any other reason is a stop of the user, as before
    from app.services import answer_runs
    assert answer_runs.ended_as("slow", "stopped") == "slow" and answer_runs.ended_as("slow") == "slow"
    assert answer_runs.ended_as(None) == "stopped" and answer_runs.ended_as("x", "error") == "error"


def test_save_partial_in_a_chat_without_a_question(env):
    chat = env.new_chat()
    r = env.post("/save-partial", {"chat_id": chat, "content": "kept"})
    assert r.status_code == 200 and [m["content"] for m in env.messages(chat)] == ["kept"]


# ---------------------------------------------------------------------------------------------------------------
# a question about an image
# ---------------------------------------------------------------------------------------------------------------
def test_stop_of_an_image_question(env, monkeypatch):
    from app.services import image_question as iq
    monkeypatch.setattr(iq, "prepare_image", lambda data: ("aGk=", {}))
    monkeypatch.setattr(iq, "choose_model", lambda *a, **k: "vision")
    env.fake.pace["Q-image"] = 0.1
    r = requests.post(env.url + "/image", headers=env.headers, stream=True, timeout=30,
                      data={"workspace_id": env.ws_id, "message": "What is Q-image?", "request_id": "i"},
                      files={"image": ("a.png", b"x", "image/png")})
    chat = int(r.headers["X-Chat-ID"])
    env.read_lines(r, 2)
    assert env.post("/stop", {"request_id": "i"}).json()["ended"]
    assert env.fake.wait_closed("Q-image", 2)
    env.ask("Tell me about Q-second.", chat).text
    assert pairs(env.messages(chat)) == [("Q-image", {"Q-image"}), ("Q-second", {"Q-second"})]


# ---------------------------------------------------------------------------------------------------------------
# the parts
# ---------------------------------------------------------------------------------------------------------------
def test_the_memory_of_early_stops_is_bounded_and_per_account():
    from app.services import answer_runs
    for i in range(answer_runs.MAX_EARLY_STOPS + 50):
        answer_runs.stop_request(1, f"r{i}")
    assert len(answer_runs._early_stops) == answer_runs.MAX_EARLY_STOPS
    run = answer_runs.register(answer_runs.AnswerRun(1, 2, request_id=f"r{answer_runs.MAX_EARLY_STOPS + 49}"))
    assert not run.stopped
    run.finish()
    answer_runs._early_stops.clear()
    answer_runs._recent.clear()


def test_no_run_is_left_after_an_answer_or_a_failure(env):
    from app.services import answer_runs
    env.ask("Tell me about Q-first.").text
    env.fake.gates["Q-gone"] = threading.Event()
    r = env.ask("Tell me about Q-gone.")
    r.close()                                  # perhaps before the model was asked
    end = time.monotonic() + 3
    while answer_runs._runs and time.monotonic() < end:
        time.sleep(0.05)
    assert answer_runs._runs == {}


def test_an_older_database_gets_the_column(tmp_path):
    import sqlalchemy as sa
    from app.db.schema import ensure_schema
    e = sa.create_engine(f"sqlite:///{tmp_path}/old.db")
    with e.begin() as c:
        c.execute(sa.text("CREATE TABLE messages (id INTEGER PRIMARY KEY, chat_id INTEGER, role TEXT, content TEXT)"))
    ensure_schema(e)
    assert "question_id" in {c["name"] for c in sa.inspect(e).get_columns("messages")}
