"""S05 (MSI, 2.7.1-t1): the global search did not find a word that is only in the user's .txt."""
import uuid

import pytest


class Collection:
    def __init__(self, rows):
        self.rows = rows            # [(text, source)]

    def count(self):
        return len(self.rows)

    def get(self, include=None, limit=None, offset=0, **kw):
        part = self.rows[offset:offset + (limit or len(self.rows))]
        return {"documents": [t for t, _ in part], "metadatas": [{"source": s} for _, s in part], "ids": [str(k) for k in range(len(part))]}


@pytest.fixture
def env(monkeypatch):
    from fastapi.testclient import TestClient
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.rag_service import rag_service
    name = f"gs_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
    db.add(u)
    db.commit()
    collections, meaning, ws_ids = {}, {}, []
    for w in range(3):
        ws = models.Workspace(name=f"W{w}", user_id=u.id)
        db.add(ws)
        db.commit()
        ws_ids.append(ws.id)
        rows = []
        for i in range(9):
            path = f"/{name}/{w}/letter-{i}.pdf"
            db.add(models.Document(workspace_id=ws.id, filename=f"letter-{i}.pdf", filepath=path, file_type="pdf", status="indexed"))
            rows.append((f"Dear customer, letter {i} of workspace {w} about the garden.", path))
        collections[ws.id] = rows
        meaning[ws.id] = [{"content": t, "metadata": {"source": s}} for t, s in rows]
    path = f"/{name}/2/notes.txt"
    db.add(models.Document(workspace_id=ws_ids[2], filename="notes.txt", filepath=path, file_type="txt", status="indexed"))
    collections[ws_ids[2]].append(("x " * 300 + "My code word is Zitronenfalter-77,\nwritten in M\u00dcNCHEN on Monday.", path))
    db.commit()
    db.close()
    calls = []

    def query(workspace_id, user_id, query_text, n_results=3, **kw):
        calls.append(workspace_id)
        return meaning[workspace_id][:n_results]
    monkeypatch.setattr(rag_service, "get_or_create_collection", lambda ws_id, user_id=None, db=None: Collection(collections[ws_id]))
    monkeypatch.setattr(rag_service, "get_or_create_kb_collection", lambda user_id: Collection([]))
    monkeypatch.setattr(rag_service, "query", query)
    monkeypatch.setattr(rag_service, "query_kb", lambda **kw: calls.append("kb") or [])
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def search(q):
        r = client.get("/api/v1/search/global", params={"q": q}, headers=headers)
        assert r.status_code == 200, r.text
        return r.json()["documents"]
    return search, calls, ws_ids


@pytest.mark.parametrize("q", ["Zitronenfalter", "zitronenfalter-77", "ZITRONEN", "code word is Zitronenfalter", "Monday Zitronenfalter",
                               "m\u00fcnchen", "Zitronenfalter-77, written"])
def test_a_word_of_a_text_file_is_found_first(env, q):
    search, calls, _ = env
    docs = search(q)
    assert docs and docs[0]["name"] == "notes.txt", [d["name"] for d in docs]


def test_the_snippet_shows_the_place(env):
    search, _, _ = env
    assert "Zitronenfalter" in search("Zitronenfalter")[0]["content_snippet"]


def test_found_as_it_stands_needs_no_model(env):
    search, calls, _ = env
    search("Zitronenfalter")
    assert calls == []


def test_a_question_is_searched_by_meaning_in_every_workspace(env):
    search, calls, ws_ids = env
    docs = search("flowers and trees")
    assert set(calls) == {"kb", *ws_ids}
    assert len(docs) == 8 and {d["workspace_id"] for d in docs} == set(ws_ids)     # no workspace takes all the places


def test_a_word_that_stands_in_every_letter(env):
    search, _, ws_ids = env
    docs = search("garden")
    assert len(docs) == 8 and {d["workspace_id"] for d in docs} == set(ws_ids)


def test_nothing_found_and_wildcards(env):
    search, _, _ = env
    assert all("notes.txt" != d["name"] for d in search("%"))


def test_a_file_of_another_account_is_never_searched(env):
    from app.api.search import rag_service
    search, calls, ws_ids = env
    seen = []
    old = rag_service.get_or_create_collection
    rag_service.get_or_create_collection = lambda ws_id, user_id=None, db=None: seen.append(ws_id) or old(ws_id, user_id, db)
    try:
        search("Zitronenfalter")
    finally:
        rag_service.get_or_create_collection = old
    assert set(seen) == set(ws_ids)
