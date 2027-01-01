"""A copy of the database before a new version changes it, however that version was installed.

The in-app updater copies the database before it starts the installer (desktop/updates.js backupDatabase). A version
installed another way (the installer started by hand, or silently with /S over an installed copy) had no such copy: the
engine changed the database at its first start. So the engine without Docker (serve_native.py) makes the same copy
itself when it finds a database older than its code, before the tables, columns and migrations of this version are
added: in the same folder, with the same name, keeping the same number of copies. It makes none when the updater's copy
of this very database is already there, and none for a new database (there is nothing to lose yet)."""
import hashlib
import logging
import os
import re
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, Optional, Set, Tuple

logger = logging.getLogger(__name__)

KEEP = 5                                   # desktop/updates.js KEEP_BACKUPS
NAME = re.compile(r"^starkllm-.*\.db$")    # desktop/updates.js BACKUP_NAME
STAMP = re.compile(r"-(\d{4}-\d{2}-\d{2})T(\d{2})-(\d{2})-(\d{2})-(\d{3})Z\.db$")
CLEANUP = "before-cleanup"                 # in the name of a copy made only for the rewrite of db/deleted_data.py
VERSION_FILE = "app-version"               # next to the database: the version that last brought it up to date
_SAFE = re.compile(r"[^0-9A-Za-z.+_-]")


class BackupFailed(RuntimeError):
    """The copy could not be made: the database must not be changed then. required is False for a copy that was asked
    for although this version adds nothing to the database (also_if_current): the start goes on without it."""

    def __init__(self, message: str, required: bool = True):
        super().__init__(message)
        self.required = required


def _schema(db: str) -> Tuple[Set[str], Dict[str, Set[str]], Optional[str]]:
    """The tables, their columns and the Alembic revision of a database file, read without changing it. After a crash or
    a power cut in the middle of a write SQLite has to put the database back as it was before that write (its
    -journal file), which a read-only connection cannot do: then it is read with a normal connection, which does it."""
    try:
        return _read_schema(sqlite3.connect(Path(db).resolve().as_uri() + "?mode=ro", uri=True))
    except sqlite3.OperationalError:
        if not os.path.isfile(db + "-journal"):
            raise
        logger.info("The database was left in the middle of a write: it is put back as it was before that write")
        return _read_schema(sqlite3.connect(db))


def _read_schema(con: sqlite3.Connection) -> Tuple[Set[str], Dict[str, Set[str]], Optional[str]]:
    try:
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        columns = {t: {r[1] for r in con.execute(f'PRAGMA table_info("{t}")')} for t in tables}
        revision = None
        if "alembic_version" in tables:
            row = con.execute("SELECT version_num FROM alembic_version").fetchone()
            revision = row[0] if row else None
        return tables, columns, revision
    finally:
        con.close()


def is_older(db: str, tables: Iterable[str], added_columns: Iterable[tuple], heads: Iterable[str] = ()) -> bool:
    """True when the database exists, holds data of an earlier start and lacks a table, a column or a migration of this
    version. A missing or empty file is a new database: False."""
    if not os.path.isfile(db) or os.path.getsize(db) == 0:
        return False
    have, columns, revision = _schema(db)
    if not have:
        return False
    if any(t not in have for t in tables):
        return True
    if any(t in columns and c not in columns[t] for t, c, *_ in added_columns):
        return True
    heads = set(heads)
    return bool(heads) and revision not in heads


def _digest(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def already_saved(db: str, folder: str) -> Optional[str]:
    """A copy in the folder with the same bytes as the database (the in-app updater made it before the installer ran,
    and nothing has changed the database since), else None."""
    if not os.path.isdir(folder):
        return None
    size, mine = os.path.getsize(db), None
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if not NAME.match(name) or not os.path.isfile(path) or os.path.getsize(path) != size:
            continue
        mine = mine or _digest(db)
        if _digest(path) == mine:
            return path
    return None


def _made_at(folder: str, name: str) -> float:
    """When a copy was made: the time in its name, else the file's time (desktop/updates.js backupTime)."""
    m = STAMP.search(name)
    if m:
        try:
            stamp = f"{m[1]}T{m[2]}:{m[3]}:{m[4]}.{m[5]}+00:00"
            return datetime.fromisoformat(stamp).timestamp()
        except ValueError:
            pass
    try:
        return os.path.getmtime(os.path.join(folder, name))
    except OSError:
        return 0.0


def _prune(folder: str, keep_name: str) -> None:
    """Keeps the newest KEEP copies; the one just made is never removed."""
    try:
        older = [n for n in os.listdir(folder) if NAME.match(n) and n != keep_name]
        older.sort(key=lambda n: (_made_at(folder, n), n), reverse=True)
        for name in older[KEEP - 1:]:
            os.remove(os.path.join(folder, name))
    except OSError as e:
        logger.warning("Older database backups could not be removed: %s", e)


def _prune_cleanup(folder: str, keep_name: str) -> None:
    """Only the newest copy made for the rewrite of deleted data is kept; copies made before an update stay."""
    try:
        for name in os.listdir(folder):
            if NAME.match(name) and f"-{CLEANUP}-" in name and name != keep_name:
                os.remove(os.path.join(folder, name))
    except OSError as e:
        logger.warning("Older copies of the database could not be removed: %s", e)


def file_name(version: str, now: datetime) -> str:
    """starkllm-<version>-2026-12-29T10-00-00-000Z.db, as the in-app updater names its copies."""
    now = now.astimezone(timezone.utc)
    stamp = now.strftime("%Y-%m-%dT%H-%M-%S-") + f"{now.microsecond // 1000:03d}Z"
    return f"starkllm-{_SAFE.sub('_', version) or 'unknown'}-{stamp}.db"


def last_version(db: str) -> Optional[str]:
    try:
        with open(os.path.join(os.path.dirname(db), VERSION_FILE), encoding="utf-8") as f:
            return f.read().strip()[:40] or None
    except OSError:
        return None


def remember_version(db: str, version: str) -> None:
    """Notes the version that brought the database up to date, for the name of the next copy."""
    if not version or not os.path.isfile(db):
        return
    try:
        with open(os.path.join(os.path.dirname(db), VERSION_FILE), "w", encoding="utf-8") as f:
            f.write(version)
    except OSError as e:
        logger.warning("The version of the database could not be noted: %s", e)


def backup_if_older(db: str, folder: str, version: str, tables: Iterable[str], added_columns: Iterable[tuple],
                    heads: Iterable[str] = (), now: Optional[datetime] = None, also_if_current: bool = False) -> Optional[str]:
    """Copies an older database into the folder before this version changes it. Returns the new copy, or None when no
    copy was needed (new database, database up to date, or the updater's copy is there). Raises BackupFailed when the
    copy could not be made. also_if_current: a database that holds data is copied even if it is up to date (before the
    one-time rewrite of db/deleted_data.py)."""
    required = is_older(db, tables, added_columns, heads)
    if not required and not (also_if_current and os.path.isfile(db) and os.path.getsize(db) > 0):
        return None
    saved = already_saved(db, folder)
    if saved:
        logger.info("Database of an earlier version: the copy made before the update is there (%s)", saved)
        return None
    old = last_version(db) or f"before-{version or 'update'}"
    # a copy only for the rewrite of deleted data has a name of its own: it never takes the place of a copy made before
    # an update (_prune), only of an earlier one of its kind
    name = file_name(old if required else f"{old}-{CLEANUP}", now or datetime.now(timezone.utc))
    target = os.path.join(folder, name)
    part = target + ".part"   # under its own name only once it is whole: a copy cut off by a crash is no backup
    try:
        os.makedirs(folder, exist_ok=True)
        shutil.copyfile(db, part)
        with open(part, "rb+") as f:
            os.fsync(f.fileno())
        os.replace(part, target)
    except OSError as e:
        try:
            os.remove(part)   # no half copy that looks like a backup
        except OSError:
            pass
        raise BackupFailed(f"The database could not be copied before this version changes it ({e}). "
                           "Make sure there is enough free disk space, then start StarkLLM again.", required) from e
    logger.info("Database of an earlier version copied to %s before it is brought up to date", target)
    _prune(folder, name) if required else _prune_cleanup(folder, name)
    return target
