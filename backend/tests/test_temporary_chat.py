"""A temporary chat (services/temporary_chat.py): in no list, search, count or memory; closing it removes everything
of it for good, never into the trash; one left by a hard close goes at the next start; it can be turned off."""
import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api.auth import create_access_token, get_password_hash
from app.db import models
from app.db.models import WITH_TRASH
from app.db.session import SessionLocal
from app.main import app
from app.services import chat_recall, temporary_chat

client = TestClient(app)
API = "/api/v1"


@pytest.fixture
def me():
    name = f"temp_{uuid.uuid4().hex[:6]}"
    with SessionLocal() as db:
        user = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(user)
        db.commit()
        uid = user.id
    h = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    ws = client.post(f"{API}/workspaces/", json={"name": "Home"}, headers=h).json()["id"]
    return SimpleNamespace(id=uid, h=h, ws=ws)


def temporary(me):
    r = client.post(f"{API}/chat/temporary/{me.ws}", headers=me.h)
    assert r.status_code == 200, r.text
    assert r.json()["temporary"] is True
    return r.json()["id"]


def say(chat_id, text="My debts are 4711 euros, the quokka plan"):
    with SessionLocal() as db:
        db.add_all([models.Message(chat_id=chat_id, role="user", content=text),
                    models.Message(chat_id=chat_id, role="assistant", content="Here is a plan for the quokka debts.")])
        db.add(models.SideQuestion(chat_id=chat_id, question="q", answer="a", selection="s"))
        db.commit()


def normal(me, title="Kept chat"):
    with SessionLocal() as db:
        c = models.Chat(workspace_id=me.ws, user_id=me.id, title=title)
        db.add(c)
        db.commit()
        return c.id


def left_of(chat_id):
    with SessionLocal() as db:
        return (db.query(models.Chat).filter_by(id=chat_id).execution_options(**WITH_TRASH).count(),
                db.query(models.Message).filter_by(chat_id=chat_id).count(),
                db.query(models.SideQuestion).filter_by(chat_id=chat_id).count())


def test_a_temporary_chat_is_in_no_list_search_or_count(me):
    kept, cid = normal(me, "quokka kept"), temporary(me)
    say(cid)
    with SessionLocal() as db:
        db.query(models.Chat).filter_by(id=cid).update({"title": "quokka debts"})
        db.commit()
    assert [c["id"] for c in client.get(f"{API}/chat/sessions/{me.ws}", headers=me.h).json()] == [kept]
    assert [c["id"] for c in client.get(f"{API}/chat/sessions/{me.ws}?q=quokka", headers=me.h).json()] == [kept]
    found = client.get(f"{API}/search/global?q=quokka", headers=me.h).json()["chats"]
    assert [c["id"] for c in found] == [kept]
    # "Look into earlier chats" never reads it
    with SessionLocal() as db:
        assert set(chat_recall._chats(db, me.id, me.ws)) == {kept}
    # but the open chat itself can be read by the app
    assert client.get(f"{API}/chat/session/{cid}", headers=me.h).json()["messages"][0]["content"].startswith("My debts")


def test_closing_removes_everything_for_good_and_never_into_the_trash(me):
    cid = temporary(me)
    say(cid)
    assert client.delete(f"{API}/chat/temporary/{cid}", headers=me.h).json() == {"removed": 1}
    assert left_of(cid) == (0, 0, 0)
    assert client.get(f"{API}/trash", headers=me.h).json()["items"] == []


def test_the_normal_delete_of_a_temporary_chat_removes_it_for_good(me):
    cid = temporary(me)
    say(cid)
    r = client.delete(f"{API}/chat/session/{cid}", headers=me.h).json()
    assert r["in_trash"] is False and left_of(cid) == (0, 0, 0)


def test_closing_never_removes_a_kept_chat(me):
    kept = normal(me)
    say(kept)
    assert client.delete(f"{API}/chat/temporary/{kept}", headers=me.h).status_code == 409
    assert left_of(kept) == (1, 2, 1)
    with SessionLocal() as db:
        assert temporary_chat.wipe(db, db.query(models.Chat).filter_by(id=kept).all()) == 0
    assert left_of(kept) == (1, 2, 1)


def test_only_an_empty_chat_is_switched(me):
    cid = normal(me)
    r = client.put(f"{API}/chat/session/{cid}/temporary", json={"temporary": True}, headers=me.h)
    assert r.status_code == 200 and r.json()["temporary"] is True
    assert client.get(f"{API}/chat/sessions/{me.ws}", headers=me.h).json() == []
    assert client.put(f"{API}/chat/session/{cid}/temporary", json={"temporary": False}, headers=me.h).status_code == 200
    assert [c["id"] for c in client.get(f"{API}/chat/sessions/{me.ws}", headers=me.h).json()] == [cid]
    say(cid)
    r = client.put(f"{API}/chat/session/{cid}/temporary", json={"temporary": True}, headers=me.h)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "not_empty"
    with SessionLocal() as db:
        assert not temporary_chat.is_temporary(db.get(models.Chat, cid))


def test_nothing_of_a_temporary_chat_becomes_memory(me):
    cid = temporary(me)
    say(cid)
    with SessionLocal() as db:
        mid = db.query(models.Message.id).filter_by(chat_id=cid, role="user").scalar()
    r = client.post(f"{API}/chat/memory/{me.ws}", json={"content": "debts 4711", "chat_id": cid, "message_id": mid}, headers=me.h)
    assert r.status_code == 409
    assert client.post(f"{API}/chat/summarize/{me.ws}?chat_id={cid}", headers=me.h).json()["status"] == "No history to summarize"
    assert client.post(f"{API}/chat/{cid}/summary/new-chat", json={}, headers=me.h).status_code == 409


def test_an_answer_of_a_temporary_chat_writes_no_trace():
    ct = SimpleNamespace(chat_obj=SimpleNamespace(temporary=1), trace={"stages": {}})
    temporary_chat.begin(ct)
    assert ct.temporary is True and ct.trace is None
    ct = SimpleNamespace(chat_obj=SimpleNamespace(temporary=None), trace={"stages": {}})
    temporary_chat.begin(ct)
    assert ct.temporary is False and ct.trace == {"stages": {}}


def test_a_temporary_chat_left_by_a_hard_close_goes_at_the_start(me):
    kept, cid = normal(me), temporary(me)
    say(cid)
    say(kept)
    with SessionLocal() as db:
        assert temporary_chat.wipe_leftovers(db) >= 1
    assert left_of(cid) == (0, 0, 0) and left_of(kept) == (1, 2, 1)


def test_it_can_be_turned_off(me, monkeypatch):
    monkeypatch.setenv("STARKLLM_TEMPORARY_CHAT", "off")
    assert client.get(f"{API}/chat/temporary", headers=me.h).json() == {"enabled": False}
    assert client.post(f"{API}/chat/temporary/{me.ws}", headers=me.h).status_code == 409
    cid = normal(me)
    assert client.put(f"{API}/chat/session/{cid}/temporary", json={"temporary": True}, headers=me.h).status_code == 409
