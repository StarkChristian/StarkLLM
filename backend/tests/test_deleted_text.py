"""After a document, a workspace or a knowledge base folder is deleted, its text is in no file of the search index."""
import os
import sqlite3
import threading
import time
import uuid

import pytest

from app.core import chroma_store
from app.core.chroma_store import open_chroma
from app.core.config import settings
from app.core.protection import protection
from app.db import models
from app.services.protected_collection import wrap
from app.services.rag_service import rag_service


def vectors(n, dim=8):
    return [[float(i % 13) + 1, float(i % 7)] + [0.5] * (dim - 2) for i in range(n)]


def fill(col, mark, n=40, **meta):
    col.add(ids=[f"{mark}-{i}" for i in range(n)], documents=[f"Letter {mark} passage {i}. " + "Some more words. " * 20 for i in range(n)],
            metadatas=[{"source": f"/up/{mark}.txt", "chunk": i, **meta} for i in range(n)], embeddings=vectors(n))


def traces(folder, mark):
    """Files that contain the mark, in any case (the full-text index writes small letters)."""
    found = []
    for base, _dirs, files in os.walk(folder):
        for f in files:
            with open(os.path.join(base, f), "rb") as fh:
                raw = fh.read().lower()
            if mark.lower().encode() in raw:
                found.append(f)
    return found


def in_fulltext_index(folder, mark):
    """Whether the words are still in the full-text index, also as deleted entries that were not merged away."""
    con = sqlite3.connect(os.path.join(folder, "chroma.sqlite3"))
    try:
        con.execute("CREATE VIRTUAL TABLE temp.words USING fts5vocab('main', 'embedding_fulltext_search', 'row')")
        tri = {mark.lower()[i:i + 3] for i in range(len(mark) - 2)}
        return tri & {t for (t,) in con.execute("SELECT term FROM temp.words")}
    finally:
        con.close()


@pytest.fixture()
def store(tmp_path, monkeypatch):
    folder = str(tmp_path / "chroma")
    monkeypatch.setattr(settings, "CHROMA_PERSIST_DIRECTORY", folder)
    client = open_chroma(folder)
    monkeypatch.setattr(rag_service, "chroma_client", client)
    monkeypatch.setattr(protection, "vector_mode", lambda: "chroma")
    asked = []
    monkeypatch.setattr(chroma_store, "clean_soon", lambda path, delay=None: asked.append(path))
    yield type("Store", (), {"dir": folder, "client": client, "asked": asked})


def clean(store):
    assert store.asked, "the delete asked for a clean-up"
    assert chroma_store.clean_now(store.dir) is True


# letters that stand in no other text of these tests
DOC, OTHER, SPACE, FOLDER = "QZXVKJ", "WYQJXK", "XQWZJV", "KVXZQY"


@pytest.mark.parametrize("n", [40, 1300], ids=["small", "saved index"])
def test_a_deleted_document(store, n):
    col = wrap(store.client.get_or_create_collection("user_1_workspace_1"))
    fill(col, DOC, n)
    fill(col, OTHER, 60)
    col.delete(where={"source": f"/up/{DOC}.txt"})
    assert traces(store.dir, f"letter {DOC}")                        # ChromaDB leaves it there
    clean(store)
    assert traces(store.dir, f"letter {DOC}") == [] and not in_fulltext_index(store.dir, DOC)
    # the rest is complete and searchable, now and in a new process
    got = col.get(include=["documents"])
    assert col.count() == 60 and all(OTHER in d for d in got["documents"])
    assert set(col.query(query_embeddings=[vectors(4)[3]], n_results=60)["ids"][0]) == set(got["ids"])
    assert col.get(where_document={"$contains": OTHER}, limit=1)["ids"]
    for more in (1, 2):                                               # nothing written after a clean-up is lost
        fill(col, f"added-{more}", 5)
        assert col.count() == 60 + 5 * more
        clean(store)
    assert reopened(store)["user_1_workspace_1"] == (70, 70, True)


def test_what_is_written_after_the_newest_document_was_deleted(store):
    """The log's numbers: the rows of the newest document go, and the next ones must not get their numbers."""
    a, b = (wrap(store.client.get_or_create_collection(f"user_1_workspace_{i}")) for i in (1, 2))
    fill(a, OTHER, 20)
    fill(b, OTHER, 20)
    fill(b, DOC, 20)
    b.delete(where={"source": f"/up/{DOC}.txt"})
    clean(store)
    fill(a, "new-a", 3)
    fill(b, "new-b", 3)
    b.delete(where={"source": "/up/new-b.txt"})
    clean(store)
    fill(b, "new-c", 2)
    assert (a.count(), b.count()) == (23, 22)
    assert reopened(store) == {"user_1_workspace_1": (23, 23, True), "user_1_workspace_2": (22, 22, True)}
    fill(a, "grow", 1500)                                             # saved from here on
    a.delete(where={"source": "/up/grow.txt"})
    clean(store)
    fill(a, "last", 4)
    assert a.count() == 27 and reopened(store)["user_1_workspace_1"] == (27, 27, True)
    con = sqlite3.connect(os.path.join(store.dir, "chroma.sqlite3"))
    assert con.execute("select count(*) from embeddings_queue where topic like '%-000000000000'").fetchone() == (1,)
    con.close()


def reopened(store):
    """{collection: (count, found by the vector search, all texts there)} of a copy, opened by another process."""
    import json, shutil, subprocess, sys
    copy = store.dir + "-copy"
    shutil.rmtree(copy, ignore_errors=True)
    shutil.copytree(store.dir, copy)
    code = ("import sys, json, chromadb\n"
            "c = chromadb.PersistentClient(path=sys.argv[1])\nout = {}\n"
            "for col in c.list_collections():\n"
            "    g = col.get(include=['documents']); n = col.count()\n"
            "    found = set(col.query(query_embeddings=[[1.0]*8], n_results=max(n, 1))['ids'][0]) if n else set()\n"
            "    out[col.name] = (n, len(found & set(g['ids'])), all(g['documents']))\n"
            "print(json.dumps(out))")
    r = subprocess.run([sys.executable, "-c", code, copy], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-800:]
    return {k: tuple(v) for k, v in json.loads(r.stdout.strip().splitlines()[-1]).items()}


def test_a_document_that_was_indexed_again(store):
    """The old text goes, the new one under the same ids stays."""
    col = wrap(store.client.get_or_create_collection("user_1_workspace_1"))
    fill(col, OTHER, 30)
    ids = [f"p{i}" for i in range(10)]
    col.upsert(ids=ids, documents=[f"Letter {DOC} {i}" for i in range(10)], metadatas=[{"source": "/up/a.txt"}] * 10, embeddings=vectors(10))
    col.delete(where={"source": "/up/a.txt"})
    col.upsert(ids=ids, documents=[f"New text {i}" for i in range(10)], metadatas=[{"source": "/up/a.txt"}] * 10, embeddings=vectors(10))
    clean(store)
    assert traces(store.dir, DOC) == []
    assert col.get(ids=["p3"])["documents"] == ["New text 3"] and col.count() == 40
    assert reopened(store)["user_1_workspace_1"] == (40, 40, True)


def test_a_changed_memory(store):
    col = wrap(store.client.get_or_create_collection("long_term_memory"))
    col.add(ids=["m"], documents=[f"The user likes {DOC}"], metadatas=[{"workspace_id": 1}], embeddings=vectors(1))
    col.update(ids=["m"], documents=["The user likes tea"], embeddings=vectors(1))
    clean(store)
    assert traces(store.dir, DOC) == [] and col.get()["documents"] == ["The user likes tea"]
    assert reopened(store)["long_term_memory"] == (1, 1, True)


@pytest.mark.parametrize("n", [40, 1300], ids=["small", "saved index"])
def test_a_deleted_workspace_over_the_api(store, n, tmp_path):
    from app.api import workspaces as api
    from app.db.session import SessionLocal
    import app.main                                                   # noqa: F401 (creates the database)
    db = SessionLocal()
    try:
        user = models.User(username="del" + uuid.uuid4().hex[:8], hashed_password="x")
        db.add(user); db.flush()
        ws, kept = models.Workspace(name="w", user_id=user.id), models.Workspace(name="k", user_id=user.id)
        db.add_all([ws, kept]); db.flush()
        path = tmp_path / "a.txt"
        path.write_text(SPACE)
        db.add(models.Document(filename="a.txt", filepath=str(path), workspace_id=ws.id, status="indexed"))
        db.commit()
        fill(rag_service.get_or_create_collection(ws.id, user.id), SPACE, n)
        fill(rag_service.get_or_create_collection(kept.id, user.id), OTHER, 50)
        api.delete_workspace(ws.id, db=db, current_user=user)
        kept_name = f"user_{user.id}_workspace_{kept.id}"
    finally:
        db.close()
    assert traces(store.dir, f"letter {SPACE}")
    clean(store)
    assert traces(store.dir, SPACE) == [] and not in_fulltext_index(store.dir, SPACE)
    assert not path.exists()
    assert reopened(store)[kept_name] == (50, 50, True)
    live = {r[0] for r in sqlite3.connect(os.path.join(store.dir, "chroma.sqlite3")).execute("select id from segments")}
    left = [d for d in os.listdir(store.dir) if os.path.isdir(os.path.join(store.dir, d)) and d not in live]
    if os.name != "nt":                                               # Windows keeps the zeroed files while they are open
        assert left == []                                             # nor the vectors of the deleted collection


def test_a_removed_knowledge_base_folder(store, tmp_path, monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.db.session import Base
    from app.services.kb_service import kb_service
    from app.services.llm_service import llm_service
    monkeypatch.setattr(llm_service, "generate_embeddings_batch", lambda model, texts: vectors(len(texts)))
    engine = create_engine(f"sqlite:///{tmp_path / 'kb.db'}")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    user = models.User(username="owner", hashed_password="x")
    db.add(user); db.commit()
    for name, mark in (("gone", FOLDER), ("kept", OTHER)):
        (tmp_path / name).mkdir()
        (tmp_path / name / "letter.txt").write_text(f"Letter {mark}. " + "Some more words about it. " * 10)
    gone, kept = (kb_service.add_folder(db, user.id, str(tmp_path / n)) for n in ("gone", "kept"))
    kb_service.sync_folder(db, gone.id); kb_service.sync_folder(db, kept.id)
    store.asked.clear()
    kb_service.delete_folder(db, gone.id, user.id)
    clean(store)
    assert traces(store.dir, FOLDER) == [] and not in_fulltext_index(store.dir, FOLDER)
    col = rag_service.get_or_create_kb_collection(user.id)
    assert col.count() and all(OTHER in d for d in col.get()["documents"])
    db.close()


def test_with_protection_on_the_file_names_go_too(store, tmp_path):
    from app.core import crypto
    protection.set_directory(str(tmp_path / "protection"))
    protection.clear_key(); protection.set_key(crypto.new_key()); protection.mark_enabled(True)
    try:
        col = wrap(store.client.get_or_create_collection("user_1_workspace_1"))
        fill(col, DOC); fill(col, OTHER)
        col.delete(where={"source": f"/up/{DOC}.txt"})
        clean(store)
        assert traces(store.dir, DOC) == [] and col.count() == 40
        assert all(OTHER in d for d in col.get()["documents"])
    finally:
        protection.set_directory(None); protection.clear_key(); protection._state_cache = None


def test_searching_and_writing_go_on_during_the_clean_up(store):
    col = wrap(store.client.get_or_create_collection("user_1_workspace_1"))
    fill(col, OTHER, 800)
    fill(col, DOC, 400)
    col.delete(where={"source": f"/up/{DOC}.txt"})
    stop, errors, written = threading.Event(), [], [0]

    def work(write):
        while not stop.is_set():
            try:
                if write:
                    i = written[0]
                    col.upsert(ids=[f"w{i}"], documents=["written meanwhile"], metadatas=[{"source": "w"}], embeddings=vectors(1))
                    written[0] += 1
                else:
                    assert len(col.query(query_embeddings=vectors(1), n_results=5)["ids"][0]) == 5
            except Exception as e:
                errors.append(e)
                return
    threads = [threading.Thread(target=work, args=(w,)) for w in (True, False, False)]
    [t.start() for t in threads]
    try:
        for _ in range(3):
            assert chroma_store.clean_now(store.dir)
    finally:
        stop.set()
        [t.join() for t in threads]
    assert errors == [] and col.count() == 800 + written[0] and written[0]
    con = sqlite3.connect(os.path.join(store.dir, "chroma.sqlite3"))
    assert con.execute("pragma integrity_check").fetchone() == ("ok",)
    con.close()
    assert clean(store) is None and traces(store.dir, f"letter {DOC}") == []


def test_the_lengths_of_a_cosine_index_are_not_touched(store):
    """hnswlib needs length.bin for the cosine distance; for l2 it is an uncleared buffer."""
    kept = {}
    for space in ("cosine", "l2"):
        col = store.client.create_collection(f"user_1_{space}", metadata={"hnsw:space": space})
        fill(wrap(col), OTHER, 1300)
        con = sqlite3.connect(os.path.join(store.dir, "chroma.sqlite3"))
        (seg,), = con.execute("select id from segments where scope = 'VECTOR' and collection = ?", (str(col.id),))
        con.close()
        path = os.path.join(store.dir, seg, "length.bin")
        with open(path, "rb") as f:
            kept[space] = (path, f.read(), col.get(ids=[f"{OTHER}-7"], include=["embeddings"])["embeddings"].tolist())
    assert chroma_store.clean_now(store.dir)
    for space, (path, before, vector) in kept.items():
        with open(path, "rb") as f:
            now = f.read()
        assert now == before if space == "cosine" else not now.strip(b"\0")
        col = store.client.get_collection(f"user_1_{space}")
        assert col.get(ids=[f"{OTHER}-7"], include=["embeddings"])["embeddings"].tolist() == vector
    assert reopened(store) == {"user_1_cosine": (1300, 1300, True), "user_1_l2": (1300, 1300, True)}


def test_an_index_file_saved_after_a_delete_is_cleaned_too(monkeypatch):
    from app.services import protected_collection as pc
    calls = []
    monkeypatch.setattr(chroma_store, "scrub_soon", lambda path, delay=None: calls.append(path))
    inner = type("Inner", (), {"add": lambda self, **k: None})()
    monkeypatch.setattr(chroma_store, "deleted_since_start", False)
    pc.ProtectedCollection(inner).add(ids=["1"])
    assert calls == []
    monkeypatch.setattr(chroma_store, "deleted_since_start", True)
    pc.ProtectedCollection(inner).add(ids=["1"])
    assert len(calls) == 1


# --- when it runs ------------------------------------------------------------------------------------------------

@pytest.fixture()
def runs(tmp_path, monkeypatch):
    folder = str(tmp_path)
    open(os.path.join(folder, "chroma.sqlite3"), "w").close()
    out = []
    monkeypatch.setattr(chroma_store, "clean_now", lambda d: out.append(time.monotonic()) or True)
    monkeypatch.setattr(chroma_store, "_clean_last", float("-inf"))
    monkeypatch.setattr(chroma_store, "_clean_thread", None)
    monkeypatch.setattr(chroma_store, "CLEAN_DELAY", 0.2)
    monkeypatch.setattr(chroma_store, "CLEAN_EVERY", 0.0)
    monkeypatch.setattr(chroma_store, "wait_until_quiet", lambda: None)
    out_dir = type("Runs", (), {"dir": folder, "list": out})
    yield out_dir
    t = chroma_store._clean_thread
    if t:
        t.join(5)


def test_many_deletes_are_one_run_and_not_at_once(runs):
    for _ in range(5):
        chroma_store.clean_soon(runs.dir)
        time.sleep(0.05)
    assert runs.list == []
    chroma_store._clean_thread.join(5)
    assert len(runs.list) == 1


def test_it_waits_for_the_answer_that_is_being_written(runs, monkeypatch):
    quiet = threading.Event()
    monkeypatch.setattr(chroma_store, "wait_until_quiet", lambda: quiet.wait(5))
    chroma_store.clean_soon(runs.dir)
    time.sleep(0.5)
    assert runs.list == []
    quiet.set()
    chroma_store._clean_thread.join(5) if chroma_store._clean_thread else None
    assert len(runs.list) == 1


def test_not_more_often_than_every_ten_minutes(runs, monkeypatch):
    assert chroma_store.CLEAN_EVERY == 0.0
    monkeypatch.setattr(chroma_store, "CLEAN_EVERY", 1.0)
    chroma_store.clean_soon(runs.dir)
    chroma_store._clean_thread.join(5)
    chroma_store.clean_soon(runs.dir)
    chroma_store._clean_thread.join(5)
    assert len(runs.list) == 2 and runs.list[1] - runs.list[0] >= 0.9


def test_what_could_not_run_is_done_at_the_next_start(tmp_path, monkeypatch):
    folder = str(tmp_path / "chroma")
    client = open_chroma(folder)
    col = client.get_or_create_collection("letters")
    col.add(ids=["a"], documents=[DOC], embeddings=vectors(1))
    asked = []
    monkeypatch.setattr(chroma_store, "clean_soon", lambda d, delay=None: asked.append(d))
    chroma_store.clean_at_start(folder)
    assert asked == [folder]                                          # an index from before this existed
    assert chroma_store.clean_now(folder) and not chroma_store.needs_cleaning(folder)
    chroma_store.clean_at_start(folder)
    assert len(asked) == 1
    monkeypatch.undo()
    monkeypatch.setattr(chroma_store, "_Thread", lambda **k: type("T", (), {"start": lambda s: None, "is_alive": lambda s: True})())
    monkeypatch.setattr(chroma_store, "_clean_thread", None)
    chroma_store.clean_soon(folder)                                   # a delete, then the app is closed
    assert chroma_store.needs_cleaning(folder)
    chroma_store.clean_at_start(str(tmp_path / "no-store"))           # no index: nothing to do


def test_a_full_disk_leaves_the_index_as_it_is(store, monkeypatch):
    col = wrap(store.client.get_or_create_collection("user_1_workspace_1"))
    fill(col, OTHER)
    monkeypatch.setattr(chroma_store.shutil, "disk_usage", lambda p: type("D", (), {"free": 1000})())
    assert chroma_store.clean_now(store.dir) is False
    assert chroma_store.needs_cleaning(store.dir) and col.count() == 40


def test_a_clean_up_that_fails_is_not_noted_as_done(store, monkeypatch):
    fill(wrap(store.client.get_or_create_collection("user_1_workspace_1")), OTHER)
    monkeypatch.setattr(chroma_store.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 1, "stderr": b"no"})())
    assert chroma_store.clean_now(store.dir) is False and chroma_store.needs_cleaning(store.dir)


def test_a_path_with_signs_that_mean_something_in_an_address(tmp_path):
    folder = str(tmp_path / "Frau Müller #1 100% ok")
    col = open_chroma(folder).get_or_create_collection("letters")
    col.add(ids=["a"], documents=[DOC], embeddings=vectors(1))
    col.delete(ids=["a"])
    assert chroma_store.clean_now(folder) and traces(folder, DOC) == []
