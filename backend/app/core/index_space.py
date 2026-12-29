"""Unused space in the files of the search index (hnswlib writes its buffers as they are; app/core/chroma_store.py,
"Leftovers in the HNSW files").

Cleared always, whether protection is on or not: right after the call of ChromaDB that made or saved an index
(_GatedBindings), when the app's own store is opened, for files of earlier runs or of a restored backup
(clear_before_opening), and in every copy that goes into a backup (copy_index_folder). Only bytes that hnswlib never
reads are written, and no file changes its size, so a power cut in the middle leaves a whole index."""
import hashlib
import logging
import os
import pathlib
import shutil
import sqlite3
import struct
import tempfile
import threading
import time
from typing import Optional

from app.core.index_repair import ask_for_check, given_up

logger = logging.getLogger(__name__)

_HNSW_HEADER = struct.Struct("<i6QiI3QdQ")      # hnswlib HEADER_FIELDS, written field by field (100 bytes)
_SLACK_FILES = ("data_level0.bin", "length.bin")
INDEX_HEADER = "header.bin"


def _unused_lengths(con) -> set:
    """Vector segments whose length.bin means nothing. It holds the lengths of the vectors, for the cosine distance only;
    with the others (StarkLLM's collections use l2) hnswlib writes the uncleared buffer, also for a persisted index, and
    never reads it. Only where no setting of the collection says cosine."""
    said = {}
    for sql in ("SELECT id, COALESCE(config_json_str, '') || COALESCE(schema_str, '') FROM collections",
                "SELECT collection_id, COALESCE(str_value, '') FROM collection_metadata",
                "SELECT s.collection, COALESCE(m.str_value, '') FROM segment_metadata m JOIN segments s ON s.id = m.segment_id"):
        try:
            rows = con.execute(sql).fetchall()
        except sqlite3.OperationalError as e:
            if "no such" not in str(e):                       # it is being written now: that says nothing about them
                raise
            logger.warning("The distance of the search indexes is not known (%s): their lengths stay as they are", e)
            return set()                                      # another version of ChromaDB
        for collection, text in rows:
            said[collection] = said.get(collection, "") + text.lower()
    return {seg for seg, collection in con.execute("SELECT id, collection FROM segments WHERE scope = 'VECTOR'")
            if collection in said and "cosine" not in said[collection]}


def index_folders(chroma_dir: str) -> list:
    """The folders of the store that hold the files of an HNSW index (by name)."""
    try:
        return sorted(e.name for e in os.scandir(chroma_dir) if e.is_dir() and os.path.isfile(os.path.join(e.path, INDEX_HEADER)))
    except OSError:
        return []


def _read_lengths(chroma_dir: str) -> set:
    if not os.path.isfile(os.path.join(chroma_dir, "chroma.sqlite3")):
        return set()
    con = sqlite3.connect(pathlib.Path(chroma_dir, "chroma.sqlite3").absolute().as_uri() + "?mode=ro", uri=True, timeout=5)
    try:
        return _unused_lengths(con)
    finally:
        con.close()


class StoreBusy(Exception):
    """The store cannot be read, or not copied as a whole, right now. `code` and `message` as in BackupError."""
    code = "index_busy"

    def __init__(self, text="The search index is in use right now, so no backup was made. Please try again in a moment."):
        super().__init__(text)

    @property
    def message(self) -> str:
        return str(self)


class StoreNotWhole(StoreBusy):
    """The store itself seems to be damaged. The next start checks all of it, and repairs it (index_repair)."""
    code = "index_not_whole"

    def __init__(self, chroma_dir: str, why: str):
        # (the encrypted backup does not come here with a given-up index: services/backup_without_index.py)
        super().__init__("The search index is damaged and could not be repaired, so this kind of backup is not possible. Please make an "
                         "encrypted backup (Settings > Backup & Restore): it works without the search index."
                         if given_up(chroma_dir) else
                         "The search index seems to be damaged, so no backup was made. Please close StarkLLM completely and "
                         "open it again: it then checks and repairs the search index. After that, make the backup again.")
        logger.error("No copy of the search index was made, it seems to be damaged: %s", why)
        ask_for_check(chroma_dir, why)


def says_damaged(e: Exception) -> bool:
    """SQLite's words for a damaged file, also when ChromaDB passes them on."""
    text = str(e).lower()
    return "malformed" in text or "not a database" in text


COPY_WAITS = (0.1, 0.2, 0.5, 1, 2)                            # seconds between the tries


def lengths_for_a_copy(chroma_dir: str) -> set:
    """_unused_lengths for a copy of the store. ChromaDB may be writing to the list of collections at that moment, so it
    is tried again. After the last try there is no copy (StoreBusy): without the list nobody knows whether an index
    needs its lengths, so clearing them could spoil it, and keeping them would copy the unused space."""
    from app.core.chroma_pause import paused
    for wait in (*COPY_WAITS, None):
        try:
            with paused(chroma_dir):
                return _read_lengths(chroma_dir)
        except sqlite3.Error as e:
            if says_damaged(e):
                raise StoreNotWhole(chroma_dir, str(e)) from e
            if wait is None:
                logger.error("No copy of the search index was made: its collections could not be read (%s). Nothing was "
                             "changed on this computer.", e)
                raise StoreBusy() from e
            logger.info("The collections of the search index could not be read (%s), trying again", e)
            time.sleep(wait)


def damaged(chroma_dir: str, restoring: bool) -> bool:
    """Whether the store of a backup is damaged. That is an error (ValueError), but not for a restore: the documents and
    chats beside it are whole, and index_repair builds the index again."""
    found = faults(os.path.join(chroma_dir, "chroma.sqlite3"))
    if found and not restoring:
        raise ValueError(f"it is damaged ({found})")
    if found:
        logger.warning("The search index in the backup is damaged (%s); it is built again at the next start", found)
    return bool(found)


SNAPSHOT_TRIES = 3


def faults(database: str) -> str:
    """What SQLite finds wrong with a copy of a chroma.sqlite3; "" when it is whole."""
    con = sqlite3.connect(database)
    try:
        found = con.execute("PRAGMA integrity_check(1)").fetchone()[0]
        return "" if found == "ok" else found[:300]
    except sqlite3.DatabaseError as e:
        return str(e)
    finally:
        con.close()


def snapshot(database: str, dst: str, inside=None) -> str:
    """A copy of the chroma.sqlite3 of a store that is in use: made while ChromaDB writes nothing (chroma_pause) and
    checked afterwards. Returns dst; raises StoreBusy rather than leave a copy that is not whole. inside(): a reading call
    of ChromaDB made in the same pause, so that what it finds is exactly what the copy holds (a collection that is made
    or deleted meanwhile, as when a new workspace is opened, is in both or in neither)."""
    from app.core.chroma_pause import paused
    for _ in range(SNAPSHOT_TRIES):
        if os.path.exists(dst):
            os.remove(dst)
        with paused(os.path.dirname(database)):
            src = sqlite3.connect(pathlib.Path(database).absolute().as_uri() + "?mode=ro", uri=True, timeout=30)
            out = sqlite3.connect(dst)
            found = ""
            try:
                src.backup(out)
                if inside is not None:
                    inside()
            except sqlite3.DatabaseError as e:
                if not says_damaged(e):
                    raise
                found = str(e)
            finally:
                out.close()
                src.close()
        found = found or faults(dst)
        if not found:
            return dst
        logger.warning("The copy of the search index is not whole (%s)", found)
    if os.path.exists(dst):
        os.remove(dst)
    raise StoreNotWhole(os.path.dirname(database), found)


def ask_the_live_store(question, chroma_dir: str, scratch_dir: str):
    """question(), a call of ChromaDB. It has many words for a damaged database: when it fails, the file itself is looked
    at, and StoreNotWhole raised if that is why."""
    try:
        return question()
    except Exception:
        database = os.path.join(chroma_dir, "chroma.sqlite3")
        if os.path.exists(database):
            with tempfile.TemporaryDirectory(dir=scratch_dir) as scratch:
                snapshot(database, os.path.join(scratch, "chroma.sqlite3"))
        raise


def meaningless_lengths(chroma_dir: str) -> set:
    """_unused_lengths of the store in chroma_dir; nothing when it cannot be read."""
    try:
        return _read_lengths(chroma_dir)
    except sqlite3.Error as e:
        logger.warning("Could not read the collections of the search index: %s", e)
        return set()


def _clear(path: str) -> None:
    """Zeros instead of the content, same size; nothing is written when they are there already."""
    with open(path, "rb") as f:
        if not any(block.strip(b"\0") for block in iter(lambda: f.read(1 << 20), b"")):
            return
    with open(path, "r+b") as f:
        left = os.path.getsize(path)
        while left > 0:
            left -= f.write(b"\0" * min(1 << 20, left))
        f.flush()
        os.fsync(f.fileno())


def clear_unused(folder: str, lengths_unused: bool = False) -> None:
    """Clear what the index in `folder` does not use. Not while ChromaDB may be saving it.

    Before the first save that is all of data_level0.bin and length.bin, which then have room for a fixed number of
    vectors. A saved index has files of exactly the size of its vectors: only the lengths can be unused there
    (lengths_unused), and data_level0.bin is never written. With files of any other size a save was cut off, or it is a
    kind we do not know: everything stays, what looks unused may be vectors (index_repair looks after it)."""
    with open(os.path.join(folder, INDEX_HEADER), "rb") as f:
        raw = f.read(_HNSW_HEADER.size)
    if len(raw) != _HNSW_HEADER.size:
        return
    version, _, room, used, element = _HNSW_HEADER.unpack(raw)[:5]
    data, lengths = (os.path.join(folder, name) for name in _SLACK_FILES)
    if version != 1 or not 0 <= used <= room or element <= 0 or not (os.path.isfile(data) and os.path.isfile(lengths)):
        return
    saved = os.path.exists(os.path.join(folder, "index_metadata.pickle"))
    count = used if saved else room
    if saved != bool(used) or os.path.getsize(data) != count * element or os.path.getsize(lengths) != count * 4:
        return
    if not saved:
        _clear(data)
    if not saved or lengths_unused:
        _clear(lengths)


def _last_save(folder: str) -> tuple:
    out = []
    for name in (INDEX_HEADER, "index_metadata.pickle"):
        try:
            with open(os.path.join(folder, name), "rb") as f:
                out.append(hashlib.sha256(f.read()).digest())
        except FileNotFoundError:
            out.append(None)
    return tuple(out)


def copy_index_folder(src: str, dst: str, lengths_unused: bool = False) -> bool:
    """Copy the files of one index to the new folder dst, without its unused space. src is not touched. An index that is
    saved meanwhile is copied again, so header and vectors belong together. False: the folder is gone (its collection was
    deleted), and there is no dst."""
    for attempt in range(5):
        try:
            before = _last_save(src)
            os.makedirs(dst)
            for name in sorted(os.listdir(src)):
                if os.path.isfile(os.path.join(src, name)):
                    shutil.copyfile(os.path.join(src, name), os.path.join(dst, name))
            if before == _last_save(src) or attempt == 4:
                break
        except FileNotFoundError:
            shutil.rmtree(dst, ignore_errors=True)
            if os.path.isdir(src):
                raise
            return False
        shutil.rmtree(dst)
    if os.path.isfile(os.path.join(dst, INDEX_HEADER)):
        clear_unused(dst, lengths_unused)
    return True


def files_for_a_copy(files, chroma_dir: str, scratch: str):
    """(path, name in the store) of every file that belongs into a copy of the store. files: the same for all that lie
    there. The indexes come as cleaned copies in `scratch`, each gone after the next step, and after the other files: an
    index may be newer than chroma.sqlite3, never older."""
    indexes, no_lengths = index_folders(chroma_dir), lengths_for_a_copy(chroma_dir)
    yield from ((full, rel) for full, rel in files if rel.split("/", 1)[0] not in indexes)
    for folder in indexes:
        copy = os.path.join(scratch, "index")
        if copy_index_folder(os.path.join(chroma_dir, folder), copy, folder in no_lengths):
            yield from ((os.path.join(copy, name), f"{folder}/{name}") for name in sorted(os.listdir(copy)))
            shutil.rmtree(copy)


def _clear_folders(chroma_dir: str, names, no_lengths: set) -> bool:
    ok = True
    for name in names:
        try:
            clear_unused(os.path.join(chroma_dir, name), name in no_lengths)
        except FileNotFoundError:
            pass                                              # the collection was deleted meanwhile
        except OSError as e:
            logger.warning("Could not clear the unused space of %s: %s", name, e)
            ok = False
    return ok


def clear_before_opening(chroma_dir: str) -> bool:
    """The index files of earlier runs and versions, and of a restored backup (open_chroma). False: not now."""
    from app.core.chroma_clean import _open_in_this_process
    real = os.path.realpath(chroma_dir)
    if not os.path.isfile(os.path.join(real, "chroma.sqlite3")) or _open_in_this_process(real):
        return False
    con = sqlite3.connect(pathlib.Path(real, "chroma.sqlite3").absolute().as_uri() + "?mode=rw", uri=True, timeout=2,
                          isolation_level=None)
    try:
        con.execute("BEGIN EXCLUSIVE")                        # another engine on the same folder: at the next start
        try:
            return _clear_folders(real, index_folders(real), _unused_lengths(con))
        finally:
            con.execute("ROLLBACK")                           # nothing was written
    finally:
        con.close()


_WRITES = frozenset(("add", "upsert", "update", "delete"))


class UnusedSpace:
    """Clears the index files a call of ChromaDB has just made or saved, while no other call is under way."""
    WAIT = 0.25                                               # the longest other calls are held for it

    def __init__(self, path: Optional[str]):
        self._path = path
        self._lock = threading.Lock()
        self._seen = {} if path is None else {n: self._stamp(n) for n in index_folders(path)}

    def _stamp(self, name: str):
        try:
            st = os.stat(os.path.join(self._path, name, "length.bin"))
            return st.st_mtime_ns, st.st_size
        except OSError:
            return None

    def _changed(self, saved_too: bool) -> list:
        try:
            names = [e.name for e in os.scandir(self._path) if e.is_dir()]
        except OSError:
            return []
        return [n for n in names if n not in self._seen or (saved_too and self._seen[n] != self._stamp(n))]

    def after(self, call: str, gates) -> None:
        if self._path is None or not self._lock.acquire(blocking=False):
            return
        try:
            names = [n for n in self._changed(call in _WRITES) if os.path.isfile(os.path.join(self._path, n, INDEX_HEADER))]
            if not names:
                return
            closed = []
            try:
                for gate in gates(self._path):
                    if not gate.close(self.WAIT):
                        return                                # busy: at the next call, or at the next start
                    closed.append(gate)
                _clear_folders(self._path, names, meaningless_lengths(self._path))
                self._seen.update((n, self._stamp(n)) for n in names)      # what failed is tried again at the next start
            finally:
                for gate in closed:
                    gate.open()
        except Exception as e:                                # never let it break indexing or a search
            logger.warning("The unused space of the index files was not cleared: %s", e)
        finally:
            self._lock.release()
