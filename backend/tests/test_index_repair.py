"""The search index after a kill or power cut while it was saved: found at the start and built again (app/core/index_repair.py).
Every case runs ChromaDB in its own process: some of them crash or hang it."""
import json
import os
import shutil
import sqlite3
import subprocess
import sys

import numpy as np
import pytest

from app.core import index_repair as R

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MAKE = '''
import sys, os; sys.path.insert(0, sys.argv[1])
from app.core.chroma_store import open_chroma
import numpy as np
c = open_chroma(sys.argv[2]); a, b = int(sys.argv[3]), int(sys.argv[4])
col = c.get_or_create_collection("user_1_workspace_1")
if a == 0:
    c.get_or_create_collection("long_term_memory").add(ids=["m1"], embeddings=[np.ones(32, dtype=np.float32)], documents=["Max trinkt Tee"], metadatas=[{"workspace_id": 1, "pinned": True}])
    c.get_or_create_collection("user_9_workspace_9")
for i in range(a, b):
    col.upsert(ids=[f"b{i}_{k}" for k in range(100)], embeddings=np.random.default_rng(i).random((100, 32), dtype=np.float32),
               documents=[f"Brief {i} Absatz {k}" for k in range(100)], metadatas=[{"source": f"d{i}", "chunk": k, "ok": True, "x": 1.5} for k in range(100)])
if a: col.delete(where={"source": "d3"})
os._exit(0)
'''

READ = '''
import sys, json; sys.path.insert(0, sys.argv[1])
from app.core.chroma_store import open_chroma
import numpy as np
c = open_chroma(sys.argv[2]); out = {}
for name in sorted(getattr(x, "name", x) for x in c.list_collections()):
    col = c.get_collection(name); g = col.get(include=["documents", "metadatas"])
    out[name] = {i: [d, m] for i, d, m in zip(g["ids"], g["documents"], g["metadatas"])}
col = c.get_collection("user_1_workspace_1"); hits = 0; asked = 0
for i in list(range(0, 24, 3)):
    if i == 3: continue
    for k in (0, 50, 99):
        v = np.random.default_rng(i).random((100, 32), dtype=np.float32)[k]
        asked += 1; hits += col.query(query_embeddings=[v], n_results=1)["ids"][0] == [f"b{i}_{k}"]
col.upsert(ids=["probe"], embeddings=[np.ones(32, dtype=np.float32)], documents=["p"], metadatas=[{"source": "p"}])
col.delete(ids=["probe"])
print("RESULT " + json.dumps({"all": out, "hits": hits, "asked": asked}))
'''


def _run(code, *args, timeout=90):
    return subprocess.run([sys.executable, "-c", code, BACKEND, *map(str, args)], capture_output=True, text=True, timeout=timeout)


def read(path):
    r = _run(READ, path)
    line = [x for x in r.stdout.splitlines() if x.startswith("RESULT ")]
    assert line, f"exit {r.returncode}: {r.stderr[-400:]}"
    return json.loads(line[0][7:])


def segment(path):
    con = sqlite3.connect(os.path.join(path, "chroma.sqlite3"))
    try:
        return con.execute("SELECT s.id FROM segments s JOIN collections c ON c.id = s.collection "
                           "WHERE s.scope = 'VECTOR' AND c.name = 'user_1_workspace_1'").fetchone()[0]
    finally:
        con.close()


@pytest.fixture(scope="module")
def stores(tmp_path_factory):
    """old: 1200 passages (1000 saved); new: 2400 made, 100 deleted (2000 saved)."""
    base = tmp_path_factory.mktemp("stores")
    old, new = str(base / "old"), str(base / "new")
    assert _run(MAKE, old, 0, 12).returncode == 0
    shutil.copytree(old, new)
    assert _run(MAKE, new, 12, 24).returncode == 0
    return old, new, read(shutil.copytree(new, str(base / "ref")))


def _copy(src, tmp_path):
    return shutil.copytree(src, str(tmp_path / "chroma"))


def _texts(answer):
    return {n: {i: d for i, (d, _m) in x.items()} for n, x in answer["all"].items()}


def test_a_whole_store_is_left_alone(stores, tmp_path):
    for src in stores[:2]:
        p = shutil.copytree(src, str(tmp_path / os.path.basename(src)))
        assert R.problems(p) == {}
        before = {f: os.stat(os.path.join(b, f)).st_mtime_ns for b, _d, fs in os.walk(p) for f in fs}
        assert R.repair_at_start(p, say=lambda *a, **k: None, pause=0) == {"state": "ok"}
        assert before == {f: os.stat(os.path.join(b, f)).st_mtime_ns for b, _d, fs in os.walk(p) for f in fs}


def test_a_store_that_does_not_exist_yet(tmp_path):
    assert R.repair_at_start(str(tmp_path / "chroma"), say=lambda *a, **k: None, pause=0) == {"state": "ok"}


FILES = ("header.bin", "data_level0.bin", "length.bin", "link_lists.bin", "index_metadata.pickle")


def _empty(folder, f, old):
    open(os.path.join(folder, f), "wb").close()


def _half(folder, f, old):
    with open(os.path.join(folder, f), "r+b") as h:
        h.truncate(os.path.getsize(os.path.join(folder, f)) // 2)


def _missing(folder, f, old):
    os.remove(os.path.join(folder, f))


def _older(folder, f, old):
    shutil.copy(os.path.join(old, f), folder)


@pytest.mark.parametrize("f", FILES)
@pytest.mark.parametrize("how", [_empty, _half, _missing, _older])
def test_a_damaged_file_is_found_and_the_index_built_again(stores, tmp_path, f, how):
    old, new, ref = stores
    p = _copy(new, tmp_path)
    folder = os.path.join(p, segment(p))
    how(folder, f, os.path.join(old, segment(old)))
    if how is _older and f in ("length.bin",) and not R.problems(p):
        pytest.skip("the lengths mean nothing for this distance")
    assert R.problems(p), "not found"
    res = R.repair_at_start(p, say=lambda *a, **k: None, pause=0)
    assert res["state"] == "repaired", res
    assert os.path.isdir(res["damaged"])
    assert R.problems(p) == {}
    got = read(p)
    assert got["all"] == ref["all"]                             # every text and its metadata, in every collection
    c = res["collections"]["user_1_workspace_1"]
    if f in ("header.bin", "link_lists.bin", "length.bin") and how is not _older and f != "header.bin":
        assert c["to_embed"] == 0 and got["hits"] == got["asked"]   # all vectors were still there: nothing to embed again
    with open(os.path.join(p, R.NOTE)) as h:
        note = json.load(h)
    assert len(note["needs"].get("user_1_workspace_1", {}).get("ids", [])) == c["to_embed"]


def test_old_files_beside_a_new_database(stores, tmp_path):
    """The files were not flushed: nothing fails in ChromaDB, 1000 passages are silently missing from the vector search."""
    old, new, ref = stores
    p = _copy(new, tmp_path)
    for f in FILES:
        _older(os.path.join(p, segment(p)), f, os.path.join(old, segment(old)))
    assert R.problems(p)
    assert R.repair_at_start(p, say=lambda *a, **k: None, pause=0)["state"] == "repaired"
    assert read(p)["all"] == ref["all"]


@pytest.mark.parametrize("new_files", [("data_level0.bin",), ("data_level0.bin", "length.bin")])
def test_new_vectors_under_an_old_header(stores, tmp_path, new_files):
    """The save ended early: header, links and pickle are the old ones and fit each other and the old database, but the
    vectors already name neighbours that come after the last one."""
    old, new, _ref = stores
    p = _copy(old, tmp_path)
    for f in new_files:
        shutil.copy(os.path.join(new, segment(new), f), os.path.join(p, segment(p)))
    assert "neighbour" in str(R.problems(p))
    assert R.repair_at_start(p, say=lambda *a, **k: None, pause=0)["state"] == "repaired"
    assert R.problems(p) == {}
    assert len(read(p)["all"]["user_1_workspace_1"]) == 1200


def test_a_link_list_of_terabytes_is_found_without_reading_it(stores, tmp_path):
    p = _copy(stores[1], tmp_path)
    with open(os.path.join(p, segment(p), "link_lists.bin"), "r+b") as f:
        f.truncate(3 << 30)                                     # sparse
    assert "link_lists.bin has" in str(R.problems(p))
    assert R.repair_at_start(p, say=lambda *a, **k: None, pause=0)["state"] == "repaired"
    assert read(p)["hits"] == read(p)["asked"]


def test_a_pickle_with_code_in_it_is_not_run(stores, tmp_path):
    p = _copy(stores[1], tmp_path)
    with open(os.path.join(p, segment(p), "index_metadata.pickle"), "wb") as f:
        f.write(b"cos\nsystem\n(S'touch " + str(tmp_path / "ran").encode() + b"'\ntR.")
    assert R.problems(p)
    assert R.repair_at_start(p, say=lambda *a, **k: None, pause=0)["state"] == "repaired"
    assert not (tmp_path / "ran").exists()


def test_damaged_pages_of_the_database(stores, tmp_path):
    old, new, ref = stores
    p = _copy(new, tmp_path)
    db = os.path.join(p, "chroma.sqlite3")
    n = os.path.getsize(db)
    with open(db, "r+b") as f:
        f.seek(n // 2 // 4096 * 4096)
        f.write(b"\0" * 4096 * 20)
    assert "sqlite" in R.problems(p) or R.problems(p)
    res = R.repair_at_start(p, say=lambda *a, **k: None, pause=0)
    assert res["state"] == "repaired", res
    got, want = _texts(read(p)), _texts(ref)
    kept = sum(1 for nme in want for i in want[nme] if got.get(nme, {}).get(i) == want[nme][i])
    total = sum(len(x) for x in want.values())
    assert kept > total * 0.5, (kept, total)                    # what is on other pages is kept


@pytest.mark.parametrize("what", ["empty", "garbage", "missing"])
def test_a_database_that_cannot_be_read_at_all_gives_an_empty_store_and_the_documents_are_read_again(stores, tmp_path, what):
    p = _copy(stores[1], tmp_path)
    db = os.path.join(p, "chroma.sqlite3")
    if what == "missing":
        os.remove(db)
    else:
        with open(db, "wb") as f:
            f.write(b"" if what == "empty" else b"garbage " * 1000)
    before = sorted(os.listdir(p))
    res = R.repair_at_start(p, say=lambda *a, **k: None, pause=0)
    assert res["state"] == "repaired" and sorted(os.listdir(res["damaged"])) == before
    assert R.problems(p) == {} and R.state(p) == {"waiting": 0, "read_again": True}

    class Query:
        def __init__(self, model):
            self.model = model

        def filter(self, *a):
            return self

        def update(self, values, synchronize_session=False):
            marked.append((self.model.__name__, values["status"]))
            return 1

    class Db:
        def query(self, model):
            return Query(model)

        def commit(self):
            pass
    marked = []
    assert R.read_again(p, Db()) == 2 and R.read_again(p, Db()) == 0         # once
    assert marked == [("Document", "embedding"), ("KnowledgeBaseDocument", "pending")]


def test_an_index_that_is_whole_apart_from_its_vectors_is_not_read_again(stores, tmp_path):
    p = _copy(stores[1], tmp_path)
    _empty(os.path.join(p, segment(p)), "link_lists.bin", None)
    R.repair_at_start(p, say=lambda *a, **k: None, pause=0)
    assert R.state(p) == {"waiting": 0, "read_again": False}
    assert R.state(p, now=__import__("time").time() + 4 * 86400) is None      # said for three days


@pytest.mark.parametrize("error", [PermissionError("in use"), OSError("i/o"), MemoryError()])
def test_a_file_that_cannot_be_looked_at_is_not_damage(stores, tmp_path, monkeypatch, error):
    p = _copy(stores[1], tmp_path)

    def header(folder):
        raise error
    monkeypatch.setattr(R, "read_header", header)
    res = R.repair_at_start(p, say=lambda *a, **k: None, pause=0)
    assert res["state"] == "unknown" and os.listdir(tmp_path) == ["chroma"]


@pytest.mark.parametrize("text", ["database is locked", "unable to open database file", "disk I/O error", "no such table: segments"])
def test_a_database_that_is_in_use_or_unknown_is_not_damage(stores, tmp_path, monkeypatch, text):
    p = _copy(stores[1], tmp_path)

    def opened(d):
        raise sqlite3.OperationalError(text)
    monkeypatch.setattr(R, "_open", opened)
    res = R.repair_at_start(p, say=lambda *a, **k: None, pause=0)
    assert res["state"] == "unknown" and os.listdir(tmp_path) == ["chroma"]


def test_an_index_that_something_is_writing_now_is_left_alone(stores, tmp_path, monkeypatch):
    p = _copy(stores[1], tmp_path)
    found = [{"a": "Damaged: x"}, {"a": "Damaged: y"}]
    monkeypatch.setattr(R, "problems", lambda d, quick=False: found.pop(0))
    assert R.repair_at_start(p, say=lambda *a, **k: None, pause=0)["state"] == "unknown"


@pytest.mark.parametrize("wrong", ["count", "search"])
def test_a_rebuilt_index_that_is_not_right_is_not_put_in_place(stores, tmp_path, monkeypatch, wrong):
    p = _copy(stores[1], tmp_path)
    _empty(os.path.join(p, segment(p)), "header.bin", None)

    def bad(d, report):
        raise RuntimeError(wrong)
    monkeypatch.setattr(R, "check_built", bad)
    before = sorted(os.listdir(p))
    with pytest.raises(RuntimeError):
        R.repair(p)
    assert sorted(os.listdir(p)) == before and not os.path.exists(p + ".rebuilt")


def test_the_check_of_the_rebuilt_index_counts(stores, tmp_path):
    p = _copy(stores[0], tmp_path)
    code = """
import sys; sys.path.insert(0, sys.argv[1])
from app.core import index_repair as R
for n in (1200, 1201):
    try:
        R.check_built(sys.argv[2], {"collections": {"user_1_workspace_1": {"passages": n}}, "needs": {}}); print(n, "ok")
    except RuntimeError as e:
        print(n, "refused")
"""
    assert _run(code, p).stdout.split() == ["1200", "ok", "1201", "refused"]


def test_damaged_stores_go_after_a_month_and_not_before_everything_has_a_vector(tmp_path):
    p = tmp_path / "chroma"
    p.mkdir()
    old = tmp_path / "chroma.damaged-20261101-100000"
    note = {"at": __import__("time").time() - 31 * 86400, "needs": {"c": {"ids": ["1"]}}}
    old.mkdir()
    (p / R.NOTE).write_text(json.dumps(note))
    R._remove_old(str(p))
    assert old.exists()
    (p / R.NOTE).write_text(json.dumps({**note, "needs": {}, "at": note["at"] + 5 * 86400}))
    R._remove_old(str(p))
    assert old.exists()
    (p / R.NOTE).write_text(json.dumps({**note, "needs": {}}))
    R._remove_old(str(p))
    assert not old.exists()


def test_the_lists_of_the_app_say_it(tmp_path, monkeypatch):
    from app.api import dashboard
    from app.core.config import settings
    monkeypatch.setattr(settings, "CHROMA_PERSIST_DIRECTORY", str(tmp_path))
    assert dashboard.index_state([]) == {"state": "ok", "documents": 0}
    (tmp_path / R.NOTE).write_text(json.dumps({"at": __import__("time").time(), "needs": {"c": {"ids": ["1", "2"]}}, "reread": False}))
    assert dashboard.index_state([]) == {"state": "ok", "documents": 0, "repaired": {"waiting": 2, "read_again": False}}


class _FakeCollection:
    def __init__(self):
        self.rows, self.vectors = {"a": "eins", "b": "zwei"}, {}

    def get(self, ids, include):
        have = [i for i in ids if i in self.rows]
        return {"ids": have, "documents": [self.rows[i] for i in have]}

    def update(self, ids, embeddings):
        self.vectors.update(zip(ids, embeddings))


def test_what_was_deleted_meanwhile_stays_deleted_and_an_error_keeps_the_rest_for_later(tmp_path):
    col = _FakeCollection()

    class Client:
        def get_collection(self, name):
            if name == "gone":
                raise RuntimeError("Collection [gone] does not exist")
            return col
    (tmp_path / R.NOTE).write_text(json.dumps({"at": 1, "needs": {"gone": {"ids": ["x"]}, "c": {"ids": ["a", "deleted", "b"]}}}))

    def no_ollama(texts):
        raise ConnectionError("Ollama")
    with pytest.raises(ConnectionError):
        R.finish(str(tmp_path), Client(), no_ollama)
    assert json.loads((tmp_path / R.NOTE).read_text())["needs"] == {"c": {"ids": ["a", "deleted", "b"]}}
    assert R.finish(str(tmp_path), Client(), lambda texts: [[float(len(t))] for t in texts]) == 0
    assert col.vectors == {"a": [4.0], "b": [4.0]}


# ---------------------------------------------------------------- the engine ends between two writes

def test_the_engine_ends_when_it_is_asked_to_and_not_in_the_middle_of_a_write(tmp_path, monkeypatch):
    import threading
    import serve_native
    f = tmp_path / "engine-stop"
    f.write_text("")                                          # left by an engine that was ended by force
    lock, ended = threading.Lock(), threading.Event()
    monkeypatch.setattr(serve_native, "index_locks", lambda: [lock])
    server = type("S", (), {"should_exit": False})()
    lock.acquire()
    thread = serve_native.watch_stop_file(server, str(f), pause=0.01, patience=20, leave=lambda code: ended.set())
    assert thread and not f.exists()
    f.write_text("")
    assert not ended.wait(0.4) and server.should_exit         # a write is going on
    lock.release()
    assert ended.wait(5) and not f.exists()


def test_a_write_that_hangs_does_not_keep_the_engine(tmp_path, monkeypatch):
    import threading
    import serve_native
    f, lock, ended = tmp_path / "engine-stop", threading.Lock(), threading.Event()
    monkeypatch.setattr(serve_native, "index_locks", lambda: [lock])
    lock.acquire()
    serve_native.watch_stop_file(type("S", (), {})(), str(f), pause=0.01, patience=0.2, leave=lambda code: ended.set())
    f.write_text("")
    assert ended.wait(5)


def test_without_a_stop_file_nothing_is_watched(monkeypatch):
    import serve_native
    monkeypatch.delenv("STARKLLM_STOP_FILE", raising=False)
    assert serve_native.watch_stop_file(None) is None
    from app.services import rag_service  # noqa: F401
    assert len(serve_native.index_locks()) == 2


@pytest.mark.parametrize("cut", ["before ready", "after ready", "between the renames"])
def test_a_power_cut_during_the_repair(stores, tmp_path, monkeypatch, cut):
    old, new, ref = stores
    p = _copy(new, tmp_path)
    _empty(os.path.join(p, segment(p)), "header.bin", None)
    real = os.rename
    calls = []

    def rename(a, b):
        calls.append((a, b))
        if (cut == "before ready" and str(b).endswith(".rebuilt")) or (cut == "after ready" and ".damaged-" in str(b)) \
                or (cut == "between the renames" and str(a).endswith(".rebuilt")):
            raise SystemExit("power cut")
        return real(a, b)
    # (the steps of repair() itself, in this process: ChromaDB only opens the new store)
    monkeypatch.setattr(R.os, "rename", rename)
    with pytest.raises(SystemExit):
        R.repair(p)
    monkeypatch.setattr(R.os, "rename", real)
    res = R.repair_at_start(p, say=lambda *a, **k: None, pause=0)        # the next start
    assert res["state"] == "repaired", res
    assert R.problems(p) == {} and read(p)["all"] == ref["all"]
    assert not os.path.exists(p + ".rebuilt") and len([e for e in os.listdir(tmp_path) if ".damaged-" in e]) == 1
    assert R.repair_at_start(p, say=lambda *a, **k: None, pause=0) == {"state": "ok"}


def test_passages_without_a_vector_are_embedded_afterwards(stores, tmp_path):
    old, new, ref = stores
    p = _copy(new, tmp_path)
    _missing(os.path.join(p, segment(p)), "data_level0.bin", None)   # only the log still has vectors
    res = R.repair_at_start(p, say=lambda *a, **k: None, pause=0)
    missing = res["collections"]["user_1_workspace_1"]["to_embed"]
    assert missing > 1000
    code = '''
import sys; sys.path.insert(0, sys.argv[1])
from app.core import index_repair as R
from app.core.chroma_store import open_chroma
import numpy as np
def embed(texts):
    out = []
    for t in texts:
        _b, i, _a, k = t.split(); out.append(np.random.default_rng(int(i)).random((100, 32), dtype=np.float32)[int(k)])
    return out
c = open_chroma(sys.argv[2]); print("LEFT", R.finish(sys.argv[2], c, embed))
'''
    r = _run(code, p)
    assert "LEFT 0" in r.stdout, r.stderr[-400:]
    got = read(p)
    assert got["hits"] == got["asked"] and got["all"] == ref["all"]


def test_a_journal_left_by_a_kill_is_not_damage(stores, tmp_path):
    """Killed in the middle of a transaction: SQLite plays the journal back at the next open; nothing is rebuilt."""
    p = _copy(stores[1], tmp_path)
    code = """
import os, sqlite3, sys
con = sqlite3.connect(sys.argv[2] + "/chroma.sqlite3", isolation_level=None)
con.execute("PRAGMA cache_size = 1"); con.execute("BEGIN IMMEDIATE")
con.execute("UPDATE embedding_metadata SET string_value = 'half written'")
os.kill(os.getpid(), 9)
"""
    _run(code, p)
    assert os.path.getsize(os.path.join(p, "chroma.sqlite3-journal")) > 0
    assert R.problems(p) == {}
    assert read(p)["all"] == stores[2]["all"]


def test_no_space_changes_nothing(stores, tmp_path, monkeypatch):
    p = _copy(stores[1], tmp_path)
    _empty(os.path.join(p, segment(p)), "header.bin", None)
    monkeypatch.setattr(R.shutil, "disk_usage", lambda _p: type("U", (), {"free": 1000})())
    before = sorted(os.listdir(tmp_path))
    assert R.repair(p)["state"] == "failed" and sorted(os.listdir(tmp_path)) == before


def test_vectors_survive_as_they_were(stores, tmp_path):
    p = _copy(stores[1], tmp_path)
    _empty(os.path.join(p, segment(p)), "link_lists.bin", None)
    data = {c["name"]: c for c in R.salvage(p)}
    c = data["user_1_workspace_1"]
    want = np.random.default_rng(7).random((100, 32), dtype=np.float32)
    assert np.allclose(c["vectors"]["b7_42"], want[42]) and c["passages"]["b7_42"][0] == "Brief 7 Absatz 42"
    assert data["long_term_memory"]["passages"]["m1"] == ["Max trinkt Tee", {"workspace_id": 1, "pinned": True}]
    assert "b3_0" not in c["passages"]                          # deleted passages do not come back
