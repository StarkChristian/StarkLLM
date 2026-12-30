"""/v1/chat/completions (other programs, Settings > Other apps) reads the documents and waits for the whole answer in a
thread, not on the event loop: while a slow answer is made, the desktop app's ping (GET /alive) and every other request
are still answered. Before, a non-streamed answer that took longer than two minutes (a slow PC, or the model loading)
left the ping unanswered, and the desktop app stopped the engine and started it again."""
import asyncio
import threading

import httpx

from app.api import openai_compat
from app.main import app
from app.services import document_access


def _blocked(monkeypatch, where):
    """The step `where` ("documents" or "answer") waits until released; returns (started, release)."""
    started, release = threading.Event(), threading.Event()

    def prepare(user_id, question):
        if where == "documents":
            started.set()
            assert release.wait(10)
        return {"system": "passages", "passages": [], "warnings": []}

    def generate_chat(**kwargs):
        if where == "answer":
            started.set()
            assert release.wait(10)
        return {"message": {"content": "done"}}

    monkeypatch.setattr(openai_compat, "_model_for", lambda req: ("m", True, False))
    monkeypatch.setattr(document_access, "prepare", prepare)
    monkeypatch.setattr(openai_compat.llm_service, "generate_chat", generate_chat)
    return started, release


def _alive_while_blocked(started, release):
    async def scenario():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost", timeout=15) as c:
            chat = asyncio.create_task(c.post("/v1/chat/completions", json={
                "model": "starkllm-rag", "messages": [{"role": "user", "content": "When is the rent due?"}]}))
            try:
                for _ in range(100):
                    if started.is_set():
                        break
                    await asyncio.sleep(0.05)
                assert started.is_set(), "the blocked step was not reached"
                r = await asyncio.wait_for(c.get("/alive"), timeout=3)
                assert r.status_code == 200 and r.json() == {"ok": True}
                assert not chat.done()
            finally:
                release.set()
            answer = await chat
        assert answer.status_code == 200, answer.text
        assert answer.json()["choices"][0]["message"]["content"].endswith("done")

    asyncio.run(scenario())


def test_ping_answers_while_the_answer_is_made(monkeypatch):
    app.dependency_overrides[openai_compat.require_key] = lambda: {"user_id": 1}
    try:
        _alive_while_blocked(*_blocked(monkeypatch, "answer"))
    finally:
        app.dependency_overrides.pop(openai_compat.require_key, None)


def test_ping_answers_while_the_documents_are_read(monkeypatch):
    app.dependency_overrides[openai_compat.require_key] = lambda: {"user_id": 1}
    try:
        _alive_while_blocked(*_blocked(monkeypatch, "documents"))
    finally:
        app.dependency_overrides.pop(openai_compat.require_key, None)
