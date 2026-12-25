"""Letter status (owner 29 Nov): replied, waiting or paid, and a due day of the user's own; in the documents list, in
GET /letters/status, gone with the document, and the table is added to the database of an older version."""
import sqlite3
import uuid

from fastapi.testclient import TestClient

from app.api.auth import create_access_token, get_password_hash
from app.db import models
from app.db.schema import ensure_schema_of_file
from app.db.session import SessionLocal
from app.main import app

client = TestClient(app)


def _user(tmp_path, names=("Bill.pdf", "Letter.pdf")):
    name = f"status_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        user = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(user)
        db.commit()
        ws = models.Workspace(name="Post", user_id=user.id)
        db.add(ws)
        db.commit()
        ids = []
        for fname in names:
            path = tmp_path / f"{uuid.uuid4().hex[:6]}_{fname}"
            path.write_bytes(b"%PDF")
            doc = models.Document(workspace_id=ws.id, filename=fname, filepath=str(path), file_type="pdf", status="indexed")
            db.add(doc)
            db.commit()
            ids.append(doc.id)
        ws_id = ws.id
    finally:
        db.close()
    return ws_id, {"Authorization": f"Bearer {create_access_token({'sub': name})}"}, ids


def test_status_and_due_day_are_set_listed_and_cleared(tmp_path):
    ws_id, headers, (bill, letter) = _user(tmp_path)
    r = client.put(f"/api/v1/letters/status/ws/{bill}", json={"status": "waiting", "due_date": "2026-12-20"}, headers=headers)
    assert r.status_code == 200 and r.json() == {"scope": "ws", "document_id": bill, "status": "waiting",
                                                 "due_date": "2026-12-20"}
    # only what is sent changes
    assert client.put(f"/api/v1/letters/status/ws/{bill}", json={"status": "paid"}, headers=headers).json()["due_date"] == "2026-12-20"
    docs = {d["id"]: d for d in client.get(f"/api/v1/documents/{ws_id}", headers=headers).json()}
    assert docs[bill]["letter_status"] == "paid" and docs[bill]["due_date"] == "2026-12-20"
    assert docs[letter]["letter_status"] is None and docs[letter]["due_date"] is None
    listed = client.get("/api/v1/letters/status", headers=headers).json()
    assert [(s["document_id"], s["status"], s["filename"]) for s in listed] == [(bill, "paid", "Bill.pdf")]
    # an empty value clears; nothing left: the mark is gone
    client.put(f"/api/v1/letters/status/ws/{bill}", json={"status": "", "due_date": ""}, headers=headers)
    assert client.get("/api/v1/letters/status", headers=headers).json() == []


def test_wrong_values_and_other_peoples_documents_are_refused(tmp_path):
    _, headers, (bill, _) = _user(tmp_path)
    _, other, _ = _user(tmp_path)
    assert client.put(f"/api/v1/letters/status/ws/{bill}", json={"status": "lost"}, headers=headers).status_code == 422
    assert client.put(f"/api/v1/letters/status/ws/{bill}", json={"due_date": "20.12.2026"}, headers=headers).status_code == 422
    assert client.put(f"/api/v1/letters/status/ws/{bill}", json={"due_date": "2026-02-30"}, headers=headers).status_code == 422
    assert client.put(f"/api/v1/letters/status/ws/{bill}", json={"status": "paid"}, headers=other).status_code == 404
    assert client.put(f"/api/v1/letters/status/xx/{bill}", json={"status": "paid"}, headers=headers).status_code == 404


def test_the_status_goes_with_the_document(tmp_path):
    ws_id, headers, (bill, _) = _user(tmp_path)
    client.put(f"/api/v1/letters/status/ws/{bill}", json={"status": "replied"}, headers=headers)
    assert client.delete(f"/api/v1/documents/{ws_id}/documents/{bill}", headers=headers).status_code == 200
    db = SessionLocal()
    try:
        # in the trash the letter keeps its status (it can be restored); deleted for good, the status goes too
        assert db.query(models.LetterStatus).filter_by(scope="ws", document_id=bill).count() == 1
        assert client.delete(f"/api/v1/trash/document/{bill}", headers=headers).status_code == 200
        db.expire_all()
        assert db.query(models.LetterStatus).filter_by(scope="ws", document_id=bill).count() == 0
    finally:
        db.close()


def test_an_older_database_gets_the_table(tmp_path):
    path = tmp_path / "old.db"
    ensure_schema_of_file(str(path))
    with sqlite3.connect(path) as conn:
        conn.execute("DROP TABLE letter_status")
    ensure_schema_of_file(str(path))
    with sqlite3.connect(path) as conn:
        cols = {row[1] for row in conn.execute("PRAGMA table_info(letter_status)")}
    assert {"user_id", "scope", "document_id", "status", "due_date", "actor_id"} <= cols
