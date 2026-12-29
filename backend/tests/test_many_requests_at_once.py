"""Many requests at once (2.10 stability): a request that holds a database connection never takes a second one for the
search index's name. With 16 or more deadline lists at once the pool of 15 connections ran out, every request waited
on the others for 30 s, /health waited too and one request ended with an error."""
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import event

from app.db import models
from app.db.session import SessionLocal, engine
from app.services import household
from app.services.rag_service import rag_service
from test_household import API, BILL, _account, _letter, _private_workspace, client

AT_ONCE = 32
SLOWEST = 2.0  # seconds


def _checkouts(action) -> int:
    """How many connections `action` takes from the pool."""
    taken = []

    def checkout(*_):
        taken.append(1)

    event.listen(engine, "checkout", checkout)
    try:
        action()
    finally:
        event.remove(engine, "checkout", checkout)
    return len(taken)


def test_the_index_lookup_uses_the_connection_the_request_holds():
    acc = _account()
    ws_id = _private_workspace(acc)
    db = SessionLocal()
    try:
        db.query(models.Workspace).filter(models.Workspace.id == ws_id).first()  # the request's own connection
        assert _checkouts(lambda: household.storage_owner(ws_id, acc.id, db)) == 0
        assert _checkouts(lambda: rag_service.get_or_create_collection(ws_id, acc.id, db)) == 0
        assert household.storage_owner(ws_id, acc.id, db) == acc.id
    finally:
        db.close()
    assert household.storage_owner(ws_id, acc.id) == acc.id, "without a session it still opens one of its own"


def test_32_deadline_lists_and_health_at_once(tmp_path):
    acc = _account()
    ws_id = _private_workspace(acc)
    _letter(tmp_path, ws_id, acc, "bill.pdf", BILL)
    # once before, so the first opening of the index and the text reader are not measured
    assert client.get(f"{API}/dashboard/deadlines", headers=acc.h).status_code == 200
    assert client.get("/health").status_code == 200

    start = threading.Barrier(AT_ONCE + 1)

    def call(path, headers=None):
        start.wait()
        began = time.monotonic()
        status = client.get(path, headers=headers).status_code
        return path, status, time.monotonic() - began

    with ThreadPoolExecutor(max_workers=AT_ONCE + 1) as pool:
        jobs = [pool.submit(call, f"{API}/dashboard/deadlines", acc.h) for _ in range(AT_ONCE)]
        jobs.append(pool.submit(call, "/health"))
        results = [j.result(timeout=120) for j in jobs]

    assert [r for r in results if r[1] != 200] == []
    slow = [(path, round(took, 2)) for path, _, took in results if took > SLOWEST]
    assert slow == [], f"slower than {SLOWEST} s: {slow}"


def test_lookups_deep_inside_a_request_do_not_wait_for_the_pool(monkeypatch):
    """With every pooled connection held (each by a request), the workspace's owner and the keys of a shared
    workspace are still found at once: those lookups have a connection of their own."""
    from app.core.protection import protection
    acc = _account()
    ws_id = _private_workspace(acc)
    monkeypatch.setattr(type(protection), "key", property(lambda self: b"k" * 32))
    held = []
    try:
        while len(held) < engine.pool.size() + engine.pool._max_overflow:
            held.append(engine.connect())
        for name, lookup in [("storage_owner", lambda: household.storage_owner(ws_id, acc.id)),
                             ("files_key_for_write", lambda: household.files_key_for_write(ws_id)),
                             ("files_key_by_id", lambda: household.files_key_by_id("no-such-key"))]:
            began = time.monotonic()
            lookup()
            assert time.monotonic() - began < SLOWEST, f"{name} waited for the pool"
    finally:
        for connection in held:
            connection.close()
    assert household.storage_owner(ws_id, acc.id) == acc.id
