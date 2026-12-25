"""Deleted workspaces and deleted documents free what ChromaDB keeps of them (app.core.chroma_store, "What deleted
collections and deleted passages leave behind"): the open index files and memory of deleted collections, their folders,
and the places of deleted passages in a live index. The start sweep never touches the folder of a live collection."""
import gc
import os
import pathlib
import platform
import random
import sqlite3
import threading
import time
import uuid

import pytest

from app.core import chroma_store

DIM = 384


def _vectors(n, seed=None):
    rnd = random.Random(seed)
    return [[rnd.random() for _ in range(DIM)] for _ in range(n)]


def _open_files(folder):
    """Files of `folder` this process has open (Linux)."""
    real = os.path.realpath(folder)
    n = 0
    for fd in os.listdir("/proc/self/fd"):
        try:
            if os.readlink(f"/proc/self/fd/{fd}").startswith(real + os.sep):
                n += 1
        except OSError:
            pass
    return n


def _rss_mb():
    with open("/proc/self/statm") as f:
        return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") >> 20


def _segment_folders(path):
    return {e.name for e in os.scandir(path) if e.is_dir() and len(e.name) == 36}


def _vector_segments(path):
    con = sqlite3.connect(pathlib.Path(path, "chroma.sqlite3").absolute().as_uri() + "?mode=ro", uri=True)
    try:
        return {s for (s,) in con.execute("SELECT id FROM segments WHERE scope = 'VECTOR'")}
    finally:
        con.close()


def _close(path):
    from chromadb.api.shared_system_client import SharedSystemClient
    real = os.path.realpath(path)
    for ident, system in list(SharedSystemClient._identifier_to_system.items()):
        if ident and os.path.realpath(ident) == real:
            system.stop()
            SharedSystemClient._identifier_to_system.pop(ident, None)
            SharedSystemClient._identifier_to_refcount.pop(ident, None)
    gc.collect()


@pytest.fixture
def store(tmp_path):
    path = str(tmp_path / "chroma")
    yield path
    _close(path)
    chroma_store._maintained.discard(os.path.realpath(path))


def test_deleted_workspaces_close_their_files_and_leave_no_folders(store, monkeypatch):
    monkeypatch.setattr(chroma_store, "RELEASE_DELAY", 3600.0)    # released by the test, not by a timer
    client = chroma_store.open_chroma(store, maintained=True)
    live = client.create_collection("user_1_workspace_1")
    live.add(ids=["keep"], embeddings=_vectors(1, 1), documents=["stays"])
    linux = platform.system() == "Linux"
    before = (_open_files(store), _rss_mb()) if linux else None
    for i in range(40):                                # a workspace with a document, a question, then deleted
        ws = client.create_collection(f"user_1_workspace_{i + 2}")
        ws.add(ids=[f"c{j}" for j in range(50)], embeddings=_vectors(50, i), documents=["text"] * 50)
        ws.query(query_embeddings=_vectors(1, 99), n_results=3)
        client.delete_collection(f"user_1_workspace_{i + 2}")
    leaked = (_open_files(store), _rss_mb()) if linux else None
    assert len(_segment_folders(store)) >= 40          # what ChromaDB 1.5 leaves while it runs

    report = chroma_store.release_now(store)

    assert report["removed"] == 40
    assert _segment_folders(store) <= _vector_segments(store)       # no folder without its segment
    if linux:
        after = (_open_files(store), _rss_mb())
        print(f"\nopen index files {before[0]} -> {leaked[0]} after 40 deletions -> {after[0]} after the release; "
              f"RSS {before[1]} -> {leaked[1]} -> {after[1]} MB")
        assert leaked[0] >= 40 * 4
        assert after[0] <= before[0] + 2
    # the collection object from before still works, and so does the store
    assert live.get(include=["documents"])["documents"] == ["stays"]
    assert live.query(query_embeddings=_vectors(1, 1), n_results=1)["ids"] == [["keep"]]
    live.add(ids=["more"], embeddings=_vectors(1, 2), documents=["new"])
    assert client.get_collection("user_1_workspace_1").count() == 2
    if linux:
        assert _open_files(store) <= before[0] + 4


def test_after_a_release_nothing_holds_the_folders_of_deleted_collections(store, monkeypatch):
    # Windows refuses to delete a file that is open (PermissionError): that is why ChromaDB's folders stayed there.
    # Here the release leaves the folders to the test, which must then be able to delete them itself.
    import shutil
    monkeypatch.setattr(chroma_store, "RELEASE_DELAY", 3600.0)
    client = chroma_store.open_chroma(store, maintained=True)
    live = client.create_collection("user_1_workspace_1")
    live.add(ids=["keep"], embeddings=_vectors(1, 1), documents=["stays"])
    for i in range(10):
        ws = client.create_collection(f"user_1_workspace_{i + 2}")
        ws.add(ids=[f"c{j}" for j in range(20)], embeddings=_vectors(20, i), documents=["t"] * 20)
        ws.query(query_embeddings=_vectors(1, 9), n_results=2)
        client.delete_collection(f"user_1_workspace_{i + 2}")
    orphans = sorted(_segment_folders(store) - _vector_segments(store))
    assert len(orphans) == 10
    held = None
    try:
        shutil.rmtree(os.path.join(store, orphans[0]))
    except PermissionError as e:
        held = e
    print(f"\n{platform.system()}: while the engine runs, deleting a deleted collection's folder "
          + (f"fails ({held})" if held else "works"))
    if platform.system() == "Windows":
        assert held is not None                        # the files are open: the reason for this change
    monkeypatch.setattr(chroma_store, "remove_orphan_folders", lambda *a, **k: (0, 0))
    assert chroma_store.release_now(store) is not None
    for name in orphans:
        folder = os.path.join(store, name)
        if os.path.isdir(folder):
            shutil.rmtree(folder)                      # no PermissionError: nothing holds them any more
    assert not (_segment_folders(store) - _vector_segments(store))
    assert live.get(include=["documents"])["documents"] == ["stays"]


def test_a_deletion_releases_the_engine_by_itself(store, monkeypatch):
    monkeypatch.setattr(chroma_store, "RELEASE_DELAY", 0.2)
    client = chroma_store.open_chroma(store, maintained=True)
    for i in range(5):
        ws = client.create_collection(f"user_1_workspace_{i}")
        ws.add(ids=["a"], embeddings=_vectors(1, i), documents=["t"])
        client.delete_collection(f"user_1_workspace_{i}")
    end = time.monotonic() + 20
    while _segment_folders(store) and time.monotonic() < end:
        time.sleep(0.2)
    assert not _segment_folders(store)
    if platform.system() == "Linux":
        assert _open_files(store) <= 3                 # chroma.sqlite3 and its journal files only


def test_calls_wait_for_a_release_and_go_on_after_it(store):
    client = chroma_store.open_chroma(store, maintained=True)
    coll = client.create_collection("user_1_workspace_1")
    coll.add(ids=[f"c{j}" for j in range(200)], embeddings=_vectors(200, 3), documents=["t"] * 200)
    errors, done = [], threading.Event()

    def ask():
        while not done.is_set():
            try:
                assert coll.count() == 200
                assert len(coll.query(query_embeddings=_vectors(1, 5), n_results=5)["ids"][0]) == 5
            except Exception as e:                     # pragma: no cover - shown by the assert below
                errors.append(e)
                return

    threads = [threading.Thread(target=ask) for _ in range(4)]
    for t in threads:
        t.start()
    try:
        for i in range(10):
            client.create_collection(f"gone_{i}").add(ids=["a"], embeddings=_vectors(1, i), documents=["t"])
            client.delete_collection(f"gone_{i}")
            assert chroma_store.release_now(store) is not None
    finally:
        done.set()
        for t in threads:
            t.join()
    assert not errors, errors[:1]


@pytest.fixture
def service(store, monkeypatch):
    """A RAGService on its own store, rebuilding through chroma_store as the engine does."""
    from app.core.config import settings
    from app.services import rag_service as rag_module
    monkeypatch.setattr(settings, "CHROMA_PERSIST_DIRECTORY", store)
    monkeypatch.setattr(rag_module.protection, "vector_mode", lambda: "chroma")
    svc = rag_module.RAGService.__new__(rag_module.RAGService)
    svc.chroma_client = chroma_store.open_chroma(store, maintained=True)
    svc._index_lock = threading.RLock()
    svc._moves_checked = None
    monkeypatch.setattr(chroma_store, "_compactor", svc.compact_collection)
    monkeypatch.setattr(chroma_store, "COMPACT_DELAY", 3600.0)    # released by the test, not by a timer
    return svc


def _index_file_sizes(path):
    return [os.path.getsize(os.path.join(path, s, "data_level0.bin")) for s in _segment_folders(path)
            if os.path.exists(os.path.join(path, s, "data_level0.bin"))]


def test_deleted_passages_do_not_make_the_index_file_grow(service, store, monkeypatch):
    from app.services.protected_collection import wrap
    monkeypatch.setattr(chroma_store, "RELEASE_DELAY", 3600.0)
    coll = service._open_or_create("user_1_workspace_1")   # get_or_create_collection without the household lookup
    coll.add(ids=["keep"], embeddings=_vectors(1, 1), documents=["the one that stays"], metadatas=[{"source": "a"}])

    def churn(rounds, release_every=None):
        biggest = 0
        for r in range(rounds):                        # a document added and deleted again
            ids = [f"d{r}_{j}" for j in range(100)]
            coll.add(ids=ids, embeddings=_vectors(100, r), documents=["t"] * 100, metadatas=[{"source": "b"}] * 100)
            coll.delete(where={"source": "b"})
            if release_every and r % release_every == release_every - 1:
                chroma_store.release_now(store)        # what the timer after a deletion does
                chroma_store.release_now(store)        # and the one after the rebuild deleted the old collection
            biggest = max(biggest, *_index_file_sizes(store))
        return biggest

    for r in range(60):                                # 6000 places, then all but one deleted, and no release yet
        coll.add(ids=[f"first{r}_{j}" for j in range(100)], embeddings=_vectors(100, r), documents=["t"] * 100,
                 metadatas=[{"source": "b"}] * 100)
    coll.delete(where={"source": "b"})
    grown = max(_index_file_sizes(store))
    chroma_store.release_now(store)
    chroma_store.release_now(store)
    rebuilt = max(_index_file_sizes(store))
    # going on, with the releases the engine makes and the rebuilds before adding (test_rebuild_before_adding.py)
    biggest = churn(120, release_every=20)
    chroma_store.release_now(store)
    chroma_store.release_now(store)
    final = max(_index_file_sizes(store))
    print(f"\ndata_level0.bin: {grown / 2**20:.1f} MB after 6000 added and deleted passages, {rebuilt / 2**20:.2f} MB "
          f"after the rebuild; then at most {biggest / 2**20:.1f} MB over 12000 more, {final / 2**20:.2f} MB at the end")
    assert grown > 8 * 2**20                           # the leak is there without a rebuild ...
    assert rebuilt < chroma_store.COMPACT_FLOOR
    assert biggest < 6 * 2**20                         # ... and bounded with it
    assert final < chroma_store.COMPACT_FLOOR
    assert _segment_folders(store) <= _vector_segments(store)
    # the object held all the time follows the rebuilt collection; nothing was lost
    assert coll.count() == 1
    assert coll.get(include=["documents"])["documents"] == ["the one that stays"]
    assert coll.query(query_embeddings=_vectors(1, 1), n_results=1)["ids"] == [["keep"]]
    coll.add(ids=["later"], embeddings=_vectors(1, 7), documents=["later"], metadatas=[{"source": "c"}])
    assert service._open_or_create("user_1_workspace_1").count() == 2
    assert [c.name for c in service.chroma_client.list_collections()] == ["user_1_workspace_1"]
    assert wrap(coll) is coll


def test_a_mostly_live_index_is_not_rebuilt(service, store):
    coll = service._open_or_create("user_1_workspace_1")
    coll.add(ids=[f"k{j}" for j in range(1500)], embeddings=_vectors(1500, 1), documents=["t"] * 1500)
    coll.delete(ids=[f"k{j}" for j in range(300)])
    first = coll.inner.id
    report = chroma_store.release_now(store)
    assert report["too_big"] == []
    assert coll.inner.id == first and coll.count() == 1200


def _make_store(path, persisted=1200):
    """A store with live collections (one with a saved index), deleted ones, and the engine closed."""
    client = chroma_store.open_chroma(path, maintained=False)
    big = client.create_collection("user_1_workspace_1")
    for i in range(0, persisted, 400):                 # above sync_threshold: the index is saved to disk
        big.add(ids=[f"b{i + j}" for j in range(400)], embeddings=_vectors(400, i), documents=["t"] * 400)
    small = client.create_collection("user_1_workspace_2")
    small.add(ids=["s"], embeddings=_vectors(1, 5), documents=["small"])
    client.create_collection("long_term_memory").add(ids=["m"], embeddings=_vectors(1, 6), documents=["memory"])
    client.create_collection("empty")
    for i in range(6):
        client.create_collection(f"gone_{i}").add(ids=["g"], embeddings=_vectors(1, i), documents=["g"])
        client.delete_collection(f"gone_{i}")
    _close(path)


def test_the_start_sweep_never_deletes_a_live_segment(tmp_path):
    path = str(tmp_path / "chroma")
    _make_store(path)
    live = _vector_segments(path)
    files_before = {s: sorted(os.listdir(os.path.join(path, s))) for s in live if os.path.isdir(os.path.join(path, s))}
    assert any("index_metadata.pickle" in f for f in files_before.values())       # a saved index is among them
    # things that are not ours to delete
    stranger = os.path.join(path, str(uuid.uuid4()))
    os.makedirs(stranger)
    pathlib.Path(stranger, "notes.txt").write_text("mine")
    upper = os.path.join(path, str(uuid.uuid4()).upper())
    os.makedirs(upper)
    pathlib.Path(upper, "header.bin").write_bytes(b"x")
    other = tmp_path / "elsewhere"
    other.mkdir()
    pathlib.Path(other, "header.bin").write_bytes(b"x")
    link = os.path.join(path, str(uuid.uuid4()))
    try:
        os.symlink(other, link, target_is_directory=True)
    except (OSError, NotImplementedError):
        link = None

    said = []
    report = chroma_store.sweep_at_start(path, say=lambda text, **_: said.append(text))

    assert report["removed"] == 6
    assert any("removed 6 folders" in s for s in said)
    for s, names in files_before.items():
        assert sorted(os.listdir(os.path.join(path, s))) == names
    assert os.path.exists(os.path.join(stranger, "notes.txt"))
    assert os.path.exists(os.path.join(upper, "header.bin"))
    assert os.path.exists(other / "header.bin")
    if link:
        assert os.path.islink(link)
    ours = {os.path.basename(f) for f in (stranger, upper, link) if f}
    assert _segment_folders(path) - ours <= live
    # everything still there and searchable
    client = chroma_store.open_chroma(path, maintained=False)
    try:
        big = client.get_collection("user_1_workspace_1")
        assert big.count() == 1200
        assert big.query(query_embeddings=_vectors(1, 0), n_results=1)["ids"] == [["b0"]]
        assert client.get_collection("user_1_workspace_2").get(include=["documents"])["documents"] == ["small"]
        assert client.get_collection("long_term_memory").count() == 1
    finally:
        _close(path)


def test_the_start_sweep_leaves_a_store_it_does_not_understand(tmp_path):
    path = tmp_path / "chroma"
    path.mkdir()
    folder = path / str(uuid.uuid4())
    folder.mkdir()
    (folder / "header.bin").write_bytes(b"x")
    con = sqlite3.connect(path / "chroma.sqlite3")
    con.execute("CREATE TABLE collections (id TEXT, name TEXT)")
    con.execute("INSERT INTO collections VALUES ('c', 'x')")        # a collection, but no segments table
    con.commit()
    con.close()
    report = chroma_store.sweep_at_start(str(path), say=lambda *a, **k: None)
    assert report["removed"] == 0 and (folder / "header.bin").exists()


def test_the_start_sweep_lets_chromadb_trim_its_log(tmp_path):
    path = str(tmp_path / "chroma")
    _make_store(path, persisted=0)
    con = sqlite3.connect(os.path.join(path, "chroma.sqlite3"))
    (text,) = con.execute("SELECT config_json_str FROM embeddings_queue_config").fetchone()
    con.execute("UPDATE embeddings_queue_config SET config_json_str = ?",
                (text.replace("true", "false"),))           # as in a store made by an old ChromaDB
    con.commit()
    con.close()
    report = chroma_store.sweep_at_start(path, say=lambda *a, **k: None)
    assert report["purge"] is True
    con = sqlite3.connect(os.path.join(path, "chroma.sqlite3"))
    (text,) = con.execute("SELECT config_json_str FROM embeddings_queue_config").fetchone()
    con.close()
    assert '"automatically_purge": true' in text
    client = chroma_store.open_chroma(path, maintained=False)
    try:
        assert client.get_collection("user_1_workspace_2").count() == 1
    finally:
        _close(path)


def test_a_long_call_does_not_hold_searches_up(store):
    # the gate closes only for a moment: a call that runs long makes the release give up and come back later
    client = chroma_store.open_chroma(store, maintained=True)
    coll = client.create_collection("user_1_workspace_1")
    coll.add(ids=["a"], embeddings=_vectors(1, 1), documents=["t"])
    gate = client._server._stark_gate
    started, finish = threading.Event(), threading.Event()

    def long_call():
        with gate.call():
            started.set()
            finish.wait(10)

    t = threading.Thread(target=long_call)
    t.start()
    started.wait(5)
    try:
        begin = time.monotonic()
        assert chroma_store.release_now(store) is None
        assert time.monotonic() - begin < chroma_store.GATE_WAIT + 1
        assert coll.count() == 1                       # searches go on at once
    finally:
        finish.set()
        t.join()
    assert chroma_store.release_now(store) is not None
    with chroma_store._engines_lock:
        assert sum(1 for _p, ref in chroma_store._engines if ref() is client._server) == 1


def test_a_noted_deletion_waits_for_a_rebuild(service, store, monkeypatch):
    # a deletion noted for later (index_deletions) that runs while a collection is copied must not land on the old
    # collection: the copy would bring the deleted passages back
    import chromadb.api.models.Collection as collection_module
    from app.core import index_deletions
    name = "user_1_workspace_1"
    coll = service._open_or_create(name)
    coll.add(ids=["keep"], embeddings=_vectors(1, 1), documents=["stays"], metadatas=[{"source": "a"}])
    coll.add(ids=["drop1", "drop2"], embeddings=_vectors(2, 2), documents=["x", "y"], metadatas=[{"source": "x"}] * 2)
    for r in range(40):                                # mostly deleted places: worth a rebuild
        ids = [f"d{r}_{j}" for j in range(100)]
        coll.add(ids=ids, embeddings=_vectors(100, r), documents=["t"] * 100, metadatas=[{"source": "b"}] * 100)
        coll.delete(where={"source": "b"})
    original_add = collection_module.Collection.add
    raced = []

    def add(self, *args, **kwargs):
        if self.name.endswith("__newmodel") and not raced:
            t = threading.Thread(target=index_deletions._delete, args=(
                store, service.chroma_client, {"collection": name, "field": "source", "values": ["x"]}))
            t.start()
            t.join(1.0)
            raced.append(t)
        return original_add(self, *args, **kwargs)

    monkeypatch.setattr(collection_module.Collection, "add", add)
    assert service.compact_collection(name) is True
    raced[0].join(10)
    monkeypatch.setattr(collection_module.Collection, "add", original_add)
    now = service.chroma_client.get_collection(name)
    assert sorted(now.get(include=[])["ids"]) == ["keep"]
