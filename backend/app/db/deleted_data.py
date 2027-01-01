"""Deleted data is overwritten.

Every connection of the database sets secure_delete (db/session.py): the space that a deleted or changed row leaves in
the file is filled with zeros. Space that earlier versions freed still holds the old bytes until SQLite reuses it, so
the engine without Docker (serve_native.py) rewrites the database once, at the first start of this version: after the
copy that is made before a version changes the database (db/upgrade_backup.py), never without it. Before the rewrite,
the activity of a shared workspace forgets the names of documents that were deleted for good (older versions kept
them there). The rewrite needs free disk space of twice the database; with less it waits for a later start. A rewrite
that fails is tried once more after WAIT_DAYS, then no more (TRIED_FILE): no start makes a copy for it again and again."""
import json
import os
import shutil
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from typing import Callable

DONE_FILE = "deleted-data-overwritten"   # next to the database: the one-time rewrite is done
STEP = "STARKLLM-STEP overwrite-deleted"  # a line of the engine's output: the desktop app shows the step (native-start.js)
ROOM = 2                                  # free disk space needed, as a multiple of the database's size
TRIED_FILE = "deleted-data-overwrite-tried"   # next to the database: failed rewrites, {"failures": n, "last": time}
MAX_TRIES, WAIT_DAYS = 2, 7               # a failed rewrite is tried once more, a week later


def _say(text: str) -> None:
    print(text, flush=True)   # reaches engine-native.log before the engine's logging is set up (serve_native.py)


def _size(n: int) -> str:
    return f"{n / (1 << 20):.0f} MB"


def _free(folder: str) -> int:
    return shutil.disk_usage(folder).free


def has_room(db: str, extra: int = 0, free: Callable[[str], int] = None) -> bool:
    """Enough free disk space for the rewrite: twice the database, plus extra copies of it (one that is still to be
    made before the rewrite)."""
    size = os.path.getsize(db) if os.path.isfile(db) else 0
    return (free or _free)(os.path.dirname(os.path.abspath(db))) >= (ROOM + extra) * size


def is_done(db: str) -> bool:
    return os.path.isfile(os.path.join(os.path.dirname(os.path.abspath(db)), DONE_FILE))


def _tried_path(db: str) -> str:
    return os.path.join(os.path.dirname(os.path.abspath(db)), TRIED_FILE)


def failures(db: str):
    """(failed rewrites so far, time of the last one) from TRIED_FILE; (0, None) when none failed."""
    try:
        with open(_tried_path(db), encoding="utf-8") as f:
            data = json.load(f)
        return int(data.get("failures", 0)), datetime.fromisoformat(data["last"])
    except (OSError, ValueError, KeyError, TypeError):
        return 0, None


def note_failure(db: str, now: datetime = None) -> int:
    count = failures(db)[0] + 1
    try:
        with open(_tried_path(db), "w", encoding="utf-8") as f:
            json.dump({"failures": count, "last": (now or datetime.now(timezone.utc)).isoformat()}, f)
    except OSError as e:
        _say(f"database: could not note the failed rewrite ({e})")
    return count


def due(db: str, now: datetime = None) -> bool:
    """The rewrite is to be tried at this start: not done yet, and not after failures (once more WAIT_DAYS after the
    first, then never)."""
    if is_done(db):
        return False
    count, last = failures(db)
    if count >= MAX_TRIES:
        return False
    return not count or last is None or (now or datetime.now(timezone.utc)) - last >= timedelta(days=WAIT_DAYS)


def mark_done(db: str) -> None:
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(db)), DONE_FILE), "w", encoding="utf-8") as f:
            f.write(datetime.now(timezone.utc).isoformat())
    except OSError as e:
        _say(f"database: could not note that deleted data was overwritten ({e}); it is done again at the next start")


def forget_deleted_names(con: sqlite3.Connection) -> int:
    """The activity of a shared workspace names a document that was deleted for good only as "a deleted document":
    such rows no longer point to a document (models.forget_documents)."""
    if not con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'workspace_activity'").fetchone():
        return 0
    return con.execute("UPDATE workspace_activity SET detail = NULL WHERE document_id IS NULL AND detail IS NOT NULL").rowcount


def overwrite_once(db: str, backed_up: bool, free: Callable[[str], int] = None, say: Callable[[str], None] = _say,
                   now: datetime = None) -> str:
    """Rewrites the database once so that nothing deleted stays in its free space. Returns what happened: "done",
    "already" (an earlier start did it), "no-copy" (no copy of the database was made before: not now), "space" (not
    enough free disk space: at a later start), "failed" (once more after WAIT_DAYS) or "later" (it failed before: not
    yet, or no more)."""
    if is_done(db):
        return "already"
    if not due(db, now):
        return "later"
    if not os.path.isfile(db) or os.path.getsize(db) == 0:
        mark_done(db)          # a new database: every row in it was written with secure_delete
        return "done"
    size = os.path.getsize(db)
    room = (free or _free)(os.path.dirname(os.path.abspath(db)))
    if room < ROOM * size:
        say(f"database: overwriting deleted data of earlier versions waits for a later start: it needs {_size(ROOM * size)} "
            f"of free disk space (twice the database), there are {_size(room)}")
        return "space"
    if not backed_up:
        say("database: deleted data of earlier versions is overwritten after a copy of the database was made; no copy "
            "was made at this start")
        return "no-copy"
    say(STEP)
    started = time.monotonic()
    try:
        con = sqlite3.connect(db, timeout=30, isolation_level=None)
        try:
            con.execute("PRAGMA secure_delete = ON")
            con.execute("BEGIN IMMEDIATE")
            forgotten = forget_deleted_names(con)
            con.execute("COMMIT")
            con.execute("VACUUM")
        finally:
            con.close()
    except sqlite3.Error as e:
        count = note_failure(db, now)
        again = f"it is tried once more in {WAIT_DAYS} days" if count < MAX_TRIES else "it is not tried again"
        say(f"database: overwriting deleted data of earlier versions failed ({e}); {again}")
        return "failed"
    mark_done(db)
    say(f"database: deleted data of earlier versions overwritten in {time.monotonic() - started:.1f} s "
        f"({_size(size)} -> {_size(os.path.getsize(db))}, {forgotten} names of deleted documents forgotten)")
    return "done"
