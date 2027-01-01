"""Deleted data is overwritten: every connection of the database sets secure_delete, and the database is rewritten once
to clear what earlier versions left in its free space (app/db/deleted_data.py)."""
import sqlite3

from sqlalchemy import text

from app.db import deleted_data, session

ROOMY = lambda folder: 1 << 50   # noqa: E731


def _plain_bytes(path) -> bytes:
    with open(path, "rb") as f:
        return f.read()


def _old_free_space(db, marker):
    con = sqlite3.connect(db)
    con.execute("PRAGMA secure_delete = OFF")
    con.execute("CREATE TABLE notes (body TEXT)")
    con.execute("CREATE TABLE workspace_activity (id INTEGER PRIMARY KEY, document_id INTEGER, detail TEXT)")
    con.executemany("INSERT INTO notes VALUES (?)", [(f"{marker} {i}",) for i in range(50)])
    con.execute("INSERT INTO workspace_activity (document_id, detail) VALUES (NULL, 'zz-old-name.pdf')")
    con.execute("INSERT INTO workspace_activity (document_id, detail) VALUES (7, 'kept-name.pdf')")
    con.commit()
    con.execute("DELETE FROM notes")
    con.commit()
    con.close()
    assert marker.encode() in _plain_bytes(db)


def test_every_connection_overwrites_what_it_deletes(tmp_path):
    engine = session._sqlite_engine(f"sqlite:///{tmp_path / 'a.db'}")
    with engine.begin() as con:
        assert con.execute(text("PRAGMA secure_delete")).scalar() == 1
        con.execute(text("CREATE TABLE t (x TEXT)"))
        con.execute(text("INSERT INTO t VALUES ('zz-gone-for-good'), ('zz-stays')"))
    with engine.begin() as con:
        con.execute(text("DELETE FROM t WHERE x = 'zz-gone-for-good'"))
    engine.dispose()
    data = _plain_bytes(tmp_path / "a.db")
    assert b"zz-gone-for-good" not in data and b"zz-stays" in data


def test_the_engines_own_connections_overwrite(tmp_path):
    with session.SessionLocal() as db:
        assert db.execute(text("PRAGMA secure_delete")).scalar() == 1
    with session.side_session() as db:
        assert db.execute(text("PRAGMA secure_delete")).scalar() == 1


def test_the_rewrite_clears_old_free_space_once(tmp_path):
    db = str(tmp_path / "starkllm.db")
    _old_free_space(db, "zz-deleted-earlier")
    said = []
    assert deleted_data.overwrite_once(db, backed_up=True, free=ROOMY, say=said.append) == "done"
    data = _plain_bytes(db)
    assert b"zz-deleted-earlier" not in data and b"zz-old-name.pdf" not in data, "names of deleted documents go too"
    assert b"kept-name.pdf" in data, "a document that still exists keeps its name"
    assert said[0] == deleted_data.STEP and "overwritten" in said[-1] and "1 names" in said[-1]
    assert deleted_data.is_done(db)
    assert deleted_data.overwrite_once(db, backed_up=True, free=ROOMY, say=said.append) == "already"


def test_not_without_twice_the_space_and_not_without_a_copy(tmp_path):
    db = str(tmp_path / "starkllm.db")
    _old_free_space(db, "zz-deleted-earlier")
    size = len(_plain_bytes(db))
    said = []
    assert deleted_data.overwrite_once(db, backed_up=True, free=lambda d: 2 * size - 1, say=said.append) == "space"
    assert "twice the database" in said[-1]
    assert deleted_data.overwrite_once(db, backed_up=False, free=ROOMY, say=said.append) == "no-copy"
    assert b"zz-deleted-earlier" in _plain_bytes(db) and not deleted_data.is_done(db), "tried again at a later start"
    assert deleted_data.has_room(db, free=lambda d: 2 * size) and not deleted_data.has_room(db, extra=1, free=lambda d: 2 * size)


def test_a_new_database_needs_no_rewrite(tmp_path):
    db = str(tmp_path / "starkllm.db")
    assert deleted_data.overwrite_once(db, backed_up=False, free=ROOMY, say=lambda s: None) == "done"
    assert deleted_data.is_done(db)


def test_a_failed_rewrite_is_tried_once_more_a_week_later_then_never(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone
    db = str(tmp_path / "starkllm.db")
    _old_free_space(db, "zz-kept-after-failure")
    real_connect = sqlite3.connect

    class NoRoomForTheTemporaryFile:
        def __init__(self, *a, **kw):
            self.con = real_connect(*a, **kw)

        def execute(self, sql, *a):
            if sql == "VACUUM":
                raise sqlite3.OperationalError("database or disk is full")
            return self.con.execute(sql, *a)

        def close(self):
            self.con.close()

    monkeypatch.setattr(deleted_data.sqlite3, "connect", NoRoomForTheTemporaryFile)
    t0 = datetime(2027, 1, 10, tzinfo=timezone.utc)
    said = []
    assert deleted_data.overwrite_once(db, True, free=ROOMY, say=said.append, now=t0) == "failed"
    assert "tried once more in 7 days" in said[-1]
    for later in (timedelta(minutes=1), timedelta(days=6)):
        assert not deleted_data.due(db, t0 + later)
        assert deleted_data.overwrite_once(db, True, free=ROOMY, say=said.append, now=t0 + later) == "later"
    assert deleted_data.due(db, t0 + timedelta(days=7))
    assert deleted_data.overwrite_once(db, True, free=ROOMY, say=said.append, now=t0 + timedelta(days=7)) == "failed"
    assert "not tried again" in said[-1]
    assert not deleted_data.due(db, t0 + timedelta(days=400)) and not deleted_data.is_done(db)
    monkeypatch.setattr(deleted_data.sqlite3, "connect", real_connect)
    assert deleted_data.overwrite_once(db, True, free=ROOMY, say=said.append, now=t0 + timedelta(days=400)) == "later"


def test_a_copy_for_the_rewrite_never_takes_the_place_of_a_copy_made_before_an_update(tmp_path):
    from datetime import datetime, timedelta, timezone
    from app.db import upgrade_backup as U
    db = tmp_path / "data" / "starkllm.db"
    db.parent.mkdir()
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE users (id INTEGER)")
    con.execute("INSERT INTO users VALUES (1)")
    con.commit()
    con.close()
    folder = tmp_path / "backups"
    folder.mkdir()
    t0 = datetime(2027, 1, 10, tzinfo=timezone.utc)
    real = [U.file_name(f"2.9.{i}", t0 - timedelta(days=30 - i)) for i in range(5)]   # five copies of earlier updates
    for name in real:
        (folder / name).write_bytes(b"an earlier copy")
    for start in range(4):   # starts that each want a copy only for the rewrite (up to date database)
        con = sqlite3.connect(db)
        con.execute("INSERT INTO users VALUES (?)", (start + 2,))   # used in between: not the same bytes as the last copy
        con.commit()
        con.close()
        made = U.backup_if_older(str(db), str(folder), "2.10.0", ["users"], [], [], also_if_current=True,
                                 now=t0 + timedelta(days=start))
        assert made and f"-{U.CLEANUP}-" in made
    names = sorted(p.name for p in folder.iterdir())
    assert all(name in names for name in real), "the copies made before updates all stay"
    assert len([n for n in names if f"-{U.CLEANUP}-" in n]) == 1, "one copy for the rewrite, the newest"
