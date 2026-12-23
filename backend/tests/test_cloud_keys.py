"""The key of an online AI service (docs/cloud-key.md): in memory only, per account, for its own server. Every key here is made up."""
import logging
import os
import sys
import uuid
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api import chat as chat_module
from app.api import cloud_key
from app.api.auth import get_password_hash, session_token
from app.api.chat import ChatRequest
from app.api.chat_context import SummaryRequest
from app.core import netguard
from app.core.config import settings
from app.db import models
from app.db.session import SessionLocal, engine
from app.main import app, on_shutdown
from app.services import backup_service, chat_compaction, cloud_keys
from app_requests import app_request
from test_encrypted_backup import PASS, make, protect, world  # noqa: F401  (fixture and helpers)

KEY = "made-up-" + uuid.uuid4().hex
ADDRESS = "https://api.example.org/v1"
URL = "/api/v1/cloud-key/internal/"


def question(**kw):
    return ChatRequest(**{"workspace_id": 1, "message": "Hi", "provider": "openai_compatible", "base_url": ADDRESS, **kw})


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "a" * 64)
    cloud_keys.forget()
    db = SessionLocal()
    users = []
    for n in ("a", "b"):
        u = models.User(username=f"ck_{n}_{uuid.uuid4().hex[:8]}", hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Keys", user_id=u.id)
        db.add(ws)
        db.commit()
        users.append(SimpleNamespace(id=u.id, name=u.username, ws=ws.id, headers={"Authorization": f"Bearer {session_token(u)}"}))
    db.close()
    yield SimpleNamespace(client=TestClient(app), a=users[0], b=users[1])
    cloud_keys.forget()


def hand(env, user, **kw):
    return app_request(env.client, "POST", URL + "set", sealed={"user": user.id, "name": user.name, "address": ADDRESS, "key": KEY, **kw})


def test_only_the_desktop_app_hands_a_key_over_and_nobody_gets_it_back(env):
    plain = {"user": env.a.id, "name": env.a.name, "address": ADDRESS, "key": KEY}
    assert env.client.post(URL + "set", json=plain, headers=env.a.headers).status_code in (403, 422)
    assert app_request(env.client, "POST", URL + "set", plain).status_code == 422, "not without encryption"
    r = hand(env, env.a)
    assert r.json() == {"known": True, "taken": True} and KEY not in r.text
    routes = {route.path for route in cloud_key.router.routes}
    assert routes == {"/internal/set", "/internal/forget", "/internal/accounts"}
    assert hand(env, env.a, name="somebody else").json() == {"known": False, "taken": False}
    assert hand(env, env.a, key="two words").json()["taken"] is False
    bad = hand(env, env.a, key=KEY * 400)
    assert bad.status_code == 400 and KEY not in bad.text


def test_accounts_that_are_gone_are_named(env):
    body = {"accounts": {str(env.a.id): env.a.name, str(env.b.id): "renamed", "99999999": "gone"}}
    assert sorted(app_request(env.client, "POST", URL + "accounts", body).json()["unknown"]) == sorted([env.b.id, 99999999])


def test_the_key_is_attached_for_its_account_and_server_only(env):
    hand(env, env.a)
    attach = lambda user=env.a.id, **kw: cloud_keys.attach(question(**kw), user).api_key
    assert attach() == KEY
    assert attach(base_url="https://API.example.org:443/v2") == KEY, "the same server"
    assert attach(user=env.b.id) is None
    for other in ("http://api.example.org/v1", "https://api.example.org:8443/v1", "https://api.example.org.evil.example/v1",
                  "https://api.example.org@evil.example/v1", "https://evil.example\\@api.example.org/v1", "https://evil.example/api.example.org", None, ""):
        assert attach(base_url=other) is None, other
    assert attach(provider="ollama", base_url=None) is None
    assert attach(api_key="own-key") == "own-key", "a page without the desktop app sends its own"
    netguard.set_phone_request(True)
    try:
        assert attach() is None
    finally:
        netguard.set_phone_request(False)


def test_no_address_means_the_default_one(env):
    hand(env, env.a, address="")
    assert cloud_keys.attach(question(base_url=None), env.a.id).api_key == KEY
    assert cloud_keys.attach(question(base_url="https://api.openai.com/v1"), env.a.id).api_key == KEY
    assert cloud_keys.attach(question(), env.a.id).api_key is None


def test_a_key_no_header_can_carry_is_refused_without_showing_it():
    with pytest.raises(HTTPException) as e:
        cloud_keys.attach(question(api_key="made\nup"), 1)
    assert e.value.status_code == 400 and "made" not in e.value.detail
    assert cloud_keys.attach(question(api_key="  "), 1).api_key is None


def test_a_request_does_not_show_its_key():
    for req in (question(api_key=KEY), SummaryRequest(api_key=KEY), cloud_key.KeyIn(user=1, name="a", key=KEY)):
        assert KEY not in repr(req) and KEY not in str(req)


def test_a_question_uses_it_and_it_is_written_nowhere(env, monkeypatch, caplog):
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    seen = []

    def model(*a, stream=False, **k):
        seen.append(repr((a, k)))
        return iter(["Rome."]) if stream else {"message": {"content": "Rome."}}
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    caplog.set_level(logging.DEBUG)
    hand(env, env.a)
    body = {"message": "What is the capital of Italy?", "stream": False, "language": "en", "model": "m", "provider": "openai_compatible", "base_url": ADDRESS}
    r = env.client.post("/api/v1/chat/", headers=env.a.headers, json={**body, "workspace_id": env.a.ws})
    assert r.status_code == 200 and seen and KEY in seen[0]
    made = []
    monkeypatch.setattr(chat_compaction, "compact", lambda *a, **k: made.append(a) or {"ok": True})
    chat_id = int(r.headers["X-Chat-ID"])
    assert env.client.post(f"/api/v1/chat/{chat_id}/summary", headers=env.a.headers,
                           json={k: body[k] for k in ("model", "provider", "base_url")}).status_code == 200
    assert KEY in made[0]
    seen.clear()
    env.client.post("/api/v1/chat/", headers=env.b.headers, json={**body, "workspace_id": env.b.ws})
    assert seen and KEY not in "".join(seen), "another account"
    assert KEY not in r.text and KEY not in caplog.text
    with engine.connect() as c:
        for table in models.Base.metadata.sorted_tables:
            assert KEY not in repr(c.execute(table.select()).fetchall()), table.name


def test_signing_out_the_app_and_the_end_of_the_engine_forget_it(env, monkeypatch):
    from app.main import kb_service
    from app.services import mail_import, summaries
    from app.services.watch_service import watcher
    for service, name in ((kb_service, "stop_background_watcher"), (watcher, "stop"), (summaries, "stop"), (mail_import, "stop")):
        monkeypatch.setattr(service, name, lambda: None)     # the other tests of this run still need them
    has = lambda u: cloud_keys.attach(question(), u.id).api_key == KEY
    hand(env, env.a), hand(env, env.b)
    env.client.post("/api/v1/auth/logout", headers=env.a.headers)
    assert not has(env.a) and has(env.b)
    hand(env, env.a)
    app_request(env.client, "POST", URL + "forget", {"user": env.b.id})
    assert has(env.a) and not has(env.b)
    app_request(env.client, "POST", URL + "forget", {"user": None})
    assert not has(env.a)
    hand(env, env.a)
    on_shutdown()
    assert not has(env.a)


@pytest.mark.parametrize("protected", [False, True])
def test_a_backup_holds_no_key(env, world, tmp_path, protected):  # noqa: F811
    """Neither the engine's memory nor the desktop app's file goes into it, not even a file that lies in the engine's own
    folder of the same name (desktop/cloud-key.js writes it to `protection` of the app's profile folder)."""
    if protected:
        protect(world)
    world.fill()
    hand(env, env.a)
    for folder in (tmp_path / "protection", tmp_path / "data" / "protection"):
        folder.mkdir(exist_ok=True)
        (folder / "cloud-keys.json").write_text('{"accounts": {"1": {"sealed": "%s"}}}' % KEY, encoding="utf-8")
    dest = tmp_path / "unpacked"
    dest.mkdir()
    manifest = backup_service.extract_backup(make(world), PASS, str(dest))
    backup_service._forget_key(str(dest))     # the data key of the unpacked copy, kept in memory for a restore
    names = [p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()]
    assert "db/starkllm.db" in names and len(names) >= 3, "the backup was unpacked"
    assert not [n for n in names + list(manifest["files"]) if "cloud-key" in n]
    found = {n: at for n in names if (at := (dest / n).read_bytes().find(KEY.encode())) >= 0}
    assert not found, f"the key is in these files of the backup (file: position): {found}"
