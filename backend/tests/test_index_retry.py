"""A search index that is in use for a moment ("database is locked", seen on Windows) is no reason to forget a deletion."""
import os
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api import workspaces
from app.core import index_retry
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
    monkeypatch.setattr(rag_service, "vector_client", lambda: type("C", (), {"delete_collection": staticmethod(delete)})())
    monkeypatch.setattr(memory_service, "clear_memories", lambda ws_id: None)


def test_a_workspace_is_deleted_when_the_lock_goes_away(db, tmp_path, monkeypatch):
    ws, path = workspace(db, tmp_path)
    delete, state = flaky(2)
    client(monkeypatch, delete)
    assert workspaces.delete_workspace(ws.id, db=db, current_user=db.user) == {"status": "deleted"}
    assert state["n"] == 3 and not path.exists() and db.query(models.Document).count() == 0


def test_a_workspace_whose_index_stays_locked_is_not_half_deleted(db, tmp_path, monkeypatch):
    ws, path = workspace(db, tmp_path)
    delete, state = flaky(99)
    client(monkeypatch, delete)
    with pytest.raises(HTTPException) as e:
        workspaces.delete_workspace(ws.id, db=db, current_user=db.user)
    assert e.value.status_code == 503 and path.exists() and db.query(models.Document).count() == 1
    client(monkeypatch, lambda name: None)                      # the user tries again
    assert workspaces.delete_workspace(ws.id, db=db, current_user=db.user) == {"status": "deleted"}
    assert not path.exists() and db.query(models.Workspace).count() == 0


def test_a_workspace_without_an_index_is_deleted(db, tmp_path, monkeypatch):
    for error in (ValueError("Collection user_1_workspace_1 does not exist."), type("NotFoundError", (Exception,), {})("x")):
        ws, path = workspace(db, tmp_path)

        def gone(name):
            raise error
        client(monkeypatch, gone)
        assert workspaces.delete_workspace(ws.id, db=db, current_user=db.user) == {"status": "deleted"}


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
    with pytest.raises(Locked):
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
