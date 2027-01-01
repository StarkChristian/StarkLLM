"""What a request may bring, with and without a session; signing out ends the session on the engine."""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.api import auth, documents
from app.api.auth import get_password_hash, session_token
from app.core import body_limit
from app.db import models
from app.db.session import SessionLocal
from app.main import app

client = TestClient(app)
MB = 1024 * 1024


@pytest.fixture
def user():
    db = SessionLocal()
    u = models.User(username="b" + uuid.uuid4().hex[:10], hashed_password=get_password_hash("secret123"), own_password=1)
    db.add(u)
    db.commit()
    db.refresh(u)
    yield u
    db.close()


def _chunks(n):
    for _ in range(n):
        yield b"x" * 65536


@pytest.mark.parametrize("path", ["/api/v1/auth/login", "/api/v1/documents/1/upload", "/api/v1/system/backup/restore", "/api/v1/system/restore",
                                  "/api/v1/voice/transcribe", "/api/v1/engine/proof", "/api/v1/chat/", "/api/v1/auth/register"])
def test_without_a_session_nothing_large_is_read(path):
    for auth_header in ({}, {"Authorization": "Bearer not-a-session"}, {"Authorization": "Bearer " + "a.b.c"}):
        h = {**auth_header, "content-type": "multipart/form-data; boundary=q"}
        assert client.post(path, content=b"x" * (MB + 1), headers=h).status_code == 413
        # without a length: counted while it comes in
        def body():
            yield b'--q\r\nContent-Disposition: form-data; name="file"; filename="x"\r\n\r\n'
            yield from _chunks(200)
        assert client.post(path, content=body(), headers=h).status_code == 413


def test_the_count_holds_without_a_length():
    """The same, seen from the engine: no more than the limit is taken in, and the answer is 413."""
    import asyncio
    taken = []

    async def route(scope, receive, send):
        while True:
            m = await receive()
            taken.append(len(m["body"]))
            if not m.get("more_body"):
                break
    async def receive():
        return {"type": "http.request", "body": b"x" * 65536, "more_body": True}
    scope = {"type": "http", "method": "POST", "path": "/api/v1/auth/login", "headers": []}
    out = []

    async def send(m):
        out.append(m)
    asyncio.run(body_limit.BodyLimit(route)(scope, receive, send))
    assert out[0]["status"] == 413 and len(out) == 2 and sum(taken) <= MB


def test_with_a_session_every_route_has_its_limit(user):
    h = "Bearer " + session_token(user)
    f = body_limit.limit_for
    assert f("/api/v1/chat/", h) == 32 * MB and f("/api/v1/meetings/sessions/abc/parts/1", h) == 32 * MB
    assert f("/api/v1/documents/7/upload", h) == 502 * MB and f("/api/v1/voice/transcribe", h) == 502 * MB
    # the photos of one letter: what the phone link lets through (desktop/phonelink.js MAX_UPLOAD), more than the pages
    # may hold together, so the route answers too_large with its page (2.10 review: 32 MB, a generic answer)
    from app.services import page_pdf
    assert f("/api/v1/documents/7/upload-pages", h) == 110 * MB > page_pdf.MAX_TOTAL_BYTES + page_pdf.MAX_PAGE_BYTES
    assert f("/api/v1/system/backup/restore", h) is None and f("/api/v1/system/restore", h) is None and f("/api/v1/system/backup/verify", h) is None
    assert f("/v1/chat/completions", "Bearer sk-x") == 4 * MB == f("/mcp", "") and f("/api/v1/mcp/config", h) == 32 * MB
    for p in ("/api/v1/documents/7/upload", "/api/v1/system/backup/restore", "/api/v1/system/restore/"):
        assert f(p, "") == f(p, "Bearer x") == f(p, h[:-10] + ("A" if h[-10] != "A" else "B") + h[-9:]) == MB
    r = client.post("/api/v1/chat/", content=b"x" * (32 * MB + 1), headers={"Authorization": h, "content-type": "application/json"})
    assert r.status_code == 413
    from app.services.recordings import MAX_BYTES
    assert MAX_BYTES < 502 * MB, "the largest recording still fits"


def test_signing_out_ends_the_session_and_only_this_one(user):
    a, b = {"Authorization": "Bearer " + session_token(user)}, {"Authorization": "Bearer " + session_token(user, kind="other")}
    assert client.get("/api/v1/auth/me", headers=a).status_code == 200 == client.get("/api/v1/auth/me", headers=b).status_code
    assert client.post("/api/v1/auth/logout", headers=a).json() == {"ok": True, "ended": True}
    assert client.get("/api/v1/auth/me", headers=a).status_code == 401
    assert client.post("/api/v1/auth/logout", headers=a).status_code == 401
    assert client.get("/api/v1/auth/me", headers=b).status_code == 200
    db = SessionLocal()
    rows = [r.digest for r in db.query(models.EndedSession)]
    db.close()
    assert all(len(d) == 64 and d not in a["Authorization"] for d in rows), "the session itself is not kept"


def test_rows_of_sessions_that_ran_out_go(user):
    db = SessionLocal()
    db.add(models.EndedSession(digest="0" * 64, ends=1))
    db.commit()
    client.post("/api/v1/auth/logout", headers={"Authorization": "Bearer " + session_token(user)})
    db.expire_all()
    assert db.get(models.EndedSession, "0" * 64) is None
    db.close()


def test_local_without_a_password_is_not_signed_out(monkeypatch, user):
    monkeypatch.setattr(auth, "password_state", lambda u: 0)
    monkeypatch.setattr(auth, "LOCAL_USERNAME", user.username)
    h = {"Authorization": "Bearer " + session_token(user)}
    assert client.post("/api/v1/auth/logout", headers=h).json()["ended"] is False
    assert client.get("/api/v1/auth/me", headers=h).status_code == 200


def test_the_place_of_a_document_is_shown_to_the_one_who_added_it():
    class D:
        filepath, added_by = "C:/Users/someone/x.pdf", 5
    class U:
        id = 5
    assert documents._own_path(D, U) == D.filepath
    U.id = 6
    assert documents._own_path(D, U) is None
    D.added_by = None
    assert documents._own_path(D, U) == D.filepath
