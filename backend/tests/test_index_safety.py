"""The search index is not lost: another embedding model, many passages, an interrupted or unreadable knowledge base, a
vector store that cannot be read."""
import os
import time
import uuid
from datetime import date, timedelta

import pytest
import requests
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.chroma_store import open_chroma
from app.core.protection import protection
from app.db import models
from app.db.models import KBDocStatus
from app.db.session import Base
from app.main import app
from app.services import kb_service as kb_module
from app.services import rag_service as rag_module
from app.services.kb_service import kb_service
from app.services.llm_service import llm_service
from app.services.rag_service import rag_service


@pytest.fixture()
def index(tmp_path, monkeypatch):
    """An own vector store; an embedding model whose vector length the test sets (index.dim)."""
    state = type("Index", (), {"dim": 8, "down": False, "calls": 0})()

    def batch(model, prompts):
        state.calls += 1
        if state.down:
            raise requests.exceptions.ConnectionError("refused")
        return [[float(len(p) % 7) + 1.0] * state.dim for p in prompts]
    monkeypatch.setattr(llm_service, "generate_embeddings_batch", batch)
    monkeypatch.setattr(llm_service, "generate_embeddings", lambda model, p, timeout=None: batch(model, [p])[0])
    monkeypatch.setattr(rag_service, "chroma_client", open_chroma(str(tmp_path / "chroma")))
    monkeypatch.setattr(protection, "vector_mode", lambda: "chroma")
    monkeypatch.setattr("app.services.household.storage_owner", lambda ws, user, db=None: user)
    state.client = rag_service.chroma_client
    yield state


def letter(tmp_path, name, text="Please pay 10 EUR by 5 December 2027. This is a letter with enough text in it."):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def sources(ws=1, user=1):
    got = rag_service.get_or_create_collection(ws, user).get(include=["metadatas"])
    return sorted({os.path.basename(m["source"]) for m in got["metadatas"]})


def names(index):
    return sorted(getattr(c, "name", c) for c in index.client.list_collections())


# --- A2: another embedding model -------------------------------------------------------------------------------

def test_a_document_with_another_vector_length_does_not_empty_the_workspace(tmp_path, index):
    rag_service.add_document(1, 1, letter(tmp_path, "a.txt"))
    rag_service.add_document(1, 1, letter(tmp_path, "b.txt"))
    index.dim = 16
    with pytest.raises(Exception) as e:
        rag_service.add_document(1, 1, letter(tmp_path, "c.txt"))
    assert sources() == ["a.txt", "b.txt"]
    from app.services.llm_service import describe_indexing_error
    text = describe_indexing_error(e.value)
    assert "another embedding model" in text and "8 numbers" in text and "Re-index" in text and text.endswith("new model.")


def test_only_that_document_fails_with_a_reason(tmp_path, index):
    from app.api import documents as D
    from app.db.session import SessionLocal
    rag_service.add_document(1, 1, letter(tmp_path, "a.txt"))
    index.dim = 16
    db = SessionLocal()
    try:
        user = models.User(username="dim" + uuid.uuid4().hex[:8], hashed_password="x")
        db.add(user); db.flush()
        ws = models.Workspace(name="w", user_id=user.id)
        db.add(ws); db.flush()
        doc = models.Document(filename="c.txt", filepath=letter(tmp_path, "c.txt"), workspace_id=ws.id, status="uploading")
        db.add(doc); db.commit()
        D._index_document_background(doc.id, 1, 1, doc.filepath)
        db.refresh(doc)
        assert doc.status == "failed" and "another embedding model" in doc.error_message
    finally:
        db.close()
    assert sources() == ["a.txt"]


def test_reindex_moves_the_whole_workspace_to_the_new_model(tmp_path, index):
    """How a changed model was and is taken over: the user presses Re-index. Now nothing is lost on the way."""
    for n in ("a.txt", "b.txt", "c.txt"):
        rag_service.add_document(1, 1, letter(tmp_path, n), display_name="my " + n)
    metadata = rag_service.get_or_create_collection(1, 1).metadata
    before = rag_service.get_or_create_collection(1, 1).get(include=["documents", "metadatas"])
    index.dim = 16
    rag_service.add_document(1, 1, str(tmp_path / "b.txt"), display_name="my b.txt", rebuild=True)
    col = rag_service.get_or_create_collection(1, 1)
    after = col.get(include=["documents", "metadatas", "embeddings"])
    assert sources() == ["a.txt", "b.txt", "c.txt"] and {len(v) for v in after["embeddings"]} == {16}
    assert dict(zip(before["ids"], before["documents"])) == dict(zip(after["ids"], after["documents"]))
    assert {m["file_name"] for m in after["metadatas"]} == {"my a.txt", "my b.txt", "my c.txt"}
    assert col.metadata == {**(metadata or {}), "starkllm:whole": 1} and names(index) == ["user_1_workspace_1"]
    rag_service.add_document(1, 1, letter(tmp_path, "d.txt"))        # from now on everything fits again
    assert sources() == ["a.txt", "b.txt", "c.txt", "d.txt"]
    assert rag_service._raw_query(col, "pay", 5)                     # and the search finds it


def test_the_same_with_the_encrypted_index(tmp_path, index, monkeypatch):
    from app.core import crypto
    from app.services import secure_index as si
    store = si.SecureStore(str(tmp_path / "secure" / "index.db"), state=type("S", (), {"key": crypto.new_key()})())
    index.client = si.SecureClient(store)
    monkeypatch.setattr(rag_service, "vector_client", lambda: index.client)
    for n in ("a.txt", "b.txt"):
        rag_service.add_document(1, 1, letter(tmp_path, n))
    index.dim = 16
    with pytest.raises(rag_module.EmbeddingModelChanged):
        rag_service.add_document(1, 1, letter(tmp_path, "c.txt"))
    assert sources() == ["a.txt", "b.txt"]
    rag_service.add_document(1, 1, str(tmp_path / "b.txt"), rebuild=True)
    assert sources() == ["a.txt", "b.txt"] and store.list_names() == ["user_1_workspace_1"]
    assert rag_service.get_or_create_collection(1, 1).dim == 16
    store.close()


def test_reindex_that_fails_half_way_leaves_the_old_index(tmp_path, index, monkeypatch):
    for n in ("a.txt", "b.txt", "c.txt"):
        rag_service.add_document(1, 1, letter(tmp_path, n))
    index.dim = 16
    good = llm_service.generate_embeddings_batch

    def stops(model, prompts):
        if index.calls >= 4:
            index.down = True
        return good(model, prompts)
    monkeypatch.setattr(llm_service, "generate_embeddings_batch", stops)
    with pytest.raises(requests.exceptions.ConnectionError):
        rag_service.add_document(1, 1, str(tmp_path / "b.txt"), rebuild=True)
    assert sources() == ["a.txt", "b.txt", "c.txt"] and names(index) == ["user_1_workspace_1"]


@pytest.mark.parametrize("cut", ["first rename", "second rename", "delete"])
def test_power_cut_while_the_collections_are_exchanged(tmp_path, index, monkeypatch, cut):
    class Power(BaseException):
        pass
    for n in ("a.txt", "b.txt"):
        rag_service.add_document(1, 1, letter(tmp_path, n))
    index.dim = 16
    from chromadb.api.models.Collection import Collection
    real_modify, real_delete = Collection.modify, index.client.delete_collection
    step = {"n": 0}

    def modify(self, *a, **k):
        step["n"] += 1
        if cut == "second rename" and step["n"] == 2:
            raise Power()
        real_modify(self, *a, **k)
        if cut == "first rename":
            raise Power()

    def delete(name):
        if cut == "delete" and name.endswith("__oldmodel"):
            raise Power()
        return real_delete(name)
    with monkeypatch.context() as m:
        m.setattr(Collection, "modify", modify)
        m.setattr(index.client, "delete_collection", delete)
        with pytest.raises(Power):
            rag_service.add_document(1, 1, str(tmp_path / "b.txt"), rebuild=True)
    monkeypatch.setattr(rag_service, "_moves_checked", None)          # the next start
    assert "a.txt" in sources() and names(index) == ["user_1_workspace_1"]
    rag_service.add_document(1, 1, str(tmp_path / "b.txt"), rebuild=True)
    assert sources() == ["a.txt", "b.txt"]


def test_a_collection_that_is_empty_takes_the_new_length(tmp_path, index):
    rag_service.add_document(1, 1, letter(tmp_path, "a.txt"))
    index.dim = 16
    rag_service.add_document(1, 1, str(tmp_path / "a.txt"))           # only its own passages: replaced
    assert sources() == ["a.txt"]
    rag_service.get_or_create_collection(1, 1).delete(where={"source": str(tmp_path / "a.txt")})
    index.dim = 4
    rag_service.add_document(1, 1, letter(tmp_path, "b.txt"))         # ChromaDB remembers the length of an empty one
    assert sources() == ["b.txt"]


def test_reindex_keeps_the_old_passages_until_the_new_ones_are_embedded(tmp_path, index):
    rag_service.add_document(1, 1, letter(tmp_path, "a.txt"))
    index.down = True
    with pytest.raises(requests.exceptions.ConnectionError):
        rag_service.add_document(1, 1, str(tmp_path / "a.txt"), rebuild=True)
    assert sources() == ["a.txt"]
    index.down = False
    letter(tmp_path, "a.txt", "Another text, shorter, but long enough to be a passage.")
    rag_service.add_document(1, 1, str(tmp_path / "a.txt"))
    texts = rag_service.get_or_create_collection(1, 1).get()["documents"]
    assert len(texts) == 1 and texts[0].startswith("Another text")    # and nothing of the old text stays


# --- A17: many passages ----------------------------------------------------------------------------------------

def test_a_document_with_more_passages_than_one_write_may_have(index):
    n = 6000
    col = rag_service.get_or_create_collection(1, 1)
    for _ in range(2):                                                # the second time they are replaced
        rag_service._embed_and_store(col, [f"text {i}" for i in range(n)], [{"source": "/x/book.txt", "chunk": i} for i in range(n)],
                                     [f"id{i}" for i in range(n)], "book")
    assert col.count() == n


# --- the knowledge base ----------------------------------------------------------------------------------------

@pytest.fixture()
def kb(tmp_path, index, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'kb.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    monkeypatch.setattr("app.db.session.SessionLocal", Session)
    db = Session()
    user = models.User(username="owner", hashed_password="x")
    db.add(user); db.commit()
    root = tmp_path / "kb"
    (root / "sub").mkdir(parents=True)
    for name in ("one.txt", "sub/two.txt"):
        (root / name).write_text(f"Letter {name}: please pay 12 EUR by 5 December 2027, thank you very much.", encoding="utf-8")
    folder = kb_service.add_folder(db, user.id, str(root))
    kb_service.sync_folder(db, folder.id)
    out = type("KB", (), {"db": db, "folder": folder, "root": root, "user": user, "index": index})()
    out.docs = lambda: {d.file_name: d for d in db.query(models.KnowledgeBaseDocument).all()}
    out.sync = lambda: kb_service.sync_folder(db, folder.id)
    out.passages = lambda: sorted({m["file_name"] for m in
                                   rag_service.get_or_create_kb_collection(user.id).get(include=["metadatas"])["metadatas"]})
    for d in out.docs().values():                                     # the user's decision about each
        db.add(models.DocumentReview(user_id=user.id, scope="kb", document_id=d.id, status="done"))
    db.commit()
    out.decisions = lambda: db.query(models.DocumentReview).count()
    assert {d.status for d in out.docs().values()} == {"indexed"} and out.passages() == ["one.txt", "two.txt"]
    yield out
    db.close()
    kb_service._missing_since = {}
    kb_service._last_change_detected = {}


def later(monkeypatch, seconds):
    real = time.time
    monkeypatch.setattr(kb_module.time, "time", lambda: real() + seconds)


def test_an_unreadable_subfolder_deletes_nothing(kb, monkeypatch):
    real = os.scandir

    def scandir(path="."):
        if str(path).endswith("sub"):
            raise PermissionError(13, "no access")
        return real(path)
    ids = {n: d.id for n, d in kb.docs().items()}
    with monkeypatch.context() as m:
        m.setattr(os, "scandir", scandir)
        for wait in (0, 100, 200):
            later(m, wait)
            assert kb.sync()["deleted"] == 0
    assert {n: d.id for n, d in kb.docs().items()} == ids and kb.decisions() == 2 and kb.passages() == ["one.txt", "two.txt"]


def test_a_file_whose_details_cannot_be_read_is_not_deleted(kb, monkeypatch):
    real = os.stat

    def stat(path, *a, **k):
        if str(path).endswith("two.txt"):
            raise OSError(5, "input/output error")
        return real(path, *a, **k)
    with monkeypatch.context() as m:
        m.setattr(os, "stat", stat)
        for wait in (0, 100):
            later(m, wait)
            kb.sync()
    assert kb.decisions() == 2 and sorted(kb.docs()) == ["one.txt", "two.txt"]


def test_a_file_that_is_away_for_one_look_keeps_its_decisions(kb, monkeypatch):
    path = kb.root / "sub" / "two.txt"
    away = kb.root.parent / "away.txt"
    os.rename(path, away)
    doc_id = kb.docs()["two.txt"].id
    assert kb.sync()["deleted"] == 0
    assert kb_service._last_change_detected[kb.folder.id] > time.time()          # the watcher looks again by itself
    os.rename(away, path)
    later(monkeypatch, 100)
    assert kb.sync()["deleted"] == 0 and kb.docs()["two.txt"].id == doc_id and kb.decisions() == 2
    # missing again: counted from this look, not from the first one
    os.rename(path, away)
    assert kb.sync()["deleted"] == 0


def test_a_deleted_file_goes_at_the_second_look(kb, monkeypatch):
    os.remove(kb.root / "one.txt")
    assert kb.sync()["deleted"] == 0 and kb.sync()["deleted"] == 0               # twice at once is one look
    later(monkeypatch, kb_module.MISSING_SECONDS + 1)
    assert kb.sync()["deleted"] == 1
    assert sorted(kb.docs()) == ["two.txt"] and kb.passages() == ["two.txt"] and kb.decisions() == 1


def test_indexing_cut_off_by_a_crash_is_taken_up_at_the_next_start(kb, monkeypatch):
    doc = kb.docs()["one.txt"]
    doc.status = KBDocStatus.INDEXING
    kb.db.commit()
    kb_service.reset_interrupted()
    kb.db.expire_all()
    assert kb.docs()["one.txt"].status == "pending"
    monkeypatch.setattr(kb_service, "_last_retry", 0.0)
    assert kb_service._folders_to_retry(kb.db) == [kb.folder.id]                 # the watcher syncs it
    assert kb.sync()["indexed"] == 1 and kb.docs()["one.txt"].status == "indexed"


def test_ollama_down_while_a_file_changes_keeps_the_letter_and_its_deadline(kb, monkeypatch):
    from app.api import dashboard
    kb.index.down = True
    (kb.root / "one.txt").write_text("Changed letter, and longer now: please pay 99 EUR by 6 December 2027, thank you very much.", encoding="utf-8")
    kb.sync()
    doc = kb.docs()["one.txt"]
    assert doc.status == "failed" and "Ollama" in doc.error_message
    assert kb.passages() == ["one.txt", "two.txt"]                               # the old text is still there
    items, pages = dashboard.documents_with_pages(kb.db, kb.user.id)
    assert sorted(i["filename"] for i in items) == ["one.txt", "two.txt"] and all(pages)
    # Ollama still down: no retry; back: the next look of the watcher, then also the reason is gone
    monkeypatch.setattr(kb_service, "_last_retry", 0.0)
    assert kb_service._folders_to_retry(kb.db) == []
    kb.index.down = False
    monkeypatch.setattr(kb_service, "_last_retry", 0.0)
    assert kb_service._folders_to_retry(kb.db) == [kb.folder.id]
    assert kb_service._folders_to_retry(kb.db) == []                             # not at every poll
    assert kb.sync()["indexed"] == 1
    doc = kb.docs()["one.txt"]
    assert doc.status == "indexed" and not doc.error_message
    texts = rag_service.get_or_create_kb_collection(kb.user.id).get(where={"document_id": doc.id})["documents"]
    assert len(texts) == 1 and "99 EUR" in texts[0]


def test_a_failure_that_is_not_ollama_is_not_tried_again(kb, monkeypatch):
    (kb.root / "broken.pdf").write_bytes(bytes(range(256)) * 4)
    kb.sync()
    assert kb.docs()["broken.pdf"].status == "failed"
    monkeypatch.setattr(kb_service, "_last_retry", 0.0)
    assert kb_service._folders_to_retry(kb.db) == []


def test_a_document_that_never_was_indexed_is_not_listed(kb):
    from app.api import dashboard
    kb.index.down = True
    (kb.root / "new.txt").write_text("A new letter that could not be read yet, 5 EUR by 1 December 2027.", encoding="utf-8")
    kb.sync()
    assert "new.txt" not in [i["filename"] for i in dashboard.documents_with_pages(kb.db, kb.user.id)[0]]


def test_while_ollama_is_down_the_files_are_not_all_read_in_vain(kb, monkeypatch):
    for i in range(5):
        (kb.root / f"n{i}.txt").write_text(f"New letter {i}, please pay 5 EUR by 1 December 2027.", encoding="utf-8")
    kb.index.down, kb.index.calls = True, 0
    kb.sync()
    assert kb.index.calls == 1
    kb.index.down = False
    assert kb.sync()["indexed"] == 5


def test_knowledge_base_another_model_and_many_passages(kb, monkeypatch):
    monkeypatch.setattr(rag_module, "WRITE_BATCH", 3)
    kb.index.dim = 16
    (kb.root / "three.txt").write_text("\n\n".join(f"Paragraph {i}. " + "word " * 120 for i in range(12)), encoding="utf-8")
    kb.sync()
    assert kb.docs()["three.txt"].status == "failed" and "another embedding model" in kb.docs()["three.txt"].error_message
    assert kb.passages() == ["one.txt", "two.txt"]
    assert kb_service.index_document(kb.db, kb.docs()["three.txt"].id, rebuild=True)     # "Index again" in the list
    assert kb.passages() == ["one.txt", "three.txt", "two.txt"]


# --- a vector store that cannot be read ------------------------------------------------------------------------

@pytest.fixture()
def home(monkeypatch):
    from app.api.auth import get_current_user
    from app.db.session import SessionLocal
    db = SessionLocal()
    user = models.User(username="idx" + uuid.uuid4().hex[:8], hashed_password="x")
    db.add(user); db.flush()
    ws = models.Workspace(name="w", user_id=user.id)
    db.add(ws); db.flush()
    due = date.today() + timedelta(days=9)
    text = (f"Stadtwerke Rheinstadt\nRechnung Nr. 4711\n{date.today():%d.%m.%Y}\nSehr geehrte Frau Beispiel,\n"
            f"bitte zahlen Sie den Rechnungsbetrag von 84,20 EUR bis zum {due:%d.%m.%Y}.\nMit freundlichen Grüßen")
    db.add(models.Document(filename="bill.txt", filepath="/x/bill.txt", workspace_id=ws.id, status="indexed", file_type="txt"))
    db.commit()
    broken = {"on": False}

    class Col:
        def get(self, **k):
            if broken["on"]:
                raise RuntimeError("Error loading hnsw index")
            return {"documents": [text], "metadatas": [{"source": "/x/bill.txt", "page": 0, "chunk": 1}]}

    class Empty:
        def get(self, **k):
            return {"documents": [], "metadatas": []}
    monkeypatch.setattr(rag_service, "get_or_create_collection", lambda ws_id, user_id, db=None: Col())
    monkeypatch.setattr(rag_service, "get_or_create_kb_collection", lambda user_id: Empty())
    user_id, ws_id = user.id, ws.id
    db.close()
    app.dependency_overrides[get_current_user] = lambda: type("U", (), {"id": user_id, "username": "x"})()
    yield type("Home", (), {"client": TestClient(app), "broken": broken, "user_id": user_id, "ws_id": ws_id})
    app.dependency_overrides.pop(get_current_user, None)


API = "/api/v1/dashboard/"


def test_a_broken_vector_store_is_an_error_state_not_nothing_due(home):
    ok = home.client.get(API + "home").json()
    assert ok["index"] == {"state": "ok", "documents": 0} and len(ok["dates"]) == 1
    assert len(home.client.get(API + "deadlines").json()["deadlines"]) == 1
    home.broken["on"] = True
    for path in ("home", "inbox", "deadlines", f"deadlines?workspace_id={home.ws_id}"):
        assert home.client.get(API + path).json()["index"] == {"state": "unreadable", "documents": 1}, path
    for path in ("dates.ics", "deadlines.ics"):                        # an empty calendar would look complete
        assert home.client.get(API + path).status_code == 503, path
    home.broken["on"] = False
    assert home.client.get(API + "deadlines").json()["index"]["state"] == "ok"
    assert home.client.get(API + "deadlines.ics").status_code == 200


def test_a_broken_store_of_another_workspace_does_not_count_for_this_one(home):
    home.broken["on"] = True
    assert home.client.get(API + f"deadlines?workspace_id={home.ws_id + 100000}").json()["index"]["state"] == "ok"


def test_the_chat_and_other_programs_are_told_too(home):
    from app.api.chat import _dates_section
    from app.db.session import SessionLocal
    from app.services import document_access
    home.broken["on"] = True
    db = SessionLocal()
    try:
        block, rows = _dates_section(db, home.user_id, home.ws_id, False, "What do I have to pay?", payment_question=True)
    finally:
        db.close()
    assert "COULD NOT BE READ" in block and rows == []
    assert document_access.dates(home.user_id)["unreadable_documents"] == ["bill.txt"]
