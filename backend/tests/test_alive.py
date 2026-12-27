"""The desktop app's ping (desktop/engine-watch-core.js): GET /alive answers at once, from the event loop, with nothing
but {"ok": true}, also while every thread of the pool is busy reading documents."""
import asyncio
import inspect
import threading

import anyio.to_thread
from fastapi.testclient import TestClient

from app import main
from app.main import app

client = TestClient(app)


def test_alive_answers_with_nothing_else():
    r = client.get("/alive")
    assert r.status_code == 200 and r.json() == {"ok": True}


def test_alive_is_answered_by_the_event_loop_not_by_a_thread():
    assert inspect.iscoroutinefunction(main.alive)


def test_alive_answers_while_every_thread_of_the_pool_is_busy():
    release = threading.Event()

    async def scenario():
        limiter = anyio.to_thread.current_default_thread_limiter()
        busy = [asyncio.create_task(anyio.to_thread.run_sync(release.wait)) for _ in range(int(limiter.total_tokens))]
        await asyncio.sleep(0.2)
        assert limiter.borrowed_tokens == limiter.total_tokens            # no thread left for a sync route
        try:
            import httpx
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as c:
                r = await asyncio.wait_for(c.get("/alive"), timeout=5)
            assert r.status_code == 200 and r.json() == {"ok": True}
        finally:
            release.set()
            await asyncio.gather(*busy)

    asyncio.run(scenario())
