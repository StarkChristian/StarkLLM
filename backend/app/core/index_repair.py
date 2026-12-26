"""Find a damaged search index at the start and build it again from what is stored.

ChromaDB keeps the passages (id, text, metadata) in chroma.sqlite3, which survives a kill, and the vectors in the files of
an HNSW index (a folder per collection: header, data_level0, length, link_lists, index_metadata.pickle). The five files are
written one after the other without fsync and are not exchanged as a whole: a kill or a power cut while they are written
leaves a mix. What that does to the engine (measured, ChromaDB 1.5.9):
  * the process ends with a segmentation fault at the first question;
  * every read and write of the collection fails ("Error loading hnsw index", "Failed to apply logs ..."), for good;
  * questions fail ("Error finding id"), reading works: search silently finds by words only;
  * nothing fails and passages are missing from the vector search;
  * the next save writes a link_lists.bin of 2 TB.
So the files are checked here in plain Python, before ChromaDB opens them, and the store is built anew when they are not
whole. The texts come from chroma.sqlite3, the vectors from its log and from data_level0.bin; a passage whose vector cannot
be read gets a zero vector (it is found by its words) and is embedded again in the background (NOTE).

Nothing is deleted: the rebuilt store is checked first, then the damaged one is renamed; it goes after KEEP_DAYS.
Every step can be cut off:
  <dir>.rebuilding            work; removed and started again
  <dir>.rebuilt (with READY)  complete, checked and on the disk; the next start only exchanges the folders
  <dir>.damaged-<time>        the old store
  <dir>.check-at-next-start   the next start looks at all of chroma.sqlite3, whatever its size (ask_for_check); it also
                              counts the repairs that did not come to their end
The store is built in its own process, so a crash of ChromaDB there does not take the engine with it, and a repair that
takes too long can be stopped: the desktop app waits 10 minutes for the engine and then ends it. After MAX_TRIES repairs
that did not come to their end, the engine starts without another try (given_up), and a backup is made without the index
(services/backup_without_index.py)."""
import contextlib
import json
import logging
import os
import pathlib
import pickle
import shutil
import sqlite3
import struct
import subprocess
import sys
import time
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)

NOTE = ".index-repair.json"                # in the new store: what was repaired and what still needs a vector
KEEP_DAYS = 30                             # then the damaged store is removed (it still holds deleted text)
SHOW_DAYS = 3                              # the app says that the index was repaired
QUICK_CHECK_MAX = 256 << 20                # a bigger database is only checked by reading its tables, unless CHECK is there
CHECK = ".check-at-next-start"
BUDGET = 480.0                             # seconds from the start of the engine; the desktop app ends it after 600
MAX_TRIES = 2                              # repairs that did not come to their end; then no further one by itself
QUICK = 60.0                               # a repair that failed sooner (no free space, ...) does not count: it costs little
FOUND = "FOUND"                            # what the process of the repair says when the index is damaged
FAR = 3.0                                  # a passage without a vector gets a random one this many times as long as a real one
READY = "READY"
HEADER = struct.Struct("<i6QiI3QdQ")
BATCH = 500
KEEP_FILES = (".index-deletions.json",)
DELETE = 3


class Damaged(Exception):
    """Not whole. Anything else that goes wrong (a file that is in use, no permission, no memory) says nothing about it."""


# ---------------------------------------------------------------- reading the files of an HNSW index

class _Plain(pickle.Unpickler):
    def find_class(self, module, name):
        raise pickle.UnpicklingError(f"{module}.{name} in index_metadata.pickle")


def read_header(folder: str) -> dict:
    with open(os.path.join(folder, "header.bin"), "rb") as f:
        raw = f.read()
    if len(raw) != HEADER.size:
        raise Damaged("header.bin has the wrong length")
    v = HEADER.unpack(raw)
    h = dict(zip(("version", "offset0", "max", "count", "size", "label", "data", "maxlevel", "enter", "maxM", "maxM0", "M",
                  "mult", "ef"), v))
    dim4 = h["label"] - h["data"]
    if h["version"] != 1 or h["offset0"] != 0 or h["data"] != h["maxM0"] * 4 + 4 or h["size"] != h["label"] + 8 \
            or dim4 <= 0 or dim4 % 4 or h["count"] > h["max"] or not 1 <= h["maxM"] <= 4096 or not -1 <= h["maxlevel"] <= 64:
        raise Damaged("header.bin is not a header")
    if h["count"] and h["enter"] >= h["count"]:
        raise Damaged("the entry point is outside the index")
    h["dim"] = dim4 // 4
    return h


def read_meta(folder: str) -> dict:
    with open(os.path.join(folder, "index_metadata.pickle"), "rb") as f:
        m = _Plain(f).load()
    if not isinstance(m, dict) or not isinstance(m.get("id_to_label"), dict):
        raise Damaged("index_metadata.pickle has another layout")
    return m


def read_level0(folder: str, h: dict):
    """(labels, vectors) of the elements whose bytes are there."""
    import numpy as np
    path = os.path.join(folder, "data_level0.bin")
    n = min(h["count"], os.path.getsize(path) // h["size"])
    if not n:
        return np.zeros(0, dtype=np.uint64), np.zeros((0, h["dim"]), dtype=np.float32)
    raw = np.memmap(path, dtype=np.uint8, mode="r", shape=(n, h["size"]))
    labels = np.ascontiguousarray(raw[:, h["label"]:h["label"] + 8]).view("<u8").reshape(n).copy()
    vectors = np.ascontiguousarray(raw[:, h["data"]:h["label"]]).view("<f4").reshape(n, h["dim"]).copy()
    del raw
    return labels, vectors


def check_neighbours(folder: str, h: dict) -> None:
    """Every vector names its neighbours by their place in data_level0.bin. A place behind the last vector belongs to a
    save whose header did not reach the disk: the counts fit then, and searching fails or ends the engine."""
    import numpy as np
    n, m = h["count"], h["maxM0"]
    if not n:
        return
    raw = np.memmap(os.path.join(folder, "data_level0.bin"), dtype=np.uint8, mode="r", shape=(n, h["size"]))
    for start in range(0, n, 20000):
        part = np.ascontiguousarray(raw[start:start + 20000, :h["data"]])
        used = part[:, :2].copy().view("<u2").reshape(-1, 1)
        places = part[:, 4:].copy().view("<u4")
        if (used > m).any() or ((places >= n) & (np.arange(m) < used)).any():
            raise Damaged("a vector names a neighbour the index does not have")
    del raw


def check_links(folder: str, h: dict) -> None:
    """Walk link_lists.bin: one size per element, then that many bytes; the file must end there. Never reads more than the
    file should have (a garbage size makes it terabytes)."""
    path = os.path.join(folder, "link_lists.bin")
    size, per = os.path.getsize(path), h["maxM"] * 4 + 4
    if size > h["count"] * (4 + per * 65):
        raise Damaged(f"link_lists.bin has {size} bytes")
    pos = 0
    with open(path, "rb") as f:
        data = f.read()
    for _ in range(h["count"]):
        if pos + 4 > size:
            raise Damaged("link_lists.bin ends too early")
        n = int.from_bytes(data[pos:pos + 4], "little")
        if n % per or n > per * 64:
            raise Damaged("link_lists.bin has a wrong size in it")
        pos += 4 + n
    if pos != size:
        raise Damaged("link_lists.bin does not end where it should")


def check_index(folder: str) -> Optional[dict]:
    """The metadata of a whole index, None for one that has never been saved; raises Damaged (or OSError, ...)."""
    if not os.path.isdir(folder) or not os.listdir(folder):
        return None
    saved = os.path.exists(os.path.join(folder, "index_metadata.pickle"))
    h = read_header(folder)
    if not saved:
        if h["count"]:
            raise Damaged("vectors were saved without index_metadata.pickle")
        return None
    if os.path.getsize(os.path.join(folder, "data_level0.bin")) < h["count"] * h["size"]:
        raise Damaged("data_level0.bin is too short")
    if os.path.getsize(os.path.join(folder, "length.bin")) < h["count"] * 4:
        raise Damaged("length.bin is too short")
    check_links(folder, h)
    check_neighbours(folder, h)
    m = read_meta(folder)
    labels, vectors = read_level0(folder, h)
    in_file, known = set(int(x) for x in labels), set(m["id_to_label"].values())
    if len(in_file) != len(labels):
        raise Damaged("a label is in the index twice")
    if not known <= in_file:
        raise Damaged("index_metadata.pickle names vectors the index does not have")
    if m.get("dimensionality") not in (None, h["dim"]):
        raise Damaged("index_metadata.pickle has another vector length")
    # A vector that was deleted may stay in the files. One that was added may not be there without its id: searching finds
    # it and then fails ("Error finding id").
    if len(in_file) > int(m.get("total_elements_added") or 0):
        raise Damaged("the index has vectors index_metadata.pickle does not know")
    return m


# ---------------------------------------------------------------- what is wrong with a store

def _open(chroma_dir: str):
    path = os.path.join(chroma_dir, "chroma.sqlite3")
    # not read-only: after a kill SQLite first has to play its journal back (normal, not damage), which is a write
    con = sqlite3.connect(pathlib.Path(path).absolute().as_uri() + "?mode=rw", uri=True, timeout=10)
    with contextlib.suppress(sqlite3.DatabaseError):
        con.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()
    with contextlib.suppress(sqlite3.DatabaseError):
        con.execute("PRAGMA query_only = ON")
    return con


def _num(v):
    return int.from_bytes(v, "big") if isinstance(v, bytes) else v


def ask_for_check(chroma_dir: str, why: str, restored: bool = False) -> None:
    """When no whole copy of the database could be made: the next start checks all of it. restored: another store is put in
    this place, for which no repair has been tried yet."""
    old = {} if restored else _asked(chroma_dir)
    try:
        _write(os.path.abspath(chroma_dir) + CHECK, {**old, "at": time.time(), "why": why, "found": not restored})
    except OSError as e:
        logger.warning("The check of the search index at the next start could not be noted: %s", e)


def check_asked(chroma_dir: str) -> bool:
    return os.path.exists(os.path.abspath(chroma_dir) + CHECK)


def _asked(chroma_dir: str) -> dict:
    try:
        with open(os.path.abspath(chroma_dir) + CHECK, encoding="utf-8") as f:
            note = json.load(f)
        return note if isinstance(note, dict) and isinstance(note.get("tries", 0), int) else {}
    except (OSError, ValueError):
        return {}


def given_up(chroma_dir: str) -> bool:
    """The repair did not come to its end MAX_TRIES times, and is not tried again by itself."""
    return _asked(chroma_dir).get("tries", 0) >= MAX_TRIES


def beyond_repair(chroma_dir: str) -> bool:
    """given_up, and the index is certainly damaged (not only too big to be checked in time)."""
    return given_up(chroma_dir) and bool(_asked(chroma_dir).get("found"))


def _checked(chroma_dir: str) -> None:
    with contextlib.suppress(OSError):
        os.remove(os.path.abspath(chroma_dir) + CHECK)


def problems(chroma_dir: str, quick: bool = False) -> dict:
    """{} when the store is whole. Otherwise {"sqlite": reason} or {segment id: reason}. quick: not all of the database is
    read, also when that was asked for."""
    path = os.path.join(chroma_dir, "chroma.sqlite3")
    if not os.path.exists(path):                              # an empty store would be made, and look like "no letters"
        left = [e for e in (os.listdir(chroma_dir) if os.path.isdir(chroma_dir) else []) if os.path.isdir(os.path.join(chroma_dir, e))]
        return {"sqlite": "chroma.sqlite3 is missing"} if left else {}
    out = {}
    try:
        if os.path.getsize(path) == 0:
            raise sqlite3.DatabaseError("chroma.sqlite3 is empty")
        con = _open(chroma_dir)
        try:
            segments = con.execute("SELECT id, scope, collection FROM segments").fetchall()
            seqs = {s: _num(n) for s, n in con.execute("SELECT segment_id, seq_id FROM max_seq_id")}
            meta_of = {c: s for s, scope, c in segments if scope == "METADATA"}
            for seg, scope, collection in segments:
                if scope != "VECTOR":
                    continue
                try:
                    m = check_index(os.path.join(chroma_dir, seg))
                    if m is None:
                        if seqs.get(seg):
                            raise Damaged("the files of a saved index are missing")
                        continue
                    # passages that count as saved and are not in the index would never be found
                    upto = seqs.get(seg)
                    if upto is None:
                        continue                              # killed before the note: ChromaDB reads its log again
                    ids = {i for (i,) in con.execute("SELECT embedding_id FROM embeddings WHERE segment_id = ? AND seq_id <= ?",
                                                     (meta_of.get(collection), upto))}
                    if not ids <= set(m["id_to_label"]):
                        raise Damaged(f"{len(ids - set(m['id_to_label']))} saved passages are not in the index")
                except (Damaged, FileNotFoundError, pickle.UnpicklingError, EOFError, ValueError, KeyError, IndexError,
                        TypeError, AttributeError, struct.error) as e:
                    out[seg] = f"{type(e).__name__}: {e}"     # any other error is raised: the file could not be looked at
            if check_asked(chroma_dir) and not quick:         # as the check of a copy; quick_check finds less
                r = con.execute("PRAGMA integrity_check(1)").fetchone()[0]
                if r != "ok":
                    out["sqlite"] = r
            elif not out and os.path.getsize(path) <= QUICK_CHECK_MAX:
                with contextlib.suppress(sqlite3.OperationalError):
                    r = con.execute("PRAGMA quick_check(1)").fetchone()[0]
                    if r != "ok":
                        out["sqlite"] = r
        finally:
            con.close()
    except sqlite3.OperationalError:                          # in use, cannot be opened, another layout: not known
        raise
    except sqlite3.DatabaseError as e:
        out["sqlite"] = str(e)
    return out


# ---------------------------------------------------------------- salvage

def _rows(con, table: str, columns: str, where: str = "1", args=()):
    """Every row that can be read. A damaged page costs its rows, not the rest: after an error it goes on behind it, in
    halves of the rowid range."""
    def span(lo, hi):
        try:
            yield from con.execute(f"SELECT {columns} FROM {table} NOT INDEXED WHERE rowid BETWEEN ? AND ? AND ({where})",
                                   (lo, hi, *args)).fetchall()
        except sqlite3.DatabaseError:
            if lo >= hi:
                return
            mid = (lo + hi) // 2
            yield from span(lo, mid)
            yield from span(mid + 1, hi)
    try:
        top = con.execute(f"SELECT MAX(rowid) FROM {table}").fetchone()[0] or 0
    except sqlite3.DatabaseError:
        top = 1 << 20
    step = 2048
    for lo in range(0, top + 1, step):
        yield from span(lo, lo + step - 1)


def salvage(chroma_dir: str) -> list:
    """[{"name", "metadata", "passages": {id: (text, metadata)}, "vectors": {id: vector}}] of what can be read."""
    import numpy as np
    if not os.path.exists(os.path.join(chroma_dir, "chroma.sqlite3")):
        raise Damaged("chroma.sqlite3 is missing")
    con = _open(chroma_dir)
    try:
        collections = {i: {"name": n} for i, n in _rows(con, "collections", "id, name")}
        if not collections:
            raise Damaged("the list of collections cannot be read")
        for cid, k, s, i, f in _rows(con, "collection_metadata", "collection_id, key, str_value, int_value, float_value"):
            if cid in collections:
                collections[cid].setdefault("metadata", {})[k] = next((v for v in (s, i, f) if v is not None), None)
        seg_of, coll_of = {}, {}
        for seg, scope, cid in _rows(con, "segments", "id, scope, collection"):
            seg_of[(cid, scope)] = seg
            if scope == "METADATA":
                coll_of[seg] = cid
        rows = {}                                             # embeddings.id -> (collection, passage id)
        for rid, seg, eid in _rows(con, "embeddings", "id, segment_id, embedding_id"):
            if coll_of.get(seg) in collections:
                rows[rid] = (coll_of[seg], eid)
        for c in collections.values():
            c.setdefault("metadata", None)
            c["passages"], c["vectors"] = {}, {}
        for rid, k, s, i, f, b in _rows(con, "embedding_metadata", "id, key, string_value, int_value, float_value, bool_value"):
            if rid not in rows:
                continue
            cid, eid = rows[rid]
            p = collections[cid]["passages"].setdefault(eid, [None, {}])
            value = bool(b) if b is not None else next((v for v in (s, i, f) if v is not None), None)
            if k == "chroma:document":
                p[0] = s
            elif value is not None:
                p[1][k] = value
        for cid, c in collections.items():                    # the saved vectors, then the newer ones of the log
            folder = os.path.join(chroma_dir, seg_of.get((cid, "VECTOR"), "-"))
            try:
                h, m = read_header(folder), read_meta(folder)
                labels, vectors = read_level0(folder, h)
                at = {}
                for pos, lab in enumerate(labels):
                    at.setdefault(int(lab), pos)
                for eid, lab in m["id_to_label"].items():
                    pos = at.get(lab)
                    if eid in c["passages"] and pos is not None:
                        v = vectors[pos]
                        if np.isfinite(v).all() and v.any():
                            c["vectors"][eid] = v
            except Exception as e:
                logger.info("Index repair: no saved vectors of '%s' (%s)", c["name"], e)
        upto = {s: _num(n) for s, n in _rows(con, "max_seq_id", "segment_id, seq_id")}
        log = sorted(_rows(con, "embeddings_queue", "seq_id, topic, id, operation, vector, encoding, metadata"))
        for seq, topic, eid, op, vector, encoding, meta in log:
            cid = topic.rsplit("/", 1)[-1]
            c = collections.get(cid)
            if c is None:
                continue
            applied = seq <= (upto.get(seg_of.get((cid, "METADATA"))) or 0)
            if op == DELETE:
                c["vectors"].pop(eid, None)
                if not applied:
                    c["passages"].pop(eid, None)
                continue
            if not applied and eid not in c["passages"] and meta:   # added and not applied before the kill
                with contextlib.suppress(ValueError):
                    d = json.loads(meta)
                    c["passages"][eid] = [d.pop("chroma:document", None), {k: v for k, v in d.items()
                                                                             if isinstance(v, (str, int, float, bool))}]
            if vector and encoding == "FLOAT32" and eid in c["passages"]:
                c["vectors"][eid] = np.frombuffer(vector, dtype="<f4").copy()
        return list(collections.values())
    finally:
        con.close()


# ---------------------------------------------------------------- build and exchange

def _sync_tree(root: str) -> None:
    for base, _d, files in os.walk(root):
        for name in files:
            with open(os.path.join(base, name), "r+b") as f:
                os.fsync(f.fileno())
        with contextlib.suppress(OSError):
            fd = os.open(base, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)


def _write(path: str, data) -> None:
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + ".tmp", path)


def build(chroma_dir: str, target: str, found: dict) -> dict:
    """A new store in `target` from what can be read of `chroma_dir`. Returns the report (NOTE)."""
    import collections as _c

    import numpy as np

    from app.core.chroma_store import open_chroma
    shutil.rmtree(target, ignore_errors=True)
    os.makedirs(target)
    data = salvage(chroma_dir)
    client = open_chroma(target)
    report = {"at": time.time(), "why": found, "collections": {}, "needs": {}}
    for c in data:
        col = client.create_collection(name=c["name"], metadata=c["metadata"] or None)
        dims = _c.Counter(len(v) for v in c["vectors"].values())
        dim = dims.most_common(1)[0][0] if dims else None
        ids, needs = list(c["passages"]), []
        # Far from every question, so only its words find such a passage. Each a different one: an index in which many are
        # the same is badly linked, also after they got their own vectors.
        rng = np.random.default_rng(1)
        norms = [float(np.linalg.norm(v)) for v in list(c["vectors"].values())[:200]]
        spread = FAR * (float(np.median(norms)) if norms else 1.0) / max(1, dim or 1) ** 0.5
        if dim is None and ids:                               # not one vector: the length is not known, texts wait in the note
            report["needs"][c["name"]] = {"texts": {i: c["passages"][i] for i in ids}}
            report["collections"][c["name"]] = {"passages": len(ids), "vectors": 0, "to_embed": len(ids)}
            continue
        for k in range(0, len(ids), BATCH):
            part = ids[k:k + BATCH]
            vecs = []
            for i in part:
                v = c["vectors"].get(i)
                if v is None or len(v) != dim:
                    needs.append(i)
                    v = rng.normal(0.0, spread, dim).astype(np.float32)
                vecs.append(v)
            metas = [c["passages"][i][1] or {"repaired": True} for i in part]
            col.add(ids=part, embeddings=vecs, documents=[c["passages"][i][0] or "" for i in part], metadatas=metas)
        if col.count() != len(ids):
            raise RuntimeError(f"'{c['name']}' has {col.count()} of {len(ids)} passages")
        report["collections"][c["name"]] = {"passages": len(ids), "vectors": len(ids) - len(needs), "to_embed": len(needs)}
        if needs:
            report["needs"][c["name"]] = {"ids": needs}
    return report


def check_built(chroma_dir: str, report: dict) -> None:
    """The rebuilt store, before anything is exchanged: its files are whole, it has every passage, and it can be searched
    (vectors find their own passages)."""
    from app.core.chroma_store import open_chroma
    client = open_chroma(chroma_dir)
    for name, what in report["collections"].items():
        col = client.get_collection(name)
        waiting = len((report["needs"].get(name) or {}).get("texts") or ())
        if col.count() != what["passages"] - waiting:
            raise RuntimeError(f"'{name}' has {col.count()} of {what['passages']} passages")
        unready = set((report["needs"].get(name) or {}).get("ids") or ())
        ids = [i for i in col.get(include=[])["ids"] if i not in unready]
        sample = ids[::max(1, len(ids) // 20)][:20]
        got = col.get(ids=sample, include=["embeddings"]) if sample else {"ids": []}
        hits = 0
        for pid, v in zip(got["ids"], got["embeddings"] if got["ids"] else ()):
            near = col.query(query_embeddings=[v], n_results=min(10, col.count()), include=["distances"])
            hits += pid in near["ids"][0] or near["distances"][0][0] <= 1e-6
        if hits * 2 < len(got["ids"]):                         # the search is approximate: a single miss is no damage
            raise RuntimeError(f"only {hits} of {len(got['ids'])} passages of '{name}' are found by their own vector")
        if col.count():
            col.get(limit=1, include=["documents", "metadatas"])


def exchange(chroma_dir: str) -> Optional[str]:
    """Put a complete new store in place. Every step is one rename; called again it goes on."""
    rebuilt = chroma_dir + ".rebuilt"
    if not os.path.exists(os.path.join(rebuilt, READY)):
        return None
    damaged = None
    if os.path.isdir(chroma_dir):
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        damaged, n = f"{chroma_dir}.damaged-{stamp}", 2
        while os.path.exists(damaged):
            damaged, n = f"{chroma_dir}.damaged-{stamp}-{n}", n + 1
        os.rename(chroma_dir, damaged)
    os.rename(rebuilt, chroma_dir)
    with contextlib.suppress(OSError):
        os.remove(os.path.join(chroma_dir, READY))
    return damaged


def repair(chroma_dir: str) -> dict:
    """The whole repair. Returns {"state": "ok" | "repaired" | "failed", ...}; the damaged store is kept."""
    if not os.path.isdir(chroma_dir) and not os.path.isdir(chroma_dir + ".rebuilt"):
        return {"state": "ok"}
    if os.path.exists(os.path.join(chroma_dir + ".rebuilt", READY)):   # cut off between the steps: only exchange the folders
        return {"state": "repaired", "resumed": True, "damaged": exchange(chroma_dir)}
    if not os.path.isdir(chroma_dir):
        return {"state": "ok"}
    found = problems(chroma_dir, quick=bool(_asked(chroma_dir).get("quick")))
    if not found:
        shutil.rmtree(chroma_dir + ".rebuilding", ignore_errors=True)
        return {"state": "ok"}
    print(FOUND, flush=True)                                  # known also when this process is stopped before its end
    # 1: the damaged files themselves can be terabytes (sparse): only what is read counts
    need = sum(min(os.path.getsize(os.path.join(b, f)), 1 << 31) for b, _d, fs in os.walk(chroma_dir) for f in fs
               if f != "link_lists.bin")
    if shutil.disk_usage(os.path.dirname(os.path.abspath(chroma_dir))).free < 2 * need + (64 << 20):
        return {"state": "failed", "why": found, "error": "not enough free disk space for the repair"}
    work = chroma_dir + ".rebuilding"
    try:
        report = build(chroma_dir, work, found)
    except (Damaged, sqlite3.DatabaseError) as e:
        if "sqlite" not in found or isinstance(e, sqlite3.OperationalError):
            return {"state": "failed", "why": found, "error": str(e)}
        # no text can be read: an empty store, into which the documents are read again from their files. What exists only
        # in the index (memories) is in the damaged store, which is kept, and in backups.
        shutil.rmtree(work, ignore_errors=True)
        os.makedirs(work)
        report = {"at": time.time(), "why": found, "collections": {}, "needs": {}, "empty": True}
    report["reread"] = "sqlite" in found                       # pages are missing: which passages were on them is not known
    for name in KEEP_FILES:
        with contextlib.suppress(OSError):
            shutil.copyfile(os.path.join(chroma_dir, name), os.path.join(work, name))
    _write(os.path.join(work, NOTE), report)
    from app.services.backup_service import close_vector_stores
    close_vector_stores(work)
    if not report.get("empty"):
        check_built(work, report)
        close_vector_stores(work)
        left = problems(work)
        if left:
            raise RuntimeError(f"the rebuilt index is not whole: {left}")
    _sync_tree(work)
    _write(os.path.join(work, READY), {})
    os.rename(work, chroma_dir + ".rebuilt")
    damaged = exchange(chroma_dir)
    return {"state": "repaired", "damaged": damaged, **{k: report[k] for k in ("why", "collections")}}


def _in_own_process(chroma_dir: str, seconds: float) -> tuple:
    """repair() in a process of its own, for at most `seconds`: (result, whether damage was found)."""
    backend = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    try:
        r = subprocess.run([sys.executable, "-s", "-P", "-c", "import sys; sys.path.insert(0, sys.argv[1]); "
                            "from app.core.index_repair import main; main(sys.argv[2])", backend, chroma_dir],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=seconds,
                           env={**os.environ, "PYTHONUTF8": "1"}, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as e:                    # the process is ended; the old store was only read
        said = e.stdout or b""
        found = FOUND in (said.decode("utf-8", "replace") if isinstance(said, bytes) else said).splitlines()
        if os.path.exists(os.path.join(chroma_dir + ".rebuilt", READY)):      # complete: only the folders are exchanged
            return {"state": "repaired", "resumed": True, "damaged": exchange(chroma_dir)}, found
        shutil.rmtree(chroma_dir + ".rebuilding", ignore_errors=True)
        return {"state": "unfinished", "error": f"stopped after {seconds:.0f} s"}, found
    lines = r.stdout.splitlines()
    line = [x for x in lines if x.startswith("RESULT ")]
    return (json.loads(line[-1][7:]) if line else {"state": "failed", "error": f"exit {r.returncode}: {r.stderr[-300:]}"},
            FOUND in lines)


def repair_at_start(chroma_dir: str, say=print, budget: float = BUDGET, started: Optional[float] = None, pause: float = 1.0) -> dict:
    """Before anything opens the store. Never raises: whatever happens, the engine starts, and in time: `budget` seconds
    after `started` (time.monotonic() at the start of the engine) the repair is stopped and the old store is used.

    The quick check runs here (it reads a few files and needs no ChromaDB). What can take long, the check of everything and
    the rebuilding, runs in its own process and counts as a try in the note (CHECK) from its beginning, so it also counts
    when the engine itself is ended meanwhile."""
    began, work = time.monotonic(), chroma_dir + ".rebuilding"
    try:
        asked, note = check_asked(chroma_dir), _asked(chroma_dir)
        if not os.path.isdir(chroma_dir + ".rebuilt"):
            if not os.path.isdir(chroma_dir):
                return {"state": "ok"}
            # Given up without any damage found: only the check of everything was cut off. The quick one goes on at every
            # start, and what it finds is repaired, with tries of its own and without the check that does not end.
            tired = given_up(chroma_dir)
            first = problems(chroma_dir, quick=True) if not asked or (tired and not note.get("found")) else {}
            if tired and not first:
                shutil.rmtree(work, ignore_errors=True)
                say(f"Search index: the repair did not come to its end {MAX_TRIES} times. It is not tried again by itself.", flush=True)
                return {"state": "given_up"}
            if not asked and not first:
                _remove_old(chroma_dir)
                return {"state": "ok"}
            if first:
                time.sleep(pause)                              # not while something else is just writing it
                if problems(chroma_dir, quick=True) != first:
                    return {"state": "unknown", "error": "the index is being written"}
                note = {"at": time.time(), "why": "found at the start", "found": True, **({"quick": True} if tired else {})}
        say("Search index: damaged (the computer or StarkLLM was stopped while it was saved). It is built again ..." if note.get("found")
            else "Search index: all of it is checked ...", flush=True)
        path, tries = os.path.abspath(chroma_dir) + CHECK, note.get("tries", 0)
        _write(path, {**note, "tries": tries + 1})             # cannot be written: no repair, it could not be counted
        result, found = _in_own_process(chroma_dir, max(1.0, budget - (time.monotonic() - (started or began))))
        if result["state"] in ("ok", "repaired"):              # else the note stays, and the next start tries again
            _checked(chroma_dir)
            if result["state"] == "ok":
                _remove_old(chroma_dir)
        else:
            quick = result["state"] != "unfinished" and time.monotonic() - began < QUICK
            _write(path, {**note, "found": bool(note.get("found") or found), "tries": tries if quick else tries + 1})
    except Exception as e:
        result = {"state": "unknown", "error": f"{type(e).__name__}: {e}"}
    shown = {k: v for k, v in result.items() if k != "collections"}
    say(f"Search index: {shown}", flush=True)
    return result


def _remove_old(chroma_dir: str) -> None:
    """Damaged stores that were replaced KEEP_DAYS ago, once nothing waits for a vector any more."""
    note = _note(chroma_dir)
    if note is None or note.get("needs") or not 0 < time.time() - note.get("at", 0) - KEEP_DAYS * 86400:
        return
    parent, name = os.path.split(os.path.abspath(chroma_dir))
    for entry in os.listdir(parent):
        if entry.startswith(name + ".damaged-"):
            shutil.rmtree(os.path.join(parent, entry), ignore_errors=True)


# ---------------------------------------------------------------- afterwards, in the engine

def _note(chroma_dir: str) -> Optional[dict]:
    try:
        with open(os.path.join(chroma_dir, NOTE), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def state(chroma_dir: str, now: Optional[float] = None) -> Optional[dict]:
    """For the app: None, or what was repaired and how many passages still wait for a vector."""
    note = _note(chroma_dir) if os.path.exists(os.path.join(chroma_dir, NOTE)) else None
    if note is None:
        return None
    waiting = sum(len(x.get("ids") or x.get("texts") or ()) for x in note.get("needs", {}).values())
    if not waiting and not 0 <= (now or time.time()) - note.get("at", 0) < SHOW_DAYS * 86400:
        return None
    return {"waiting": waiting, "read_again": bool(note.get("reread"))}


def to_be_read_again(db, failed_too: bool = False) -> int:
    """Every document counts as not yet in the search index: it is read again from its file. Returns how many. failed_too:
    also those whose last reading failed (with a damaged index every reading fails)."""
    from app.db import models
    done, kb_done = [models.DocStatus.INDEXED], [models.KBDocStatus.INDEXED]
    if failed_too:
        done.append(models.DocStatus.FAILED)
        kb_done.append(models.KBDocStatus.FAILED)
    n = db.query(models.Document).filter(models.Document.status.in_(done)) \
        .update({"status": models.DocStatus.EMBEDDING, "index_attempts": 0}, synchronize_session=False)
    n += db.query(models.KnowledgeBaseDocument).filter(models.KnowledgeBaseDocument.status.in_(kb_done)) \
        .update({"status": models.KBDocStatus.PENDING}, synchronize_session=False)
    db.commit()
    return n


def read_again(chroma_dir: str, db) -> int:
    """Once after a repair in which text was missing: every document is read again from its file. Returns how many."""
    note = _note(chroma_dir)
    if not note or not note.get("reread") or note.get("reread_marked"):
        return 0
    n = to_be_read_again(db)
    _write(os.path.join(chroma_dir, NOTE), {**note, "reread_marked": True})
    return n


def finish(chroma_dir: str, client, embed, wrap=lambda c: c, lock=contextlib.nullcontext()) -> int:
    """Embed the passages that have no vector yet. wrap: what makes a collection readable while protection is on; lock: one
    write to the index at a time. Returns how many collections are left; the note keeps what is done."""
    path, note = os.path.join(chroma_dir, NOTE), _note(chroma_dir)
    if not note:
        return 0
    for name, what in list(note.get("needs", {}).items()):
        try:
            col = wrap(client.get_collection(name))
        except Exception as e:
            from app.core.index_retry import not_there
            if not not_there(e):
                raise
            del note["needs"][name]                            # the workspace was deleted since
            _write(path, note)
            continue
        field = "texts" if "texts" in what else "ids"
        while what[field]:
            part = list(what[field])[:64]
            with lock:
                if field == "texts":
                    have = set(col.get(ids=part, include=[])["ids"])
                    part_new = [i for i in part if i not in have]
                    if part_new:
                        _add_texts(col, part_new, what["texts"], embed)
                else:
                    got = col.get(ids=part, include=["documents"])   # what was deleted since is not there
                    if got["ids"]:
                        col.update(ids=got["ids"], embeddings=embed([d or " " for d in got["documents"]]))
            if field == "texts":
                what["texts"] = {i: v for i, v in what["texts"].items() if i not in part}
            else:
                what["ids"] = what["ids"][64:]
            _write(path, note)
        del note["needs"][name]
        _write(path, note)
    return len(note.get("needs", {}))


def _add_texts(col, ids, texts, embed) -> None:
    """Passages that are in the note only. Their text is as ChromaDB had it, sealed while protection is on."""
    from app.core import index_adding
    from app.services.protected_collection import open_documents
    stored = [texts[i][0] or "" for i in ids]
    vectors = embed([d or " " for d in open_documents(stored)])
    with index_adding.adding_to(getattr(col, "inner", col), len(ids)) as inner:
        inner.add(ids=ids, documents=stored, metadatas=[texts[i][1] or {"repaired": True} for i in ids], embeddings=vectors)


def finish_in_background(chroma_dir: str, pause: float = 300) -> None:
    """Started with the engine. Waits for the unlock and for Ollama."""
    from app.core.protection import protection
    from app.services.llm_service import llm_service
    from app.services.protected_collection import wrap
    from app.services.rag_service import rag_service
    while (_note(chroma_dir) or {}).get("needs"):
        try:
            if protection.locked or rag_service.chroma_client is None:
                raise RuntimeError("not now")
            finish(chroma_dir, rag_service.chroma_client,
                   lambda texts: llm_service.generate_embeddings_batch(rag_service.embedding_model, texts), wrap,
                   rag_service._index_lock)
        except Exception as e:
            logger.info("Search index: passages still wait for their vectors (%s)", e)
            time.sleep(pause)


def main(chroma_dir: str) -> None:
    try:
        result = repair(chroma_dir)
    except sqlite3.OperationalError as e:                     # in use: that says nothing about the index
        result = {"state": "unknown", "error": str(e)}
    print("RESULT " + json.dumps(result), flush=True)
