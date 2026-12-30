"""The engine copies an older database before it brings it up to date, however the new version was installed (2.9.2
release test: a silent installer update over an installed copy made no copy; only the in-app updater did)."""
import os
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine

from app.db import upgrade_backup as U
from app.db.schema import ADDED_COLUMNS
from app.db.session import Base

BACKEND = Path(__file__).resolve().parents[1]
# the newest column of this version; a database of the version before lacks it
OLD_TABLE, OLD_COLUMN = ADDED_COLUMNS[-1][0], ADDED_COLUMNS[-1][1]
# and a table of this version (one no other table points to)
NEW_TABLE = next(t.name for t in reversed(Base.metadata.sorted_tables) if t.name not in ("users", OLD_TABLE))


def _heads():
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    return ScriptDirectory.from_config(cfg).get_heads()


def _old_database(folder: Path) -> Path:
    """A database as an earlier version left it: data in it, its Alembic revision, a table and a column of this version
    missing."""
    db = folder / "data" / "starkllm.db"
    db.parent.mkdir(parents=True)
    engine = create_engine(f"sqlite:///{db}")
    Base.metadata.create_all(bind=engine)
    engine.dispose()
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)")
    con.execute("INSERT INTO alembic_version VALUES (?)", (_heads()[0],))
    con.execute(f'ALTER TABLE "{OLD_TABLE}" DROP COLUMN "{OLD_COLUMN}"')
    con.execute(f'DROP TABLE "{NEW_TABLE}"')
    con.execute("INSERT INTO users (username, hashed_password) VALUES ('kim', 'x')")
    con.commit()
    con.close()
    return db


def _start(folder: Path):
    """The engine's start without Docker up to the database (serve_native.main), in the user's folder."""
    env = {k: v for k, v in os.environ.items() if k != "SQLITE_URL"}
    env["PYTHONPATH"] = str(BACKEND)
    code = "import os, serve_native; os.makedirs('data', exist_ok=True); serve_native.prepare_database()"   # as main()
    r = subprocess.run([sys.executable, "-c", code], cwd=folder, env=env, capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stderr[-3000:]
    return r


def _backups(folder: Path):
    d = folder / "backups"
    return sorted(d.iterdir()) if d.is_dir() else []


def _tables(db: Path):
    con = sqlite3.connect(db)
    try:
        return {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    finally:
        con.close()


def _columns(db: Path, table: str):
    con = sqlite3.connect(db)
    try:
        return {r[1] for r in con.execute(f'PRAGMA table_info("{table}")')}
    finally:
        con.close()


def test_installer_update_copies_the_old_database_before_it_is_changed(tmp_path):
    db = _old_database(tmp_path)
    (db.parent / U.VERSION_FILE).write_text("2.9.2", encoding="utf-8")
    before = db.read_bytes()
    _start(tmp_path)
    copies = _backups(tmp_path)
    assert len(copies) == 1, copies
    assert U.NAME.match(copies[0].name) and copies[0].name.startswith("starkllm-2.9.2-")
    assert U.STAMP.search(copies[0].name), "named like the in-app updater's copies (desktop/updates.js)"
    assert copies[0].read_bytes() == before, "the copy is the database as it was, byte for byte"
    assert db.read_bytes() != before, "then the database was brought up to date"
    assert NEW_TABLE in _tables(db) and NEW_TABLE not in _tables(copies[0])
    assert OLD_COLUMN not in _columns(copies[0], OLD_TABLE), "the copy is of the earlier version"
    # the next start finds the database up to date: no second copy
    con = sqlite3.connect(db)
    con.execute(f'ALTER TABLE "{OLD_TABLE}" ADD COLUMN "{OLD_COLUMN}" INTEGER')   # what app/main.py ensure_schema adds
    con.commit()
    con.close()
    _start(tmp_path)
    assert _backups(tmp_path) == copies


def test_no_second_copy_when_the_in_app_updater_made_one(tmp_path):
    db = _old_database(tmp_path)
    updater = tmp_path / "backups" / "starkllm-2.9.2-2026-12-28T10-00-00-000Z.db"
    updater.parent.mkdir()
    shutil.copyfile(db, updater)
    _start(tmp_path)
    assert _backups(tmp_path) == [updater]


def test_no_copy_for_a_new_installation(tmp_path):
    _start(tmp_path)
    assert (tmp_path / "data" / "starkllm.db").is_file()
    assert _backups(tmp_path) == []
    assert (tmp_path / "data" / U.VERSION_FILE).read_text(encoding="utf-8").strip(), "the version is noted for next time"


def test_older_means_a_table_a_column_or_a_migration_of_this_version_is_missing(tmp_path):
    db = tmp_path / "s.db"
    assert U.is_older(str(db), ["users"], [], []) is False, "no file"
    db.write_bytes(b"")
    assert U.is_older(str(db), ["users"], [], []) is False, "empty file"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE users (id INTEGER, name TEXT)")
    con.execute("CREATE TABLE alembic_version (version_num TEXT)")
    con.execute("INSERT INTO alembic_version VALUES ('b7')")
    con.commit()
    con.close()
    assert U.is_older(str(db), ["users"], [("users", "name", "TEXT")], ["b7"]) is False
    assert U.is_older(str(db), ["users", "chats"], [], ["b7"]) is True
    assert U.is_older(str(db), ["users"], [("users", "call_me", "TEXT")], ["b7"]) is True
    assert U.is_older(str(db), ["users"], [("chats", "pins", "TEXT")], ["b7"]) is False, "a column of a missing table"
    assert U.is_older(str(db), ["users"], [], ["c8"]) is True


def test_old_version_unknown_names_the_new_one(tmp_path):
    db = tmp_path / "data" / "starkllm.db"
    db.parent.mkdir()
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE users (id INTEGER)")
    con.commit()
    con.close()
    now = datetime(2026, 12, 29, 10, 0, 0, 123000, tzinfo=timezone.utc)
    made = U.backup_if_older(str(db), str(tmp_path / "backups"), "2.10.0", ["users", "chats"], [], [], now=now)
    assert os.path.basename(made) == "starkllm-before-2.10.0-2026-12-29T10-00-00-123Z.db"


def test_the_newest_five_copies_are_kept(tmp_path):
    folder = tmp_path / "backups"
    folder.mkdir()
    for day in range(1, 7):
        (folder / f"starkllm-2.9.{day}-2026-12-0{day}T10-00-00-000Z.db").write_bytes(b"old")
    (folder / "notes.txt").write_text("mine")
    db = tmp_path / "data" / "starkllm.db"
    db.parent.mkdir()
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE users (id INTEGER)")
    con.commit()
    con.close()
    made = U.backup_if_older(str(db), str(folder), "2.10.0", ["users", "chats"], [], [])
    names = sorted(p.name for p in folder.iterdir())
    assert os.path.basename(made) in names and "notes.txt" in names
    assert len([n for n in names if U.NAME.match(n)]) == U.KEEP
    assert "starkllm-2.9.1-2026-12-01T10-00-00-000Z.db" not in names, "the oldest go"


def test_no_change_when_the_copy_cannot_be_made(tmp_path):
    db = tmp_path / "data" / "starkllm.db"
    db.parent.mkdir()
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE users (id INTEGER)")
    con.commit()
    con.close()
    blocked = tmp_path / "backups"
    blocked.write_text("a file where the folder should be")
    with pytest.raises(U.BackupFailed):
        U.backup_if_older(str(db), str(blocked), "2.10.0", ["users", "chats"], [], [])
