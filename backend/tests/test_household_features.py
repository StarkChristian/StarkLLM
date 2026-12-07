"""Shared household workspaces (2.8, option 12) together with the features that came after it: long-term memory,
document health, the tax package, the meeting assistant, watched folders and reply letters. A member uses them in
the shared workspace like the owner; an account outside the household gets a 404; a member who leaves loses them;
what is private (memories, meeting recordings) stays the account's own."""
import hashlib
import math
import os
import re
import uuid

import pytest
from fastapi.testclient import TestClient

from app.api.auth import create_access_token, get_password_hash
from app.core.chroma_store import open_chroma
from app.core.config import settings
from app.db import models
from app.db.session import SessionLocal
from app.main import app
from app.services import meetings
from app.services.memory_service import memory_service
from app.services.protected_collection import wrap
from app.services.rag_service import rag_service

client = TestClient(app)
API = "/api/v1"

BILL = """Stadtwerke Rheinstadt
Datum: 15.05.2025
Rechnung Nr. 2025-118
Strom 01-04/2025
Kundennummer: 4400-118-27
Bitte überweisen Sie 96,50 EUR bis zum 30.05.2025."""


# ---------------------------------------------------------------- helpers

def _account(prefix):
    name = f"{prefix}_{uuid.uuid4().hex[:6]}"
    db = SessionLocal()
    try:
        user = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(user)
        db.commit()
        uid = user.id
    finally:
        db.close()
    return type("Account", (), {"id": uid, "name": name,
                                "h": {"Authorization": f"Bearer {create_access_token({'sub': name})}"}})


def _household():
    """Anna owns "Our home", Ben has joined it, Carl is another account of this PC."""
    anna, ben, carl = _account("anna"), _account("ben"), _account("carl")
    r = client.post(f"{API}/household/workspaces", json={"name": "Our home"}, headers=anna.h)
    assert r.status_code == 200, r.text
    ws = r.json()["id"]
    assert client.post(f"{API}/household/workspaces/{ws}/invite", json={"username": ben.name},
                       headers=anna.h).status_code == 200
    assert client.post(f"{API}/household/invitations/{ws}/accept", headers=ben.h).status_code == 200
    return anna, ben, carl, ws


def _letter(tmp_path, ws_id, by, filename, body):
    path = tmp_path / f"{uuid.uuid4().hex[:6]}_{filename}"
    path.write_bytes(b"%PDF")
    db = SessionLocal()
    try:
        doc = models.Document(workspace_id=ws_id, filename=filename, filepath=str(path), file_type="pdf",
                              status="indexed", added_by=by.id)
        db.add(doc)
        db.commit()
        doc_id = doc.id
    finally:
        db.close()
    rag_service.get_or_create_collection(ws_id, by.id).add(
        ids=[uuid.uuid4().hex], documents=[body], metadatas=[{"source": str(path), "page": 0, "chunk": 1}],
        embeddings=[[1.0, 0.0]])
    return doc_id


def _leave(ws, member):
    assert client.post(f"{API}/household/workspaces/{ws}/leave", headers=member.h).status_code == 200


def _embed(text):
    v = [0.0] * 32
    for w in re.findall(r"\w+", str(text).lower()):
        v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 32] += 1.0
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


@pytest.fixture
def memory_store(monkeypatch, tmp_path):
    from app.services.llm_service import llm_service
    coll = wrap(open_chroma(str(tmp_path / "chroma")).get_or_create_collection("long_term_memory"))
    monkeypatch.setattr(memory_service, "_memory_collection", coll)
    monkeypatch.setattr(llm_service, "generate_embeddings", lambda model, text, *a, **k: _embed(text))
    monkeypatch.setattr(llm_service, "generate_embeddings_batch", lambda model, texts, *a, **k: [_embed(t) for t in texts])
    return coll


@pytest.fixture
def uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setattr(settings, "TEMP_DIR", str(tmp_path / "tmp"))
    os.makedirs(settings.UPLOAD_DIR)
    return tmp_path


# ---------------------------------------------------------------- long-term memory

def test_memory_in_a_shared_workspace_is_per_account(memory_store):
    anna, ben, carl, ws = _household()
    url = f"{API}/chat/memory/{ws}"
    a = client.post(url, json={"content": "Anna prefers letters in German."}, headers=anna.h)
    assert a.status_code == 200, a.text
    b = client.post(url, json={"content": "Ben pays the electricity bill."}, headers=ben.h)
    assert b.status_code == 200, b.text

    # memories come from private chats: each member sees and changes only their own
    assert [m["content"] for m in client.get(url, headers=anna.h).json()] == ["Anna prefers letters in German."]
    assert [m["content"] for m in client.get(url, headers=ben.h).json()] == ["Ben pays the electricity bill."]
    assert client.patch(f"{url}/{a.json()['id']}", json={"pinned": True}, headers=ben.h).status_code == 404
    assert client.delete(f"{url}/{a.json()['id']}", headers=ben.h).status_code == 404
    client.delete(url, headers=ben.h)   # "Delete all memory" of Ben leaves Anna's
    assert len(client.get(url, headers=anna.h).json()) == 1
    export = client.get(f"{url}/export", headers=ben.h).json()
    assert export["memories"] == [] and export["workspace_id"] == ws

    # "Remember this" from another member's chat is refused: chats are private
    db = SessionLocal()
    try:
        chat = models.Chat(workspace_id=ws, user_id=anna.id, title="Anna's chat")
        db.add(chat)
        db.commit()
        chat_id = chat.id
    finally:
        db.close()
    assert client.post(url, json={"content": "x", "chat_id": chat_id}, headers=ben.h).status_code == 404

    # outside the household: nothing
    assert client.get(url, headers=carl.h).status_code == 404
    assert client.post(url, json={"content": "Carl was here."}, headers=carl.h).status_code == 404
    _leave(ws, ben)
    assert client.get(url, headers=ben.h).status_code == 404


# ---------------------------------------------------------------- document health

def test_document_health_for_members_only(tmp_path):
    anna, ben, carl, ws = _household()
    doc = _letter(tmp_path, ws, anna, "strom.pdf", BILL)
    url = f"{API}/documents/{ws}/documents/{doc}/health"
    assert client.get(url, headers=anna.h).status_code == 200
    assert client.get(url, headers=ben.h).status_code == 200
    assert client.get(url, headers=carl.h).status_code == 404
    _leave(ws, ben)
    assert client.get(url, headers=ben.h).status_code == 404


# ---------------------------------------------------------------- tax package

def test_tax_package_includes_the_shared_letters_for_members(tmp_path):
    anna, ben, carl, ws = _household()
    _letter(tmp_path, ws, anna, "strom.pdf", BILL)
    body = {"year": 2025, "workspaces": [ws], "lang": "de"}

    def names(acc):
        r = client.post(f"{API}/taxpack/preview", json=body, headers=acc.h)
        assert r.status_code == 200, r.text
        return {row["filename"] for row in r.json()["rows"]}

    assert "strom.pdf" in names(anna)
    assert "strom.pdf" in names(ben)
    assert names(carl) == set()            # a workspace id of another household is ignored
    _leave(ws, ben)
    assert names(ben) == set()


# ---------------------------------------------------------------- meeting assistant

def test_meetings_in_a_shared_workspace(uploads, monkeypatch):
    anna, ben, carl, ws = _household()
    monkeypatch.setattr(meetings, "transcribe_meeting", lambda meeting_id, transcribe=None: None)
    start = {"workspace_id": ws, "consent": True, "mime": "audio/webm"}
    assert client.post(f"{API}/meetings/sessions", json=start, headers=carl.h).status_code == 404

    sid = client.post(f"{API}/meetings/sessions", json=start, headers=ben.h).json()["id"]
    assert client.put(f"{API}/meetings/sessions/{sid}/parts/0", content=b"A" * 50, headers=ben.h).status_code == 200
    r = client.post(f"{API}/meetings/sessions/{sid}/stop", json={"title": "Family call"}, headers=ben.h)
    assert r.status_code == 200, r.text
    meeting = r.json()

    # the transcript is a document of the shared workspace, added by Ben; the recording stays Ben's
    docs = {d["filename"]: d for d in client.get(f"{API}/documents/{ws}", headers=anna.h).json()}
    assert docs["Family call.txt"]["added_by"] == ben.name
    acts = client.get(f"{API}/household/workspaces/{ws}/activity", headers=anna.h).json()["activity"]
    assert any(a["action"] == "document_added" and a["actor"] == ben.name for a in acts)
    assert [m["id"] for m in client.get(f"{API}/meetings", headers=ben.h).json()["meetings"]] == [meeting["id"]]
    assert client.get(f"{API}/meetings", headers=anna.h).json()["meetings"] == []
    assert client.get(f"{API}/meetings/{meeting['id']}/summary", headers=anna.h).status_code == 404

    # Ben leaves: his meeting in that workspace is out of reach too
    _leave(ws, ben)
    assert client.get(f"{API}/meetings", headers=ben.h).json()["meetings"] == []
    assert client.get(f"{API}/meetings/{meeting['id']}/summary", headers=ben.h).status_code == 404
    assert client.get(f"{API}/meetings/{meeting['id']}/audio", headers=ben.h).status_code == 404


# ---------------------------------------------------------------- watched folders

def test_watched_folder_into_a_shared_workspace(tmp_path, monkeypatch):
    from app.api import documents as docs_api
    from app.services import watch_service
    from app.services.watch_service import FolderWatcher
    monkeypatch.setattr(docs_api, "_index_document_background", lambda *a, **k: None)
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "data" / "uploads"))
    monkeypatch.setattr(settings, "WATCH_STABLE_SECONDS", 4)
    anna, ben, carl, ws = _household()
    scans = tmp_path / "Scans"
    scans.mkdir()
    body = {"folder_path": str(scans), "workspace_id": ws}
    assert client.post(f"{API}/watch-folders/", json=body, headers=carl.h).status_code == 404
    r = client.post(f"{API}/watch-folders/", json=body, headers=ben.h)
    assert r.status_code == 200, r.text
    folder_id = r.json()["id"]

    class Clock:
        now = 1000.0

        def __call__(self):
            return self.now

    clock = Clock()
    watcher = FolderWatcher(clock=clock)

    def settle():   # two looks some seconds apart: what kept its size is imported
        for _ in range(2):
            watcher.poll_once(folder_id)
            clock.now += 5

    try:
        (scans / "brief.pdf").write_bytes(b"%PDF-1.4\n" + b"Stadtwerke Rheinstadt, Rechnung 96,50 EUR\n" * 20)
        settle()
        docs = {d["filename"]: d for d in client.get(f"{API}/documents/{ws}", headers=anna.h).json()}
        assert docs["brief.pdf"]["added_by"] == ben.name

        # after Ben left, his folder no longer feeds the household's workspace
        _leave(ws, ben)
        (scans / "zweiter.pdf").write_bytes(b"%PDF-1.4\n" + b"Finanzamt Rheinstadt, Bescheid 2025\n" * 20)
        settle()
        assert "zweiter.pdf" not in {d["filename"] for d in client.get(f"{API}/documents/{ws}", headers=anna.h).json()}
    finally:
        db = SessionLocal()
        try:
            db.query(models.WatchedImport).filter(models.WatchedImport.folder_id == folder_id).delete(synchronize_session=False)
            db.query(models.WatchedFolder).filter(models.WatchedFolder.id == folder_id).delete(synchronize_session=False)
            db.commit()
        finally:
            db.close()
        watch_service.watcher.forget_folder(folder_id)


# ---------------------------------------------------------------- reply letters

def test_reply_letter_to_a_shared_letter(tmp_path):
    anna, ben, carl, ws = _household()
    doc = _letter(tmp_path, ws, anna, "strom.pdf", BILL)
    body = {"scope": "ws", "document_id": doc, "kind": "objection", "use_model": False}
    r = client.post(f"{API}/letters/draft", json=body, headers=ben.h)
    assert r.status_code == 200, r.text
    assert r.json()["workspace_id"] == ws
    assert client.post(f"{API}/letters/draft", json=body, headers=carl.h).status_code == 404
    _leave(ws, ben)
    assert client.post(f"{API}/letters/draft", json=body, headers=ben.h).status_code == 404


# ---------------------------------------------------------------- letters from e-mail

from test_mail_import import PASSWORD, env, make_mail, pdf  # noqa: E402,F401  (the fake IMAP server and its fixture)


def test_mail_import_into_a_shared_workspace(env, monkeypatch):
    from datetime import datetime, timedelta
    from app.services import vault
    anna, ben, carl, ws = _household()
    written = []
    real_write = vault.write_bytes
    monkeypatch.setattr(vault, "write_bytes", lambda path, data, workspace_id=None: (
        written.append(workspace_id), real_write(path, data, workspace_id))[1])

    body = {"host": "imap.example.org", "port": 993, "security": "ssl", "username": "me@example.org",
            "folders": ["INBOX"], "workspace_id": ws}
    assert client.post(f"{API}/mail/accounts", json=body, headers=carl.h).status_code == 404   # not in the household
    r = client.post(f"{API}/mail/accounts", json=body, headers=ben.h)
    assert r.status_code == 200, r.text
    acc = r.json()["id"]
    db = SessionLocal()
    try:
        db.get(models.MailAccount, acc).created_at = datetime.utcnow() - timedelta(hours=1)
        db.commit()
    finally:
        db.close()
    env.mail_import.set_password(acc, PASSWORD)

    env.server.add("INBOX", make_mail(attachments=[("bescheid.pdf", "application/pdf", pdf("Bescheid"))]),
                   datetime.utcnow() - timedelta(minutes=5))
    result = env.mail_import.run_check(acc)
    assert result["ok"] and result["imported"] == 1, result
    # a document of the shared workspace, added by Ben, in the trail, written with the workspace's file key
    docs = {d["filename"]: d for d in client.get(f"{API}/documents/{ws}", headers=anna.h).json()}
    assert docs["bescheid.pdf"]["added_by"] == ben.name
    acts = client.get(f"{API}/household/workspaces/{ws}/activity", headers=anna.h).json()["activity"]
    assert any(a["action"] == "document_added" and a["actor"] == ben.name and a["document"] == "bescheid.pdf" for a in acts)
    assert written == [ws]

    # Ben leaves: his account imports nothing more into the household's workspace
    _leave(ws, ben)
    env.server.add("INBOX", make_mail(subject="Noch einer", attachments=[("zweiter.pdf", "application/pdf", pdf("2"))]),
                   datetime.utcnow())
    result = env.mail_import.run_check(acc)
    assert not result["ok"] and result["error"] == "workspace_missing", result
    assert "zweiter.pdf" not in {d["filename"] for d in client.get(f"{API}/documents/{ws}", headers=anna.h).json()}
