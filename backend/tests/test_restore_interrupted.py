"""A restore that is cut off (power, locked files) loses nothing: the next start finishes it or puts everything back.

The power cut is simulated: an exception that nothing catches, before or after the n-th file operation. A locked file
on Windows is simulated too: renaming the folder fails, and one file in it cannot be deleted."""
import os
import shutil
import sqlite3
import threading
from datetime import datetime, timedelta

import pytest

from app.core.config import settings
from app.core.protection import ProtectionState
from app.services import backup_service as bk

LIGHT = dict(time_cost=1, memory_kib=64, parallelism=1)
PASS = "correct horse battery staple"


class Power(BaseException):
    """The power is gone: nothing in the product may catch this."""


class Folder:
    def __init__(self, root, documents=None):
        self.root = str(root)
        self.paths = bk.Paths(database=os.path.join(self.root, "starkllm.db"), uploads=os.path.join(self.root, "uploads"),
                              chroma=os.path.join(self.root, "chroma"), protection_dir=os.path.join(self.root, "protection"),
                              root=self.root, secure_index="")
        if documents is None:                                      # a copy of a folder
            return
        for part in ("uploads", "protection", "chroma"):
            os.makedirs(os.path.join(self.root, part))
        with open(os.path.join(self.paths.chroma, "marker"), "w") as f:
            f.write(",".join(documents))
        con = sqlite3.connect(self.paths.database)
        con.execute("create table documents (id integer primary key, filename text)")
        for d in documents:
            con.execute("insert into documents (filename) values (?)", (d,))
            with open(os.path.join(self.paths.uploads, d), "w") as f:
                f.write("content of " + d)
        con.commit()
        con.close()

    def rows(self):
        if not os.path.exists(self.paths.database):
            return "NO DATABASE"
        con = sqlite3.connect(f"file:{self.paths.database}?mode=ro", uri=True)
        try:
            return [r[0] for r in con.execute("select filename from documents order by filename")]
        finally:
            con.close()

    def uploads(self):
        return sorted(os.listdir(self.paths.uploads)) if os.path.isdir(self.paths.uploads) else "NO FOLDER"

    def chroma(self):
        try:
            with open(os.path.join(self.paths.chroma, "marker")) as f:
                return f.read()
        except OSError:
            return "NO STORE"

    def everything(self):
        return self.rows(), self.uploads(), self.chroma()

    def tree(self, top):
        return sorted(os.path.relpath(os.path.join(b, f), top) for b, _d, fs in os.walk(top) for f in fs)


BACKED_UP = (["old1.pdf", "old2.pdf"], ["old1.pdf", "old2.pdf"], "old1.pdf,old2.pdf")
CURRENT = (["new1.pdf", "new2.pdf", "new3.pdf"], ["new1.pdf", "new2.pdf", "new3.pdf"], "new1.pdf,new2.pdf,new3.pdf")


@pytest.fixture()
def backup(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "TEMP_DIR", str(tmp_path / "tmp"))
    monkeypatch.setattr(bk, "MOVE_PAUSE", 0, raising=False)
    src = Folder(tmp_path / "source", BACKED_UP[0])
    path = str(tmp_path / "b.starkbackup")
    bk.create_backup(path, PASS, paths=src.paths, state=ProtectionState(src.paths.protection_dir), kdf=LIGHT)
    return path


def staged(tmp_path, backup, name="live"):
    ready = tmp_path / "staged-once"
    if not ready.exists():
        bk.stage_restore(backup, PASS, Folder(ready, CURRENT[0]).paths)
    shutil.copytree(ready, tmp_path / name)
    return Folder(tmp_path / name)


def cut_power(monkeypatch, at, after):
    """Cut the power at the n-th file operation: before it happens, or right after it happened. Only the operations of
    the restore itself count, that is of this thread: a background job of an earlier test (the chroma scrubber also
    syncs files) took the cut for itself, and the restore ran through uncut."""
    count, me = {"n": 0}, threading.get_ident()

    def wrap(module, name):
        real = getattr(module, name)

        def step(*args, **kwargs):
            if threading.get_ident() != me:
                return real(*args, **kwargs)
            count["n"] += 1
            mine = count["n"]
            if mine == at and not after:
                raise Power()
            result = real(*args, **kwargs)
            if mine == at and after:
                raise Power()
            return result
        monkeypatch.setattr(module, name, step)
    for name in ("rename", "replace", "remove", "makedirs", "fsync"):
        wrap(os, name)
    return count


def apply_until_cut(monkeypatch, live, at, after):
    with monkeypatch.context() as m:
        count = cut_power(m, at, after)
        try:
            bk.apply_pending_restore(live.paths)
            assert count["n"] < at, f"the power was not cut at step {at}"       # else the test would prove nothing
            return False
        except Power:
            return True


@pytest.mark.parametrize("after", [False, True], ids=["before", "after"])
def test_power_cut_at_every_step_the_next_start_finishes_the_restore(tmp_path, backup, monkeypatch, after):
    uncut = staged(tmp_path, backup, "uncut")
    with monkeypatch.context() as m:
        total = cut_power(m, 0, after)
        bk.apply_pending_restore(uncut.paths)
    steps = 0
    for at in range(1, total["n"] + 2):
        live = staged(tmp_path, backup, f"live{at}")
        if not apply_until_cut(monkeypatch, live, at, after):
            break
        steps += 1
        bk.apply_pending_restore(live.paths)                                   # the next start
        assert live.everything() == BACKED_UP, f"cut at step {at}"
        assert not bk.pending_restore(live.paths)
        # the data from before is kept, complete and in one folder
        assert len(os.listdir(live.paths.undo)) == 1, f"cut at step {at}"
        undo = os.path.join(live.paths.undo, os.listdir(live.paths.undo)[0])
        assert sorted(os.listdir(os.path.join(undo, "uploads"))) == CURRENT[1], f"cut at step {at}"
        con = sqlite3.connect(os.path.join(undo, "database"))
        assert [r[0] for r in con.execute("select filename from documents order by 1")] == CURRENT[0]
        con.close()
        assert bk.discard_undo(live.paths) is True and live.everything() == BACKED_UP
        shutil.rmtree(live.root)
    # every operation of a whole restore was a cut, not only a few of them: one per move and note at least
    assert steps == total["n"] > 2 * len([c for c in bk._component_paths(uncut.paths).values() if c])


@pytest.mark.parametrize("after", [False, True], ids=["before", "after"])
def test_other_threads_do_not_take_the_cut(tmp_path, backup, monkeypatch, after):
    """As in the whole suite, where the scrubber of an earlier test is still at work."""
    stop, errors = threading.Event(), []
    noise = open(tmp_path / "noise", "w")

    def work():
        while not stop.is_set():
            try:
                os.fsync(noise.fileno())
                os.makedirs(tmp_path / "noise-folder", exist_ok=True)
            except BaseException as e:
                errors.append(e)
                return
    thread = threading.Thread(target=work)
    thread.start()
    try:
        for at in (1, 5, 9):
            live = staged(tmp_path, backup, f"noisy{at}")
            assert apply_until_cut(monkeypatch, live, at, after) is True
            bk.apply_pending_restore(live.paths)
            assert live.everything() == BACKED_UP
    finally:
        stop.set()
        thread.join()
        noise.close()
    assert errors == []


def test_two_power_cuts_in_a_row(tmp_path, backup, monkeypatch):
    n = 0
    for first in range(1, 60, 7):
        for second in range(1, 60, 9):
            live = staged(tmp_path, backup, f"live-{first}-{second}")
            if not apply_until_cut(monkeypatch, live, first, True):
                return
            apply_until_cut(monkeypatch, live, second, False)
            bk.apply_pending_restore(live.paths)
            assert live.everything() == BACKED_UP, (first, second)
            assert len(os.listdir(live.paths.undo)) == 1
            n += 1
            shutil.rmtree(live.root)
    assert n


def test_the_undo_copy_cannot_be_deleted_while_a_restore_is_not_finished(tmp_path, backup, monkeypatch):
    live = staged(tmp_path, backup)
    real = os.rename
    count = {"n": 0}

    def cut(a, b, **k):
        count["n"] += 1
        if count["n"] == 4:
            raise Power()
        return real(a, b, **k)
    with monkeypatch.context() as m:
        m.setattr(os, "rename", cut)
        with pytest.raises(Power):
            bk.apply_pending_restore(live.paths)
    before = live.tree(live.paths.undo)
    assert before
    with pytest.raises(bk.BackupError) as e:
        bk.discard_undo(live.paths)
    assert e.value.code == "restore_pending" and live.tree(live.paths.undo) == before
    # nor does staging another backup throw away the half that is still in staging
    with pytest.raises(bk.BackupError) as e:
        bk.stage_restore(backup, PASS, live.paths)
    assert e.value.code == "restore_pending"
    bk.apply_pending_restore(live.paths)
    assert live.everything() == BACKED_UP and bk.discard_undo(live.paths) is True


def test_a_restore_an_older_version_stopped_in_is_finished(tmp_path, backup):
    """2.7.0 and older wrote no journal: after a cut the database of the backup is in place, READY is still there, and
    their next start moved that database away again."""
    live = staged(tmp_path, backup)
    undo = os.path.join(live.paths.undo, (datetime.now() - timedelta(minutes=5)).strftime("%Y%m%d-%H%M%S"))
    os.makedirs(undo)
    shutil.move(live.paths.database, os.path.join(undo, "database"))
    shutil.move(os.path.join(live.paths.staging, "db", "starkllm.db"), live.paths.database)
    shutil.move(live.paths.uploads, os.path.join(undo, "uploads"))
    bk.apply_pending_restore(live.paths)
    assert live.everything() == BACKED_UP
    assert os.listdir(live.paths.undo) == [os.path.basename(undo)]
    assert sorted(os.listdir(os.path.join(undo, "uploads"))) == CURRENT[1]


def test_what_the_engine_made_between_two_starts_is_kept(tmp_path, backup, monkeypatch):
    live = staged(tmp_path, backup)
    real = os.rename
    with monkeypatch.context() as m:
        m.setattr(os, "rename", lambda a, b, **k: (real(a, b, **k), (_ for _ in ()).throw(Power())))
        with pytest.raises(Power):
            bk.apply_pending_restore(live.paths)                               # the database is aside, nothing is in place
    assert live.rows() == "NO DATABASE"
    con = sqlite3.connect(live.paths.database)                                 # something made an empty one
    con.execute("create table documents (id integer primary key, filename text)")
    con.execute("insert into documents (filename) values ('written in between')")
    con.commit()
    con.close()
    bk.apply_pending_restore(live.paths)
    assert live.everything() == BACKED_UP
    kept = [f for f in live.tree(live.paths.undo) if "made-in-between" in f]
    assert len(kept) == 1
    con = sqlite3.connect(os.path.join(live.paths.undo, kept[0]))
    assert con.execute("select filename from documents").fetchall() == [("written in between",)]
    con.close()


def windows_locks(monkeypatch, live, locked_file):
    """One open file in uploads: the folder cannot be renamed, the file cannot be deleted (WinError 32)."""
    real_rename, real_unlink, real_remove = os.rename, os.unlink, os.remove

    def rename(a, b, **k):
        if str(a) == live.paths.uploads:
            raise PermissionError(13, "WinError 32")
        return real_rename(a, b, **k)

    def unlink(p, *a, **k):
        if os.path.basename(str(p)) == locked_file and "restore-undo" not in str(p):
            raise PermissionError(13, "WinError 32")
        return real_unlink(p, *a, **k)
    monkeypatch.setattr(os, "rename", rename)
    monkeypatch.setattr(os, "unlink", unlink)
    monkeypatch.setattr(os, "remove", lambda p, *a, **k: unlink(p) if "new" in os.path.basename(str(p)) else real_remove(p, *a, **k))


def test_locked_file_everything_is_put_back_completely(tmp_path, backup, monkeypatch):
    live = staged(tmp_path, backup)
    with monkeypatch.context() as m:
        windows_locks(m, live, "new3.pdf")
        with pytest.raises(bk.BackupError) as e:
            bk.apply_pending_restore(live.paths)
    assert e.value.code == "locked_files"
    assert live.everything() == CURRENT                                        # all three files, not only the locked one
    assert bk.pending_restore(live.paths)
    assert not os.path.exists(live.paths.undo) or live.tree(live.paths.undo) == []
    assert bk.apply_pending_restore(live.paths)["applied"] and live.everything() == BACKED_UP


@pytest.mark.parametrize("after", [False, True], ids=["before", "after"])
def test_power_cut_while_putting_back(tmp_path, backup, monkeypatch, after):
    for at in range(1, 400):
        live = staged(tmp_path, backup, f"live{at}")
        real = os.rename

        def rename(a, b, **k):
            if str(a) == live.paths.chroma:
                raise OSError(5, "locked")
            return real(a, b, **k)
        with monkeypatch.context() as m:
            m.setattr(os, "rename", rename)
            cut_power(m, at, after)
            try:
                bk.apply_pending_restore(live.paths)
            except Power:
                pass
            except bk.BackupError as e:
                assert e.code == "locked_files" and live.everything() == CURRENT, at
                break
        bk.apply_pending_restore(live.paths)
        assert live.everything() == BACKED_UP, at
        undo = [f for f in live.tree(live.paths.undo) if f.endswith(".pdf")]
        assert len(undo) == 3, (at, undo)
        shutil.rmtree(live.root)
    else:
        raise AssertionError("never reached the end")


def test_putting_back_is_not_possible_the_start_says_so_and_loses_nothing(tmp_path, backup, monkeypatch):
    live = staged(tmp_path, backup)
    real = os.rename
    with monkeypatch.context() as m:
        def rename(a, b, **k):
            if str(a) == live.paths.chroma or str(b) == live.paths.uploads and "restore-undo" in str(a):
                raise PermissionError(13, "WinError 32")
            return real(a, b, **k)
        m.setattr(os, "rename", rename)
        with pytest.raises(bk.BackupError) as e:
            bk.apply_pending_restore(live.paths)
    assert e.value.code == "restore_incomplete"
    with pytest.raises(bk.BackupError):
        bk.discard_undo(live.paths)
    bk.apply_pending_restore(live.paths)                                       # later: the files are free
    assert live.everything() == BACKED_UP
    assert len([f for f in live.tree(live.paths.undo) if f.endswith(".pdf")]) == 3


def test_the_old_write_ahead_log_goes_with_the_old_database(tmp_path, backup):
    live = staged(tmp_path, backup)
    con = sqlite3.connect(live.paths.database)
    con.execute("pragma journal_mode=wal")
    con.execute("insert into documents (filename) values ('only in the log')")
    con.commit()
    # as after a power cut: the database and its log, without the clean close that empties the log
    copy = tmp_path / "copy"
    os.makedirs(copy)
    for side in ("", "-wal"):
        shutil.copy2(live.paths.database + side, copy / ("db" + side))
    con.close()
    for side in ("", "-wal"):
        shutil.copy2(copy / ("db" + side), live.paths.database + side)
    undo = bk.apply_pending_restore(live.paths)["undo"]
    assert live.rows() == BACKED_UP[0]
    con = sqlite3.connect(os.path.join(undo, "database"))
    assert ("only in the log",) in con.execute("select filename from documents").fetchall()
    con.close()


def test_between_two_drives_the_original_goes_only_when_the_copy_is_complete(tmp_path, monkeypatch):
    import errno
    real = os.rename

    def rename(a, b, **k):
        if os.path.dirname(str(a)) != os.path.dirname(str(b)):
            raise OSError(errno.EXDEV, "another drive")
        return real(a, b, **k)
    src, dst = tmp_path / "a" / "uploads", tmp_path / "b" / "uploads"
    os.makedirs(src); os.makedirs(dst.parent)
    (src / "x.pdf").write_text("x")
    monkeypatch.setattr(os, "rename", rename)
    bk._move(str(src), str(dst))
    assert (dst / "x.pdf").read_text() == "x" and not src.exists() and os.listdir(dst.parent) == ["uploads"]

    def locked(a, b, **k):
        if str(a) == str(dst) and str(b).endswith(".restore-old"):
            raise PermissionError(13, "WinError 32")
        return rename(a, b, **k)
    monkeypatch.setattr(os, "rename", locked)
    with pytest.raises(OSError):
        bk._move(str(dst), str(src))
    assert (dst / "x.pdf").read_text() == "x" and not src.exists()


def test_the_engine_does_not_start_on_half_a_restore():
    """main.py: every other problem with a pending restore only goes to the log."""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(here, "app", "main.py"), encoding="utf-8") as f:
        head = f.read().split("from app.db.session import")[0]
    assert 'if getattr(_e, "code", "") == "restore_incomplete":\n        raise' in head


# --- A29: a backup of an older version, without a restart ---------------------------------------------------------

def test_restore_of_an_older_database_gets_the_new_columns_without_a_restart(tmp_path, monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from app.api import backup as api
    from app.db import models, session
    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    session.Base.metadata.create_all(engine)
    with Session(engine) as db:                            # an old document without the day it was added
        user = models.User(username="old", hashed_password="x")
        db.add(user); db.flush()
        ws = models.Workspace(name="w", user_id=user.id)
        db.add(ws); db.flush()
        db.add(models.Document(filename="a.txt", filepath="/gone/a.txt", workspace_id=ws.id, status="indexed"))
        db.commit()
    with engine.begin() as c:
        c.exec_driver_sql("ALTER TABLE documents DROP COLUMN added_by")
        c.exec_driver_sql("UPDATE documents SET created_at = NULL")
        c.exec_driver_sql("ALTER TABLE workspaces DROP COLUMN shared")
        c.exec_driver_sql("DROP TABLE deadline_done")
    monkeypatch.setattr(session, "engine", engine)
    monkeypatch.setattr(bk, "default_paths", lambda: bk.Paths(
        database=str(tmp_path / "old.db"), uploads="", chroma="", protection_dir="", root=str(tmp_path)))
    import app.core.chroma_store as chroma_store
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    monkeypatch.setattr(chroma_store, "open_chroma", lambda path: None)
    monkeypatch.setattr(rag_service, "chroma_client", None)
    monkeypatch.setattr(memory_service, "chroma_client", None)
    monkeypatch.setattr(memory_service, "refresh", lambda: None)
    monkeypatch.setattr(api.protection, "clear_key", lambda: None)
    api._reopen_live_state(None)
    with Session(engine) as db:
        assert db.query(models.Document).one().created_at is not None and db.query(models.Workspace).count() == 1
        assert db.query(models.DeadlineDone).all() == []


# --- A13: one leftover inbox row ---------------------------------------------------------------------------------

def test_the_engine_starts_with_a_leftover_inbox_decision(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main
    from app.db import models
    from app.db.session import SessionLocal
    for name in ("start_background_watcher", "stop_background_watcher"):
        monkeypatch.setattr(main.kb_service, name, lambda: None)
    from app.services import summaries, watch_service
    monkeypatch.setattr(watch_service.watcher, "start", lambda: None)
    monkeypatch.setattr(watch_service.watcher, "stop", lambda: None)
    monkeypatch.setattr(summaries, "resume_on_start", lambda: None)
    monkeypatch.setattr("app.api.documents.resume_interrupted_indexing", lambda: None)
    monkeypatch.setenv("STARKLLM_MAIL_IMPORT", "off")
    db = SessionLocal()
    try:
        user = models.User(username="orphan" + os.urandom(3).hex(), hashed_password="x")
        db.add(user)
        db.flush()
        db.add(models.DocumentReview(user_id=user.id, scope="ws", document_id=987654321, status="done"))
        db.commit()
    finally:
        db.close()
    with TestClient(main.app) as client:                                       # with: runs the startup
        assert client.get("/health").status_code == 200
    db = SessionLocal()
    try:
        assert db.query(models.DocumentReview).filter_by(document_id=987654321).count() == 0
    finally:
        db.close()
