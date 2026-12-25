"""Routines (services/routines.py, docs/design/safe-agent.md section 8): the morning brief is always there, it is due
once a day by the engine's own clock, a missed time runs once, and every change and run is in the activity log
without content."""
import uuid
from datetime import datetime, timedelta
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api.auth import create_access_token, get_password_hash
from app.db import models
from app.db.session import SessionLocal
from app.main import app
from app.services import routines

client = TestClient(app)
NOW = datetime(2027, 1, 5, 9, 30)


def _user():
    name = f"rt_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        uid = u.id
    finally:
        db.close()
    return uid, {"Authorization": f"Bearer {create_access_token({'sub': name})}"}


def _r(at="first_start", state="on", last=None):
    return SimpleNamespace(at=at, state=state, last_run_at=last)


def test_first_start_of_the_day():
    assert routines.due(_r(), NOW) == "first_start"
    assert routines.due(_r(last=NOW.replace(hour=7)), NOW) is None
    assert routines.due(_r(last=NOW - timedelta(days=3)), NOW) == "first_start"
    assert routines.due(_r(state="paused"), NOW) is None


def test_a_time_of_day_and_one_catch_up():
    assert routines.due(_r("09:25", last=NOW - timedelta(days=1)), NOW) == "time"
    assert routines.due(_r("08:00", last=NOW - timedelta(days=1)), NOW) == "catch_up"
    assert routines.due(_r("08:00", last=NOW - timedelta(days=4)), NOW) == "catch_up"     # once, not four times
    assert routines.due(_r("08:00", last=NOW.replace(hour=8, minute=1)), NOW) is None
    assert routines.due(_r("10:00", last=NOW - timedelta(hours=20)), NOW) is None          # ran after yesterday's 10:00
    assert routines.due(_r("10:00", last=NOW - timedelta(days=2)), NOW) == "catch_up"      # yesterday's 10:00 missed
    assert routines.due(_r("10:00"), NOW) is None                                           # new: no day before it
    assert routines.due(_r("25:00"), NOW) is None


def test_the_brief_is_always_there_and_does_nothing_outward():
    _, headers = _user()
    body = client.get("/api/v1/routines", headers=headers).json()
    assert [r["kind"] for r in body["routines"]] == ["morning_brief"]
    brief = body["routines"][0]
    assert brief["state"] == "on" and brief["at"] == "first_start" and brief["notify"] is False
    assert brief["due"] == "first_start"
    assert brief["may"] == {"reads": ["deadlines", "inbox"], "prepares": [], "outward": "never", "model": False,
                            "network": False, "memory": False}
    assert len(client.get("/api/v1/routines", headers=headers).json()["routines"]) == 1


def test_a_run_is_kept_without_content_and_logged():
    uid, headers = _user()
    rid = client.get("/api/v1/routines", headers=headers).json()["routines"][0]["id"]
    r = client.post(f"/api/v1/routines/{rid}/runs", json={"cause": "first_start", "outcome": "done", "parts": 3},
                    headers=headers)
    brief = r.json()["routines"][0]
    assert brief["due"] is None and brief["runs"][0]["parts"] == 3 and brief["last_run_at"]
    assert client.post(f"/api/v1/routines/{rid}/runs", json={"cause": "first_start", "outcome": "done",
                       "title": "Rundfunkbeitrag"}, headers=headers).status_code == 200   # extra fields are dropped
    assert client.post(f"/api/v1/routines/{rid}/runs", json={"cause": "nightly", "outcome": "done"},
                       headers=headers).status_code == 422
    events = client.get("/api/v1/audit?event=routine_run", headers=headers).json()["events"]
    assert len(events) == 2 and events[0]["actor"] == "ai" and events[0]["target"] == "morning_brief"


def test_changes_pause_and_other_accounts():
    _, headers = _user()
    _, other = _user()
    rid = client.get("/api/v1/routines", headers=headers).json()["routines"][0]["id"]
    assert client.put(f"/api/v1/routines/{rid}", json={"at": "7:00"}, headers=headers).status_code == 422
    brief = client.put(f"/api/v1/routines/{rid}", json={"at": "07:00", "notify": True}, headers=headers).json()["routines"][0]
    assert brief["at"] == "07:00" and brief["notify"] is True
    assert client.put(f"/api/v1/routines/{rid}", json={"state": "paused"}, headers=other).status_code == 404
    assert client.post(f"/api/v1/routines/{rid}/runs", json={"cause": "run_now", "outcome": "done"},
                       headers=other).status_code == 404
    assert client.post("/api/v1/routines/pause-all", headers=headers).json()["routines"][0]["state"] == "paused"
    kinds = [e["event"] for e in client.get("/api/v1/audit", headers=headers).json()["events"]]
    assert "all_paused" in kinds and "routine_changed" in kinds


def test_only_the_last_runs_are_kept():
    uid, _ = _user()
    db = SessionLocal()
    try:
        row = routines.ensure(db, uid)[0]
        for i in range(routines.KEEP_RUNS + 5):
            routines.record_run(db, row, "run_now", "done", 1, NOW + timedelta(minutes=i))
        assert db.query(models.RoutineRun).filter(models.RoutineRun.routine_id == row.id).count() == routines.KEEP_RUNS
    finally:
        db.close()
