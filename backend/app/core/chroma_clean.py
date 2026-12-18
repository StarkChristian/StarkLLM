"""Remove what deleted documents left in the files of the search index, at the start of the engine.

ChromaDB keeps the text of deleted passages in three places of chroma.sqlite3:
* its log (embeddings_queue): the added text stays there as a normal row until the vectors are saved, which for a
  collection of less than 1000 passages never happens;
* the full-text index: deleted words only go when its parts are merged ("optimize");
* free space in the file: SQLite does not overwrite deleted rows. VACUUM writes every page anew.
The index folder of a deleted collection stays as well (chroma_store.wipe_index_leftovers).

Only at the start, before anything opens the store (main.py), never while the engine runs: ChromaDB brings its own copy
of SQLite, and two copies in one process do not see each other's file locks. SQLite does the work in transactions, so a
power cut, a full disk or a time limit leaves the store as it was, and the next start tries again.

Only log rows that ChromaDB has applied are touched. After a crash the log can hold additions and deletions it has not
applied yet; they are the only place these exist in."""
import contextlib
import json
import logging
import os
import pathlib
import shutil
import sqlite3
import subprocess
import sys
import time

logger = logging.getLogger(__name__)

MARK = ".deleted-text-removed"            # in the folder of the store: nothing was deleted since the last clean-up
TRIED = ".deleted-text-tried"             # an attempt began and did not end: too slow, killed, out of memory
MAX_BYTES = 1 << 30                       # a bigger index is left alone: the start would take too long
MAX_SECONDS = 60.0                        # looked at between steps; the desktop app waits 180 s for the Docker engine
TRY_AGAIN = 24 * 3600                     # then once a day, not at every start
SPACE = 2.2                               # VACUUM needs a copy and a journal
# collections in the middle of being exchanged (protection_migration, rag_service)
UNDER_WAY = ("__protecting", "__newmodel", "__oldmodel")
# A log row of no collection. The log numbers its rows with the highest number in it plus one, and every collection
# remembers up to which number it has read: if the last rows went, the next ones would get numbers that count as read,
# and would be lost. So the highest number stays taken.
PLACEHOLDER = "persistent://default/default/00000000-0000-0000-0000-000000000000"
DELETE = 3


class Skipped(Exception):
    """Not now; why. The store was not touched."""


def note_deleted(chroma_dir: str) -> None:
    """Called before passages are deleted or replaced: the next start cleans."""
    with contextlib.suppress(OSError):
        os.remove(os.path.join(chroma_dir, MARK))


def needed(chroma_dir: str) -> bool:
    return (os.path.isfile(os.path.join(chroma_dir, "chroma.sqlite3"))
            and not os.path.exists(os.path.join(chroma_dir, MARK)))


def _write(path: str, text: str) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _open_in_this_process(chroma_dir: str) -> bool:
    module = sys.modules.get("chromadb.api.shared_system_client")
    if module is None:
        return False
    here = os.path.realpath(chroma_dir)
    return any(name and os.path.realpath(name) == here
               for name in list(module.SharedSystemClient._identifier_to_system))


def _number(value):
    """A log number as ChromaDB stores it (older versions: eight bytes); None when it is something else."""
    if isinstance(value, bytes) and len(value) == 8:
        return int.from_bytes(value, "big")
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _applied(con, chroma_dir: str) -> list:
    """(topic, number up to which the collection's texts are applied, whether its vectors were ever saved)."""
    seen, folders = {}, {}
    for segment, scope, collection, seq in con.execute(
            "SELECT s.id, s.scope, s.collection, m.seq_id FROM segments s LEFT JOIN max_seq_id m ON m.segment_id = s.id"):
        seen.setdefault(collection, {})[scope] = seq
        if scope == "VECTOR":
            folders[collection] = segment
    out = []
    for (topic,) in con.execute("SELECT DISTINCT topic FROM embeddings_queue").fetchall():
        scopes = seen.get(topic.rsplit("/", 1)[-1])
        if not scopes or "VECTOR" not in scopes:
            continue                                        # not a collection as we know them: leave it
        upto = _number(scopes.get("METADATA"))
        if upto is not None:
            # saved: noted, or (killed while it was being saved for the first time) the files are there without the note
            saved = scopes["VECTOR"] is not None or os.path.exists(
                os.path.join(chroma_dir, folders[topic.rsplit("/", 1)[-1]], "index_metadata.pickle"))
            out.append((topic, upto, saved))
    return out


def clean_log(con, chroma_dir: str) -> int:
    """Take the text of replaced and deleted passages out of ChromaDB's log. Returns how many rows ChromaDB has not
    applied yet (after a crash); they and everything they need stay as they are."""
    applied = _applied(con, chroma_dir)
    waiting = con.execute("SELECT COUNT(*) FROM embeddings_queue WHERE topic != ?", (PLACEHOLDER,)).fetchone()[0]
    dropped = 0
    for topic, upto, saved in applied:
        waiting -= con.execute("SELECT COUNT(*) FROM embeddings_queue WHERE topic = ? AND seq_id <= ?", (topic, upto)).fetchone()[0]
        con.execute("CREATE TEMP TABLE newest (id TEXT PRIMARY KEY, seq INTEGER, deleted INTEGER) WITHOUT ROWID")
        con.execute("INSERT INTO newest SELECT id, MAX(seq_id), MAX(CASE WHEN operation = ? THEN seq_id END) "
                    "FROM embeddings_queue WHERE topic = ? AND seq_id <= ? GROUP BY id", (DELETE, topic, upto))
        # The vectors are read from the log (id, vector, operation); the text only by the part that has applied it.
        con.execute("UPDATE embeddings_queue SET metadata = NULL WHERE topic = ? AND seq_id <= ? AND metadata IS NOT NULL "
                    "AND seq_id < (SELECT n.seq FROM newest n WHERE n.id = embeddings_queue.id)", (topic, upto))
        if not saved:
            # no vectors are saved: ChromaDB reads the log from its first row at every start, and a passage that was added
            # and deleted is the same as one that never was. (Otherwise the saved index may still need the deletion.)
            dropped += con.execute(
                "DELETE FROM embeddings_queue WHERE topic = ? AND seq_id <= ? AND seq_id <= (SELECT n.deleted FROM newest n "
                "WHERE n.id = embeddings_queue.id)", (topic, upto)).rowcount
        con.execute("DROP TABLE newest")
    if dropped:
        numbers = [_number(v) or 0 for (v,) in con.execute("SELECT seq_id FROM max_seq_id")]
        top = max([con.execute("SELECT COALESCE(MAX(seq_id), 0) FROM embeddings_queue").fetchone()[0], *numbers])
        con.execute("DELETE FROM embeddings_queue WHERE topic = ?", (PLACEHOLDER,))
        con.execute("INSERT INTO embeddings_queue (seq_id, operation, topic, id) VALUES (?, ?, ?, 'x')",
                    (top + 1, DELETE, PLACEHOLDER))
    return waiting


def _check(con) -> None:
    tables = {name for (name,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    if not {"collections", "segments", "max_seq_id", "embeddings_queue", "embedding_fulltext_search"} <= tables:
        raise Skipped("the store has another layout")
    if any(name.endswith(UNDER_WAY) for (name,) in con.execute("SELECT name FROM collections")):
        raise Skipped("the search index is being changed")


def _ready(chroma_dir: str, max_bytes: int = MAX_BYTES) -> None:
    """Raises Skipped when the store must not be cleaned now."""
    if _open_in_this_process(chroma_dir):
        raise Skipped("the store is open already")
    size = os.path.getsize(os.path.join(chroma_dir, "chroma.sqlite3"))
    if size > max_bytes:
        raise Skipped(f"the index is too big ({size >> 20} MB)")
    if shutil.disk_usage(chroma_dir).free < SPACE * size + (16 << 20):
        raise Skipped("not enough free disk space")


def clean(chroma_dir: str, max_seconds: float = MAX_SECONDS, max_bytes: int = MAX_BYTES) -> bool:
    """Clean the store in `chroma_dir`, in this process. True: done; False: done, but ChromaDB has not applied its whole
    log yet (the next start cleans again). Raises Skipped, or what went wrong; the store is then as it was."""
    _ready(chroma_dir, max_bytes)
    return _clean_store(chroma_dir, max_seconds)


def _clean_store(chroma_dir: str, max_seconds: float = MAX_SECONDS) -> bool:
    path = os.path.join(chroma_dir, "chroma.sqlite3")
    from app.core.chroma_store import wipe_index_leftovers   # before the file is ours: it takes a moment to import
    # SQLite's temporary copy stays in the data folder: the system's may be small, and is another place for the text
    before = {name: os.environ.get(name) for name in ("SQLITE_TMPDIR", "TMP", "TEMP")}
    os.environ.update({name: chroma_dir for name in before})
    try:
        con = sqlite3.connect(pathlib.Path(path).absolute().as_uri() + "?mode=rw", uri=True, timeout=2, isolation_level=None)
        try:
            con.execute("PRAGMA locking_mode = EXCLUSIVE")
            try:
                con.execute("BEGIN EXCLUSIVE")               # another engine on the same folder: not now
            except sqlite3.OperationalError as e:
                raise Skipped(f"the store is in use ({e})")
            end = time.monotonic() + max_seconds
            con.set_progress_handler(lambda: time.monotonic() > end, 2000)
            try:
                con.execute("PRAGMA secure_delete = ON")
                _check(con)
                waiting = clean_log(con, chroma_dir)
                con.execute("INSERT INTO embedding_fulltext_search (embedding_fulltext_search) VALUES ('optimize')")
                con.execute("COMMIT")
            except BaseException:
                con.set_progress_handler(None, 0)
                with contextlib.suppress(sqlite3.Error):     # SQLite may have rolled back itself; the cause counts
                    con.execute("ROLLBACK")
                raise
            con.execute("VACUUM")
            # the folders beside it, while the file is still ours alone: an engine that started meanwhile (it would wait)
            # must not make an index in a folder that counts as left over
            con.set_progress_handler(None, 0)
            con.execute("BEGIN EXCLUSIVE")
            wiped = wipe_index_leftovers(chroma_dir, con=con)
            con.execute("COMMIT")
        finally:
            con.close()
    finally:
        for name, value in before.items():
            os.environ.pop(name, None) if value is None else os.environ.update({name: value})
    return waiting == 0 and wiped


# At the start the clean-up runs in a process of its own. The text it reads (SQLite's page cache, the full-text index)
# stays in that process's memory and ends with it, so the engine that opens the store afterwards, and the index files
# it creates (chroma_store.py, "Leftovers in the HNSW files"), never had it.
CHILD = ("import sys, json; sys.path.insert(0, sys.argv[1]); from app.core import chroma_clean as c; "
         "print('RESULT ' + json.dumps(c._child(sys.argv[2])), flush=True)")
CHILD_TIMEOUT = 10 * MAX_SECONDS                             # SQLite stops itself after MAX_SECONDS; this is the last resort


def _child(chroma_dir: str) -> dict:
    try:
        return {"whole": _clean_store(chroma_dir)}
    except Skipped as e:
        return {"skipped": str(e)}
    except sqlite3.OperationalError as e:
        return {"error": str(e), "sqlite": True}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


def _clean_in_child(chroma_dir: str, timeout: float = CHILD_TIMEOUT) -> bool:
    """_clean_store in a process of its own; the same result, Skipped or error as in this process."""
    backend = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    try:
        r = subprocess.run([sys.executable, "-s", "-P", "-c", CHILD, backend, chroma_dir], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout, env={**os.environ, "PYTHONUTF8": "1"},
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        raise sqlite3.OperationalError("interrupted: the clean-up took too long")
    line = [x for x in r.stdout.splitlines() if x.startswith("RESULT ")]
    if not line:
        raise RuntimeError(f"the clean-up ended with exit code {r.returncode}: {r.stderr.strip()[-300:]}")
    result = json.loads(line[-1][7:])
    if "skipped" in result:
        raise Skipped(result["skipped"])
    if "error" in result:
        raise (sqlite3.OperationalError if result.get("sqlite") else RuntimeError)(result["error"])
    return bool(result["whole"])


def clean_at_start(chroma_dir: str, *, restore_pending: bool = False, protection_state: dict = None, say=print) -> str:
    """The step of the start sequence. Returns what happened ("clean", "done", "again", "skipped: ...", "failed: ...") and
    says so in the log. Never raises: whatever happens, the engine starts."""
    try:
        if not needed(chroma_dir):
            return "clean"
        migration = (protection_state or {}).get("migration") or {}
        tried = os.path.join(chroma_dir, TRIED)
        if restore_pending:
            raise Skipped("a restore is not finished")
        if migration.get("state") == "running" or migration.get("vector_swaps"):
            raise Skipped("protection is being changed")
        with contextlib.suppress(OSError, ValueError):
            with open(tried, encoding="utf-8") as f:
                if 0 <= time.time() - float(json.load(f)["at"]) < TRY_AGAIN:
                    raise Skipped("the last attempt did not come to its end; it is tried again tomorrow")
        path = os.path.join(chroma_dir, "chroma.sqlite3")
        size, begin = os.path.getsize(path), time.monotonic()
        say(f"Search index: removing what deleted documents left in its files ({size >> 20} MB, at most {MAX_SECONDS:.0f} s) ...",
            flush=True)
        _write(tried, json.dumps({"at": time.time()}))       # before it begins: a start that is killed in it is not repeated
        slow = False
        try:
            _ready(chroma_dir)
            whole = _clean_in_child(chroma_dir)
        except sqlite3.OperationalError as e:
            slow = "interrupt" in str(e)
            raise
        finally:
            if not slow:
                with contextlib.suppress(OSError):
                    os.remove(tried)
        if whole:
            _write(os.path.join(chroma_dir, MARK), "1")
        say(f"Search index: done in {time.monotonic() - begin:.1f} s, now {os.path.getsize(path) >> 20} MB"
            + ("" if whole else "; the next start goes on"), flush=True)
        return "done" if whole else "again"
    except Skipped as e:
        say(f"Search index: deleted text stays in its files for now, {e}.", flush=True)
        return f"skipped: {e}"
    except Exception as e:
        logger.error("The search index could not be cleaned; the next start tries again: %s", e)
        say(f"Search index: deleted text could not be removed ({e}). The index itself is whole; the next start tries again.", flush=True)
        return f"failed: {e}"
