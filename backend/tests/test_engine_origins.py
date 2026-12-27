"""Which pages may use the engine (app/core/origins.py): the engine's own page and the published ports always, by their
whole origin including the port; development servers only with STARKLLM_DEV=1."""
from fastapi.testclient import TestClient

from app.core import origins
from app.main import app

client = TestClient(app)
LOCAL = {"localhost", "127.0.0.1", "::1", "testserver"}
SESSION = "/api/v1/auth/desktop-session"


def _blocked(r):
    return r.status_code == 403 and "other web sites" in r.json().get("detail", "")


def test_the_engines_own_page_counts_by_its_whole_origin(monkeypatch):
    monkeypatch.delenv("STARKLLM_PUBLISHED_PORTS", raising=False)
    monkeypatch.delenv("STARKLLM_DEV", raising=False)
    assert origins.may_use("http://127.0.0.1:15173", "127.0.0.1:15173", LOCAL)
    assert not origins.may_use("http://127.0.0.1:9999", "127.0.0.1:15173", LOCAL)       # another port of this PC
    assert not origins.may_use("https://127.0.0.1:15173", "127.0.0.1:15173", LOCAL)     # another scheme
    assert not origins.may_use("http://localhost:15173", "127.0.0.1:15173", LOCAL)      # another host name
    assert not origins.may_use("http://evil.example:15173", "evil.example:15173", LOCAL)
    for odd in ("null", "", "file://", "http://127.0.0.1:15173/x", "http://user@127.0.0.1:15173", "http://127.0.0.1:99999"):
        assert not origins.may_use(odd, "127.0.0.1:15173", LOCAL), odd


def test_dev_servers_only_in_dev_mode(monkeypatch):
    monkeypatch.delenv("STARKLLM_PUBLISHED_PORTS", raising=False)
    monkeypatch.delenv("STARKLLM_DEV", raising=False)
    for origin in ("http://localhost:5174", "http://localhost:3000", "http://localhost:8080", "http://localhost"):
        assert not origins.allowed_cors(origin) and not origins.may_use(origin, "localhost:8000", LOCAL), origin
    monkeypatch.setenv("STARKLLM_DEV", "1")
    for origin in ("http://localhost:5173", "http://localhost:5174", "http://127.0.0.1:3000", "http://localhost:8080", "http://localhost"):
        assert origins.allowed_cors(origin) and origins.may_use(origin, "localhost:8000", LOCAL), origin
    assert not origins.allowed_cors("http://localhost:9999")


def test_the_published_ports_of_docker_count(monkeypatch):
    monkeypatch.delenv("STARKLLM_DEV", raising=False)
    monkeypatch.setenv("STARKLLM_PUBLISHED_PORTS", "8000,5173")
    assert origins.may_use("http://localhost:5173", "localhost:8000", LOCAL)     # the web UI (or Vite) on the published port
    assert origins.may_use("http://127.0.0.1:5173", "127.0.0.1:8000", LOCAL)
    assert not origins.may_use("http://localhost:3000", "localhost:8000", LOCAL)
    assert not origins.allowed_cors("http://evil.example:5173")


def test_cors_answers_only_allowed_origins(monkeypatch):
    monkeypatch.delenv("STARKLLM_PUBLISHED_PORTS", raising=False)
    monkeypatch.delenv("STARKLLM_DEV", raising=False)
    r = client.options("/health", headers={"origin": "http://localhost:3000", "host": "localhost:8000"})
    assert "access-control-allow-origin" not in r.headers
    monkeypatch.setenv("STARKLLM_DEV", "1")
    r = client.options("/health", headers={"origin": "http://localhost:3000", "host": "localhost:8000"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_a_change_from_another_port_of_this_pc_is_refused(monkeypatch):
    monkeypatch.delenv("STARKLLM_PUBLISHED_PORTS", raising=False)
    monkeypatch.delenv("STARKLLM_DEV", raising=False)
    assert _blocked(client.post(SESSION, headers={"origin": "http://localhost:8080", "host": "localhost:8000"}))
    assert not _blocked(client.post(SESSION, headers={"origin": "http://localhost:8000", "host": "localhost:8000"}))
    assert not _blocked(client.post(SESSION, headers={"host": "localhost:8000"}))          # programs send no Origin
