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
