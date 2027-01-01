"""The live text route (api/voice_live.py): a logged-in user gets a ticket, the ticket goes in the first message (never
in the address), works once and only for a few seconds, only this PC's pages may connect, one session per account,
and a whole session gives the written text and "done". The speech engine is a fake: no model is loaded."""
import asyncio
import inspect
import json
import threading
import uuid

import numpy as np
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.api import voice_live as R
from app.api.auth import create_access_token, get_password_hash
from app.db import models
from app.db.session import SessionLocal
from app.main import app
from app.services import dictation as D
from app.services import live_dictation as L
from app.services import live_engines as E
from app.services import speech_models as S

client = TestClient(app)
RATE = L.RATE


class FakeWindow:
    """One word per second of sound: " w0" in the first second, " w1" in the next, and so on."""
    fail = None

    def __init__(self, name="base"):
        self.name = name

    def words(self, audio, language, prompt="", names=""):
        if FakeWindow.fail:
            raise FakeWindow.fail
        return [L.Word(f" w{i}", float(i), i + 0.5) for i in range(int(len(audio) / RATE))]

    def language(self, audio, languages, recent=None, seconds=0.0):
        return {"language": languages[0], "uncertain": False, "alternatives": languages[1:], "outside": False}


@pytest.fixture(autouse=True)
def fake(monkeypatch):
    FakeWindow.fail = None
    monkeypatch.setattr(E, "WhisperWindow", FakeWindow)
    monkeypatch.setattr(D, "_speech", lambda audio: [(0, len(audio))] if len(audio) and np.any(audio) else [])
    monkeypatch.setattr(S, "here", lambda name: name == "base")
    monkeypatch.setattr(L, "TICK_SECONDS", 0.01)


def _user():
    name = f"live_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        db.add(models.User(username=name, hashed_password=get_password_hash("x" * 12)))
        db.commit()
    finally:
        db.close()
    return {"Authorization": f"Bearer {create_access_token({'sub': name})}"}


def _ticket(headers, **body):
    r = client.post("/api/v1/voice/live", headers=headers, json={"languages": "de", **body})
    assert r.status_code == 200, r.text
    return r.json()


def _second():
    return np.full(RATE, 1000, dtype="<i2").tobytes()


def _refused(session, ticket, **connect):
    with pytest.raises(WebSocketDisconnect) as e:
        with client.websocket_connect(f"/api/v1/voice/live/{session}", **connect) as ws:
            ws.send_text(json.dumps({"ticket": ticket}))
            ws.receive_json()
    return e.value.code


def test_a_ticket_needs_a_logged_in_user():
    assert client.post("/api/v1/voice/live", json={}).status_code == 401
    t = _ticket(_user())
    assert t["session"] and t["ticket"] and t["languages"] == ["de"] and t["model"] == "base" and t["rate"] == 16000
    assert any(p.endswith("/voice/live") for p in app.openapi()["paths"])


def test_a_whole_session_gives_the_text_once_and_done():
    t = _ticket(_user())
    with client.websocket_connect(f"/api/v1/voice/live/{t['session']}") as ws:
        ws.send_text(json.dumps({"ticket": t["ticket"]}))
        assert ws.receive_json()["type"] == "ready"
        for _ in range(3):
            ws.send_bytes(_second())
        ws.send_text(json.dumps({"type": "stop"}))
        events = []
        while not events or events[-1]["type"] != "done":
            events.append(ws.receive_json())
    commits = [e for e in events if e["type"] == "commit"]
    assert " ".join(c["text"] for c in commits) == "w0 w1 w2"
    assert [c["seg"] for c in commits] == list(range(len(commits)))
    assert not [e for e in events if e["type"] == "error"]


def test_a_ticket_works_once():
    t = _ticket(_user())
    with client.websocket_connect(f"/api/v1/voice/live/{t['session']}") as ws:
        ws.send_text(json.dumps({"ticket": t["ticket"]}))
        assert ws.receive_json()["type"] == "ready"
        ws.send_text(json.dumps({"type": "stop"}))
        while ws.receive_json()["type"] != "done":
            pass
    assert _refused(t["session"], t["ticket"]) == R.POLICY


def test_a_wrong_ticket_is_refused_and_the_right_one_is_gone_too():
    t = _ticket(_user())
    assert _refused(t["session"], "not-the-ticket") == R.POLICY
    assert _refused(t["session"], t["ticket"]) == R.POLICY


def test_an_old_ticket_is_refused(monkeypatch):
    monkeypatch.setattr(R, "TICKET_SECONDS", -1.0)
    t = _ticket(_user())
    assert _refused(t["session"], t["ticket"]) == R.POLICY


def test_another_web_site_cannot_connect():
    t = _ticket(_user())
    assert _refused(t["session"], t["ticket"], headers={"origin": "http://example.com"}) == R.POLICY


def test_a_new_ticket_ends_the_older_one():
    h = _user()
    old = _ticket(h)
    new = _ticket(h)
    assert _refused(old["session"], old["ticket"]) == R.POLICY
    with client.websocket_connect(f"/api/v1/voice/live/{new['session']}") as ws:
        ws.send_text(json.dumps({"ticket": new["ticket"]}))
        assert ws.receive_json()["type"] == "ready"


def test_the_ticket_is_never_read_from_the_address():
    source = inspect.getsource(R)
    assert "query_params" not in source and "Query(" not in source


def test_a_message_too_large_closes_the_session():
    t = _ticket(_user())
    with pytest.raises(WebSocketDisconnect) as e:
        with client.websocket_connect(f"/api/v1/voice/live/{t['session']}") as ws:
            ws.send_text(json.dumps({"ticket": t["ticket"]}))
            ws.receive_json()
            ws.send_bytes(b"\0" * (R.MAX_MESSAGE_BYTES + 2))
            while True:
                ws.receive_json()
    assert e.value.code == R.TOO_BIG


def test_without_a_speech_model_the_page_hears_why():
    FakeWindow.fail = S.NoModel("small")
    t = _ticket(_user())
    with client.websocket_connect(f"/api/v1/voice/live/{t['session']}") as ws:
        ws.send_text(json.dumps({"ticket": t["ticket"]}))
        assert ws.receive_json()["type"] == "ready"
        ws.send_bytes(_second())
        assert ws.receive_json() == {"type": "error", "code": "no_model"}


def test_nothing_of_the_sound_or_the_text_is_written_or_logged():
    for module in (R, L, E):
        source = inspect.getsource(module)
        assert "open(" not in source and "tempfile" not in source
    assert "logger.info" not in inspect.getsource(R)


def test_the_engine_says_that_it_can_tell_where_a_turn_ends():
    # the page offers "Send when I stop speaking" only after this answer; an older engine has none
    assert client.get("/api/v1/voice/live").status_code == 401
    r = client.get("/api/v1/voice/live", headers=_user())
    assert r.status_code == 200 and r.json() == {"turns": True}


def test_with_turns_the_page_hears_where_speech_starts_and_the_turn_ends(monkeypatch):
    from app.services import turn_detection as T
    monkeypatch.setattr(T, "make_detector", lambda: (lambda frame: float(np.abs(frame).max() > 0.01)))
    t = _ticket(_user(), turns=True)
    with client.websocket_connect(f"/api/v1/voice/live/{t['session']}") as ws:
        ws.send_text(json.dumps({"ticket": t["ticket"]}))
        assert ws.receive_json()["type"] == "ready"
        ws.send_bytes(_second())
        ws.send_bytes(np.zeros(int(1.5 * RATE), dtype="<i2").tobytes())     # the long pause is 1.2 s
        ws.send_text(json.dumps({"type": "stop"}))
        events = []
        while not events or events[-1]["type"] != "done":
            events.append(ws.receive_json())
    speech = [e for e in events if e["type"] == "speech"]
    assert speech == [{"type": "speech", "state": "start", "at": 0.0}, {"type": "speech", "state": "end", "at": 1.024}]
    # without asking, nothing changes for dictation
    t = _ticket(_user())
    with client.websocket_connect(f"/api/v1/voice/live/{t['session']}") as ws:
        ws.send_text(json.dumps({"ticket": t["ticket"]}))
        ws.receive_json()
        ws.send_bytes(_second())
        ws.send_text(json.dumps({"type": "stop"}))
        events = []
        while not events or events[-1]["type"] != "done":
            events.append(ws.receive_json())
    assert not [e for e in events if e["type"] == "speech"]


# --- the page closes the connection while the engine sends: a normal end (no server needed) ---

class GoneSocket:
    """A WebSocket whose page has left: every send fails as a closed connection does; nothing more comes in."""

    def __init__(self, error):
        self.error, self.sent, self.closed = error, [], False

    async def receive(self):
        await asyncio.Event().wait()          # the page sends nothing more

    async def send_json(self, event):
        self.sent.append(event)
        raise self.error

    async def close(self, code=1000):
        self.closed = True
        raise RuntimeError('Cannot call "send" once a close message has been sent.')


class TickingTalk:
    def has_new(self):
        return True

    def tick(self):
        return [{"type": "partial", "seg": 0, "text": "x"}]


@pytest.mark.parametrize("error", [WebSocketDisconnect(code=1006), ConnectionResetError(), RuntimeError("closed")])
def test_a_page_that_leaves_while_a_pass_is_sent_ends_the_session_quietly(monkeypatch, caplog, error):
    monkeypatch.setattr(L, "TICK_SECONDS", 0.001)
    ws = GoneSocket(error)
    with caplog.at_level("ERROR"):
        asyncio.run(asyncio.wait_for(R._run(ws, TickingTalk(), 1, "s"), 5))   # returns, raises nothing
    assert ws.sent == [{"type": "partial", "seg": 0, "text": "x"}], "no error or done is sent to a page that has gone"
    assert not [r for r in caplog.records if r.levelname == "ERROR"], "a normal close is not logged as a failure"


class StopSocket:
    """A page that says "stop" while a pass is still running."""

    def __init__(self, talk):
        self.talk, self.sent, self.closed = talk, [], False

    async def receive(self):
        await asyncio.to_thread(self.talk.started.wait, 5)
        threading.Timer(0.05, self.talk.release.set).start()   # the pass ends only after "stop" has arrived
        return {"type": "websocket.receive", "text": json.dumps({"type": "stop"})}

    async def send_json(self, event):
        self.sent.append(event)

    async def close(self, code=1000):
        self.closed = True


class SlowTalk:
    def __init__(self):
        self.started, self.release, self.asked = threading.Event(), threading.Event(), 0

    def has_new(self):
        self.asked += 1
        return self.asked == 1

    def tick(self):
        self.started.set()
        self.release.wait(5)
        return [{"type": "commit", "seg": 0, "text": "w1"}]

    def finish(self):
        return [{"type": "commit", "seg": 1, "text": "w2"}]


def test_the_words_of_a_pass_that_runs_when_the_page_says_stop_are_not_lost(monkeypatch):
    monkeypatch.setattr(L, "TICK_SECONDS", 0.001)
    talk = SlowTalk()
    ws = StopSocket(talk)
    asyncio.run(asyncio.wait_for(R._run(ws, talk, 1, "s"), 5))
    assert [e.get("text") for e in ws.sent] == ["w1", "w2", None] and ws.sent[-1] == {"type": "done"} and ws.closed


def test_sending_to_a_closed_page_is_a_normal_end_and_closing_it_again_is_harmless():
    ws = GoneSocket(WebSocketDisconnect(code=1006))
    with pytest.raises(R._Gone):
        asyncio.run(R._send(ws, {"type": "done"}))
    asyncio.run(R._close(ws))                 # no error
    assert ws.closed


class SpeakingSocket(GoneSocket):
    """The page sends one message of sound, then has left by the time the engine answers it."""

    def __init__(self, error):
        super().__init__(error)
        self.given = False

    async def receive(self):
        if not self.given:
            self.given = True
            return {"type": "websocket.receive", "bytes": b"\0\0" * 1600}
        await asyncio.Event().wait()


class TurnTalk:
    def feed(self, data):
        return [{"type": "speech", "state": "start", "at": 0.0}]

    def too_long(self):
        return False

    def has_new(self):
        return False


# --- a page that sends nothing: the session ends by time, and a newer session ends it at once ---

class SilentSocket:
    """A page that keeps the connection but sends nothing (a stuck or sleeping tab)."""

    def __init__(self):
        self.sent, self.closed, self.waits, self.cancelled = [], False, 0, 0

    async def receive(self):
        self.waits += 1
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            self.cancelled += 1
            raise

    async def send_json(self, event):
        self.sent.append(event)

    async def close(self, code=1000):
        self.closed = True


class QuietTalk:
    def has_new(self):
        return False


def test_a_page_that_leaves_while_a_turn_event_is_sent_ends_the_session_quietly(monkeypatch, caplog):
    monkeypatch.setattr(L, "TICK_SECONDS", 0.001)
    monkeypatch.setitem(R._current, 1, "s")
    ws = SpeakingSocket(WebSocketDisconnect(code=1006))
    with caplog.at_level("ERROR"):
        asyncio.run(asyncio.wait_for(R._run(ws, TurnTalk(), 1, "s"), 5))
    assert ws.sent == [{"type": "speech", "state": "start", "at": 0.0}]
    assert not [r for r in caplog.records if r.levelname == "ERROR"]


def test_a_page_that_sends_nothing_is_ended_after_a_while(monkeypatch):
    monkeypatch.setattr(R, "QUIET_SECONDS", 0.05)
    monkeypatch.setattr(R, "CHECK_SECONDS", 0.01)
    monkeypatch.setitem(R._current, 991, "s")
    ws = SilentSocket()
    asyncio.run(asyncio.wait_for(R._run(ws, QuietTalk(), 991, "s"), 5))
    assert ws.sent == [{"type": "error", "code": "quiet"}, {"type": "done"}] and ws.closed
    assert ws.waits == 1 and ws.cancelled == 1, "one wait for the page, given up at the end; no message is lost"


def test_a_newer_session_ends_one_whose_page_sends_nothing(monkeypatch):
    monkeypatch.setattr(R, "QUIET_SECONDS", 60)
    monkeypatch.setattr(R, "CHECK_SECONDS", 0.01)
    monkeypatch.setitem(R._current, 992, "newer")
    ws = SilentSocket()
    asyncio.run(asyncio.wait_for(R._run(ws, QuietTalk(), 992, "s"), 5))
    assert ws.sent == [{"type": "error", "code": "replaced"}, {"type": "done"}] and ws.closed
