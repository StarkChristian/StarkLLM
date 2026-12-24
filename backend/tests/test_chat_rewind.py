"""Rewind to here, Undo, and New chat from here (services/chat_rewind.py): the removed turns wait in the trash with
everything that belongs to them, come back whole, and a copy leaves the original as it is."""
import json
from datetime import datetime, timedelta

import pytest

from app.db import models
from app.db.models import WITH_TRASH
from app.db.session import SessionLocal
from app.services.memory_service import memory_service
from test_trash import API, account, bin_of, client, me  # noqa: F401  (the fixture)

T0 = datetime(2026, 12, 1, 10, 0, 0)


def talk(who, turns=3, title="Rent letter"):
    """A chat of `turns` questions and answers, a side question after each answer; returns (chat id, message ids)."""
    with SessionLocal() as db:
        c = models.Chat(workspace_id=who.ws, user_id=who.id, title=title)
        db.add(c)
        db.commit()
        ids = []
        for n in range(turns):
            q = models.Message(chat_id=c.id, role="user", content=f"question {n}", created_at=T0 + timedelta(minutes=10 * n))
            db.add(q)
            db.flush()
            a = models.Message(chat_id=c.id, role="assistant", content=f"answer {n}", question_id=q.id,
                               sources=json.dumps({"ws": [{"name": "rent.pdf"}]}), created_at=T0 + timedelta(minutes=10 * n + 1))
            db.add(a)
            db.flush()
            db.add(models.SideQuestion(chat_id=c.id, selection=f"answer {n}", question=f"side {n}", answer="ok",
                                       created_at=T0 + timedelta(minutes=10 * n + 2)))
            ids += [q.id, a.id]
        db.commit()
        return c.id, ids


def contents(chat_id):
    with SessionLocal() as db:
        return [m.content for m in db.query(models.Message).filter_by(chat_id=chat_id)
                .order_by(models.Message.created_at, models.Message.id)]


def sides(chat_id):
    with SessionLocal() as db:
        return sorted(s.question for s in db.query(models.SideQuestion).filter_by(chat_id=chat_id))


def the_chat(chat_id):
    with SessionLocal() as db:
        return db.query(models.Chat).filter(models.Chat.id == chat_id).execution_options(**WITH_TRASH).first()


def post(who, url, body=None):
    return client.post(API + url, json=body or {}, headers=who.h)


def pin(chat_id, ids):
    with SessionLocal() as db:
        c = db.get(models.Chat, chat_id)
        c.pins = json.dumps({"messages": ids, "documents": []})
        db.commit()


def test_rewind_moves_the_later_turns_into_the_trash_and_undo_brings_them_back(me):
    cid, ids = talk(me)
    pin(cid, [ids[1], ids[3]])
    memory_service.memory_collection.add(
        ids=["early", "late", "saved"], documents=["has a dog", "moves in May", "pays 900"], embeddings=[[1.0], [2.0], [3.0]],
        metadatas=[{"workspace_id": me.ws, "chat_id": cid, "status": "suggested", "created_at": "2026-12-01T10:05:00+00:00"},
                   {"workspace_id": me.ws, "chat_id": cid, "status": "suggested", "created_at": "2026-12-01T10:15:00+00:00"},
                   {"workspace_id": me.ws, "chat_id": cid, "status": "active", "message_id": ids[2],
                    "created_at": "2026-12-01T10:30:00+00:00"}])

    r = post(me, "/chat/rewind", {"chat_id": cid, "from_message_id": ids[2], "part_title": "Rent letter (removed part)"})
    assert r.status_code == 200, r.text
    d = r.json()
    part = d["part_id"]
    assert d["moved"] == 4 and d["kept"] == 2
    assert contents(cid) == ["question 0", "answer 0"]
    assert contents(part) == ["question 1", "answer 1", "question 2", "answer 2"]
    assert sides(cid) == ["side 0"] and sides(part) == ["side 1", "side 2"]
    assert json.loads(the_chat(cid).pins)["messages"] == [ids[1]]
    assert json.loads(the_chat(part).pins)["messages"] == [ids[3]]
    assert ("chat", part) in bin_of(me) and the_chat(part).title == "Rent letter (removed part)"
    assert [m["id"] for m in memory_service.get_suggestions(me.ws)] == ["early"]      # the later one is in the trash
    assert memory_service.memory_collection.get(ids=["saved"])["metadatas"][0]["chat_id"] == part

    r = post(me, f"/chat/rewind/{part}/undo")
    assert r.status_code == 200, r.text
    assert r.json() == {"chat_id": cid, "restored": 4}
    assert contents(cid) == [f"{w} {n}" for n in range(3) for w in ("question", "answer")]
    assert sides(cid) == ["side 0", "side 1", "side 2"]
    assert sorted(json.loads(the_chat(cid).pins)["messages"]) == sorted([ids[1], ids[3]])
    assert the_chat(part) is None and ("chat", part) not in bin_of(me)
    assert sorted(m["id"] for m in memory_service.get_suggestions(me.ws)) == ["early", "late"]
    assert memory_service.memory_collection.get(ids=["saved"])["metadatas"][0]["chat_id"] == cid


def test_after_an_answer_only_what_follows_goes(me):
    cid, ids = talk(me, turns=2)
    d = post(me, "/chat/rewind", {"chat_id": cid, "keep_count": 2}).json()
    assert d["moved"] == 2 and contents(cid) == ["question 0", "answer 0"]
    assert the_chat(d["part_id"]).title == "Rent letter (removed part)"     # a name also when the app sends none
    assert post(me, "/chat/rewind", {"chat_id": cid, "keep_count": 2}).json() == {"part_id": None, "moved": 0, "kept": 2}


def test_no_undo_once_the_chat_went_on_and_the_part_stays_in_the_trash(me):
    cid, ids = talk(me, turns=2)
    part = post(me, "/chat/rewind", {"chat_id": cid, "from_message_id": ids[2]}).json()["part_id"]
    with SessionLocal() as db:
        db.add(models.Message(chat_id=cid, role="user", content="a new question"))
        db.commit()
    r = post(me, f"/chat/rewind/{part}/undo")
    assert r.status_code == 409 and r.json()["detail"]["code"] == "chat_changed"
    assert contents(part) == ["question 1", "answer 1"] and ("chat", part) in bin_of(me)
    assert client.post(f"{API}/trash/chat/{part}/restore", headers=me.h).status_code == 200   # a chat of its own
    assert post(me, f"/chat/rewind/{part}/undo").status_code == 404


def test_the_removed_part_deleted_for_good_leaves_nothing(me):
    cid, ids = talk(me, turns=2)
    part = post(me, "/chat/rewind", {"chat_id": cid, "from_message_id": ids[2]}).json()["part_id"]
    assert client.delete(f"{API}/trash/chat/{part}", headers=me.h).status_code == 200
    assert contents(part) == [] and sides(part) == [] and the_chat(part) is None
    assert post(me, f"/chat/rewind/{part}/undo").status_code == 404
    assert contents(cid) == ["question 0", "answer 0"]


def test_another_account_cannot_rewind_undo_or_copy(me):
    cid, ids = talk(me, turns=2)
    other = account("rewind")
    assert post(other, "/chat/rewind", {"chat_id": cid, "keep_count": 0}).status_code == 404
    assert post(other, "/chat/fork", {"chat_id": cid, "message_id": ids[1]}).status_code == 404
    part = post(me, "/chat/rewind", {"chat_id": cid, "keep_count": 2}).json()["part_id"]
    assert post(other, f"/chat/rewind/{part}/undo").status_code == 404
    assert contents(part) == ["question 1", "answer 1"]


def test_new_chat_from_here_copies_up_to_the_message_and_leaves_the_original(me):
    cid, ids = talk(me, turns=3)
    pin(cid, [ids[0], ids[4]])
    with SessionLocal() as db:
        c = db.get(models.Chat, cid)
        c.summary, c.summary_upto, c.summary_at = "They talked about the rent.", ids[1], T0 + timedelta(minutes=5)
        db.commit()
    r = post(me, "/chat/fork", {"chat_id": cid, "message_id": ids[3], "title": "Rent letter (copy)"})
    assert r.status_code == 200, r.text
    new = r.json()["chat_id"]
    assert r.json()["copied"] == 4 and r.json()["title"] == "Rent letter (copy)"
    assert contents(new) == ["question 0", "answer 0", "question 1", "answer 1"]
    assert len(contents(cid)) == 6 and sides(cid) == ["side 0", "side 1", "side 2"]
    assert sides(new) == ["side 0", "side 1"]
    with SessionLocal() as db:
        copied = db.query(models.Message).filter_by(chat_id=new).order_by(models.Message.created_at).all()
        assert copied[1].question_id == copied[0].id and copied[3].question_id == copied[2].id
        assert json.loads(copied[1].sources) == {"ws": [{"name": "rent.pdf"}]}
        n = db.get(models.Chat, new)
        assert json.loads(n.pins)["messages"] == [copied[0].id]          # the pin of a copied message, on the copy
        assert n.summary == "They talked about the rent." and n.summary_upto == copied[1].id
        assert n.workspace_id == me.ws and n.user_id == me.id
    assert post(me, "/chat/fork", {"chat_id": cid, "message_id": 10 ** 9}).status_code == 404
    by_count = post(me, "/chat/fork", {"chat_id": cid, "keep_count": 2}).json()       # an answer the page has no id of
    assert contents(by_count["chat_id"]) == ["question 0", "answer 0"]
    assert by_count["title"] == "Rent letter (copy)"
    assert post(me, "/chat/fork", {"chat_id": cid}).status_code == 422


def test_the_plain_cut_drops_the_pins_of_what_it_deletes(me):
    cid, ids = talk(me, turns=2)
    pin(cid, [ids[0], ids[3]])
    assert post(me, "/chat/truncate", {"chat_id": cid, "from_message_id": ids[2]}).json()["deleted"] == 2
    assert json.loads(the_chat(cid).pins)["messages"] == [ids[0]]


@pytest.mark.parametrize("url,body", [("/chat/rewind", {"chat_id": 1, "keep_count": 0}),
                                      ("/chat/fork", {"chat_id": 1, "message_id": 1}),
                                      ("/chat/rewind/1/undo", None)])
def test_the_switch_turns_it_off(me, monkeypatch, url, body):
    monkeypatch.setenv("STARKLLM_CHAT_REWIND", "0")
    assert post(me, url, body).status_code == 404


def test_the_app_window_learns_the_switch(monkeypatch):
    """The menu under the messages is only shown when /api/v1/version says the switch is on."""
    from app.main import version
    monkeypatch.delenv("STARKLLM_CHAT_REWIND", raising=False)
    assert version()["chat_rewind"] is True
    monkeypatch.setenv("STARKLLM_CHAT_REWIND", "0")
    assert version()["chat_rewind"] is False
