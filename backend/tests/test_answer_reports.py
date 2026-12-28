"""Report an answer (services/answer_reports.py, api/answer_reports.py): marked on this computer, nothing sent. The
contract of the phone (Line E's design note, build plan 2): PUT and DELETE /api/v1/chat/message/{id}/report, the
report in each message of GET /api/v1/chat/session/{id}, separate from the thumbs."""
import json
import uuid

import pytest
from fastapi.testclient import TestClient

from app.api.auth import create_access_token, get_password_hash
from app.db import models
from app.db.session import SessionLocal
from app.main import app
from app.services import answer_reports

client = TestClient(app)


@pytest.fixture
def chats():
    """Two accounts, each with a chat of one question and one answer."""
    ids = {}
    db = SessionLocal()
    try:
        for who in ("me", "other"):
            name = f"report_{who}_{uuid.uuid4().hex[:8]}"
            u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
            db.add(u); db.commit()
            ws = models.Workspace(name=f"Reports {who}", user_id=u.id); db.add(ws); db.commit()
            chat = models.Chat(workspace_id=ws.id, title="A question"); db.add(chat); db.commit()
            q = models.Message(chat_id=chat.id, role="user", content="Is this letter real?"); db.add(q)
            a = models.Message(chat_id=chat.id, role="assistant", content="An answer that may be wrong."); db.add(a)
            db.commit()
            ids[who] = {"chat": chat.id, "q": q.id, "a": a.id,
                        "headers": {"Authorization": f"Bearer {create_access_token({'sub': name})}"}}
    finally:
        db.close()
    yield ids


def _put(who, message_id, body):
    return client.put(f"/api/v1/chat/message/{message_id}/report", headers=who["headers"], json=body)


def _stored(message_id):
    db = SessionLocal()
    try:
        return db.get(models.Message, message_id)
    finally:
        db.close()


def test_an_answer_is_marked_and_shows_in_the_session(chats):
    me = chats["me"]
    r = _put(me, me["a"], {"reason": "offensive", "note": "  rude words  "})
    assert r.status_code == 200, r.text
    report = r.json()["report"]
    assert report["reason"] == "offensive" and report["note"] == "rude words" and report["at"]
    messages = client.get(f"/api/v1/chat/session/{me['chat']}", headers=me["headers"]).json()["messages"]
    assert [m["report"] for m in messages] == [None, report]
    assert [m["report"] for m in client.get(f"/api/v1/chat/messages/{me['chat']}", headers=me["headers"]).json()] == [None, report]
    assert _stored(me["a"]).feedback is None, "the thumbs stay as they are"


def test_a_second_report_replaces_the_first_and_no_note_is_none(chats):
    me = chats["me"]
    _put(me, me["a"], {"reason": "offensive", "note": "first"})
    r = _put(me, me["a"], {"reason": "wrong"})
    assert r.json()["report"]["reason"] == "wrong" and r.json()["report"]["note"] is None
    assert json.loads(_stored(me["a"]).report)["reason"] == "wrong"
    assert _put(me, me["a"], {"reason": "other", "note": "   "}).json()["report"]["note"] is None


def test_taking_back_clears_it_also_when_there_was_none(chats):
    me = chats["me"]
    _put(me, me["a"], {"reason": "other", "note": "see above"})
    for _ in range(2):
        r = client.delete(f"/api/v1/chat/message/{me['a']}/report", headers=me["headers"])
        assert r.status_code == 200 and r.json()["report"] is None
    assert _stored(me["a"]).report is None
    messages = client.get(f"/api/v1/chat/session/{me['chat']}", headers=me["headers"]).json()["messages"]
    assert [m["report"] for m in messages] == [None, None]


def test_only_known_reasons_a_short_note_and_only_answers(chats):
    me = chats["me"]
    assert _put(me, me["a"], {"reason": "spam"}).status_code == 400
    assert _put(me, me["a"], {}).status_code == 422
    assert _put(me, me["a"], {"reason": "wrong", "note": "x" * 501}).status_code == 400
    assert _put(me, me["a"], {"reason": "wrong", "note": "x" * 500}).status_code == 200
    assert _put(me, me["q"], {"reason": "wrong"}).status_code == 400, "the user's own question is not an answer"
    assert _stored(me["q"]).report is None
    # half of a character, as the JSON escape a client may send (the test client cannot write such a text itself)
    half = client.put(f"/api/v1/chat/message/{me['a']}/report", content=b'{"reason": "wrong", "note": "half \\ud83d"}',
                      headers={**me["headers"], "Content-Type": "application/json"})
    assert half.status_code in (400, 422), half.text
    assert json.loads(_stored(me["a"]).report)["note"] == "x" * 500, "the report before stays"
    assert _put(me, me["a"], {"reason": "wrong", "note": "\U0001F600" * 500}).json()["report"]["note"] == "\U0001F600" * 500


def test_only_the_owner_reaches_a_message(chats):
    me, other = chats["me"], chats["other"]
    assert _put(other, me["a"], {"reason": "offensive"}).status_code == 404
    assert client.delete(f"/api/v1/chat/message/{me['a']}/report", headers=other["headers"]).status_code == 404
    assert client.put(f"/api/v1/chat/message/{me['a']}/report", json={"reason": "offensive"}).status_code == 401
    assert _put(me, 999999999, {"reason": "offensive"}).status_code == 404
    assert _put(me, 10**30, {"reason": "offensive"}).status_code == 422, "a number no database id can have"
    assert client.delete(f"/api/v1/chat/message/{10**30}/report", headers=me["headers"]).status_code == 422
    assert _stored(me["a"]).report is None


def test_half_of_a_character_is_no_note():
    with pytest.raises(ValueError):
        answer_reports.made("wrong", "half \ud83d")
    assert answer_reports.made("wrong", "\U0001F600 fine")["note"] == "\U0001F600 fine"


def test_a_stored_value_that_cannot_be_read_counts_as_none():
    m = models.Message(role="assistant", content="x")
    for raw in (None, "", "not json", "[]", json.dumps({"reason": "spam"})):
        m.report = raw
        assert answer_reports.of(m) is None, raw
    m.report = json.dumps({"reason": "wrong", "note": "", "at": "2026-12-26T10:00:00+00:00"})
    assert answer_reports.of(m) == {"reason": "wrong", "note": None, "at": "2026-12-26T10:00:00+00:00"}


def test_the_column_is_added_to_a_database_of_before(tmp_path):
    from sqlalchemy import create_engine, text
    from app.db.schema import ensure_schema
    from app.db.session import Base
    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE messages DROP COLUMN report"))
    assert "messages.report" in ensure_schema(engine, tries=1)
    assert "messages.report" not in ensure_schema(engine, tries=1)
    engine.dispose()
