"""The morning brief (owner 29 Nov): overdue and soon due letters from the letter status, new documents and unfinished
tasks, computed on this PC for the day on the user's PC."""
import uuid
from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from app.api.auth import create_access_token, get_password_hash
from app.db import models
from app.db.session import SessionLocal
from app.main import app

client = TestClient(app)


def _user(tmp_path):
    name = f"brief_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        user = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(user)
        db.commit()
        ws = models.Workspace(name="Post", user_id=user.id)
        db.add(ws)
        db.commit()
        ids = []
        for i, fname in enumerate(("Old bill.pdf", "Rent.pdf", "Insurance.pdf", "Tax.pdf", "Later.pdf")):
            path = tmp_path / f"{uuid.uuid4().hex[:6]}.pdf"
            path.write_bytes(b"%PDF")
            doc = models.Document(workspace_id=ws.id, filename=fname, filepath=str(path), file_type="pdf", status="indexed",
                                  created_at=datetime.utcnow() - timedelta(days=10 if i < 4 else 0))
            db.add(doc)
            db.commit()
            ids.append(doc.id)
        db.add(models.MeetingTask(user_id=user.id, document_id=ids[0], meeting_id=1, text="Call the landlord", done=0))
        db.add(models.MeetingTask(user_id=user.id, document_id=ids[0], meeting_id=1, text="Send the form", done=1))
        db.commit()
        uid = user.id
    finally:
        db.close()
    return uid, {"Authorization": f"Bearer {create_access_token({'sub': name})}"}, ids


def test_brief_has_overdue_due_new_documents_and_tasks(tmp_path):
    _, headers, (old, rent, insurance, tax, later) = _user(tmp_path)
    put = lambda i, body: client.put(f"/api/v1/letters/status/ws/{i}", json=body, headers=headers)
    put(old, {"status": "waiting", "due_date": "2026-12-01"})      # overdue
    put(rent, {"due_date": "2026-12-06"})                          # today
    put(insurance, {"due_date": "2026-12-09"})                     # in 3 days: soon
    put(tax, {"status": "paid", "due_date": "2026-12-02"})         # paid: settled
    put(later, {"due_date": "2026-12-20"})                         # later
    body = client.get("/api/v1/letters/brief?today=2026-12-06", headers=headers).json()
    assert body["today"] == "2026-12-06"
    assert [m["filename"] for m in body["overdue"]] == ["Old bill.pdf"]
    assert [m["filename"] for m in body["due"]] == ["Rent.pdf", "Insurance.pdf"]
    assert body["new_documents"]["count"] == 1 and body["new_documents"]["items"][0]["filename"] == "Later.pdf"
    assert body["unfinished_tasks"]["count"] == 1 and body["unfinished_tasks"]["items"][0]["text"] == "Call the landlord"


def test_new_documents_since_the_last_brief(tmp_path):
    _, headers, _ = _user(tmp_path)
    since = (datetime.utcnow() - timedelta(days=30)).isoformat() + "Z"
    assert client.get(f"/api/v1/letters/brief?today=2026-12-06&since={since}", headers=headers).json()["new_documents"]["count"] == 5
    assert client.get("/api/v1/letters/brief?today=06.12.2026", headers=headers).status_code == 422


def test_other_accounts_see_nothing_of_mine(tmp_path):
    _, headers, mine = _user(tmp_path)
    _, other, _ = _user(tmp_path)
    client.put(f"/api/v1/letters/status/ws/{mine[0]}", json={"due_date": "2026-12-01"}, headers=headers)
    body = client.get("/api/v1/letters/brief?today=2026-12-06", headers=other).json()
    assert body["overdue"] == [] and not {d["id"] for d in body["new_documents"]["items"]} & set(mine)
    assert body["unfinished_tasks"]["count"] == 1   # only the other account's own task
