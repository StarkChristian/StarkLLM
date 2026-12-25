"""Signing in: wrong passwords wait, keys of other programs end with the password, an example key makes no session."""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.api import auth, system
from app.api.auth import create_access_token, get_password_hash
from app.db import models
from app.db.session import SessionLocal
from app.main import app
from app.services import connections_service, document_health

client = TestClient(app)


@pytest.fixture
def user(monkeypatch):
    monkeypatch.setattr(auth.settings, "SECRET_KEY", "c" * 64)
    auth._forget_tries()
    db = SessionLocal()
    u = models.User(username="u" + uuid.uuid4().hex[:10], hashed_password=get_password_hash("secret123"), own_password=1)
    db.add(u)
    db.commit()
    db.refresh(u)
    yield u
    db.close()
    auth._forget_tries()


def _login(name, pw):
    return client.post("/api/v1/auth/login", data={"username": name, "password": pw})


def test_wrong_passwords_wait_and_the_right_one_still_comes_in(user, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(auth.time, "monotonic", lambda: now[0])
    codes = [_login(user.username, f"no{i}").status_code for i in range(8)]
    assert codes == [401] * 5 + [429] * 3
    r = _login(user.username, "secret123")
    assert r.status_code == 429 and "wait 1 seconds" in r.json()["detail"]
    waits = []
    for _ in range(12):
        now[0] += 61
        assert _login(user.username, "no").status_code == 401
        waits.append(auth._wait_for(str(user.id)))
    assert waits[:3] == [2, 4, 8] and max(waits) == 60, "never longer than a minute"
    now[0] += 61
    assert _login(user.username, "secret123").status_code == 200
    assert _login(user.username, "no").status_code == 401, "and it starts anew"
    # another account is not held up, and a name that does not exist answers the same way
    assert [_login("nobody-here", "x").status_code for _ in range(6)] == [401] * 5 + [429]


def test_the_keys_of_other_programs_end_with_the_password(user, tmp_path, monkeypatch):
    key = connections_service.create_key("editor", user.id)
    other = connections_service.create_key("editor", user.id + 100000)
    h = {"Authorization": "Bearer " + auth.session_token(user)}
    assert client.post("/api/v1/auth/change-password", json={"new_password": "another456", "current_password": "wrong"}, headers=h).status_code == 403
    assert len(connections_service.state(user.id)["keys"]) == 1
    assert client.post("/api/v1/auth/change-password", json={"new_password": "another456", "current_password": "secret123"}, headers=h).status_code == 200
    assert connections_service.state(user.id)["keys"] == []
    assert len(connections_service.state(user.id + 100000)["keys"]) == 1
    connections_service.delete_keys_of(user.id + 100000)
    assert key and other


@pytest.mark.parametrize("own", [None, 0])
def test_with_a_published_key_a_session_without_a_password_tag_counts_for_nothing(user, own, monkeypatch):
    db = SessionLocal()
    u = db.get(models.User, user.id)
    u.own_password, u.own_password_for = own, auth._of_password(u.hashed_password) if own == 0 else None
    db.commit()
    db.close()
    me = lambda: client.get("/api/v1/auth/me", headers={"Authorization": "Bearer " + create_access_token({"sub": user.username})}).status_code
    assert me() == 200, "a key of its own: the sessions of 2.7.0 run on"
    for key in ("starkllm_research_beta_secure_fallback_key_2026_change_in_production", "dev_secret_key_please_change_in_production"):
        monkeypatch.setattr(auth.settings, "SECRET_KEY", key)
        assert me() == 401


def test_the_health_view_does_not_unpack_a_huge_word_file(tmp_path, monkeypatch):
    import zipfile
    p = tmp_path / "bomb.docx"
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        with z.open("word/document.xml", "w") as f:
            for _ in range(120):
                f.write(b" " * (1024 * 1024))
    read = []
    real = zipfile.ZipFile.read
    monkeypatch.setattr(zipfile.ZipFile, "read", lambda self, n, *a: read.append(getattr(n, "filename", n)) or real(self, n, *a))
    out = document_health.inspect_docx(str(p))
    assert "too large" in out["error"] and "word/document.xml" not in read


def test_code_of_a_chat_never_runs_in_the_engine_without_docker(monkeypatch):
    monkeypatch.delenv("STARKLLM_CODE_RUNNER", raising=False)
    monkeypatch.setenv("STARKLLM_NATIVE_ENGINE", "1")
    assert system.code_runner_enabled() is False
    monkeypatch.setenv("STARKLLM_CODE_RUNNER", "on")
    assert system.code_runner_enabled() is False


def test_many_made_up_names_do_not_switch_off_the_wait_of_a_real_account(user, monkeypatch):
    now = [5000.0]
    monkeypatch.setattr(auth.time, "monotonic", lambda: now[0])
    for i in range(auth.UNKNOWN_NAMES_KEPT + 500):
        now[0] += 0.1
        auth._wrong_password("name junk%d" % i)
    now[0] += 120
    codes = [_login(user.username, f"no{i}").status_code for i in range(8)]
    assert codes == [401] * 5 + [429] * 3, "the real account is still counted"
    assert auth._wait_for(str(user.id)) > 0
    assert len(auth._unknown) == auth.UNKNOWN_NAMES_KEPT, "names that do not exist stay bounded, the oldest go"
    assert "name junk0" not in auth._unknown and "name junk%d" % (auth.UNKNOWN_NAMES_KEPT + 499) in auth._unknown


def test_wrong_passwords_over_all_names_are_limited_per_minute(user, monkeypatch):
    now = [9000.0]
    monkeypatch.setattr(auth.time, "monotonic", lambda: now[0])
    for i in range(auth.WRONG_PER_MINUTE):
        assert _login("sprayed%d" % i, "x").status_code == 401
    assert _login(user.username, "no").status_code == 401, "an account without wrong passwords still gets an answer"
    r = _login(user.username, "no")
    assert r.status_code == 429, "after the minute's limit, a name that already failed waits"
    now[0] += 61
    assert _login(user.username, "secret123").status_code == 200
