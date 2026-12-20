"""A search index that is in use for a moment ("database is locked", seen on Windows) is no reason to forget a deletion."""
import os
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api import workspaces
from app.core import index_deletions, index_retry
from app.core.config import settings
from app.core.protection import ProtectionLocked
from app.db import models
from app.db.session import Base
from app.services import kb_service as kb_module
from app.services.kb_service import kb_service
from app.services.llm_service import llm_service
from app.services.memory_service import memory_service
from app.services.rag_service import rag_service


class Locked(Exception):
    pass


LOCKED = "Error executing plan: Internal error: error returned from database: (code: 5) database is locked"


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(index_retry.time, "sleep", lambda s: None)


@pytest.fixture(autouse=True)
def note_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "CHROMA_PERSIST_DIRECTORY", str(tmp_path / "chroma"))
    return str(tmp_path / "chroma")


@pytest.fixture()
def db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'x.db'}")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    session.user = models.User(username="o" + uuid.uuid4().hex[:6], hashed_password="x")
    session.add(session.user)
    session.commit()
    yield session
    session.close()


def flaky(times, error=LOCKED):
    state = {"n": 0}

    def action(*a, **k):
        state["n"] += 1
        if state["n"] <= times:
            raise Locked(error)
        return "done"
    return action, state


def test_it_is_tried_again_only_for_a_locked_store():
    action, state = flaky(3)
    assert index_retry.retry_locked(action) == "done" and state["n"] == 4
    action, state = flaky(99)
    with pytest.raises(Locked):
        index_retry.retry_locked(action)
    assert state["n"] == len(index_retry.PAUSES) + 1
    action, state = flaky(1, "dimension mismatch")
    with pytest.raises(Locked):
        index_retry.retry_locked(action)
    assert state["n"] == 1


def workspace(db, tmp_path):
    ws = models.Workspace(name="w", user_id=db.user.id)
    db.add(ws)
    db.flush()
    path = tmp_path / "a.txt"
    path.write_text("a letter")
    db.add(models.Document(filename="a.txt", filepath=str(path), workspace_id=ws.id, status="indexed"))
    db.commit()
    return ws, path


def client(monkeypatch, delete):
    def none(name):
        raise ValueError(f"Collection {name} does not exist.")
    fake = type("C", (), {"delete_collection": staticmethod(delete), "get_collection": staticmethod(none),
                          "list_collections": staticmethod(lambda: [])})()
    monkeypatch.setattr(rag_service, "vector_client", lambda: fake)
    monkeypatch.setattr(memory_service, "clear_memories", lambda ws_id: None)


def test_a_workspace_is_deleted_when_the_lock_goes_away(db, tmp_path, monkeypatch):
    ws, path = workspace(db, tmp_path)
    delete, state = flaky(2)
    client(monkeypatch, delete)
    assert workspaces.delete_workspace(ws.id, db=db, current_user=db.user) == {"status": "deleted", "index": "deleted"}
    assert state["n"] == 3 and not path.exists() and db.query(models.Document).count() == 0


def test_a_workspace_whose_index_stays_locked_is_not_half_deleted(db, tmp_path, monkeypatch, note_dir):
    ws, path = workspace(db, tmp_path)
    delete, state = flaky(99)
    client(monkeypatch, delete)
    with pytest.raises(HTTPException) as e:
        workspaces.delete_workspace(ws.id, db=db, current_user=db.user)
    assert e.value.detail["code"] == "index_busy" and index_deletions.entries(note_dir) == []
    assert e.value.status_code == 503 and path.exists() and db.query(models.Document).count() == 1
    client(monkeypatch, lambda name: None)                      # the user tries again
    assert workspaces.delete_workspace(ws.id, db=db, current_user=db.user) == {"status": "deleted", "index": "deleted"}
    assert not path.exists() and db.query(models.Workspace).count() == 0


def test_a_workspace_without_an_index_is_deleted(db, tmp_path, monkeypatch):
    for error in (ValueError("Collection user_1_workspace_1 does not exist."), type("NotFoundError", (Exception,), {})("x")):
        ws, path = workspace(db, tmp_path)

        def gone(name):
            raise error
        client(monkeypatch, gone)
        assert workspaces.delete_workspace(ws.id, db=db, current_user=db.user) == {"status": "deleted", "index": "deleted"}


@pytest.fixture()
def kb(db, tmp_path, monkeypatch):
    class Col:
        def __init__(self):
            self.passages, self.delete_action = {}, lambda: None

        def count(self):
            return sum(self.passages.values())

        def get(self, **k):
            return {"ids": [], "embeddings": []}

        def upsert(self, documents, embeddings, metadatas, ids):
            for m in metadatas:
                self.passages[m["document_id"]] = self.passages.get(m["document_id"], 0) + 1

        def delete(self, where):
            self.delete_action()
            want = where["document_id"]
            for i in (want["$in"] if isinstance(want, dict) else [want]):
                self.passages.pop(i, None)
    col = Col()
    monkeypatch.setattr(rag_service, "get_or_create_kb_collection", lambda user_id: col)
    monkeypatch.setattr(llm_service, "generate_embeddings_batch", lambda model, texts: [[1.0] * 4 for _ in texts])
    root = tmp_path / "kb"
    root.mkdir()
    (root / "one.txt").write_text("Letter one, please pay 5 EUR by 1 December 2027, thank you.")
    (root / "two.txt").write_text("Letter two, please pay 7 EUR by 2 December 2027, thank you.")
    folder = kb_service.add_folder(db, db.user.id, str(root))
    kb_service.sync_folder(db, folder.id)
    assert len(col.passages) == 2
    yield type("KB", (), {"db": db, "col": col, "folder": folder, "root": root})
    kb_service._missing_since = {}
    kb_service._last_change_detected = {}


def test_a_removed_folder(kb):
    action, state = flaky(2)
    kb.col.delete_action = action
    assert kb_service.delete_folder(kb.db, kb.folder.id, kb.db.user.id) is True
    assert state["n"] == 3 and kb.col.passages == {} and kb.db.query(models.KnowledgeBaseFolder).count() == 0


def test_a_removed_folder_whose_index_stays_locked_stays(kb):
    kb.col.delete_action, _ = flaky(99)
    with pytest.raises(index_retry.IndexBusy):
        kb_service.delete_folder(kb.db, kb.folder.id, kb.db.user.id)
    assert kb.db.query(models.KnowledgeBaseFolder).count() == 1 and kb.db.query(models.KnowledgeBaseDocument).count() == 2
    kb.col.delete_action = lambda: None
    assert kb_service.delete_folder(kb.db, kb.folder.id, kb.db.user.id) is True and kb.col.passages == {}


def test_a_deleted_file_keeps_its_record_until_its_text_is_gone(kb, monkeypatch):
    os.remove(kb.root / "one.txt")
    kb_service.sync_folder(kb.db, kb.folder.id)                  # the first look
    real = kb_module.time.time
    monkeypatch.setattr(kb_module.time, "time", lambda: real() + kb_module.MISSING_SECONDS + 1)
    kb.col.delete_action, _ = flaky(99)
    assert kb_service.sync_folder(kb.db, kb.folder.id)["deleted"] == 0
    assert kb.db.query(models.KnowledgeBaseDocument).count() == 2 and len(kb.col.passages) == 2
    assert kb.folder.id in kb_service._last_change_detected      # the watcher comes back by itself
    kb.col.delete_action = lambda: None
    assert kb_service.sync_folder(kb.db, kb.folder.id)["deleted"] == 1
    assert kb.db.query(models.KnowledgeBaseDocument).count() == 1 and len(kb.col.passages) == 1


# --- a damaged index, and a locked protection ------------------------------------------------------------------------

DAMAGED = "database disk image is malformed"


def test_a_workspace_with_a_damaged_index_can_be_deleted_and_nothing_is_forgotten(db, tmp_path, monkeypatch, note_dir):
    ws, path = workspace(db, tmp_path)
    number, owner = ws.id, db.user.id
    delete, _ = flaky(99, DAMAGED)
    client(monkeypatch, delete)
    assert workspaces.delete_workspace(number, db=db, current_user=db.user) == {"status": "deleted", "index": "later"}
    assert not path.exists() and db.query(models.Workspace).count() == 0
    name = f"user_{owner}_workspace_{number}"
    assert index_deletions.entries(note_dir) == [{"collection": name}]
    # still damaged at the next start: noted on; a new workspace with the same number never sees the old text
    broken = type("C", (), {"delete_collection": staticmethod(delete)})()
    assert index_deletions.settle(note_dir, broken, db) == 1
    with pytest.raises(index_deletions.NotDeletedYet):
        index_deletions.before_use(note_dir, name, broken)
    gone = []
    good = type("C", (), {"delete_collection": staticmethod(gone.append)})()
    index_deletions.before_use(note_dir, name, good)
    assert gone == [name] and index_deletions.entries(note_dir) == [] and not os.path.exists(os.path.join(note_dir, index_deletions.FILE))
    index_deletions.before_use(note_dir, name, good)
    assert gone == [name]


def test_the_next_start_deletes_what_is_noted(db, note_dir):
    index_deletions.note(note_dir, "user_1_workspace_5")
    index_deletions.note(note_dir, "user_1_workspace_5")                # once
    index_deletions.note(note_dir, "user_1_workspace_6")
    assert len(index_deletions.entries(note_dir)) == 2
    gone = []

    def delete(name):
        if name.endswith("6"):
            raise ValueError("Collection user_1_workspace_6 does not exist.")
        gone.append(name)
    assert index_deletions.settle(note_dir, type("C", (), {"delete_collection": staticmethod(delete)})(), db) == 0
    assert gone == ["user_1_workspace_5"]


def test_if_the_note_cannot_be_written_nothing_is_deleted(db, tmp_path, monkeypatch, note_dir):
    ws, path = workspace(db, tmp_path)
    delete, _ = flaky(99, DAMAGED)
    client(monkeypatch, delete)
    monkeypatch.setattr(index_deletions.os, "replace", lambda a, b: (_ for _ in ()).throw(OSError(28, "No space left on device")))
    with pytest.raises(OSError):
        workspaces.delete_workspace(ws.id, db=db, current_user=db.user)
    db.rollback()
    assert path.exists() and db.query(models.Workspace).count() == 1


def test_the_index_names_go_through_the_note(monkeypatch, tmp_path, note_dir):
    """rag_service: the collection of a new workspace with an old number is made only after the old one is gone."""
    from app.core.chroma_store import open_chroma
    real = open_chroma(str(tmp_path / "store"))
    monkeypatch.setattr(rag_service, "vector_client", lambda: real)
    monkeypatch.setattr("app.services.household.storage_owner", lambda ws, user: user)
    real.get_or_create_collection("user_1_workspace_3").add(ids=["old"], documents=["old text"], embeddings=[[1.0, 2.0]])
    index_deletions.note(note_dir, "user_1_workspace_3")
    assert rag_service.get_or_create_collection(3, 1).count() == 0
    assert index_deletions.entries(note_dir) == []


def test_memories_of_a_deleted_workspace_are_noted_too(db, tmp_path, monkeypatch, note_dir):
    ws, _ = workspace(db, tmp_path)
    number = ws.id
    client(monkeypatch, lambda name: None)
    monkeypatch.setattr(memory_service, "clear_memories", lambda i: (_ for _ in ()).throw(Locked(LOCKED)))
    assert workspaces.delete_workspace(number, db=db, current_user=db.user)["index"] == "later"
    assert index_deletions.entries(note_dir) == [{"collection": "long_term_memory", "field": "workspace_id", "values": [number]}]


def test_a_knowledge_base_folder_with_a_damaged_index(kb, note_dir):
    ids = sorted(kb.col.passages)
    kb.col.delete_action, _ = flaky(99, DAMAGED)
    assert kb_service.delete_folder(kb.db, kb.folder.id, kb.db.user.id) == "later"
    assert kb.db.query(models.KnowledgeBaseFolder).count() == 0
    entry, = index_deletions.entries(note_dir)
    assert entry["field"] == "document_id" and entry["values"] == ids
    # a new document has got one of the numbers: its passages are not deleted
    again = kb_service.add_folder(kb.db, kb.db.user.id, str(kb.root))
    kb.db.add(models.KnowledgeBaseDocument(id=ids[0], folder_id=again.id, file_path="/x", file_name="x", file_type="txt",
                                           file_size=1, last_modified=again.created_at or __import__("datetime").datetime.utcnow(), status="indexed"))
    kb.db.commit()
    kb.col.delete_action = lambda: None
    store = type("C", (), {"get_collection": staticmethod(lambda name: kb.col)})()
    assert index_deletions.settle(note_dir, store, kb.db) == 0 and sorted(kb.col.passages) == ids[:1]


def test_a_locked_protection_says_so_and_deletes_nothing(db, kb, tmp_path, monkeypatch, note_dir):
    def locked(*a, **k):
        raise ProtectionLocked("StarkLLM is locked")
    ws, path = workspace(db, tmp_path)
    client(monkeypatch, locked)
    with pytest.raises(ProtectionLocked):
        workspaces.delete_workspace(ws.id, db=db, current_user=db.user)
    kb.col.delete_action = locked
    with pytest.raises(ProtectionLocked):
        kb_service.delete_folder(kb.db, kb.folder.id, kb.db.user.id)
    assert path.exists() and index_deletions.entries(note_dir) == []


# --- a single document -----------------------------------------------------------------------------------------------

def delete_document(db, ws, doc, action, monkeypatch, forever):
    import asyncio
    from app.api import documents
    monkeypatch.setattr(rag_service, "get_or_create_collection", lambda w, u: type("C", (), {"delete": staticmethod(action)})())
    return asyncio.run(documents.delete_document(ws.id, doc.id, forever=forever, db=db, current_user=db.user))


@pytest.mark.parametrize("forever", [True, False])   # for good, and into the trash (2.8.3)
@pytest.mark.parametrize("error,code", [(LOCKED, "index_busy"), (DAMAGED, "index_damaged")])
def test_a_document_whose_text_cannot_be_deleted_stays(db, tmp_path, monkeypatch, error, code, forever):
    ws, path = workspace(db, tmp_path)
    doc = db.query(models.Document).one()
    action, _ = flaky(99, error)
    with pytest.raises(HTTPException) as e:
        delete_document(db, ws, doc, action, monkeypatch, forever)
    assert (e.value.status_code, e.value.detail["code"]) == (503, code)
    assert ("in use" in e.value.detail["message"]) is (code == "index_busy")
    assert path.exists() and db.query(models.Document).count() == 1
    action, state = flaky(2)
    assert delete_document(db, ws, doc, action, monkeypatch, forever)["status"] == "deleted" and state["n"] == 3
    assert path.exists() is not forever and db.query(models.Document).count() == 0


@pytest.mark.parametrize("forever", [True, False])
def test_a_document_while_protection_is_locked(db, tmp_path, monkeypatch, forever):
    ws, path = workspace(db, tmp_path)
    with pytest.raises(ProtectionLocked):
        delete_document(db, ws, db.query(models.Document).one(), lambda **k: (_ for _ in ()).throw(ProtectionLocked("locked")), monkeypatch, forever)
    assert path.exists() and db.query(models.Document).count() == 1


def test_the_answers_over_http(db, kb, monkeypatch):
    from fastapi.testclient import TestClient
    from app.api.auth import get_current_user
    from app.db.session import get_db
    from app.main import app
    app.dependency_overrides[get_current_user] = lambda: kb.db.user
    app.dependency_overrides[get_db] = lambda: kb.db
    try:
        http = TestClient(app)
        url = f"/api/v1/knowledge-base/folders/{kb.folder.id}"
        kb.col.delete_action, _ = flaky(99)
        r = http.delete(url)
        assert r.status_code == 503 and r.json()["detail"]["code"] == "index_busy"
        kb.col.delete_action = lambda: (_ for _ in ()).throw(ProtectionLocked("locked"))
        assert http.delete(url).status_code == 423
        kb.col.delete_action, _ = flaky(99, DAMAGED)
        assert http.delete(url).json() == {"status": "deleted", "index": "later"}
        assert http.delete(url).status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_a_backup_leaves_the_note_out(tmp_path):
    from app.services import backup_service as bk
    (tmp_path / "chroma").mkdir()
    index_deletions.note(str(tmp_path / "chroma"), "x")
    (tmp_path / "chroma" / "chroma.sqlite3").write_text("x")
    assert [rel for _f, rel in bk._walk(str(tmp_path / "chroma"))] == ["chroma.sqlite3"]
