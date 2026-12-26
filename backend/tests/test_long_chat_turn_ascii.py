"""eval/long-chat/lc_turn.py prints one JSON line in pure ASCII, so a Windows console with code page 1252 can print
answers in Persian, Arabic, Chinese or with emoji without the write failing. A stand-in engine on 127.0.0.1 streams
such an answer; the script runs with a cp1252 stdout and must end cleanly with the same text after decoding."""
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "eval" / "long-chat" / "lc_turn.py"
if not SCRIPT.exists():
    pytest.skip("the engine alone, without eval/", allow_module_level=True)

ANSWER = ("\u0633\u0644\u0627\u0645 \u0645\u0631\u062d\u0628\u0627 \u4f60\u597d \U0001F600 "
          "\u201cquoted\u201d \u2013 1\u202f234,50\u00a0\u20ac")


class _Engine(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        body = ANSWER.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("X-Chat-ID", "7")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def test_output_is_ascii_json_with_cp1252_console():
    server = HTTPServer(("127.0.0.1", 0), _Engine)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        env = dict(os.environ, PYTHONIOENCODING="cp1252")
        done = subprocess.run(
            [sys.executable, "-I", str(SCRIPT), "--api", f"http://127.0.0.1:{server.server_port}",
             "--token", "test", "--ws", "1", "--msg", "hello", "--deadline", "20"],
            capture_output=True, env=env, timeout=60)
    finally:
        server.shutdown()
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    assert done.stdout.isascii()
    out = json.loads(done.stdout.decode("ascii"))
    assert out["ok"] is True and out["status_code"] == 200 and out["chat_id"] == "7"
    assert out["text"] == ANSWER
