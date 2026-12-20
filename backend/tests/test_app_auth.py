"""The engine proves that it is ours, and takes requests of the desktop app once, for that request only."""
import json
import os
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(__file__))

from fastapi.testclient import TestClient

from app.core import app_auth, netguard
from app.core.config import settings
from app.main import app
from app_requests import app_request, ask_proof, mac, seal, signed

URL = "/api/v1/privacy/offline/desktop"
FALLBACK = "starkllm_research_beta_secure_fallback_key_2026_change_in_production"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "a" * 64)
    monkeypatch.setattr(netguard, "DATA_DIR", str(tmp_path))
    monkeypatch.delenv("STARKLLM_OFFLINE", raising=False)
    monkeypatch.delenv("STARKLLM_PUBLISHED_PORTS", raising=False)
    netguard.reset_for_tests()
    yield TestClient(app)
    netguard.reset_for_tests()


def test_the_engine_proves_that_it_knows_the_key_for_this_challenge_and_port(client):
    challenge, nonce, ok = ask_proof(client)
    assert ok
    assert ask_proof(client, challenge)[1] != nonce, "another nonce each time"
    assert not ask_proof(client, secret="b" * 64)[2]
    assert not ask_proof(client, port=5173)[2], "the port is the engine's own, not one somebody names"
    r = client.post("/api/v1/engine/proof", json={"challenge": "c" * 64}, headers={"Host": "localhost:5173"})
    assert r.json()["port"] == 80


def test_the_same_values_as_in_the_desktop_app():
    # desktop/test/engine-trust.test.js asserts the same
    assert mac("test-secret", "starkllm-engine-proof-v1", "1" * 64, "2" * 96, "5173").hexdigest() == \
        "f3e2a3b788d6ba6ab6c1e1f7273041a81283bcfa80f6a7005b0fdbd11ac59b4c"


@pytest.mark.parametrize("bad", ["", "x", "A" * 64, "a" * 63, "a" * 64 + "\n"])
def test_only_a_challenge_is_answered(client, bad):
    assert client.post("/api/v1/engine/proof", json={"challenge": bad}).status_code == 422


def test_the_public_fallback_secret_proves_nothing_and_allows_nothing(client, monkeypatch):
    proof = ask_proof(client)[:2]
    monkeypatch.setattr(settings, "SECRET_KEY", FALLBACK)
    assert client.post("/api/v1/engine/proof", json={"challenge": "a" * 64}).status_code == 403
    body = b'{"enabled": true}'
    assert client.put(URL, content=body, headers=signed(client, "PUT", URL, body, proof=proof)).status_code == 403


def test_a_request_of_the_app_counts_once(client):
    body = b'{"enabled": true}'
    h = signed(client, "PUT", URL, body)
    assert client.put(URL, content=body, headers=h).json()["offline"] is True
    assert client.put(URL, content=body, headers=h).status_code == 403, "not a second time"


def test_it_counts_for_this_method_path_and_content_only(client):
    body = b'{"enabled": true}'
    assert client.put(URL, content=b'{"enabled": false}', headers=signed(client, "PUT", URL, body)).status_code == 403
    assert client.put(URL, content=body, headers=signed(client, "POST", URL, body)).status_code == 403
    assert client.put(URL, content=body, headers=signed(client, "PUT", "/api/v1/auth/desktop-session", body)).status_code == 403
    assert client.put(URL, content=body, headers=signed(client, "PUT", URL, body, secret="b" * 64)).status_code == 403


def test_a_nonce_of_another_challenge_or_an_earlier_start_or_an_old_one_does_not_count(client, monkeypatch):
    body = b'{"enabled": true}'
    c1, n1 = ask_proof(client)[:2]
    assert client.put(URL, content=body, headers=signed(client, "PUT", URL, body, proof=("d" * 64, n1))).status_code == 403
    assert client.put(URL, content=body, headers=signed(client, "PUT", URL, body, proof=(c1, "e" * 96))).status_code == 403
    old = ask_proof(client)[:2]
    monkeypatch.setattr(app_auth, "_BOOT_KEY", b"x" * 32)
    assert client.put(URL, content=body, headers=signed(client, "PUT", URL, body, proof=old)).status_code == 403
    late = ask_proof(client)[:2]
    real = app_auth._now
    monkeypatch.setattr(app_auth, "_now", lambda: real() + app_auth.NONCE_SECONDS + 1)
    assert client.put(URL, content=body, headers=signed(client, "PUT", URL, body, proof=late)).status_code == 403


@pytest.mark.parametrize("path,method", [("/api/v1/auth/desktop-session", "POST"), ("/api/v1/auth/phone-session", "POST"), (URL, "PUT"),
                                         ("/api/v1/system/protection/unlock", "POST"), ("/api/v1/system/protection/lock", "POST"),
                                         ("/api/v1/mail/internal/passwords", "POST"), ("/api/v1/mail/internal/forget", "POST"),
                                         ("/api/v1/cloud-key/internal/set", "POST"), ("/api/v1/cloud-key/internal/forget", "POST"),
                                         ("/api/v1/cloud-key/internal/accounts", "POST")])
def test_the_values_of_older_versions_are_refused(client, path, method):
    """No downgrade: the static keys that were sent up to 2.7.0."""
    import hashlib
    import hmac
    old = {c: hmac.new(settings.SECRET_KEY.encode(), c.encode(), hashlib.sha256).hexdigest()
           for c in ("starkllm-desktop-session", "starkllm-protection-unlock", "starkllm-mail-secrets")}
    for value in old.values():
        r = client.request(method, path, json={"enabled": True, "key": "x", "passwords": {}, "ids": None},
                           headers={"X-Desktop-Key": value, "X-StarkLLM-Internal": value})
        assert r.status_code in (401, 403), f"{path}: {r.status_code}"


def test_what_the_app_encrypts_is_for_this_request_only(client):
    c, n = ask_proof(client)[:2]
    call = app_auth.AppCall("/p", c, n)
    box = app_auth.SealedBody(**seal(settings.SECRET_KEY, c, n, "/p", {"a": 1}))
    assert json.loads(call.open(box)) == {"a": 1}
    for other in (app_auth.AppCall("/q", c, n), app_auth.AppCall("/p", c, "f" * 96)):
        with pytest.raises(Exception) as e:
            other.open(box)
        assert e.value.status_code == 400
    assert "key" not in json.dumps(box.model_dump())


def test_in_docker_the_port_is_the_published_one(monkeypatch):
    req = lambda host: SimpleNamespace(client=SimpleNamespace(host=host), scope={"server": ("172.18.0.2", 8000)})
    monkeypatch.setenv("STARKLLM_PUBLISHED_PORTS", "8100,5273")
    monkeypatch.setattr(app_auth, "_frontend_addresses", lambda: {"172.18.0.3"})
    assert app_auth.port_of(req("172.18.0.1")) == 8100
    assert app_auth.port_of(req("172.18.0.3")) == 5273, "came through the web UI's container"
    monkeypatch.setenv("STARKLLM_PUBLISHED_PORTS", "")
    assert app_auth.port_of(req("127.0.0.1")) == 8000


def test_app_request_works_end_to_end(client):
    assert app_request(client, "PUT", URL, {"enabled": True}).json()["offline"] is True
