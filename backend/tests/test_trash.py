"""The trash (services/trash.py): a deleted chat or document is out of every list, search, answer, deadline and
phone, comes back whole, or goes for good, and then nothing of it is left. Every account has its own."""
import os
import sqlite3
import uuid
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.api.auth import create_access_token, get_password_hash
from app.core import netguard
from app.core.chroma_store import open_chroma
from app.core.config import settings
from app.db import models
from app.db.models import WITH_TRASH
from app.db.session import SessionLocal
from app.main import app
from app.services import household, trash
from app.services.memory_service import memory_service
from app.services.protected_collection import wrap
from app.services.rag_service import rag_service

client = TestClient(app)
API = "/api/v1"
BILL = """Stadtwerke Rheinstadt
Datum: 15.05.2025
Rechnung Nr. 2025-118
Kundennummer: 4400-118-27
Bitte \u00fcberweisen Sie 96,50 EUR bis zum 30.05.2025."""


def account(prefix="trash"):
    name = f"{prefix}_{uuid.uuid4().hex[:6]}"
    with SessionLocal() as db:
        user = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(user)
        db.commit()
        uid = user.id
    return type("Account", (), {"id": uid, "name": name,
                                "h": {"Authorization": f"Bearer {create_access_token({'sub': name})}"}})


@pytest.fixture
def me(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    os.makedirs(settings.UPLOAD_DIR)
    store = open_chroma(str(tmp_path / "chroma"))
    monkeypatch.setattr(memory_service, "_memory_collection", wrap(store.get_or_create_collection("long_term_memory")))
    who = account()
    who.ws = client.post(f"{API}/workspaces/", json={"name": "Home"}, headers=who.h).json()["id"]
    return who


def letter(who, ws=None, filename="bill.pdf", body=BILL, status="indexed"):
    path = os.path.join(settings.UPLOAD_DIR, f"{uuid.uuid4().hex[:8]}_{filename}")
    with open(path, "wb") as f:
        f.write(b"%PDF " + body.encode())
    with SessionLocal() as db:
        doc = models.Document(workspace_id=ws or who.ws, filename=filename, filepath=path, file_type="pdf", status=status,
                              added_by=who.id)
        db.add(doc)
        db.commit()
        doc_id = doc.id
    if status == "indexed":
        passages(who, ws).add(ids=[uuid.uuid4().hex], documents=[body], embeddings=[[1.0, 0.5]],
                              metadatas=[{"source": path, "page": 0, "chunk": 1, "file_name": filename}])
    return doc_id, path


def passages(who, ws=None):
    return rag_service.get_or_create_collection(ws or who.ws, who.id)


def in_index(who, path, ws=None):
    return passages(who, ws).get(where={"source": path}, include=["documents", "metadatas", "embeddings"])


def chat(who, text="What about the zebra contract?", ws=None):
    with SessionLocal() as db:
        c = models.Chat(workspace_id=ws or who.ws, user_id=who.id, title="Zebra plans")
        db.add(c)
        db.commit()
        db.add_all([models.Message(chat_id=c.id, role="user", content=text), models.SideQuestion(chat_id=c.id, question="q", answer="a", selection="s")])
        db.commit()
        return c.id


def row(model, item_id):
    with SessionLocal() as db:
        return db.query(model).filter(model.id == item_id).execution_options(**WITH_TRASH).first()


def get(who, url):
    r = client.get(API + url, headers=who.h)
    assert r.status_code == 200, (url, r.text)
    return r.json()


def documents(who, ws=None):
    return [d["id"] for d in get(who, f"/documents/{ws or who.ws}")]


def bin_of(who):
    return [(i["kind"], i["id"]) for i in get(who, "/trash")["items"]]


def delete_doc(who, doc_id, ws=None, forever=False):
    r = client.delete(f"{API}/documents/{ws or who.ws}/documents/{doc_id}" + ("?forever=true" if forever else ""), headers=who.h)
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------------------------------------------------- documents

def test_a_document_is_out_of_everything_and_comes_back_whole(me):
    doc_id, path = letter(me)
    before = in_index(me, path)
    assert client.post(f"{API}/dashboard/inbox/ws/{doc_id}", json={"title": "Power bill"}, headers=me.h).status_code == 200
    key = get(me, "/dashboard/deadlines")["deadlines"][0]["key"]
    assert client.put(f"{API}/dashboard/deadlines/reminders", json={"key": key, "days_before": [3]}, headers=me.h).status_code == 200

    assert delete_doc(me, doc_id) == {"status": "deleted", "document_id": doc_id, "in_trash": True}
    assert documents(me) == [] and bin_of(me) == [("document", doc_id)]
    assert get(me, "/dashboard/deadlines")["deadlines"] == [] and get(me, "/dashboard/inbox")["documents"] == []
    assert "bill.pdf" not in str(get(me, "/search/global?q=bill")) and in_index(me, path)["ids"] == []
    for url in ("file", "content", "facts", "status", "health"):
        assert client.get(f"{API}/documents/{me.ws}/documents/{doc_id}/{url}", headers=me.h).status_code == 404, url
    from app.services import document_access
    assert document_access.documents(me.id) == [] and os.path.exists(path)

    r = client.post(f"{API}/trash/document/{doc_id}/restore", headers=me.h)
    assert r.json() == {"status": "restored", "workspace_id": me.ws, "reading": False}
    after = in_index(me, path)
    assert after["ids"] == before["ids"] and after["documents"] == before["documents"] and after["metadatas"] == before["metadatas"]
    assert [list(v) for v in after["embeddings"]] == [list(v) for v in before["embeddings"]]
    assert documents(me) == [doc_id] and bin_of(me) == [] and not os.path.exists(trash.kept_path(path))
    deadline = get(me, "/dashboard/deadlines")["deadlines"][0]
    assert deadline["reminders"] == [3]
    assert get(me, "/dashboard/inbox")["documents"][0]["title"] == "Power bill"


@pytest.mark.parametrize("through_the_trash", [True, False])
def test_for_good_leaves_nothing_of_a_document(me, through_the_trash):
    from app.services import summaries
    doc_id, path = letter(me)
    summaries.save(path, {"document": "x"})
    client.post(f"{API}/dashboard/inbox/ws/{doc_id}", json={"title": "Power bill"}, headers=me.h)
    if through_the_trash:
        delete_doc(me, doc_id)
        assert client.delete(f"{API}/trash/document/{doc_id}", headers=me.h).json() == {"status": "deleted"}
    else:
        assert delete_doc(me, doc_id, forever=True)["in_trash"] is False
    assert os.listdir(settings.UPLOAD_DIR) == [] and in_index(me, path)["ids"] == [] and row(models.Document, doc_id) is None
    with SessionLocal() as db:
        assert db.query(models.DocumentReview).filter_by(document_id=doc_id, user_id=me.id).count() == 0
    assert bin_of(me) == [] and client.post(f"{API}/trash/document/{doc_id}/restore", headers=me.h).status_code == 404


@pytest.mark.parametrize("through_the_trash", [True, False])
def test_for_good_leaves_no_trace_in_the_database_file(me, through_the_trash):
    from app.db.session import engine
    ben = account("ben")
    ws = client.post(f"{API}/household/workspaces", json={"name": "Ours"}, headers=me.h).json()["id"]
    client.post(f"{API}/household/workspaces/{ws}/invite", json={"username": ben.name}, headers=me.h)
    client.post(f"{API}/household/invitations/{ws}/accept", headers=ben.h)
    name = f"zz-{uuid.uuid4().hex[:10]}.pdf"
    doc_id, path = letter(me, ws, filename=name)
    if through_the_trash:
        delete_doc(me, doc_id, ws)
        assert client.delete(f"{API}/trash/document/{doc_id}", headers=me.h).json() == {"status": "deleted"}
    else:
        delete_doc(me, doc_id, ws, forever=True)
    with open(engine.url.database, "rb") as f:
        data = f.read()
    assert name.encode() not in data and os.path.basename(path).encode() not in data, "name and path are overwritten"
    deleted = [a for a in get(me, f"/household/workspaces/{ws}/activity")["activity"] if a["action"] == "document_deleted"]
    assert deleted and all(a["document"] is None and a["document_id"] is None for a in deleted), "a deleted document"


@pytest.mark.parametrize("through_the_trash", [True, False])
def test_a_file_that_is_in_use_stays_in_the_trash(me, monkeypatch, through_the_trash):
    doc_id, path = letter(me)
    if through_the_trash:
        delete_doc(me, doc_id)
    real = os.remove
    monkeypatch.setattr(trash.os, "remove", lambda p: (_ for _ in ()).throw(PermissionError(13, "in use")) if p == path else real(p))
    url = f"/trash/document/{doc_id}" if through_the_trash else f"/documents/{me.ws}/documents/{doc_id}?forever=true"
    r = client.delete(API + url, headers=me.h)
    assert r.status_code == 503 and r.json()["detail"]["code"] == "file_in_use"
    assert bin_of(me) == [("document", doc_id)]
    assert client.delete(f"{API}/trash", headers=me.h).json() == {"deleted": 0, "left": 1}
    monkeypatch.undo()


def test_if_the_index_cannot_be_changed_nothing_is_moved(me, monkeypatch):
    doc_id, path = letter(me)
    monkeypatch.setattr(trash, "_forget_passages", lambda *a: (_ for _ in ()).throw(trash.TrashProblem({"code": "index_damaged", "message": "x"})))
    r = client.delete(f"{API}/documents/{me.ws}/documents/{doc_id}", headers=me.h)
    assert r.status_code == 503 and r.json()["detail"]["code"] == "index_damaged"
    assert documents(me) == [doc_id] and row(models.Document, doc_id).status == "indexed"
    assert not os.path.exists(trash.kept_path(path)) and len(in_index(me, path)["ids"]) == 1


@pytest.mark.parametrize("change", ["no passages kept", "another embedding model", "was being read"])
def test_a_document_that_must_be_read_again_is(me, monkeypatch, change):
    from app.api import documents as D
    started = []
    monkeypatch.setattr(D, "_start_indexing", lambda db, doc, ws, user, path: started.append((doc.id, path)))
    doc_id, path = letter(me, status="chunking" if change == "was being read" else "indexed")
    delete_doc(me, doc_id)
    if change == "no passages kept":
        os.remove(trash.kept_path(path))
    if change == "another embedding model":
        monkeypatch.setattr(rag_service, "embedding_model", "another")
    assert client.post(f"{API}/trash/document/{doc_id}/restore", headers=me.h).json()["reading"] is True
    assert started == [(doc_id, path)] and documents(me) == [doc_id]


def test_every_letter_of_the_inbox_can_go_to_the_trash_from_there(me):
    """Also one that came from a phone into another workspace of the same name: the row knows its own workspace."""
    twin = client.post(f"{API}/workspaces/", json={"name": "Home"}, headers=me.h).json()["id"]
    here, there = letter(me)[0], letter(me, twin, filename="phone.pdf", body=BILL + " 2")[0]
    with SessionLocal() as db:      # added before the account was noted, as an older version did
        db.query(models.Document).filter(models.Document.id == there).update({"added_by": None})
        db.commit()
    rows = get(me, "/dashboard/inbox")["documents"]
    assert {r["id"] for r in rows} == {here, there}
    for r in rows:
        assert r["can_delete"] is True
        delete_doc(me, r["id"], r["workspace_id"])
    assert get(me, "/dashboard/inbox")["documents"] == [] and len(bin_of(me)) == 2


def test_the_same_file_can_be_added_again(me):
    from app.api.documents import _same_document
    doc_id, path = letter(me, filename="note.txt")
    copy = path + "x"
    for p in (path, copy):
        with open(p, "w") as f:
            f.write("a short note")
    with SessionLocal() as db:
        assert _same_document(db, me.ws, copy, os.path.getsize(copy)).id == doc_id
        delete_doc(me, doc_id)
        assert _same_document(db, me.ws, copy, os.path.getsize(copy)) is None


def test_a_meeting_goes_with_its_document_and_keeps_its_sound(me, tmp_path):
    doc_id, _ = letter(me, filename="meeting.txt")
    sound = tmp_path / "m.webm"
    sound.write_bytes(b"x")
    with SessionLocal() as db:
        m = models.MeetingRecording(user_id=me.id, document_id=doc_id, workspace_id=me.ws, audio_path=str(sound), status="ready")
        db.add(m)
        db.commit()
        mid = m.id
    assert len(get(me, "/meetings")["meetings"]) == 1
    delete_doc(me, doc_id)
    assert get(me, "/meetings")["meetings"] == [] and client.get(f"{API}/meetings/{mid}/audio", headers=me.h).status_code == 404
    with SessionLocal() as db:                         # the start of the engine
        models.forget_orphans(db)
    assert sound.exists() and row(models.MeetingRecording, mid)
    client.delete(f"{API}/trash/document/{doc_id}", headers=me.h)
    assert not sound.exists() and not row(models.MeetingRecording, mid)


# ---------------------------------------------------------------------------------------------------------- chats

def test_a_chat_is_out_of_everything_and_comes_back(me):
    cid = chat(me)
    folder = client.post(f"{API}/chat/folders/{me.ws}", json={"name": "Old"}, headers=me.h).json()["id"]
    client.put(f"{API}/chat/session/{cid}/move", json={"folder_id": folder}, headers=me.h)
    r = client.delete(f"{API}/chat/session/{cid}", headers=me.h)
    assert r.json() == {"status": "deleted", "in_trash": True}
    assert get(me, f"/chat/sessions/{me.ws}") == [] and get(me, f"/chat/sessions/{me.ws}?q=zebra") == []
    assert "ebra" not in str(get(me, "/search/global?q=zebra")["results"] if "results" in get(me, "/search/global?q=zebra") else [])
    for method, url in (("get", f"/chat/session/{cid}"), ("patch", f"/chat/session/{cid}"), ("get", f"/chat/session/{cid}/side-questions")):
        assert client.request(method, API + url, headers=me.h, json={"title": "x"} if method == "patch" else None).status_code == 404
    assert bin_of(me) == [("chat", cid)] and get(me, "/trash")["items"][0]["name"] == "Zebra plans"
    client.delete(f"{API}/chat/folders/{folder}", headers=me.h)
    assert client.post(f"{API}/trash/chat/{cid}/restore", headers=me.h).status_code == 200
    assert [(c["id"], c["folder_id"]) for c in get(me, f"/chat/sessions/{me.ws}")] == [(cid, None)]
    assert get(me, f"/chat/session/{cid}")["messages"][0]["content"].startswith("What about")


@pytest.mark.parametrize("through_the_trash", [True, False])
def test_for_good_leaves_nothing_of_a_chat(me, through_the_trash):
    cid = chat(me)
    if through_the_trash:
        client.delete(f"{API}/chat/session/{cid}", headers=me.h)
        assert client.delete(f"{API}/trash/chat/{cid}", headers=me.h).status_code == 200
    else:
        assert client.delete(f"{API}/chat/session/{cid}?forever=true", headers=me.h).json()["in_trash"] is False
    with SessionLocal() as db:
        assert db.query(models.Message).filter_by(chat_id=cid).count() == 0
        assert db.query(models.SideQuestion).filter_by(chat_id=cid).count() == 0
    assert row(models.Chat, cid) is None


def test_memory_suggestions_go_with_the_chat_and_saved_ones_stay(me):
    cid = chat(me)
    base = {"workspace_id": me.ws, "chat_id": cid, "created_at": "2026-12-01"}
    memory_service.memory_collection.add(ids=["s", "a"], documents=["likes zebras", "pays in cash"], embeddings=[[1.0], [2.0]],
                                         metadatas=[{**base, "status": "suggested"}, {**base, "status": "active"}])

    def state():
        return [m["id"] for m in memory_service.get_suggestions(me.ws)], [m["id"] for m in memory_service.get_memories(me.ws)]
    assert state() == (["s"], ["a"])
    client.delete(f"{API}/chat/session/{cid}", headers=me.h)
    assert state() == ([], ["a"])
    client.post(f"{API}/trash/chat/{cid}/restore", headers=me.h)
    assert state() == (["s"], ["a"])
    client.delete(f"{API}/chat/session/{cid}?forever=true", headers=me.h)
    assert state() == ([], ["a"]) and memory_service.memory_collection.get(ids=["s"])["ids"] == []


@pytest.mark.parametrize("way", ["one", "all", "directly"])
@pytest.mark.parametrize("forget", [False, True])
def test_the_user_decides_about_what_was_learned_from_a_chat(me, way, forget):
    cid, other = chat(me), chat(me)
    base = {"workspace_id": me.ws, "created_at": "2026-12-01", "status": "active"}
    memory_service.memory_collection.add(ids=["m1", "m2", "o"], documents=["pays in cash", "has two cats", "likes tea"],
                                         embeddings=[[1.0], [2.0], [3.0]],
                                         metadatas=[{**base, "chat_id": cid}, {**base, "chat_id": cid}, {**base, "chat_id": other}])
    ask = f"forget_memories={str(forget).lower()}"
    if way == "directly":
        assert client.delete(f"{API}/chat/session/{cid}?forever=true&{ask}", headers=me.h).status_code == 200
    else:
        client.delete(f"{API}/chat/session/{cid}", headers=me.h)
        assert [i["memories"] for i in get(me, "/trash")["items"]] == [2]       # the app asks because of this number
        url = f"{API}/trash/chat/{cid}" if way == "one" else f"{API}/trash"
        assert client.delete(f"{url}?{ask}", headers=me.h).status_code == 200
    assert row(models.Chat, cid) is None
    left = {m["id"] for m in memory_service.get_memories(me.ws)}
    assert left == ({"o"} if forget else {"m1", "m2", "o"})


def test_if_the_memory_cannot_be_changed_the_chat_waits_in_the_trash(me, monkeypatch):
    cid = chat(me)
    client.delete(f"{API}/chat/session/{cid}", headers=me.h)

    def broken(*_a, **_k):
        raise RuntimeError("index")
    monkeypatch.setattr(memory_service, "forget_chat", broken)
    assert client.delete(f"{API}/trash/chat/{cid}?forget_memories=true", headers=me.h).status_code == 503
    assert bin_of(me) == [("chat", cid)]
    assert client.delete(f"{API}/trash/chat/{cid}", headers=me.h).status_code == 200    # kept: as before


# ---------------------------------------------------------------------------------------------------------- who and when

def test_every_account_has_its_own_trash(me):
    other = account()
    doc_id, _ = letter(me)
    cid = chat(me)
    delete_doc(me, doc_id)
    client.delete(f"{API}/chat/session/{cid}", headers=me.h)
    assert bin_of(other) == []
    for kind, i in (("document", doc_id), ("chat", cid)):
        assert client.post(f"{API}/trash/{kind}/{i}/restore", headers=other.h).status_code == 404
        assert client.delete(f"{API}/trash/{kind}/{i}", headers=other.h).status_code == 404
    assert client.delete(f"{API}/trash", headers=other.h).json() == {"deleted": 0, "left": 0}
    assert len(bin_of(me)) == 2
    assert client.delete(f"{API}/trash", headers=me.h).json() == {"deleted": 2, "left": 0} and bin_of(me) == []


def test_a_shared_workspace(me):
    ben = account("ben")
    ws = client.post(f"{API}/household/workspaces", json={"name": "Ours"}, headers=me.h).json()["id"]
    client.post(f"{API}/household/workspaces/{ws}/invite", json={"username": ben.name}, headers=me.h)
    client.post(f"{API}/household/invitations/{ws}/accept", headers=ben.h)
    doc_id, _ = letter(ben, ws)
    cid = chat(ben, ws=ws)
    delete_doc(ben, doc_id, ws)
    client.delete(f"{API}/chat/session/{cid}", headers=ben.h)
    assert documents(me, ws) == [] and bin_of(me) == [] and len(bin_of(ben)) == 2
    assert client.post(f"{API}/household/workspaces/{ws}/leave", headers=ben.h).status_code == 200
    # the letter belongs to the household and is in the owner's trash; the private chat is gone
    assert bin_of(ben) == [] and bin_of(me) == [("document", doc_id)] and row(models.Chat, cid) is None
    assert client.post(f"{API}/trash/document/{doc_id}/restore", headers=me.h).status_code == 200
    assert documents(me, ws) == [doc_id]
    actions = [a["action"] for a in get(me, f"/household/workspaces/{ws}/activity")["activity"]]
    assert actions[0] == "document_restored" and "document_deleted" in actions


def test_the_inbox_and_the_preview_say_who_may_delete_a_letter(me):
    """The buttons there delete in the letter's own workspace; in a shared one only the owner and who added it."""
    ben = account("ben")
    ws = client.post(f"{API}/household/workspaces", json={"name": "Ours"}, headers=me.h).json()["id"]
    client.post(f"{API}/household/workspaces/{ws}/invite", json={"username": ben.name}, headers=me.h)
    client.post(f"{API}/household/invitations/{ws}/accept", headers=ben.h)
    mine, bens = letter(me, ws)[0], letter(ben, ws, filename="b.pdf", body=BILL + " b")[0]

    def may(who):
        inbox = {d["id"]: d["can_delete"] for d in get(who, "/dashboard/inbox")["documents"]}
        assert inbox == {d: get(who, f"/documents/{ws}/documents/{d}/content")["can_delete"] for d in (mine, bens)}
        return inbox
    assert may(me) == {mine: True, bens: True} and may(ben) == {mine: False, bens: True}
    assert client.delete(f"{API}/documents/{ws}/documents/{mine}", headers=ben.h).status_code == 403


def test_the_keys_of_a_shared_workspace_reach_the_trash(me, monkeypatch):
    """A file in the trash gets the new key too; else it could not be opened after the old one is thrown away."""
    doc_id, path = letter(me)
    delete_doc(me, doc_id)
    seen = []
    monkeypatch.setattr(household.crypto, "file_key_id", lambda p: seen.append(p) or "old")
    with SessionLocal() as db:
        assert household._needs_rekey(db, me.ws, "new") is True
    assert seen == [path]


def test_a_deleted_workspace_takes_its_trash_with_it(me):
    doc_id, _ = letter(me)
    cid = chat(me)
    delete_doc(me, doc_id)
    client.delete(f"{API}/chat/session/{cid}", headers=me.h)
    assert client.delete(f"{API}/workspaces/{me.ws}", headers=me.h).status_code == 200
    assert os.listdir(settings.UPLOAD_DIR) == [] and not row(models.Document, doc_id) and not row(models.Chat, cid)


def test_only_the_user_empties_the_trash(me, monkeypatch):
    doc_id, path = letter(me)
    cid = chat(me)
    delete_doc(me, doc_id)
    client.delete(f"{API}/chat/session/{cid}", headers=me.h)
    long_ago = datetime.utcnow() - timedelta(days=400)
    with SessionLocal() as db:
        db.query(models.Document).filter_by(id=doc_id).update({"trashed_at": long_ago})
        db.query(models.Chat).filter_by(id=cid).update({"trashed_at": long_ago})
        db.query(models.Message).filter_by(chat_id=cid).update({"created_at": long_ago - timedelta(days=1)})
        db.commit()
    trash._stop.clear()
    trash._run()                # what runs after a start; it ends, nothing comes back later to empty the trash
    assert {i for _k, i in bin_of(me)} == {doc_id, cid} and os.path.exists(path)


def test_a_phone_deletes_into_the_trash_and_never_for_good(me, monkeypatch):
    cid = chat(me)
    monkeypatch.setattr(netguard, "is_phone_request", lambda: True)
    for url in (f"{API}/chat/session/{cid}?forever=true",):
        assert client.delete(url, headers=me.h).json() == {"status": "deleted", "in_trash": True}
    assert client.get(f"{API}/trash", headers=me.h).status_code == 403
    monkeypatch.undo()
    assert bin_of(me) == [("chat", cid)]


# ---------------------------------------------------------------------------------------------------------- versions

def test_an_older_version_and_back(me):
    """The older version shows the rows again and reads the document again by itself (its status says it was cut off).
    What was used there is no longer in the trash after the next update; what was not, still is."""
    used, path = letter(me)
    unused, path2 = letter(me, filename="other.pdf")
    talked, quiet = chat(me), chat(me)
    for d in (used, unused):
        delete_doc(me, d)
    for c in (talked, quiet):
        client.delete(f"{API}/chat/session/{c}", headers=me.h)
    from app.api.documents import INTERRUPTED
    assert row(models.Document, used).status in INTERRUPTED
    with SessionLocal() as db:
        db.query(models.Document).filter(models.Document.id == used).update({"status": "indexed"})
        db.add(models.Message(chat_id=talked, role="user", content="more", created_at=datetime.utcnow() + timedelta(hours=1)))
        db.commit()
        # a moment before the PC went off: in the trash, its passages still in the index
        passages(me).add(ids=["left"], documents=["text"], embeddings=[[1.0, 0.0]], metadatas=[{"source": path2}])
        stray = os.path.join(settings.UPLOAD_DIR, "gone.pdf" + trash.KEPT)
        open(stray, "w").close()
        trash.settle(db)
    assert documents(me) == [used] and [c["id"] for c in get(me, f"/chat/sessions/{me.ws}")] == [talked]
    assert sorted(bin_of(me)) == sorted([("document", unused), ("chat", quiet)])
    assert in_index(me, path2)["ids"] == [] and not os.path.exists(stray) and os.path.exists(trash.kept_path(path2))


def test_the_database_of_an_older_version_gets_the_columns(tmp_path):
    from app.db.schema import ensure_schema_of_file
    file = str(tmp_path / "old.db")
    ensure_schema_of_file(file)
    con = sqlite3.connect(file)
    new = {"chats": ["trashed_at"], "documents": ["trashed_at", "trashed_by", "trashed_status"]}
    for table, columns in new.items():
        for c in columns:
            con.execute(f"ALTER TABLE {table} DROP COLUMN {c}")
    con.execute("INSERT INTO chats (title, is_pinned) VALUES ('kept', 0)")
    con.commit()
    con.close()
    assert sorted(ensure_schema_of_file(file)) == sorted(f"{t}.{c}" for t, cs in new.items() for c in cs)
    con = sqlite3.connect(file)
    assert con.execute("SELECT title, trashed_at FROM chats").fetchall() == [("kept", None)]
    con.close()
