"""Imports do not stop the engine (A23), and the same file imported in parallel is stored once (A24)."""
import asyncio
import threading
import time
import uuid

import httpx
import pytest

from app.api import documents as D
from app.api.auth import get_current_user
from app.core.config import settings
from app.db import models
from app.db.session import SessionLocal
from app.main import app


@pytest.fixture()
def space(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setattr(D, "_index_document_background", lambda *a, **k: None)
    db = SessionLocal()
    user = models.User(username="par" + uuid.uuid4().hex[:8], hashed_password="x")
    db.add(user)
    db.flush()
    ws = models.Workspace(name="w", user_id=user.id)
    db.add(ws)
    db.commit()
    ids = type("Space", (), {"user": user.id, "ws": ws.id, "tmp": tmp_path})
    db.close()
    app.dependency_overrides[get_current_user] = lambda: type("U", (), {"id": ids.user, "username": "x"})()
    yield ids
    app.dependency_overrides.pop(get_current_user, None)


def in_parallel(n, fn):
    barrier, out = threading.Barrier(n), []

    def work(i):
        db = SessionLocal()
        try:
            barrier.wait()
            out.append(fn(db, i))
        finally:
            db.close()
    threads = [threading.Thread(target=work, args=(i,)) for i in range(n)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    return out


def stored(ws):
    db = SessionLocal()
    try:
        return db.query(models.Document).filter_by(workspace_id=ws).count()
    finally:
        db.close()


def test_one_letter_from_three_ways_at_once_is_stored_once(space, monkeypatch):
    real = D._same_document

    def slow(*a, **k):                                  # the gap between the check and the new entry, made wide
        found = real(*a, **k)
        time.sleep(0.15)
        return found
    monkeypatch.setattr(D, "_same_document", slow)
    source = space.tmp / "letter.txt"
    source.write_bytes(b"the same letter")

    def add(db, i):
        if i % 2:
            return D.store_document_bytes(db, space.ws, space.user, "letter.txt", b"the same letter")[1]
        return D.add_file_from_disk(db, space.ws, space.user, str(source), "letter.txt")[1]
    assert sorted(in_parallel(4, add)) == [False, True, True, True]
    assert stored(space.ws) == 1
    import os
    assert len(os.listdir(settings.UPLOAD_DIR)) == 1    # the copies of the others are gone


def test_different_letters_at_once_are_all_stored(space):
    out = in_parallel(6, lambda db, i: D.store_document_bytes(db, space.ws, space.user, f"{i}.txt", f"letter {i}".encode())[1])
    assert out == [False] * 6 and stored(space.ws) == 6


def at_one_moment(monkeypatch):
    """The clock of Windows moves in steps of about 15 ms; here it stands still, so every import is in the same step."""
    monkeypatch.setattr(D.time, "time", lambda: 1_800_000_000.0)


def test_one_letter_twice_in_the_same_moment_is_stored_once(space, monkeypatch):
    at_one_moment(monkeypatch)
    source = space.tmp / "letter.txt"
    source.write_bytes(b"the same letter")
    out = in_parallel(4, lambda db, i: D.add_file_from_disk(db, space.ws, space.user, str(source), "letter.txt")[1])
    assert sorted(out) == [False, True, True, True] and stored(space.ws) == 1
    db = SessionLocal()
    try:
        path = db.query(models.Document).filter_by(workspace_id=space.ws).one().filepath
    finally:
        db.close()
    with open(path, "rb") as f:                         # the removed copies were not the one that stays
        assert f.read() == b"the same letter"


def test_different_letters_with_one_name_in_the_same_moment_keep_their_content(space, monkeypatch):
    at_one_moment(monkeypatch)
    for i in range(4):
        (space.tmp / str(i)).mkdir()
        (space.tmp / str(i) / "scan.txt").write_bytes(f"letter {i}".encode())
    in_parallel(4, lambda db, i: D.add_file_from_disk(db, space.ws, space.user, str(space.tmp / str(i) / "scan.txt"), "scan.txt"))
    with_client = [("photo.txt", b"photo 1"), ("photo.txt", b"photo 2")]
    from fastapi.testclient import TestClient
    for name, data in with_client:
        r = TestClient(app).post(f"/api/v1/documents/{space.ws}/upload", files={"file": (name, data)})
        assert r.status_code == 200 and not r.json().get("duplicate")
    for text in ("first note", "second note"):
        assert TestClient(app).post(f"/api/v1/documents/{space.ws}/ingest-note", json={"title": "Note", "content": text}).status_code == 200
    db = SessionLocal()
    try:
        paths = [d.filepath for d in db.query(models.Document).filter_by(workspace_id=space.ws).all()]
    finally:
        db.close()
    contents = []
    for path in paths:
        with open(path, "rb") as f:
            contents.append(f.read())
    assert len(set(paths)) == 8 and len(set(contents)) == 8


def test_another_workspace_does_not_wait(space):
    assert D._adding_to(1) is D._adding_to(1) and D._adding_to(1) is not D._adding_to(2)


def slowest_health_answer(space, request):
    """The longest wait for a small answer while `request` runs in the same event loop."""
    async def run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
            task, worst = asyncio.ensure_future(request(client)), 0.0
            while not task.done():
                begin = time.perf_counter()
                await asyncio.sleep(0.05)                # a request that arrives while the import runs
                assert (await client.get("/api/v1/version")).status_code == 200
                worst = max(worst, time.perf_counter() - begin)
            return worst, (await task).status_code
    return asyncio.run(run())


def test_a_slow_page_import_does_not_stop_the_engine(space, monkeypatch):
    class Page:
        content = b"<html><title>Page</title><body><p>" + b"Enough text to keep this page as a document. " * 5 + b"</p></body></html>"

        def raise_for_status(self):
            pass

    def slow(*a, **k):
        time.sleep(1.5)
        return Page()
    monkeypatch.setattr(D.netguard, "fetch", slow)
    worst, status = slowest_health_answer(space, lambda c: c.post(f"/api/v1/documents/{space.ws}/ingest-url", json={"url": "https://example.org/"}))
    assert status == 200 and worst < 0.8


def test_a_slow_upload_does_not_stop_the_engine(space, monkeypatch):
    real = D.shutil.copyfileobj

    def slow(src, dst, *a):
        time.sleep(1.5)
        return real(src, dst, *a)
    monkeypatch.setattr(D.shutil, "copyfileobj", slow)
    worst, status = slowest_health_answer(space, lambda c: c.post(f"/api/v1/documents/{space.ws}/upload",
                                                                  files={"file": ("a.txt", b"a letter")}))
    assert status == 200 and worst < 0.8
    assert stored(space.ws) == 1


def test_none_of_the_import_handlers_blocks_the_event_loop():
    for name in ("upload_document", "ingest_url", "ingest_page", "ingest_youtube", "ingest_github", "ingest_note"):
        assert not asyncio.iscoroutinefunction(getattr(D, name)), name
