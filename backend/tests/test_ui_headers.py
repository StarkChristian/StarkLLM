"""The API's description pages are off, and the UI and the engine's answers carry a Content-Security-Policy header."""
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from fastapi.testclient import TestClient

PROBE = """
import os, sys
sys.path.insert(0, %r)
from fastapi.testclient import TestClient
from app.main import app, UI_CSP
c = TestClient(app)
out = []
for p in ("/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect", "/", "/assets/a.js"):
    r = c.get(p, headers={"host": "127.0.0.1"})
    out.append((p, r.status_code, "UI" if "marker-of-the-ui" in r.text else "-", r.headers.get("content-security-policy") == UI_CSP))
print(repr(out))
"""


def run(tmp_path, **env):
    ui = tmp_path / "ui"
    (ui / "assets").mkdir(parents=True, exist_ok=True)
    (ui / "index.html").write_text("<!doctype html><title>marker-of-the-ui</title>")
    (ui / "assets" / "a.js").write_text("1")
    work = tmp_path / "work"
    (work / "data").mkdir(parents=True, exist_ok=True)
    e = {**os.environ, "STARKLLM_STATIC_DIR": str(ui), "PYTHONPATH": os.pathsep.join(sys.path), **env}
    e.pop("PYTEST_CURRENT_TEST", None)
    r = subprocess.run([sys.executable, "-c", PROBE % str(BACKEND)], cwd=work, env=e, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return {p: (status, ui_page, csp) for p, status, ui_page, csp in eval(r.stdout.strip().splitlines()[-1])}


def test_the_engine_serves_no_description_pages_and_the_ui_with_its_policy(tmp_path):
    got = run(tmp_path, STARKLLM_API_DOCS="")
    for p in ("/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"):
        assert got[p] == (200, "UI", True), f"{p} is the app itself, not a page of the API"
    assert got["/"] == (200, "UI", True)
    assert got["/assets/a.js"][2] is True


def test_a_developer_can_turn_them_on(tmp_path):
    got = run(tmp_path, STARKLLM_API_DOCS="1")
    assert got["/docs"][1] == "-" and got["/openapi.json"][1] == "-"


def test_answers_of_the_api_are_data_not_pages():
    from app.main import DATA_CSP, app
    r = TestClient(app).get("/health")
    assert r.headers["content-security-policy"] == DATA_CSP and "default-src 'none'" in DATA_CSP
    assert r.headers["x-content-type-options"] == "nosniff"


def test_the_header_is_the_policy_of_the_built_page():
    from app.main import UI_CSP
    vite = BACKEND.parent / "frontend" / "vite.config.js"
    nginx = BACKEND.parent / "frontend" / "nginx.conf"
    if not vite.exists():
        pytest.skip("only the backend is here")
    block = re.search(r"const CSP = \[(.*?)\]\.join", vite.read_text(encoding="utf-8"), re.S).group(1)
    parts = re.findall(r'^\s*"([^"]+)",?$', block, re.M)
    assert UI_CSP == "; ".join(parts + ["frame-ancestors 'none'"])
    assert nginx.read_text(encoding="utf-8").count(f'add_header Content-Security-Policy "{UI_CSP}";') == 2
