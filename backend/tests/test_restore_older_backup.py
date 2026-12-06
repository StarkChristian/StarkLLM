"""A backup made by an older version is restored while the engine runs: the tables get the columns of this version."""
import os
import subprocess
import sys

import pytest

SCRIPT = """
import io, os, sqlite3, sys, zipfile, tempfile, shutil
from fastapi.testclient import TestClient
from app.main import app
from app.db.session import engine
from app.db import models
from app.db.session import SessionLocal
from app_requests import app_request
KIND = sys.argv[1]
OLD_NAME = '\u0639\u0644\u06cc\\u200c\u0631\u0636\u0627'
c = TestClient(app)
token = app_request(c, "POST", "/api/v1/auth/desktop-session").json()["access_token"]
h = {"Authorization": "Bearer " + token}
assert c.post("/api/v1/workspaces/", json={"name": "Letters"}, headers=h).status_code == 200
NEW = [("users", "own_password"), ("users", "own_password_for"), ("users", "name_key"), ("documents", "index_attempts"), ("documents", "by_phone"), ("mail_accounts", "secret_for")]

def columns(path):
    con = sqlite3.connect(path)
    try:
        return {(t, r[1]) for t, _ in NEW for r in con.execute(f"PRAGMA table_info({t})")}
    finally:
        con.close()

def make_old(path):
    con = sqlite3.connect(path)
    con.execute("DROP INDEX IF EXISTS ux_users_name_key")
    for t, col in NEW:
        con.execute(f"ALTER TABLE {t} DROP COLUMN {col}")
    con.execute("INSERT INTO users (username, hashed_password) VALUES (?, ?)", (OLD_NAME, "x"))
    con.commit(); con.close()
    assert not set(NEW) & columns(path)

# Windows: the data files are in use while the engine answers the request, so the backup is put in place at the next
# start (the answer says "pending"). What that start does is done here.
def finish(r):
    if r.status_code == 200 and r.json().get("pending"):
        assert os.name == "nt", r.text
        from app.api import backup as live
        from app.services import backup_service as later
        live._release_live_state()
        done = later.apply_pending_restore()
        live._reopen_live_state(done.get("data_key"))
    return r
DB = os.path.join("data", "starkllm.db")
assert set(NEW) <= columns(DB)
if KIND == "zip":
    b = c.get("/api/v1/system/backup", headers=h)
    assert b.status_code == 200
    d = tempfile.mkdtemp()
    zipfile.ZipFile(io.BytesIO(b.content)).extractall(d)
    make_old(os.path.join(d, "starkllm.db"))
    z = shutil.make_archive(os.path.join(tempfile.mkdtemp(), "old"), "zip", d)
    r = c.post("/api/v1/system/restore", headers=h, files={"file": ("old.zip", open(z, "rb"), "application/zip")})
else:
    from app.services import backup_service as backups
    root = tempfile.mkdtemp()
    old = os.path.join(root, "starkllm.db")
    backups._sqlite_snapshot(DB, old)
    make_old(old)
    base = backups.default_paths()
    import dataclasses
    paths = dataclasses.replace(base, database=old) if dataclasses.is_dataclass(base) else base
    out = os.path.join(root, "old.starkbackup")
    from app.services.rag_service import rag_service
    backups.create_backup(out, "a long passphrase 123", paths=paths, chroma_client=rag_service.chroma_client)
    r = c.post("/api/v1/system/backup/restore", headers=h, data={"passphrase": "a long passphrase 123"},
               files={"file": ("old.starkbackup", open(out, "rb"), "application/octet-stream")})
print(r.status_code, r.text[:300])
assert r.status_code == 200
finish(r)
assert set(NEW) <= columns(DB)
s = SessionLocal()
assert [(u.username, u.own_password, u.name_key) for u in s.query(models.User).order_by(models.User.id)] == [("local", None, "local"), (OLD_NAME, None, "\u0639\u0644\u06cc\u0631\u0636\u0627")]
s.close()
me = c.get("/api/v1/auth/me", headers=h)
assert me.status_code == 200 and me.json()["has_password"] is False
assert [w["name"] for w in c.get("/api/v1/workspaces/", headers=h).json()].count("Letters") == 1
assert c.post("/api/v1/auth/login", data={"username": "a", "password": "b"}).status_code == 401
assert app_request(c, "POST", "/api/v1/auth/desktop-session").status_code == 409   # two accounts, "local" of an older version: the login page
print("RESTORED")
"""


@pytest.mark.parametrize("kind", ["zip", "backup"])
def test_an_older_backup_is_restored_into_the_running_engine(tmp_path, kind):
    r = _run(tmp_path, SCRIPT, kind)
    assert r.returncode == 0 and "RESTORED" in r.stdout, r.stdout[-2000:] + r.stderr[-4000:]


def _run(tmp_path, script, kind):
    tests = os.path.dirname(os.path.abspath(__file__))
    (tmp_path / "data").mkdir()
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([os.path.dirname(tests), tests, os.environ.get("PYTHONPATH", "")]),
           "SECRET_KEY": "d" * 64, "PYTEST_CURRENT_TEST": "x"}
    return subprocess.run([sys.executable, "-W", "ignore", "-c", script, kind], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=280)


def test_a_migration_is_tried_again_and_then_fails_visibly(tmp_path):
    import sqlite3
    import threading
    import time
    from sqlalchemy import create_engine
    from app.db.schema import SchemaFailed, ensure_schema
    file = tmp_path / "x.db"
    e = create_engine(f"sqlite:///{file}", connect_args={"timeout": 0.05})
    ensure_schema(e)
    with e.begin() as conn:
        conn.exec_driver_sql("ALTER TABLE users DROP COLUMN own_password")
    e.dispose()
    # another program holds the file: for a moment
    con = sqlite3.connect(file, check_same_thread=False)
    con.execute("BEGIN EXCLUSIVE")
    threading.Timer(0.6, con.rollback).start()
    assert ensure_schema(e, tries=20, pause=0.1) == ["users.own_password"]
    # ... and for good
    with e.begin() as conn:
        conn.exec_driver_sql("ALTER TABLE users DROP COLUMN own_password")
    e.dispose()
    con.execute("BEGIN IMMEDIATE")
    t0 = time.time()
    with pytest.raises(SchemaFailed, match="users.own_password"):
        ensure_schema(e, tries=3, pause=0.05)
    assert time.time() - t0 < 20
    con.rollback()
    con.close()


FAILS = SCRIPT.replace("print(r.status_code, r.text[:300])", """print(r.status_code, r.text[:300])
from app.db.schema import SchemaFailed
assert r.status_code == 500 and "Nothing was changed" in r.text
s = SessionLocal()
assert [(u.username, u.own_password) for u in s.query(models.User)] == [("local", 0)]
s.close()
assert not os.path.exists(os.path.join("data", "restore-staging"))
assert c.get("/api/v1/auth/me", headers=h).status_code == 200
print("REFUSED"); raise SystemExit(0)
""").replace("DB = os.path.join", """import app.db.schema as m
m.PAUSE_SECONDS = 0
real = m.text
def broken(sql):
    if "ADD COLUMN index_attempts" in sql:
        raise OSError("disk full")
    return real(sql)
m.text = broken
DB = os.path.join""", 1)


@pytest.mark.parametrize("kind", ["zip", "backup"])
def test_a_backup_that_cannot_be_brought_to_this_version_changes_nothing(tmp_path, kind):
    r = _run(tmp_path, FAILS, kind)
    assert r.returncode == 0 and "REFUSED" in r.stdout, r.stdout[-2000:] + r.stderr[-4000:]


def test_the_migration_is_run_again_without_harm(tmp_path):
    from sqlalchemy import create_engine
    from app.db.schema import ensure_schema
    e = create_engine(f"sqlite:///{tmp_path / 'x.db'}")
    ensure_schema(e)
    with e.begin() as conn:
        conn.exec_driver_sql("ALTER TABLE users DROP COLUMN own_password")
    assert ensure_schema(e) == ["users.own_password"] and ensure_schema(e) == []


def test_the_first_error_of_a_restore_is_the_one_that_is_told(monkeypatch, tmp_path):
    from app.api import backup
    from app.services import backup_service as b
    monkeypatch.setattr(backup, "_save_upload", lambda f: str(tmp_path / "x"))
    (tmp_path / "x").write_text("x")
    monkeypatch.setattr(b, "stage_restore", lambda *a: {"ok": True})
    monkeypatch.setattr(b, "staged_data_key", lambda: None)
    monkeypatch.setattr(backup, "_release_live_state", lambda: None)
    opened = []

    def reopen(key):
        opened.append(key)
        raise RuntimeError("second")
    monkeypatch.setattr(backup, "_reopen_live_state", reopen)

    def apply():
        raise OSError("first")
    monkeypatch.setattr(b, "apply_pending_restore", apply)
    with pytest.raises(OSError, match="first"):
        backup.restore(file=None, passphrase="p", current_user=None)
    assert opened == [None], "opened again all the same"

    def locked():
        raise b.BackupError("locked_files", "in use")
    (tmp_path / "x").write_text("x")
    monkeypatch.setattr(b, "apply_pending_restore", locked)
    with pytest.raises(RuntimeError, match="second"):          # no error of the restore itself: this one
        backup.restore(file=None, passphrase="p", current_user=None)
    (tmp_path / "x").write_text("x")
    monkeypatch.setattr(backup, "_reopen_live_state", lambda key: None)
    assert backup.restore(file=None, passphrase="p", current_user=None)["pending"] is True


LOST = """
import base64, io, os, sys, tempfile
from fastapi.testclient import TestClient
from app.main import app
from app.core import crypto
from app.core.protection import protection
from app.services import backup_service as backups
from app.services.rag_service import rag_service
from app.api import backup as api
from app_requests import app_request
c = TestClient(app)
token = app_request(c, "POST", "/api/v1/auth/desktop-session").json()["access_token"]
h = {"Authorization": "Bearer " + token}
assert c.post("/api/v1/workspaces/", json={"name": "Letters"}, headers=h).status_code == 200
key = crypto.new_key()
protection.set_key(key); protection.mark_enabled(True)
out = os.path.join(tempfile.mkdtemp(), "b.starkbackup")
backups.create_backup(out, "a long passphrase 123", chroma_client=rag_service.chroma_client)
# Windows: the data files are in use while the engine answers the request, so the backup is put in place at the next
# start (the answer says "pending"). What that start does is done here.
def finish(r):
    if r.status_code == 200 and r.json().get("pending"):
        assert os.name == "nt", r.text
        from app.api import backup as live
        from app.services import backup_service as later
        live._release_live_state()
        done = later.apply_pending_restore()
        live._reopen_live_state(done.get("data_key"))
    return r
def restore():
    with open(out, "rb") as f:
        return finish(c.post("/api/v1/system/backup/restore", headers=h, data={"passphrase": "a long passphrase 123"}, files={"file": ("b.starkbackup", f, "application/octet-stream")}))
B64 = base64.b64encode(key).decode()
B = "/api/v1/system/backup"
r = restore()
assert r.status_code == 200 and r.json()["data_key"] == B64, r.text
# the answer did not arrive: the window asks again
assert c.get(B + "/status", headers=h).json()["key_waiting"] is True
assert c.post(B + "/restored-key").status_code == 401
assert c.post(B + "/restored-key", headers={**h, "x-starkllm-phone": "1"}).status_code == 403
assert c.post(B + "/restored-key", headers=h).json() == {"data_key": B64}
assert c.post(B + "/key-stored", headers=h).json() == {"ok": True}
assert c.get(B + "/status", headers=h).json()["key_waiting"] is False and c.post(B + "/restored-key", headers=h).status_code == 404
# the app hands over this key: it has it. Another key changes nothing
assert restore().status_code == 200 and backups.waiting_key == B64
backups.key_arrived("other"); assert backups.waiting_key == B64
assert app_request(c, "POST", "/api/v1/system/protection/unlock", sealed={"key": B64}).status_code == 200 and backups.waiting_key is None
# a power cut: nothing in memory, the data is locked, the key is on no disk. The same backup is restored again.
backups.waiting_key = None; backups._unpacked_keys.clear(); protection.clear_key()
assert protection.locked
for d, _, fs in os.walk("data"):
    for f in fs:
        assert key not in open(os.path.join(d, f), "rb").read() and B64.encode() not in open(os.path.join(d, f), "rb").read(), f
assert c.post("/api/v1/auth/login", data={"username": "a", "password": "b"}).status_code == 401
r = restore()
assert r.status_code == 200 and r.json()["data_key"] == B64 and not protection.locked, r.text
assert [w["name"] for w in c.get("/api/v1/workspaces/", headers=h).json()].count("Letters") == 1
print("RESTORED")
"""


def test_the_key_of_a_protected_restore_is_not_lost_when_its_answer_is(tmp_path):
    r = _run(tmp_path, LOST, "x")
    assert r.returncode == 0 and "RESTORED" in r.stdout, r.stdout[-2000:] + r.stderr[-4000:]
