"""Opening the ChromaDB store (one place for the engine, backups and tests).

On Windows ChromaDB sizes the in-memory pool of its HNSW indexes from the C runtime's stdio limit, which it reads from
the old msvcrt.dll: 512 // 5 = 102 indexes. The pool is split into 64 shards by index id, so each shard holds only
one index, and opening a second index in the same shard pushes the first out. An index that is still below its
sync_threshold (1000 vectors) exists only in that pool, so after it is pushed out ChromaDB cannot read it any more
("Error creating hnsw segment reader: Nothing found on disk") until a write to that collection or a restart rebuilds
it from the write-ahead log. Which collections share a shard depends on their random ids, so this hit at random:
search, protection on/off and backups on the engine without Docker. Linux has a large file limit, so Docker never
saw it.

The fix: raise the stdio limit of the C runtime that Python and ChromaDB's bindings really use (ucrtbase, the files
of persisted HNSW indexes are opened there) and size the pool from that limit the same way ChromaDB does. That gives
1638 indexes, 25 per shard.

The same number is the most on every system. ChromaDB keeps the index of a deleted collection in the pool (four open
files and about 2.6 MB each) until it is pushed out, and with the file limits of Docker and of an app started by Electron
(about a million) the pool held 200000 indexes: nothing was ever pushed out. Newer Docker versions (seen with 29.8) give a
container a soft limit of 1024 files, which is 204 indexes, three per shard: the same "Nothing found on disk" as on
Windows. So the soft limit is raised to the same 8192 files where the system allows it."""
import contextlib
import ctypes
import gc
import json
import logging
import os
import pathlib
import platform
import sqlite3
import threading
import time
import types
import uuid
import weakref
from typing import Optional

import chromadb
from chromadb.api.rust import RustBindingsAPI

from app.core.index_space import _HNSW_HEADER, _SLACK_FILES, StoreBusy, UnusedSpace, clear_before_opening, _unused_lengths

logger = logging.getLogger(__name__)

STDIO_LIMIT = 8192            # the most the Universal CRT allows
_FILES_PER_INDEX = 5          # what ChromaDB reckons per HNSW index (4 data files and the metadata)
MOST_INDEXES = STDIO_LIMIT // _FILES_PER_INDEX    # 1638
_prepared = False


def _hnsw_pool_size() -> int:
    return ctypes.cdll.ucrtbase._getmaxstdio() // _FILES_PER_INDEX


def prepare() -> None:
    """Make ChromaDB's index pool big enough on Windows, and not endless anywhere. Idempotent."""
    global _prepared
    if _prepared:
        return
    _prepared = True
    windows = platform.system() == "Windows"
    if windows:
        try:
            ucrt = ctypes.cdll.ucrtbase
            if ucrt._getmaxstdio() < STDIO_LIMIT and ucrt._setmaxstdio(STDIO_LIMIT) == -1:
                logger.warning("Could not raise the open file limit to %s.", STDIO_LIMIT)
        except (OSError, AttributeError) as e:
            logger.warning("Could not raise the open file limit: %s", e)
            windows = False
    else:
        try:
            import resource
            soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
            most = STDIO_LIMIT if hard == resource.RLIM_INFINITY else min(STDIO_LIMIT, hard)
            if soft != resource.RLIM_INFINITY and soft < most:
                resource.setrlimit(resource.RLIMIT_NOFILE, (most, hard))
        except (ImportError, OSError, ValueError) as e:
            logger.warning("Could not raise the open file limit: %s", e)
    original = RustBindingsAPI.__init__

    def __init__(self, system):
        original(self, system)
        size = max(self.hnsw_cache_size, _hnsw_pool_size()) if windows else self.hnsw_cache_size
        self.hnsw_cache_size = min(size, MOST_INDEXES)

    RustBindingsAPI.__init__ = __init__
    _gate_the_engine()


def open_chroma(path: str, maintained: Optional[bool] = None):
    """The ChromaDB store in `path` (a store already open in this process is reused, as ChromaDB does).
    maintained: what deleted collections and passages leave in it is freed while it runs (release_soon); by default
    only for the app's own store (settings.CHROMA_PERSIST_DIRECTORY), never for copies (backups, repairs)."""
    prepare()
    from app.core import onnx_quiet
    onnx_quiet.quiet()
    if maintained is None:
        from app.core.config import settings
        maintained = os.path.realpath(path) == os.path.realpath(settings.CHROMA_PERSIST_DIRECTORY)
    if maintained:
        _maintained.add(os.path.realpath(path))
        try:
            clear_before_opening(path)
        except Exception as e:                                # never stop the search index from opening
            logger.warning("The unused space of the index files was not cleared: %s", e)
    return chromadb.PersistentClient(path=os.path.abspath(path), settings=chromadb.config.Settings(anonymized_telemetry=False))


# --- Leftovers in the HNSW files ----------------------------------------------------------------------------------------
#
# When ChromaDB creates the files of an HNSW index (header.bin, data_level0.bin, length.bin, link_lists.bin in a folder
# named after the segment), hnswlib writes its whole freshly allocated, never cleared buffers into data_level0.bin and
# length.bin (initPersistentIndex). On Windows the heap hands back freed memory as it was, so these files can contain
# whatever the process had in memory a moment before: chunk text, metadata, file names, also text that protection at
# rest keeps encrypted elsewhere. Real vectors are only written there when the index is persisted (from 1000 vectors
# on; the header then counts them). ChromaDB also never deletes the folder of a deleted collection.


def _persisted_elements(folder: str) -> Optional[int]:
    """How many vectors the index in `folder` has written to disk (None: not an hnswlib index we understand)."""
    try:
        with open(os.path.join(folder, "header.bin"), "rb") as f:
            raw = f.read(_HNSW_HEADER.size)
    except OSError:
        return None
    if len(raw) != _HNSW_HEADER.size:
        return None
    fields = _HNSW_HEADER.unpack(raw)
    return fields[3] if fields[0] == 1 else None      # version 1; cur_element_count


def _zero_file(path: str) -> None:
    size = os.path.getsize(path)
    with open(path, "r+b") as f:      # ChromaDB may still hold the file open (Windows allows writing, not deleting)
        done = 0
        while done < size:
            step = min(1 << 20, size - done)
            f.write(b"\0" * step)
            done += step
        f.flush()
        os.fsync(f.fileno())


# Collections below this many vectors have never written vectors into their index files: ChromaDB persists an HNSW
# index from hnsw:sync_threshold (1000, StarkLLM never changes it) on. Below it, zeroing data_level0.bin/length.bin
# cannot touch real data, even if ChromaDB writes to the collection at the same time.
SAFE_BELOW = 900


def _small_vector_segments(con) -> set:
    """Vector segments whose collection holds fewer than SAFE_BELOW vectors (counted in the metadata segment)."""
    rows = con.execute(
        "SELECT v.id, COUNT(e.id) FROM segments v "
        "JOIN segments m ON m.collection = v.collection AND m.scope = 'METADATA' "
        "LEFT JOIN embeddings e ON e.segment_id = m.id "
        "WHERE v.scope = 'VECTOR' GROUP BY v.id")
    return {seg for seg, n in rows if n < SAFE_BELOW}


def wipe_index_leftovers(chroma_dir: str, while_in_use: bool = False, con=None) -> bool:
    """Remove readable leftovers from the HNSW files of the store in `chroma_dir`:
    - the folders of deleted collections: every file is overwritten with zeros, then deleted (if ChromaDB still holds
      a file open, Windows keeps the zeroed file until ChromaDB lets go);
    - indexes that have not written any vector yet: their data_level0.bin and length.bin hold nothing but the
      uncleared buffer and are overwritten with zeros (the vectors live in memory and in ChromaDB's log until the
      index is persisted, which writes them again);
    - not while in use: length.bin of a persisted index where it means nothing (_unused_lengths).
    Returns False if a file could not be overwritten."""
    if not os.path.isdir(chroma_dir):
        return True
    own = con is None                                         # else the caller has the file open, and locked
    try:
        con = con if not own else sqlite3.connect(pathlib.Path(chroma_dir, "chroma.sqlite3").absolute().as_uri() + "?mode=ro", uri=True, timeout=5)
        try:
            live = {row[0] for row in con.execute("SELECT id FROM segments")}
            small = _small_vector_segments(con) if while_in_use else None
            unused_lengths = set() if while_in_use else _unused_lengths(con)
        finally:
            if own:
                con.close()
    except sqlite3.Error as e:
        logger.warning("Could not read the segments of %s: %s", chroma_dir, e)
        return False
    ok = True
    for entry in os.scandir(chroma_dir):
        try:
            uuid.UUID(entry.name)
        except ValueError:
            continue
        if not entry.is_dir():
            continue
        orphan = entry.name not in live
        if not orphan and (_persisted_elements(entry.path) != 0
                           or os.path.exists(os.path.join(entry.path, "index_metadata.pickle"))):
            if not while_in_use and entry.name in unused_lengths and _persisted_elements(entry.path):
                try:
                    path = os.path.join(entry.path, "length.bin")
                    with open(path, "rb") as f:
                        dirty = any(block.strip(b"\0") for block in iter(lambda: f.read(1 << 20), b""))
                    if dirty:
                        _zero_file(path)
                except FileNotFoundError:
                    pass
                except OSError as e:
                    logger.warning("Could not overwrite %s: %s", entry.path, e)
                    ok = False
            continue                                          # persisted vectors (or unknown format): leave them
        if not orphan and small is not None and entry.name not in small:
            continue                                          # in use and near its first save: next time
        for name in os.listdir(entry.path) if orphan else _SLACK_FILES:
            path = os.path.join(entry.path, name)
            if not os.path.isfile(path):
                continue
            try:
                _zero_file(path)
            except OSError as e:
                logger.warning("Could not overwrite %s: %s", path, e)
                ok = False
                continue
            if orphan:
                with contextlib.suppress(OSError):
                    os.remove(path)
        if orphan:
            with contextlib.suppress(OSError):
                os.rmdir(entry.path)
    return ok


# --- While protection at rest is on --------------------------------------------------------------------------------------
#
# The clean-up above runs after every move between the readable and the encrypted index. A collection that is created
# later, while protection is on and the search index is still ChromaDB's, gets the same uncleared buffers in its new
# index files. So while protection is on, every write to ChromaDB (through ProtectedCollection) asks for a clean-up a
# few seconds later, and the engine runs one at start. Writes and the clean-up never run at the same time (WRITE_LOCK);
# indexes close to their first save are left for the next run (SAFE_BELOW).

WRITE_LOCK = threading.RLock()
SCRUB_DELAY = 5.0
_scrub_timer_lock = threading.Lock()
_Thread = threading.Thread          # the real class: tests may replace threading.Thread to watch indexing threads


class _DelayedScrub(_Thread):
    def __init__(self, delay: float, action, name: str = "chroma-scrub"):
        _Thread.__init__(self, name=name, daemon=True)
        self.due = time.monotonic() + delay
        self._delay = delay
        self._action = action
        self._cancelled = threading.Event()

    def cancel(self):
        self._cancelled.set()

    def run(self):
        if not self._cancelled.wait(self._delay):
            self._action()


_scrub_timer: Optional[_DelayedScrub] = None


def scrub_now(chroma_dir: str) -> bool:
    from app.core.chroma_pause import paused
    try:
        with _release_lock, WRITE_LOCK, paused(chroma_dir):   # in the order of release_now
            ok = wipe_index_leftovers(chroma_dir, while_in_use=True)
    except StoreBusy:
        ok = False
    if not ok:
        logger.warning("Some ChromaDB index files could not be cleaned; the next write or start tries again.")
    return ok


def scrub_soon(chroma_dir: str, delay: float = SCRUB_DELAY) -> None:
    """Clean the index files `delay` seconds after the last write (one run for a whole batch of writes)."""
    global _scrub_timer

    def run():
        try:
            scrub_now(chroma_dir)
        except Exception as e:                               # never let a clean-up break indexing
            logger.warning("ChromaDB index clean-up failed: %s", e)

    with _scrub_timer_lock:
        if _scrub_timer is not None:
            _scrub_timer.cancel()
        _scrub_timer = _DelayedScrub(delay, run)
        _scrub_timer.start()



# --- What deleted collections and deleted passages leave behind ----------------------------------------------------------
#
# ChromaDB 1.5 never lets go of a deleted collection while it runs: the HNSW index stays in the engine's index pool
# (four open files and its memory) and its folder stays on disk. The pool closes an index only when it pushes one out,
# and ours is big enough that this does not happen (see the top), and ChromaDB has no call that drops a single index.
# Measured on a Mac over an hour with 213 workspaces made and deleted: open index files 8 -> 860, 213 folders (69 MB),
# engine memory 392 -> 737 MB.
#
# So a while after collections were deleted the engine is opened anew (release_now): every call into it passes a gate;
# the gate is closed once no call is under way, and the engine is dropped with every index it holds, which closes their
# files and frees their memory. While no engine has the store open, chroma.sqlite3 is read and the folders of deleted
# collections are removed (remove_orphan_folders: only folders named like a segment that the store no longer has). Then
# a new engine is opened on the same files and the gate opens again. Collection objects stay valid: they talk to the same
# RustBindingsAPI, only its bindings are exchanged. Calls wait meanwhile (well under a second for a store of normal size);
# afterwards each collection is read in again at its first use, as after a start.
#
# Deleted passages: hnswlib only marks them deleted, ChromaDB never gives their place to a new passage, and the index
# files keep growing (data_level0.bin 0.3 -> 17.7 MB in an hour with one passage left). While the engine is closed the
# index files are measured too: a collection with more deleted places than live passages, and an index file bigger than
# COMPACT_FLOOR, is handed to the compactor (rag_service.compact_collection), which copies its passages into a fresh
# collection that takes its place. That deletes the old collection, so the next release removes its folder.

COMPACT_FLOOR = 2 << 20       # bytes of data_level0.bin below which an index is never rebuilt
RELEASE_DELAY = 5.0           # seconds after a collection was deleted (a series of deletions makes one release)
COMPACT_DELAY = 30.0          # seconds after passages were deleted and an index file may have grown too big
RETRY_DELAY = 60.0            # the engine was busy all the time: once more after this
START_DELAY = 120.0           # an index found too big at the start: rebuilt this long after the start
GATE_WAIT = 1.5               # the longest the gate stays closed waiting for calls under way (searches wait meanwhile)
WRITE_WAIT = 30.0             # the longest a release waits for a write to end (the gate is still open then)
_INDEX_FILES = frozenset(("header.bin", "data_level0.bin", "length.bin", "link_lists.bin", "index_metadata.pickle"))

_maintained = set()           # real paths of the stores that are released while the engine runs (open_chroma)
_engines = []                 # (real path, weak reference to its RustBindingsAPI)
_engines_lock = threading.Lock()
_release_lock = threading.RLock()   # one release at a time; a store is not stopped (backup_service) during one
_release_timers = {}
_release_timers_lock = threading.Lock()
_measured = {}                # segment folder -> size of its data_level0.bin when it was last found not worth rebuilding
_replaced = {}                # id of a rebuilt collection -> the collection that took its place
_dead = {}                    # collection id -> how many places of its index belong to deleted passages (index_adding.py)
_compactor = None
_original_start = None


class _Gate:
    """Calls into the engine pass while it is open; close() waits until none is under way and holds new ones."""

    def __init__(self):
        self._cond = threading.Condition(threading.Lock())
        self._calls = 0
        self._closed = False

    @contextlib.contextmanager
    def call(self):
        with self._cond:
            while self._closed:
                self._cond.wait()
            self._calls += 1
        try:
            yield
        finally:
            with self._cond:
                self._calls -= 1
                if not self._calls:
                    self._cond.notify_all()

    def close(self, wait: float) -> bool:
        end = time.monotonic() + wait
        with self._cond:
            while self._closed:                       # a release, or index files being cleared (UnusedSpace)
                left = end - time.monotonic()
                if left <= 0:
                    return False
                self._cond.wait(left)
            self._closed = True                       # new calls wait from now on
            while self._calls:
                left = end - time.monotonic()
                if left <= 0:
                    self._closed = False
                    self._cond.notify_all()
                    return False
                self._cond.wait(left)
            return True

    def open(self) -> None:
        with self._cond:
            self._closed = False
            self._cond.notify_all()


# What only reads the store (measured: the file stays as it is); every other call counts as writing.
_READS = frozenset(("get", "query", "count", "count_collections", "get_collection", "list_collections", "heartbeat",
                    "get_max_batch_size", "get_version"))


class _GatedBindings:
    """Stands in for ChromaDB's Rust bindings: every call passes the gate and goes to the engine open at that moment. A
    call that may write passes the gate for writing first (paused)."""
    __slots__ = ("target", "gate", "writes", "space")

    def __init__(self, target, gate: _Gate, path: Optional[str] = None):
        self.target = target
        self.gate = gate
        self.writes = _Gate()
        self.space = UnusedSpace(path)

    def _there(self, name, _configuration=None, _schema=None, metadata=None, get_or_create=False, *where):
        """get_or_create_collection of a collection that exists, as every question opens its workspace, is only read: it
        does not wait while a backup copies the store (paused). None: it has to be made, or that cannot be said."""
        if not get_or_create or metadata is not None:
            return None
        try:
            return self.get_collection(name, *where)
        except Exception:                                     # not there; any other error comes again from the real call
            return None

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)

        def call(*args, **kwargs):
            if name == "create_collection" and not kwargs:
                there = self._there(*args)
                if there is not None:
                    return there
            try:
                with contextlib.nullcontext() if name in _READS else self.writes.call(), self.gate.call():
                    target = self.target
                    if target is None:
                        raise RuntimeError("The search index could not be opened again; restart StarkLLM.")
                    result = getattr(target, name)(*args, **kwargs)
                if name == "delete" and args and args[0] in _dead and isinstance(result, int):
                    _dead[args[0]] += result
                return result
            finally:
                self.space.after(name, _gates)
        call.__name__ = name
        return call


def _path_of(api) -> Optional[str]:
    try:
        settings = api._system.settings
        return os.path.realpath(settings.persist_directory) if settings.is_persistent and settings.persist_directory else None
    except Exception:
        return None


def _gate_the_engine() -> None:
    global _original_start
    original_start, original_stop = RustBindingsAPI.start, RustBindingsAPI.stop
    original_delete = RustBindingsAPI.delete_collection
    _original_start = original_start

    def start(self):
        original_start(self)
        gate = self.__dict__.get("_stark_gate") or _Gate()
        self._stark_gate = gate
        path = _path_of(self)
        self.bindings = _GatedBindings(self.bindings, gate, path)
        _dead.clear()                                # the files may be others than before (a restored backup)
        for old in [i for i, new in list(_replaced.items()) if _path_of(getattr(new, "_client", None)) == path]:
            _replaced.pop(old, None)                 # ... and hold a collection again that was rebuilt since
        if path:
            with _engines_lock:
                _engines[:] = [(p, ref) for p, ref in _engines if ref() is not None and ref() is not self]
                _engines.append((path, weakref.ref(self)))

    def stop(self):
        with _release_lock:                          # not in the middle of a release
            original_stop(self)

    def delete_collection(self, *args, **kwargs):
        result = original_delete(self, *args, **kwargs)
        path = _path_of(self)
        if path in _maintained:
            release_soon(path, RELEASE_DELAY)
        return result

    RustBindingsAPI.start = start
    RustBindingsAPI.stop = stop
    RustBindingsAPI.delete_collection = delete_collection


def _gates(real: str) -> list:
    return [api.bindings.gate for api in _open_engines(real)]


def _open_engines(real: str) -> list:
    with _engines_lock:
        apis = [ref() for path, ref in _engines if path == real]
    return [api for api in apis if api is not None and isinstance(api.__dict__.get("bindings"), _GatedBindings)]


def set_compactor(action) -> None:
    """action(collection name, its id or None, seconds to wait for other writes or None) rebuilds a collection whose index
    holds mostly deleted passages (rag_service); with an id only if the name still belongs to that collection."""
    global _compactor
    _compactor = action


def replaced(old, new) -> None:
    """`new` took the place of the collection `old` (a rebuild): objects that still hold `old` use `new` (current())."""
    _replaced[str(old.id)] = new
    _dead.pop(str(old.id), None)


def current(collection):
    """The collection now in the place of `collection` (itself unless it was rebuilt)."""
    for _ in range(100):
        new = _replaced.get(str(getattr(collection, "id", "")))
        if new is None:
            break
        collection = new
    return collection


# Segment folders

def _segment_folders(real: str):
    """The folders in the store that are named like a segment (a UUID as ChromaDB writes it); no links."""
    for entry in os.scandir(real):
        try:
            if str(uuid.UUID(entry.name)) != entry.name:
                continue
        except ValueError:
            continue
        if entry.is_dir(follow_symlinks=False):
            yield entry


def _live_segments(con) -> set:
    tables = {name for (name,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    if not {"collections", "segments"} <= tables:
        raise sqlite3.DatabaseError("not a ChromaDB store of a known layout")
    without = con.execute("SELECT COUNT(*) FROM collections c WHERE NOT EXISTS "
                          "(SELECT 1 FROM segments s WHERE s.collection = c.id)").fetchone()[0]
    if without:
        raise sqlite3.DatabaseError(f"{without} collections without segments")
    return {str(segment) for (segment,) in con.execute("SELECT id FROM segments")}


def remove_orphan_folders(chroma_dir: str, con) -> tuple:
    """Remove the index folders of deleted collections from the store in `chroma_dir`. `con` reads its chroma.sqlite3;
    no engine may have the store open (at the start, or while released). Only a folder directly in `chroma_dir`, named
    like a segment, whose segment the store does not have, that holds nothing but HNSW index files; their content is
    overwritten with zeros first (it can hold text, see above). Returns (folders removed, bytes freed)."""
    real = os.path.realpath(chroma_dir)
    live = _live_segments(con)
    removed = freed = 0
    for entry in list(_segment_folders(real)):
        if entry.name in live:
            continue
        try:
            names = os.listdir(entry.path)
            files = [os.path.join(entry.path, n) for n in names]
            if any(n not in _INDEX_FILES or os.path.islink(f) or not os.path.isfile(f) for n, f in zip(names, files)):
                logger.warning("Left the folder %s alone: it holds files that are not of a search index.", entry.path)
                continue
            size = sum(os.path.getsize(f) for f in files)
            for f in files:
                _zero_file(f)
                os.remove(f)
            os.rmdir(entry.path)
        except OSError as e:
            logger.warning("Could not remove the folder of a deleted index %s: %s", entry.path, e)
            continue
        _measured.pop(entry.name, None)
        removed, freed = removed + 1, freed + size
    return removed, freed


def index_places(folder: str) -> Optional[int]:
    """How many passages the index file in `folder` has room for, deleted ones included (None: not known)."""
    try:
        with open(os.path.join(folder, "header.bin"), "rb") as f:
            raw = f.read(_HNSW_HEADER.size)
        size = os.path.getsize(os.path.join(folder, "data_level0.bin"))
    except OSError:
        return None
    if len(raw) != _HNSW_HEADER.size:
        return None
    fields = _HNSW_HEADER.unpack(raw)
    per = fields[4]                                   # size_data_per_element
    return size // per if fields[0] == 1 and per > 0 else None


def _too_big(real: str, con) -> list:
    """Collections whose index holds more deleted places than live passages, above COMPACT_FLOOR."""
    try:
        rows = con.execute(
            "SELECT c.name, v.id, (SELECT COUNT(*) FROM embeddings e WHERE e.segment_id = m.id) FROM collections c "
            "JOIN segments v ON v.collection = c.id AND v.scope = 'VECTOR' "
            "JOIN segments m ON m.collection = c.id AND m.scope = 'METADATA'").fetchall()
    except sqlite3.OperationalError:                  # another layout: nothing is rebuilt
        return []
    out = []
    for name, segment, live in rows:
        folder = os.path.join(real, str(segment))
        places = index_places(folder)
        if places is None:
            continue
        size = os.path.getsize(os.path.join(folder, "data_level0.bin"))
        _measured[str(segment)] = size
        if size >= COMPACT_FLOOR and places - live > live:
            out.append(name)
    return out


def _something_to_rebuild(real: str) -> bool:
    """Cheap, from the file sizes only: an index file above COMPACT_FLOOR that has grown since it was last measured."""
    try:
        for entry in _segment_folders(real):
            try:
                size = os.path.getsize(os.path.join(entry.path, "data_level0.bin"))
            except OSError:
                continue
            if size >= COMPACT_FLOOR and _measured.get(entry.name) != size:
                return True
    except OSError:
        pass
    return False


def _read_only(real: str):
    return sqlite3.connect(pathlib.Path(real, "chroma.sqlite3").absolute().as_uri() + "?mode=ro", uri=True, timeout=5)


# Releasing the engine

def _start_engine(api, proxy: _GatedBindings) -> None:
    """Open a new engine for `api` behind its gate. ChromaDB's start() is run on a stand-in that has what it reads, so
    api.bindings stays the gated proxy all the time (no call can reach an engine past the gate)."""
    for attempt in range(3):
        try:
            scratch = types.SimpleNamespace(_system=api._system, hnsw_cache_size=api.hnsw_cache_size)
            _original_start(scratch)                  # sets scratch.bindings to a new engine
            proxy.target = scratch.bindings
            return
        except Exception as e:
            logger.error("The search index could not be opened again (attempt %s): %s", attempt + 1, e)
            time.sleep(1)


def release_now(path: str, wait: float = GATE_WAIT, write_wait: float = WRITE_WAIT) -> Optional[dict]:
    """Drop the engine of the store in `path` with all it holds of deleted collections, remove their folders, open it
    again, and rebuild collections whose index holds mostly deleted passages. Returns what was done (None: the store is
    not open, or calls were under way all the time)."""
    real = os.path.realpath(path)
    with _release_lock:
        apis = _open_engines(real)
        if not apis or not os.path.isfile(os.path.join(real, "chroma.sqlite3")):
            return None
        if not WRITE_LOCK.acquire(timeout=write_wait):
            return None
        closed = []
        try:
            for api in apis:
                if not api._stark_gate.close(wait):
                    return None
                closed.append(api)
            for api in closed:
                api.bindings.target = None            # the engine goes, and closes the files of every index it held
            gc.collect()
            report = {"removed": 0, "freed": 0, "too_big": []}
            try:
                # as at the start: the store's own lock, so another process that writes to it (a second engine on the
                # same folder) is waited for or makes this step wait for the next release
                con = sqlite3.connect(pathlib.Path(real, "chroma.sqlite3").absolute().as_uri() + "?mode=rw", uri=True,
                                      timeout=2, isolation_level=None)
                try:
                    con.execute("BEGIN IMMEDIATE")
                    try:
                        report["removed"], report["freed"] = remove_orphan_folders(real, con)
                        report["too_big"] = _too_big(real, con)
                    finally:
                        con.execute("ROLLBACK")       # nothing was written
                finally:
                    con.close()
            except Exception as e:
                logger.warning("Search index: deleted index folders were not checked: %s", e)
        finally:
            try:
                for api in closed:
                    if api.bindings.target is None:
                        _start_engine(api, api.bindings)
            finally:
                for api in closed:
                    api._stark_gate.open()
                WRITE_LOCK.release()
    if report["removed"]:
        logger.info("Search index: removed %s folders of deleted collections (%.1f MB).", report["removed"],
                    report["freed"] / (1 << 20))
    for name in report["too_big"]:
        if _compactor is None:
            break
        try:
            if _compactor(name):
                logger.info("Search index: '%s' was rebuilt without its deleted passages.", name)
        except Exception as e:
            logger.warning("Search index: '%s' could not be rebuilt: %s", name, e)
    return report


def _run_release(path: str) -> None:
    with _release_timers_lock:
        if _release_timers.get(path) is threading.current_thread():
            del _release_timers[path]
    try:
        if release_now(path) is None and _open_engines(path):
            release_soon(path, RETRY_DELAY)
    except Exception as e:                            # never let it break the engine's work
        logger.warning("Search index: releasing deleted indexes failed: %s", e)


def release_soon(path: str, delay: float = RELEASE_DELAY) -> None:
    """release_now() in `delay` seconds; a release that is due earlier already covers it."""
    real = os.path.realpath(path)
    with _release_timers_lock:
        timer = _release_timers.get(real)
        if timer is not None and timer.is_alive() and timer.due <= time.monotonic() + delay:
            return
        if timer is not None:
            timer.cancel()
        timer = _DelayedScrub(delay, lambda: _run_release(real), name="chroma-release")
        _release_timers[real] = timer
        timer.start()


def passages_deleted(path: str) -> None:
    """Called after passages were deleted from a collection of the store in `path`: if an index file may have grown
    too big, a release (which measures and rebuilds) follows in COMPACT_DELAY seconds."""
    real = os.path.realpath(path)
    if real in _maintained and _something_to_rebuild(real):
        release_soon(real, COMPACT_DELAY)


# At the start

def _purge_the_log(con) -> bool:
    """Let ChromaDB delete rows of its log (embeddings_queue) once they are saved in the index (automatically_purge).
    It is on in stores made by ChromaDB 0.5.6 and later, off in older ones; `chroma utils vacuum` turns it on the same
    way. Returns whether it was turned on now."""
    try:
        rows = con.execute("SELECT rowid, config_json_str FROM embeddings_queue_config").fetchall()
    except sqlite3.OperationalError:
        return False
    changed = False
    for rowid, text in rows:
        try:
            config = json.loads(text)
        except (TypeError, ValueError):
            continue
        if isinstance(config, dict) and config.get("automatically_purge") is False:
            config["automatically_purge"] = True
            con.execute("UPDATE embeddings_queue_config SET config_json_str = ? WHERE rowid = ?", (json.dumps(config), rowid))
            changed = True
    return changed


def sweep_at_start(chroma_dir: str, say=print) -> dict:
    """The step of the start sequence, before anything opens the store (main.py): remove the folders of deleted
    collections (an engine stopped before it released them, or a version before this one), let ChromaDB trim its log,
    and note indexes that are mostly deleted passages for a rebuild soon after the start. Never raises."""
    real = os.path.realpath(chroma_dir)
    report = {"removed": 0, "freed": 0, "too_big": [], "purge": False}
    if not os.path.isfile(os.path.join(real, "chroma.sqlite3")):
        return report
    try:
        from app.core.chroma_clean import _open_in_this_process
        if _open_in_this_process(real):
            return report
        con = sqlite3.connect(pathlib.Path(real, "chroma.sqlite3").absolute().as_uri() + "?mode=rw", uri=True, timeout=2,
                              isolation_level=None)
        try:
            try:
                con.execute("BEGIN EXCLUSIVE")         # another engine on the same folder: not now
            except sqlite3.OperationalError as e:
                say(f"Search index: folders of deleted collections stay for now, the store is in use ({e}).", flush=True)
                return report
            try:
                report["removed"], report["freed"] = remove_orphan_folders(real, con)
                report["purge"] = _purge_the_log(con)
                report["too_big"] = _too_big(real, con)
                con.execute("COMMIT")
            except BaseException:
                with contextlib.suppress(sqlite3.Error):
                    con.execute("ROLLBACK")
                raise
        finally:
            con.close()
    except Exception as e:
        logger.error("Search index: folders of deleted collections were not checked: %s", e)
        return report
    if report["removed"]:
        say(f"Search index: removed {report['removed']} folders of deleted collections "
            f"({report['freed'] / (1 << 20):.1f} MB).", flush=True)
    if report["purge"]:
        say("Search index: ChromaDB now deletes saved rows of its log (automatically_purge).", flush=True)
    if report["too_big"]:
        say(f"Search index: {len(report['too_big'])} indexes are mostly deleted passages; they are rebuilt soon.", flush=True)
        _maintained.add(real)
        release_soon(real, START_DELAY)
    return report
