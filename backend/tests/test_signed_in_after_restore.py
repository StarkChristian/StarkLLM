"""A backup of another PC is restored into a fresh profile while the window is signed in as "local": the session of before
ends, and the desktop app gets a new one by itself, but only for an account without a password of its own."""
import os
import subprocess
import sys

import pytest
from fastapi import HTTPException

sys.path.insert(0, os.path.dirname(__file__))

SCRIPT = r"""
import dataclasses, io, os, shutil, sqlite3, sys, tempfile, zipfile
from fastapi.testclient import TestClient
from app.main import app
from app.api import auth
from app_requests import app_request
KIND, ACCOUNT = sys.argv[1].split("-")
URL = "/api/v1/auth/desktop-session"
c = TestClient(app)
old = app_request(c, "POST", URL).json()["access_token"]
h = {"Authorization": "Bearer " + old}

# the database of the other PC: its account "local" has another (random or chosen) password
def other_pc(path):
    hashed = auth.get_password_hash("of-the-other-pc")
    own, stands_for = {"none": (0, auth._of_password(hashed)), "chosen": (1, None), "unknown": (None, None)}[ACCOUNT]
    con = sqlite3.connect(path)
    con.execute("UPDATE users SET hashed_password = ?, own_password = ?, own_password_for = ?", (hashed, own, stands_for))
    con.commit(); con.close()

root = tempfile.mkdtemp()
if KIND == "zip":
    d = os.path.join(root, "d")
    zipfile.ZipFile(io.BytesIO(c.get("/api/v1/system/backup", headers=h).content)).extractall(d)
    other_pc(os.path.join(d, "starkllm.db"))
    z = shutil.make_archive(os.path.join(root, "other"), "zip", d)
    r = c.post("/api/v1/system/restore", headers=h, files={"file": ("other.zip", open(z, "rb"), "application/zip")})
else:
    from app.services import backup_service as backups
    from app.services.rag_service import rag_service
    db = os.path.join(root, "starkllm.db")
    backups._sqlite_snapshot(os.path.join("data", "starkllm.db"), db)
    other_pc(db)
    out = os.path.join(root, "other.starkbackup")
    backups.create_backup(out, "a long passphrase 123", paths=dataclasses.replace(backups.default_paths(), database=db), chroma_client=rag_service.chroma_client)
    r = c.post("/api/v1/system/backup/restore", headers=h, data={"passphrase": "a long passphrase 123"},
               files={"file": ("other.starkbackup", open(out, "rb"), "application/octet-stream")})
    if r.status_code == 200 and r.json().get("pending"):     # Windows: the next start does this
        from app.api import backup as live
        live._release_live_state()
        live._reopen_live_state(backups.apply_pending_restore().get("data_key"))
assert r.status_code == 200, r.text
me = lambda token: c.get("/api/v1/auth/me", headers={"Authorization": "Bearer " + token}).status_code
print("old", me(old))
again = app_request(c, "POST", URL, body={"again": True})
print("again", again.status_code, me(again.json()["access_token"]) if again.status_code == 200 else "-")
print("old still", me(old))
print("phone or other PC", c.post(URL, json={"again": True}).status_code)
"""


@pytest.mark.parametrize("kind", ["zip", "backup"])
@pytest.mark.parametrize("account, again", [("none", "200 200"), ("chosen", "409 -"), ("unknown", "409 -")])
def test_a_restore_into_a_fresh_profile(tmp_path, kind, account, again):
    tests = os.path.dirname(os.path.abspath(__file__))
    (tmp_path / "data").mkdir()
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([os.path.dirname(tests), tests, os.environ.get("PYTHONPATH", "")]),
           "SECRET_KEY": "d" * 64, "PYTEST_CURRENT_TEST": "x"}
    r = subprocess.run([sys.executable, "-W", "ignore", "-c", SCRIPT, f"{kind}-{account}"], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=280)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-4000:]
    told = [line for line in r.stdout.splitlines() if line.startswith(("old", "again", "phone"))]
    assert told == ["old 401", f"again {again}", "old still 401", "phone or other PC 403"]


@pytest.fixture()
def own(tmp_path, monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool
    from app.api import auth
    from app.db.session import Base
    monkeypatch.setattr(auth.settings, "SECRET_KEY", "a" * 64)
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


def test_after_signing_out_of_an_account_with_a_password_there_is_no_new_session(own):
    from app.api import auth
    first = auth.desktop_session(db=own)["access_token"]
    local = auth.get_current_user(token=first, db=own)
    again = auth.DesktopSession(again=True)
    assert auth.desktop_session(again, db=own)["access_token"]       # no password yet: the app signs it in, as ever
    changed = auth.change_password(auth.ChangePasswordRequest(new_password="chosen123"), current_user=local, db=own)["access_token"]
    auth.logout(token=changed, current_user=local, db=own)
    for token in (first, changed):
        with pytest.raises(HTTPException) as e:
            auth.get_current_user(token=token, db=own)
        assert e.value.status_code == 401
    with pytest.raises(HTTPException) as e:
        auth.desktop_session(again, db=own)
    assert e.value.status_code == 409


def test_an_account_of_an_older_version_keeps_its_session_and_the_start_of_the_app(own):
    from app.api import auth
    from app.db.models import User
    first = auth.desktop_session(db=own)["access_token"]
    local = own.query(User).one()
    local.own_password = local.own_password_for = None      # 2.7.0 or older: not known whether it has a password
    own.commit()
    with pytest.raises(HTTPException) as e:
        auth.desktop_session(auth.DesktopSession(again=True), db=own)
    assert e.value.status_code == 409
    assert auth.get_current_user(token=first, db=own).username == "local"
    later = auth.desktop_session(db=own)["access_token"]     # what a start and a phone ask
    assert auth.get_current_user(token=later, db=own).username == "local"


def test_while_the_protection_is_locked_there_is_no_session(own, monkeypatch):
    from fastapi.testclient import TestClient
    from app.core.protection import ProtectionState
    from app.db.session import get_db
    from app.main import app
    from app_requests import app_request
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: own)
    ask = lambda: app_request(TestClient(app), "POST", "/api/v1/auth/desktop-session", body={"again": True})
    assert app_request(TestClient(app), "POST", "/api/v1/auth/desktop-session").status_code == 200
    assert ask().status_code == 200
    monkeypatch.setattr(ProtectionState, "locked", property(lambda self: True))
    r = ask()
    assert r.status_code == 423 and "access_token" not in r.text
