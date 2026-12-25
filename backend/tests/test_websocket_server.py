"""The engine's server speaks WebSocket (live voice, docs/design/live-voice.md section 9): uvicorn with the websockets
package from requirements.txt, on this PC only. No network beyond the loopback."""
import asyncio
import socket
import threading
import time

import uvicorn
import websockets
from fastapi import FastAPI, WebSocket


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_websockets_is_pinned_where_the_engine_packages_install_from():
    from pathlib import Path
    wanted = (Path(__file__).resolve().parents[1] / "requirements.txt").read_text(encoding="utf-8").splitlines()
    assert f"websockets=={websockets.__version__}" in wanted


def test_uvicorn_answers_a_websocket_on_the_loopback():
    app = FastAPI()

    @app.websocket("/echo")
    async def echo(ws: WebSocket):
        await ws.accept()
        data = await ws.receive_bytes()
        await ws.send_text(f"{len(data)} bytes")
        await ws.close()

    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, ws="websockets", log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.05)
        assert server.started

        async def talk():
            async with websockets.connect(f"ws://127.0.0.1:{port}/echo") as ws:
                await ws.send(b"\0" * 3200)           # 100 ms of 16 kHz mono PCM16
                return await ws.recv()
        assert asyncio.run(talk()) == "3200 bytes"
    finally:
        server.should_exit = True
        thread.join(timeout=5)
