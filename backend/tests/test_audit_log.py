"""The activity log (owner 29 Nov): local, append-only, events only; seen, filtered and exported as CSV in Settings,
kept as long as the user chose."""
import uuid
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api.auth import create_access_token, get_password_hash
from app.db import models
from app.db.session import SessionLocal, engine
from app.main import app
from app.services import audit_log

client = TestClient(app)


def _user():
    name = f"audit_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        user = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(user)
        db.commit()
        ws = models.Workspace(name="Post", user_id=user.id)
        db.add(ws)
        db.commit()
        ids = (user.id, ws.id)
    finally:
        db.close()
    return ids, {"Authorization": f"Bearer {create_access_token({'sub': name})}"}


def test_events_are_listed_newest_first_and_filtered():
    (uid, ws), headers = _user()
    assert audit_log.record(uid, "document_added", target="pdf", workspace_id=ws)
    assert audit_log.record(uid, "tool_used", actor="ai", target="search_local_kb")
    assert audit_log.record(uid, "settings_changed", target="appearance")
    body = client.get("/api/v1/audit", headers=headers).json()
    assert body["total"] == 3 and body["retention_days"] == 90
    assert [e["event"] for e in body["events"]] == ["settings_changed", "tool_used", "document_added"]
    assert [e["target"] for e in client.get("/api/v1/audit?actor=ai", headers=headers).json()["events"]] == ["search_local_kb"]
    assert client.get("/api/v1/audit?event=document_added", headers=headers).json()["events"][0]["workspace_id"] == ws
    assert client.get("/api/v1/audit?event=nonsense", headers=headers).status_code == 422
    assert client.get("/api/v1/audit?since=yesterday", headers=headers).status_code == 422


def test_no_content_is_stored_only_short_codes():
    (uid, _), headers = _user()
    audit_log.record(uid, "document_added", target="Steuerbescheid 2025 Müller.pdf")
    audit_log.record(uid, "export", target="https://example.org/x")
    audit_log.record(uid, "not_an_event")
    audit_log.record(uid, "export", actor="someone")
    events = client.get("/api/v1/audit", headers=headers).json()["events"]
    assert [(e["event"], e["target"]) for e in events] == [("export", None), ("document_added", None)]


def test_the_log_is_append_only():
    (uid, _), _ = _user()
    audit_log.record(uid, "export", target="chat_docx")
    with pytest.raises(Exception, match="append-only"):
        with engine.begin() as conn:
            conn.execute(text("UPDATE audit_log SET event = 'x' WHERE user_id = :u"), {"u": uid})
    paths = {getattr(r, "path", "") for r in app.routes}
    assert not any(p.startswith("/api/v1/audit/") and "{" in p for p in paths)   # nothing to change one event


def test_csv_export_with_bom_and_safe_cells():
    (uid, _), headers = _user()
    audit_log.record(uid, "document_added", target="pdf")
    audit_log.record(uid, "settings_changed", target="-x")
    r = client.get("/api/v1/audit/export.csv", headers=headers)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    body = r.content.decode("utf-8")
    assert body.startswith("﻿time_utc,actor,event,detail,workspace_id\r\n")
    rows = body.strip().split("\r\n")[1:]
    assert rows[0].split(",")[1:4] == ["user", "document_added", "pdf"]
    assert ",'-x," in rows[1]
    # the export itself is an event
    assert client.get("/api/v1/audit?event=export", headers=headers).json()["events"][0]["target"] == "activity_log"


def test_retention_removes_old_events_and_is_a_setting():
    (uid, _), headers = _user()
    db = SessionLocal()
    try:
        db.add(models.AuditEvent(user_id=uid, actor="user", event="export", created_at=datetime.utcnow() - timedelta(days=40)))
        db.add(models.AuditEvent(user_id=uid, actor="user", event="export", created_at=datetime.utcnow() - timedelta(days=10)))
        db.commit()
    finally:
        db.close()
    assert client.get("/api/v1/audit", headers=headers).json()["total"] == 2   # 90 days by default
    assert client.put("/api/v1/audit/settings", json={"retention_days": 7}, headers=headers).status_code == 422
    assert client.put("/api/v1/audit/settings", json={"retention_days": 30}, headers=headers).json()["retention_days"] == 30
    events = client.get("/api/v1/audit", headers=headers).json()["events"]
    assert [e["event"] for e in events] == ["settings_changed", "export"]    # the 40-day-old one went
    assert client.get("/api/v1/audit/settings", headers=headers).json() == {"retention_days": 30, "choices": [30, 90, 365, 0]}


def test_the_page_reports_only_its_own_kinds_of_events():
    (_, _), headers = _user()
    assert client.post("/api/v1/audit/events", json={"event": "settings_changed", "target": "appearance"}, headers=headers).json() == {"recorded": True}
    assert client.post("/api/v1/audit/events", json={"event": "tool_used", "target": "x"}, headers=headers).status_code == 422
    assert client.get("/api/v1/audit", headers=headers).json()["events"][0]["target"] == "appearance"


def test_the_engine_writes_web_tasks_and_exports():
    (uid, ws), headers = _user()
    r = client.post("/api/v1/chat/web-task", json={"workspace_id": ws, "task": "Find the opening hours", "answer": "9-17",
                                                   "url": "https://example.org/hours"}, headers=headers)
    assert r.status_code == 200
    events = client.get("/api/v1/audit", headers=headers).json()["events"]
    assert [(e["actor"], e["event"], e["target"]) for e in events] == [("ai", "web_task_run", None)]
    db = SessionLocal()
    try:
        stored = [tuple(r) for r in db.execute(text("SELECT event, target FROM audit_log WHERE user_id = :u"), {"u": uid})]
    finally:
        db.close()
    assert "opening" not in repr(stored) and "example.org" not in repr(stored)


def test_other_accounts_do_not_see_my_events():
    (uid, _), _ = _user()
    _, other = _user()
    audit_log.record(uid, "export", target="chat_docx")
    assert client.get("/api/v1/audit", headers=other).json()["total"] == 0


def test_the_route_table_names_only_short_codes():
    from app.services import audit_routes
    assert audit_routes.match("POST", "/api/v1/documents/7/upload") == ("document_added", "user", "file", 7)
    assert audit_routes.match("DELETE", "/api/v1/documents/7/documents/12") == ("document_deleted", "user", "document", 7)
    assert audit_routes.match("GET", "/api/v1/dashboard/deadlines.ics") == ("export", "user", "deadlines_calendar", None)
    assert audit_routes.match("GET", "/api/v1/documents/7/upload") is None          # another method
    assert audit_routes.match("POST", "/api/v1/documents/7/upload/x") is None       # not the same route
    assert audit_routes.match("POST", "/elsewhere/chat/web-task") is None
    for _, _, event, actor, target in audit_routes.ROUTES:
        assert event in audit_log.EVENTS and actor in audit_log.ACTORS
        assert target is None or audit_log.clean_target(target) == target


def test_only_a_request_that_succeeded_and_named_its_account_is_written():
    from app.services import audit_routes
    (uid, ws), headers = _user()
    assert not audit_routes.after("POST", "/api/v1/chat/export/docx", 422, uid)
    assert not audit_routes.after("POST", "/api/v1/chat/export/docx", 200, None)
    assert not audit_routes.after("GET", "/api/v1/workspaces", 200, uid)
    assert audit_routes.after("POST", "/api/v1/chat/export/docx", 200, uid)
    r = client.post("/api/v1/chat/web-task", json={"workspace_id": 10 ** 9, "task": "x", "answer": "y"}, headers=headers)
    assert r.status_code >= 300
    events = client.get("/api/v1/audit", headers=headers).json()["events"]
    assert [(e["event"], e["target"]) for e in events] == [("export", "chat_docx")]


def test_a_changed_permission_is_an_event_of_the_page():
    (_, _), headers = _user()
    r = client.post("/api/v1/audit/events", json={"event": "grant_changed", "target": "site.read"}, headers=headers)
    assert r.json() == {"recorded": True}
    assert client.get("/api/v1/audit?event=grant_changed", headers=headers).json()["events"][0]["target"] == "site.read"
