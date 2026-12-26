"""The search index is rebuilt before passages are added when most of what it holds was deleted (index_adding.py)."""
import os
import random
import subprocess
import sys
import threading
import time

import numpy as np
import pytest

from app.core import chroma_store, collection_names, index_adding
from app.services import protected_collection

DIM = 24
NAME = "user_1_workspace_1"


def _vectors(n, seed):
    return np.random.default_rng(seed).random((n, DIM), dtype=np.float32).tolist()


def _service(store):
    from app.services import rag_service as rag_module
    svc = rag_module.RAGService.__new__(rag_module.RAGService)
    svc.chroma_client = chroma_store.open_chroma(store, maintained=True)
    svc._index_lock = threading.RLock()
    svc._moves_checked = None
    return svc


@pytest.fixture
def store(tmp_path, monkeypatch):
    from app.core.config import settings
    path = str(tmp_path / "chroma")
    os.makedirs(path)
    monkeypatch.setattr(settings, "CHROMA_PERSIST_DIRECTORY", path)
    for name in ("RELEASE_DELAY", "COMPACT_DELAY"):              # no timer in the middle of a test
        monkeypatch.setattr(chroma_store, name, 3600.0)
    yield path
    from chromadb.api.client import SharedSystemClient
    system = SharedSystemClient._identifier_to_system.pop(path, None)
    if system is not None:
        system.stop()
    chroma_store._dead.clear()
    chroma_store._replaced.clear()
    index_adding._not_again.clear()


@pytest.fixture
def service(store, monkeypatch):
    from app.services import llm_service, rag_service as rag_module
    monkeypatch.setattr(rag_module.protection, "vector_mode", lambda: "chroma")

    def never(*a, **k):
        raise AssertionError("a rebuild must not embed anything")
    monkeypatch.setattr(llm_service.llm_service, "generate_embeddings_batch", never)
    svc = _service(store)
    svc.rebuilt = []

    def compact(name, of=None, wait=None):
        done = svc.compact_collection(name, of, wait)
        if done:
            svc.rebuilt.append(name)
        return done
    monkeypatch.setattr(chroma_store, "_compactor", compact)
    return svc


def _add(coll, first, n, source="a", seed=None):
    coll.add(ids=[f"p{i}" for i in range(first, first + n)], embeddings=_vectors(n, first if seed is None else seed),
             documents=[f"text {i}" for i in range(first, first + n)],
             metadatas=[{"source": source, "page": i} for i in range(first, first + n)])


def _filled(service, live, dead, name=NAME):
    coll = service._open_or_create(name)
    _add(coll, 0, live + dead)
    if dead:
        coll.delete(ids=[f"p{i}" for i in range(live, live + dead)])
    return coll


def _names(service):
    return sorted(c.name for c in service.chroma_client.list_collections())


# --- when ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("live, dead, rebuilt", [(50, 49, False), (50, 50, False), (50, 51, True), (0, 100, True), (60, 0, False)])
def test_rebuilt_only_when_more_is_deleted_than_alive(service, live, dead, rebuilt):
    coll = _filled(service, live, dead)
    before = coll.inner.id
    _add(coll, 1000, 5)
    assert bool(service.rebuilt) is rebuilt and (coll.inner.id != before) is rebuilt
    assert coll.count() == live + 5 and _names(service) == [NAME]
    with chroma_store.WRITE_LOCK:
        assert index_adding.deleted_places(coll.inner) == (0 if rebuilt else dead)


def test_an_index_in_which_everything_is_linked_stays(service):
    coll = _filled(service, 3, 8)
    _add(coll, 1000, 5)                                          # 16 places in all
    assert not service.rebuilt
    _add(coll, 2000, 1)                                          # alive again: 8 to 8
    assert not service.rebuilt and coll.count() == 9
    coll = _filled(service, 3, 8, "user_1_workspace_2")
    _add(coll, 1000, 6)                                          # 17
    assert service.rebuilt == ["user_1_workspace_2"] and coll.count() == 9


def test_upsert_rebuilds_and_update_does_not(service):
    coll = _filled(service, 20, 60)
    coll.update(ids=["p1"], metadatas=[{"source": "changed"}])
    assert not service.rebuilt
    coll.upsert(ids=["p1", "new"], embeddings=_vectors(2, 5), documents=["one", "two"], metadatas=[{"source": "a"}] * 2)
    assert service.rebuilt == [NAME] and coll.count() == 21


@pytest.mark.parametrize("first, gone, again, gone_again", [(100, 70, 30, 10), (1300, 900, 0, 0), (1100, 100, 1200, 900),
                                                            (990, 500, 40, 35)])
def test_the_deleted_places_are_known_after_a_start(service, first, gone, again, gone_again):
    """Counted from the files (below and above the 1000 from which ChromaDB saves an index) as while running."""
    coll = service._open_or_create(NAME)
    coll.add(ids=["x"], embeddings=_vectors(1, 1), documents=["x"])
    with chroma_store.WRITE_LOCK:
        assert index_adding.deleted_places(coll.inner) == 0
    _add(coll, 0, first)
    coll.delete(ids=[f"p{i}" for i in range(gone)])
    if again:
        _add(coll, 5000, again)
        coll.delete(ids=[f"p{i}" for i in range(5000, 5000 + gone_again)])
    rebuilt = bool(service.rebuilt)
    with chroma_store.WRITE_LOCK:
        running = index_adding.deleted_places(coll.inner)
        chroma_store._dead.clear()
        assert index_adding.deleted_places(coll.inner) == running
    assert running == (gone_again if rebuilt else gone + gone_again)


# --- what stays the same -----------------------------------------------------------------------------------------------

def test_the_same_passages_are_found_before_and_after(service, store):
    coll = _filled(service, 300, 400)
    held = [service._open_or_create(NAME) for _ in range(2)]     # e.g. a search and the knowledge base
    raw = service.chroma_client.get_collection(NAME)
    queries = _vectors(40, 77)
    include = ["documents", "metadatas", "embeddings"]
    before, found = coll.get(include=include), coll.query(query_embeddings=queries, n_results=10)
    assert service.compact_collection(NAME, str(coll.inner.id))
    for c in (coll, *held, protected_collection.wrap(chroma_store.current(raw))):
        after = c.get(include=include)
        order, was = np.argsort(after["ids"]), np.argsort(before["ids"])
        for part in ("ids", "documents", "metadatas"):
            assert [after[part][i] for i in order] == [before[part][i] for i in was]
        assert np.array_equal(np.asarray(after["embeddings"])[order], np.asarray(before["embeddings"])[was])
        again = c.query(query_embeddings=queries, n_results=10)
        assert again["ids"] == found["ids"] and np.allclose(again["distances"], found["distances"])
        assert c.name == NAME
    _add(held[0], 1000, 5)
    assert coll.count() == held[1].count() == 305


def test_memories_are_rebuilt_too(service):
    from app.services import memory_service
    assert memory_service.ALSO_REBUILT is collection_names.ALSO_REBUILT and "long_term_memory" in collection_names.ALSO_REBUILT
    coll = _filled(service, 5, 40, "long_term_memory")
    _add(coll, 1000, 1)
    assert service.rebuilt == ["long_term_memory"] and coll.count() == 6


# --- what comes in between ---------------------------------------------------------------------------------------------

def test_a_full_disk_leaves_the_old_index_and_the_passages_are_added(service, monkeypatch):
    import chromadb.api.models.Collection as collection_module
    coll = _filled(service, 40, 60)
    original, tried = collection_module.Collection.add, []

    def full(self, *a, **k):
        if self.name.endswith("__newmodel"):
            tried.append(1)
            raise OSError(28, "No space left on device")
        return original(self, *a, **k)
    monkeypatch.setattr(collection_module.Collection, "add", full)
    _add(coll, 1000, 5)
    _add(coll, 2000, 5)
    assert len(tried) == 1                                       # not once more for every document
    assert coll.count() == 50 and _names(service) == [NAME]
    monkeypatch.setattr(collection_module.Collection, "add", original)
    index_adding._not_again.clear()
    coll.delete(ids=[f"p{i}" for i in range(20)])
    _add(coll, 3000, 5)
    assert service.rebuilt == [NAME] and coll.count() == 35


def test_an_incomplete_copy_never_takes_the_place(service, monkeypatch):
    import chromadb.api.models.Collection as collection_module
    coll = _filled(service, 40, 60)
    original = collection_module.Collection.add

    def loses_one(self, ids, embeddings, documents, metadatas):
        cut = -1 if self.name.endswith("__newmodel") else None
        return original(self, ids=ids[:cut], embeddings=embeddings[:cut], documents=documents[:cut], metadatas=metadatas[:cut])
    monkeypatch.setattr(collection_module.Collection, "add", loses_one)
    _add(coll, 1000, 5)
    assert not service.rebuilt and coll.count() == 45 and _names(service) == [NAME]


CUT = """
import os, sys, threading
sys.path[:0] = [{backend!r}, {tests!r}]
os.environ.setdefault("SECRET_KEY", "tests-" + "0" * 58)
from app.core.config import settings
settings.CHROMA_PERSIST_DIRECTORY = {store!r}
import chromadb.api.models.Collection as m
from app.core import chroma_store
import test_rebuild_before_adding as t
from app.services import rag_service as rag_module
rag_module.protection.vector_mode = lambda: "chroma"
svc = t._service({store!r})
chroma_store.set_compactor(svc.compact_collection)
t.collection_names.ALSO_REBUILT.add("long_term_memory")
coll = t._filled(svc, 40, 60, {name!r})
where = {where!r}
add, modify, delete = m.Collection.add, m.Collection.modify, type(svc.chroma_client).delete_collection
def cut_add(self, *a, **k):
    if self.name.endswith("__newmodel"):
        if where == "during the copy":
            k = {{key: value[:10] for key, value in k.items()}}
        add(self, *a, **k)
        os._exit(7)
    return add(self, *a, **k)
def cut_modify(self, name=None, **k):
    if where == "between the names" and self.name.endswith("__newmodel"):
        os._exit(7)
    modify(self, name=name, **k)
def cut_delete(self, name):
    if name.endswith("__oldmodel"):
        os._exit(7)
    return delete(self, name)
if where in ("during the copy", "after the copy"):
    m.Collection.add = cut_add
m.Collection.modify = cut_modify
if where == "before the old one goes":
    type(svc.chroma_client).delete_collection = cut_delete
t._add(coll, 1000, 5)
os._exit(0)
"""


@pytest.mark.parametrize("name", [NAME, "long_term_memory"])
@pytest.mark.parametrize("where", ["during the copy", "after the copy", "between the names", "before the old one goes"])
def test_the_engine_ends_in_the_middle(store, monkeypatch, where, name):
    """Power cut, or the app closed: the process ends at once, and the next start has every passage under its name."""
    here = os.path.dirname(os.path.abspath(__file__))
    code = CUT.format(backend=os.path.dirname(here), tests=here, store=store, where=where, name=name)
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300, cwd=os.path.dirname(here))
    assert done.returncode == 7, done.stderr[-2000:]
    from app.services import rag_service as rag_module
    monkeypatch.setattr(rag_module.protection, "vector_mode", lambda: "chroma")
    svc = _service(store)
    if name == "long_term_memory":                               # may be opened before the workspaces are
        collection_names.put_back(svc.chroma_client, name, name + rag_module.OLD_MODEL)
        assert svc.chroma_client.get_or_create_collection(name).count() == 40
    svc._finish_moves(svc.chroma_client)
    assert _names(svc) == [name]
    got = svc.chroma_client.get_collection(name).get(include=["documents"])
    assert dict(zip(got["ids"], got["documents"])) == {f"p{i}": f"text {i}" for i in range(40)}
    monkeypatch.setattr(chroma_store, "_compactor", svc.compact_collection)
    monkeypatch.setattr(collection_names, "ALSO_REBUILT", {"long_term_memory"})
    coll = protected_collection.wrap(svc.chroma_client.get_collection(name))
    _add(coll, 1000, 5)
    assert coll.count() == 45 and _names(svc) == [name]


def test_it_waits_for_a_backup_and_searches_do_not(service, store):
    from app.core.chroma_pause import paused
    coll = _filled(service, 40, 60)
    t = threading.Thread(target=_add, args=(coll, 1000, 5))
    with paused(store):                                          # the copy of the backup is made here
        t.start()
        time.sleep(0.5)
        assert t.is_alive() and not service.rebuilt and _names(service) == [NAME]
        other = protected_collection.wrap(service.chroma_client.get_collection(NAME))
        assert other.query(query_embeddings=_vectors(1, 3), n_results=3)["ids"][0] and other.count() == 40
    t.join(30)
    assert not t.is_alive() and service.rebuilt == [NAME] and coll.count() == 45


def test_searches_go_on_while_it_is_copied(service, monkeypatch):
    import chromadb.api.models.Collection as collection_module
    coll = _filled(service, 40, 60)
    original, copying, go_on = collection_module.Collection.add, threading.Event(), threading.Event()

    def slow(self, *a, **k):
        if self.name.endswith("__newmodel"):
            copying.set()
            assert go_on.wait(20)
        return original(self, *a, **k)
    monkeypatch.setattr(collection_module.Collection, "add", slow)
    t = threading.Thread(target=_add, args=(coll, 1000, 5))
    t.start()
    assert copying.wait(20)
    other = service._open_or_create(NAME)
    assert len(other.query(query_embeddings=_vectors(1, 3), n_results=10)["ids"][0]) == 10
    go_on.set()
    t.join(30)
    assert other.count() == 45


@pytest.mark.parametrize("read", ["get", "query", "count"])
def test_a_search_under_way_at_the_exchange_goes_on_in_the_new_index(service, monkeypatch, read):
    import chromadb.api.models.Collection as collection_module
    coll = _filled(service, 40, 60)
    under = "get" if read == "query" else read                   # so small an index is compared with every vector
    inner, original = coll.inner, getattr(collection_module.Collection, under)

    def late(self, *a, **k):                                     # the old collection goes just before it is read
        if self is inner and not service.rebuilt:
            t = threading.Thread(target=_add, args=(service._open_or_create(NAME), 1000, 5))
            t.start()
            t.join(30)
        return original(self, *a, **k)
    reader = protected_collection.wrap(inner)
    with chroma_store.WRITE_LOCK:
        index_adding.deleted_places(inner)
    monkeypatch.setattr(collection_module.Collection, under, late)
    if read == "count":
        assert reader.count() == 45
    elif read == "get":
        assert len(reader.get()["ids"]) == 45
    else:
        assert len(reader.query(query_embeddings=_vectors(1, 3), n_results=5)["ids"][0]) == 5
    assert service.rebuilt == [NAME]


def test_two_additions_at_once_make_one_rebuild(service):
    _filled(service, 100, 300)
    handles = [service._open_or_create(NAME) for _ in range(6)]
    threads = [threading.Thread(target=_add, args=(c, 1000 * (n + 1), 20)) for n, c in enumerate(handles)]
    [t.start() for t in threads]
    [t.join(60) for t in threads]
    assert service.rebuilt == [NAME] and _names(service) == [NAME]
    assert {c.count() for c in handles} == {100 + 6 * 20}


def test_not_while_protection_is_being_turned_on(service):
    from app.services import protection_migration
    coll = _filled(service, 40, 60)
    with protection_migration._RUN_LOCK:
        _add(coll, 1000, 5)
    assert not service.rebuilt and coll.count() == 45


def test_protected_text_is_copied_as_it_is_and_a_locked_app_changes_nothing(service, monkeypatch):
    from app.core.protection import ProtectionLocked
    protection = protected_collection.protection
    monkeypatch.setattr(protection, "seal_text", lambda text, context: "sealed " + text[::-1])
    coll = _filled(service, 40, 60)
    stored = dict(zip(*[coll.inner.get()[k] for k in ("ids", "documents")]))
    assert stored["p3"] == "sealed 3 txet"

    def locked(*a):
        raise ProtectionLocked()
    monkeypatch.setattr(protection, "open_text", locked)         # the copy needs no key
    with monkeypatch.context() as m:
        m.setattr(protection, "seal_text", locked)
        with pytest.raises(ProtectionLocked):
            _add(coll, 1000, 5)
    assert not service.rebuilt and coll.count() == 40
    _add(coll, 1000, 5)
    after = dict(zip(*[coll.inner.get()[k] for k in ("ids", "documents")]))
    assert service.rebuilt == [NAME] and {k: after[k] for k in stored} == stored and len(after) == 45


def test_a_name_that_belongs_to_another_collection_by_now_is_left_alone(service):
    coll = _filled(service, 40, 60)
    old = coll.inner
    collection_names.recreate(service.chroma_client, NAME)
    assert service.compact_collection(NAME, str(old.id)) is False


def test_documents_that_come_and_go(service):
    """What is found stays right through many rounds, and the index does not fill up with deleted places."""
    coll, rnd, there = service._open_or_create(NAME), random.Random(4), {}
    for r in range(40):
        n = rnd.randint(5, 60)
        _add(coll, r * 100, n, source=f"d{r}")
        there[f"d{r}"] = n
        while len(there) > 3:
            gone = rnd.choice(sorted(there))
            coll.delete(where={"source": gone})
            del there[gone]
        assert coll.count() == sum(there.values())
    assert 3 < len(service.rebuilt) < 30 and _names(service) == [NAME]


# --- what a rebuild may leave behind -------------------------------------------------------------------------------------

def test_a_restored_backup_with_the_index_of_before_the_rebuild(service, store, tmp_path):
    """The backup holds the collection under the id it had before; nothing may point that id to the closed store."""
    import shutil
    from app.services import backup_service
    coll = _filled(service, 40, 60)
    backup_service.close_vector_stores(str(tmp_path))
    shutil.copytree(store, tmp_path / "backup")
    service.chroma_client, service._moves_checked = chroma_store.open_chroma(store, maintained=True), None
    coll = service._open_or_create(NAME)
    _add(coll, 1000, 5)
    assert service.rebuilt == [NAME]
    service.chroma_client = None
    backup_service.close_vector_stores(str(tmp_path))
    shutil.rmtree(store)
    shutil.copytree(tmp_path / "backup", store)
    service.chroma_client = chroma_store.open_chroma(store, maintained=True)
    coll = service._open_or_create(NAME)
    assert coll.count() == 40 and len(coll.query(query_embeddings=_vectors(1, 3), n_results=5)["ids"][0]) == 5
    _add(coll, 2000, 5)
    assert coll.count() == 45


def _renames_fail(monkeypatch, fails):
    import chromadb.api.models.Collection as collection_module
    original = collection_module.Collection.modify

    def modify(self, name=None, **k):
        if fails(self.name, name):
            raise OSError(28, "No space left on device")
        return original(self, name=name, **k)
    monkeypatch.setattr(collection_module.Collection, "modify", modify)
    return lambda: monkeypatch.setattr(collection_module.Collection, "modify", original)


@pytest.mark.parametrize("name", [NAME, "long_term_memory"])
def test_the_second_name_cannot_be_written(service, monkeypatch, name):
    coll = _filled(service, 40, 60, name)
    _renames_fail(monkeypatch, lambda old, new: old.endswith("__newmodel"))
    _add(coll, 1000, 5)
    assert not service.rebuilt and _names(service) == [name]
    assert coll.count() == service._open_or_create(name).count() == 45


def test_neither_name_can_be_written_and_the_workspace_never_opens_empty(service, monkeypatch):
    coll = _filled(service, 40, 60)
    again = _renames_fail(monkeypatch, lambda old, new: not new.endswith("__oldmodel"))
    _add(coll, 1000, 5)
    assert coll.count() == 45 and _names(service) == [NAME + "__oldmodel"]
    with pytest.raises(OSError):
        service._open_or_create(NAME)
    assert _names(service) == [NAME + "__oldmodel"]
    again()
    assert service._open_or_create(NAME).count() == 45 and _names(service) == [NAME]


def test_an_addition_does_not_wait_for_a_long_write_of_the_index(service, monkeypatch):
    """"Re-index" embeds a whole workspace with the lock held; a memory is added meanwhile."""
    monkeypatch.setattr(index_adding, "LOCK_WAIT", 0.3)
    coll, held, go_on = _filled(service, 40, 60, "long_term_memory"), threading.Event(), threading.Event()

    def reindex():
        with service._index_lock:
            held.set()
            go_on.wait(60)
    threads = [threading.Thread(target=reindex), threading.Thread(target=_add, args=(coll, 1000, 5))]
    threads[0].start()
    assert held.wait(10)
    threads[1].start()
    threads[1].join(10)
    waited = threads[1].is_alive()
    go_on.set()
    [t.join(60) for t in threads]
    assert not waited and not service.rebuilt and coll.count() == 45
    index_adding._not_again.clear()
    _add(coll, 2000, 5)
    assert service.rebuilt == ["long_term_memory"] and coll.count() == 50


def _leftover(service, name, deleted):
    """Both names were given and the old collection is still there; then passages were deleted."""
    coll = service.chroma_client.create_collection(name + "__newmodel", metadata=collection_names.marked(None))
    coll.modify(name=name)
    _add(coll, 0, 40)
    old = service.chroma_client.create_collection(name + "__oldmodel")
    _add(old, 0, 40)
    if deleted:
        coll.delete(ids=[f"p{i}" for i in range(deleted)])


@pytest.mark.parametrize("deleted", [0, 30, 40])
def test_what_was_deleted_after_an_exchange_goes_at_the_next_start(service, deleted):
    _leftover(service, NAME, deleted)
    _leftover(service, "long_term_memory", deleted)
    service._moves_checked = None
    assert service._open_or_create(NAME).count() == 40 - deleted
    assert _names(service) == ["long_term_memory", NAME]


@pytest.mark.parametrize("deleted", [0, 30, 40])
def test_memories_opened_before_any_workspace_leave_nothing_behind(service, deleted, monkeypatch):
    from app.services.memory_service import MemoryService
    _leftover(service, "long_term_memory", deleted)
    memory = MemoryService.__new__(MemoryService)
    memory.chroma_client, memory._memory_collection = service.chroma_client, None
    assert memory.memory_collection.count() == 40 - deleted and _names(service) == ["long_term_memory"]


def test_a_leftover_goes_before_the_next_rebuild(service):
    _leftover(service, NAME, 30)
    coll = service.chroma_client.get_collection(NAME)
    _add(protected_collection.wrap(coll), 1000, 5)
    assert service.rebuilt == [NAME] and _names(service) == [NAME] and service._open_or_create(NAME).count() == 15


def test_the_mark_stays_with_the_collection(service, store, tmp_path, monkeypatch):
    """Renamed, opened again, protected, rebuilt once more, repaired, and moved into the encrypted index and back."""
    from app.core import crypto, index_repair
    from app.services import secure_index as si
    mark = {"starkllm:whole": 1}
    coll = _filled(service, 40, 60)
    _add(coll, 1000, 5)
    assert coll.metadata == service.chroma_client.get_collection(NAME).metadata == mark
    assert service.compact_collection(NAME) and service._open_or_create(NAME).metadata == mark
    secure = si.SecureClient(si.SecureStore(str(tmp_path / "s" / "i.db"), state=type("S", (), {"key": crypto.new_key()})()))
    moved = secure.create_collection(NAME + "__newmodel", metadata=coll.metadata)
    _add(moved, 0, 3)
    moved.modify(name=NAME)
    assert secure.get_collection(NAME).metadata == mark and moved.query(query_embeddings=_vectors(1, 3), n_results=2)["ids"][0]
    secure.store.close()
    assert [c["metadata"] for c in index_repair.salvage(store)] == [mark]


def _of_an_older_version(service, name=NAME, live=1, old=40):
    """Up to 2.8.4: the second name could not be written, and opening made a new collection under the free name."""
    _filled(service, old, 0, name).inner.modify(name=name + "__oldmodel")
    coll = protected_collection.wrap(service.chroma_client.create_collection(name))
    if live:
        _add(coll, 5000, live)
    service._moves_checked = None
    return coll


def test_the_complete_index_of_an_older_version_stays(service):
    _of_an_older_version(service)
    both, count = [NAME, NAME + "__oldmodel"], lambda: service.chroma_client.get_collection(NAME + "__oldmodel").count()
    coll = service._open_or_create(NAME)                         # start and opening
    assert coll.count() == 1 and _names(service) == both and count() == 40
    _add(coll, 1000, 10)
    coll.delete(ids=[f"p{i}" for i in range(1000, 1010)])
    _add(coll, 2000, 8)                                          # would be rebuilt: 1 alive, 10 deleted
    assert not service.rebuilt and coll.count() == 9 and _names(service) == both and count() == 40
    assert service.compact_collection(NAME) is False and _names(service) == both
    service.delete_collection(NAME)
    assert _names(service) == []


def test_the_note_of_a_deleted_workspace_takes_both(service, store):
    from app.core import index_deletions
    _of_an_older_version(service)
    index_deletions.note(store, NAME)
    assert service._open_or_create(NAME).count() == 0 and _names(service) == [NAME]


def test_an_exchange_of_an_older_version_that_was_complete_is_finished(service):
    _of_an_older_version(service, live=40)
    assert service._open_or_create(NAME).count() == 40 and _names(service) == [NAME]


def test_older_versions_never_exchanged_the_memories(service):
    _of_an_older_version(service, "long_term_memory", live=0)
    service._open_or_create(NAME)
    assert _names(service) == ["long_term_memory", NAME]
    assert service.chroma_client.get_collection("long_term_memory").count() == 0


def test_the_old_index_cannot_be_removed_after_the_exchange(service, monkeypatch):
    coll, delete = _filled(service, 40, 60), service.chroma_client.delete_collection

    def busy(name):
        if name.endswith("__oldmodel"):
            raise RuntimeError("database is locked")
        return delete(name)
    monkeypatch.setattr(service.chroma_client, "delete_collection", busy)
    _add(coll, 1000, 5)
    assert service.rebuilt == [NAME] and coll.count() == 45 and len(_names(service)) == 2
    with pytest.raises(RuntimeError):                            # else the next start would give it the free name
        service.delete_collection(NAME)
    assert coll.count() == 45
    monkeypatch.setattr(service.chroma_client, "delete_collection", delete)
    service.delete_collection(NAME)
    assert _names(service) == []


def test_a_workspace_deleted_right_after_a_cut_off_exchange_stays_deleted(service):
    coll = _filled(service, 40, 0)
    coll.inner.modify(name=NAME + "__oldmodel")                  # cut off between the two names
    service._moves_checked = None
    service.delete_collection(NAME)
    assert _names(service) == []


def test_protection_waits_for_a_rebuild(monkeypatch):
    from app.services import protection_migration as migration
    monkeypatch.setattr(migration, "RUN_WAIT", 5.0)
    migration._RUN_LOCK.acquire()
    timer = threading.Timer(0.3, migration._RUN_LOCK.release)
    timer.start()
    assert migration.busy() is False
    timer.join()
    monkeypatch.setattr(migration, "RUN_WAIT", 0.1)
    with migration._RUN_LOCK:
        assert migration.busy() is True


def test_the_index_of_earlier_chats_is_rebuilt_too(service, monkeypatch):
    """The pieces of earlier chats (chat_recall) come and go with the chats: added, replaced, deleted. That collection
    came after this step and wrote to ChromaDB directly, so a mostly deleted one was added to without a rebuild."""
    from app.services import chat_recall, memory_service
    monkeypatch.setattr(memory_service.memory_service, "chroma_client", service.chroma_client)
    monkeypatch.setattr(chat_recall, "_test_collection", None)
    assert "chat_recall" in collection_names.ALSO_REBUILT
    coll = chat_recall._collection()
    meta = [{"kind": "message", "chat_id": 1, "message_id": i, "workspace_id": 1, "user_id": 1} for i in range(45)]
    coll.upsert(ids=[f"m{i}-0" for i in range(45)], embeddings=_vectors(45, 1), metadatas=meta)
    coll.delete(ids=[f"m{i}-0" for i in range(5, 45)])          # the chat was deleted
    chat_recall._collection().upsert(ids=["m99-0"], embeddings=_vectors(1, 2), metadatas=[{**meta[0], "message_id": 99}])
    assert service.rebuilt == ["chat_recall"]
    again = chat_recall._collection()
    assert again.count() == 6 and again.metadata.get("hnsw:space") == "cosine"
    assert sorted(again.get(include=[])["ids"]) == sorted([f"m{i}-0" for i in range(5)] + ["m99-0"])
