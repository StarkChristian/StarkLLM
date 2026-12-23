"""Smaller rules of 2.7.1: an interrupted reading, the order of mail accounts, an empty key, the proof of a busy engine."""
import asyncio
import subprocess
import sys
import time
from pathlib import Path

import pytest

from app.api import documents, engine_proof
from app.core import app_auth
from app.db import models
from app.db.session import SessionLocal

BACKEND = Path(__file__).resolve().parents[1]


def _doc(tmp_path, name):
    db = SessionLocal()
    u = models.User(username=f"{name}{time.time_ns()}", hashed_password="x")
    db.add(u)
    db.commit()
    ws = models.Workspace(name="W", user_id=u.id)
    db.add(ws)
    db.commit()
    p = tmp_path / f"{name}.txt"
    p.write_text("A letter about the rent of March with enough words.")
    d = models.Document(workspace_id=ws.id, filename=p.name, filepath=str(p), file_type="txt", status="embedding")
    db.add(d)
    db.commit()
    out = d.id, ws.id, u.id, str(p)
    db.close()
    return out


def _state(doc_id):
    db = SessionLocal()
    try:
        d = db.get(models.Document, doc_id)
        return d.status, d.index_attempts
    finally:
        db.close()


@pytest.mark.filterwarnings("ignore::pytest.PytestUnhandledThreadExceptionWarning")
def test_a_long_book_that_is_cut_off_every_evening_is_not_given_up(tmp_path, monkeypatch):
    doc_id, ws, user, path = _doc(tmp_path, "book")
    other = []

    def stored(self, collection, *a, **kw):      # the PC is switched off while the passages are embedded
        other.append(1)
        raise SystemExit
    monkeypatch.setattr(type(documents.rag_service), "_embed_and_store", stored)
    for _ in range(documents.MAX_RESUMES + 3):
        documents.resume_interrupted_indexing()
        assert _state(doc_id) == ("embedding", 0)
    assert len(other) >= documents.MAX_RESUMES + 3
    # cut off while it is read: counted, and given up
    monkeypatch.setattr(type(documents.rag_service), "_process_file_to_chunks", lambda self, p: (_ for _ in ()).throw(SystemExit()))
    for _ in range(documents.MAX_RESUMES + 1):
        documents.resume_interrupted_indexing()
    assert _state(doc_id)[0] == "failed"


def test_a_new_mail_account_comes_last(monkeypatch):
    import inspect
    from app.api import mail
    assert "order_by(models.MailAccount.created_at, models.MailAccount.id)" in inspect.getsource(mail.list_accounts)
    from datetime import datetime, timedelta
    db = SessionLocal()
    u = models.User(username=f"m{time.time_ns()}", hashed_password="x")
    db.add(u)
    db.commit()
    ws = models.Workspace(name="W", user_id=u.id)
    db.add(ws)
    db.commit()
    base = 1_500_000 + time.time_ns() % 1_000_000
    for k, number in enumerate((base + 30, base + 10, base + 20)):
        db.add(models.MailAccount(id=number, user_id=u.id, workspace_id=ws.id, host=f"h{k}", port=993, security="ssl", username="x", folders="[]",
                                  created_at=datetime(2026, 1, 1) + timedelta(days=k), state="{}"))
    db.commit()
    assert [a["id"] for a in mail.list_accounts(db=db, user=u)["accounts"]] == [base + 30, base + 10, base + 20]
    db.close()


@pytest.mark.parametrize("key, ok", [("", False), ("  ", False), ("a" * 64, True), (None, True)])
def test_the_engine_does_not_start_with_an_empty_key(key, ok, tmp_path):
    import os
    env = {k: v for k, v in os.environ.items() if k != "SECRET_KEY"}
    env["PYTHONPATH"] = str(BACKEND) + os.pathsep + env.get("PYTHONPATH", "")
    if key is not None:
        env["SECRET_KEY"] = key
    r = subprocess.run([sys.executable, "-c", "from app.core.config import settings"], env=env, cwd=tmp_path, capture_output=True, text=True, timeout=120)
    assert (r.returncode == 0) == ok, r.stderr
    assert ok or "SECRET_KEY is empty" in r.stderr


class _Request:
    class client:
        host = "172.18.0.3"


def test_the_proof_of_a_docker_engine_needs_no_worker_thread_and_looks_up_now_and_then(monkeypatch):
    import anyio
    import threading
    monkeypatch.setenv("STARKLLM_PUBLISHED_PORTS", "8000,5173")
    monkeypatch.setattr(app_auth.settings, "SECRET_KEY", "c" * 64)
    monkeypatch.setattr(app_auth, "_addresses", (None, set()))
    lookups = []
    real = app_auth.netguard._real_getaddrinfo
    # only the lookups of "frontend" count: a thread another test left running (a model download) may look up its own
    # host at the same time, and it gets the real answer (native tests on Windows, 20 Dec 2026: 3 lookups instead of 1)
    monkeypatch.setattr(app_auth.netguard, "_real_getaddrinfo", lambda host, *a, **kw: real(host, *a, **kw) if host != "frontend" else
                        (lookups.append(threading.current_thread().name) or [(0, 0, 0, "", ("172.18.0.3", 0))]))
    release = threading.Event()

    async def main():
        limiter = anyio.to_thread.current_default_thread_limiter()
        limiter.total_tokens = 2
        busy = [asyncio.create_task(anyio.to_thread.run_sync(release.wait)) for _ in range(4)]      # every worker thread is taken
        await asyncio.sleep(0.1)
        answers = [await asyncio.wait_for(engine_proof.proof(app_auth.Challenge(challenge="ab" * 32), _Request), 5) for _ in range(5)]
        release.set()
        await asyncio.gather(*busy)
        return answers
    try:
        answers = asyncio.run(main())
    finally:
        release.set()
    assert {a["port"] for a in answers} == {5173}
    assert len(lookups) == 1 and lookups[0].startswith("proof")
    monkeypatch.setattr(app_auth, "ADDRESS_SECONDS", 0)
    app_auth._frontend_addresses()
    assert len(lookups) == 2, "an address counts for some seconds only"


def test_no_file_of_a_library_is_shipped_in_the_image():
    docker = (BACKEND / "Dockerfile").read_text(encoding="utf-8")
    assert docker.index("ENV ORT_DISABLE_TELEMETRY=1") < docker.index("RUN pip install")
    model = docker[docker.index("RUN python -c"):docker.index("# Nothing that a library writes")]
    assert "rm -rf /root/.cache/Microsoft" in model
    check = docker[docker.index("# Nothing that a library writes"):]
    assert "-iname deviceid" in check and "| grep ." in check and check.index("RUN !") < check.index("COPY ./app")
