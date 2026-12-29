"""Smaller rules for several accounts and for what the engine looks at."""
import inspect
import json
import socket
import uuid

import pytest
from urllib.parse import urlparse
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api import auth, chat, documents, studio
from app.api.auth import get_password_hash
from app.core import netguard
from app.core.protection import ProtectionState as Protection, protection
from app.db import models
from app.db.session import SessionLocal
from app.main import app

client = TestClient(app)


@pytest.fixture
def accounts(monkeypatch):
    monkeypatch.setattr(auth.settings, "SECRET_KEY", "c" * 64)
    db = SessionLocal()
    first = db.query(models.User).order_by(models.User.id).first()
    if first is None:
        first = models.User(username="first" + uuid.uuid4().hex[:8], hashed_password="x")
        db.add(first)
    first.own_password = 1
    other = models.User(username="u" + uuid.uuid4().hex[:10], hashed_password=get_password_hash("secret123"), own_password=1)
    db.add(other)
    db.commit()
    db.refresh(other)
    db.refresh(first)
    h = lambda u: {"Authorization": "Bearer " + auth.session_token(u)}
    yield h(first), h(other)
    db.close()


def test_only_the_administrator_clears_the_list_of_connections(accounts, monkeypatch):
    cleared = []
    monkeypatch.setattr(netguard, "clear_log", lambda: cleared.append(1))
    admin, other = accounts
    r = client.delete("/api/v1/privacy/network-log", headers=other)
    assert r.status_code == 403 and cleared == []
    assert client.delete("/api/v1/privacy/network-log", headers=admin).json() == {"ok": True} and cleared == [1]


def test_only_the_administrator_changes_the_tools_of_all(accounts, monkeypatch):
    from app.api import mcp
    done = []
    monkeypatch.setattr(mcp.mcp_service, "update_config", lambda c: done.append(c) or c)
    admin, other = accounts
    assert client.post("/api/v1/mcp/config", json={"enabled": False}, headers=other).status_code == 403
    assert client.post("/api/v1/mcp/config", json={"servers": [{"x": "y" * 70000}]}, headers=admin).status_code == 413
    assert done == []
    assert client.post("/api/v1/mcp/config", json={"enabled": True}, headers=admin).status_code == 200
    assert client.get("/api/v1/mcp/config", headers=other).status_code == 200 and done == [{"enabled": True}]


def test_reading_a_document_does_not_hold_the_other_requests():
    for f in (documents.get_document_facts, documents.get_document_content, documents.get_document_file, documents.reindex_document, studio.synthesize_studio):
        assert not inspect.iscoroutinefunction(f), f.__name__


class _Answer:
    def __init__(self, location=None):
        self.status_code, self.headers, self.raw, self.encoding = (302 if location else 200), ({"Location": location} if location else {}), None, "utf-8"

    def raise_for_status(self):
        pass

    def iter_content(self, n):
        yield b"page"

    def close(self):
        pass


@pytest.mark.parametrize("start, to, ok", [("http://invented.invalid/", "http://127.0.0.1:8000/x", False), ("http://invented.invalid/", "http://192.168.1.1/", False), ("http://invented.invalid/", "http://localhost/", False), ("http://invented.invalid/", "http://printer.local/", False),
                                           ("http://invented.invalid/", "//[::1]/", False), ("http://invented.invalid/", "/other", True), ("http://invented.invalid/", "https://www.invented.invalid/", True), ("http://192.168.1.5/a", "http://192.168.1.5/b", True)])
def test_a_page_of_the_internet_does_not_lead_to_this_pc_or_the_home_network(start, to, ok, monkeypatch):
    asked = []
    monkeypatch.setattr(netguard, "request", lambda m, url, **k: asked.append(url) or _Answer(to if len(asked) == 1 else None))
    kw = {} if netguard.classify(urlparse(start).hostname) == "internet" else {"internet_only": False}
    if ok:
        assert netguard.fetch(start, feature="web_import", **kw).content == b"page" and len(asked) == 2
    else:
        with pytest.raises(netguard.FetchLimit, match="this computer or the home network"):
            netguard.fetch(start, feature="web_import", **kw)
        assert asked == [start]


def test_every_way_to_look_up_a_name_is_refused_offline(monkeypatch):
    monkeypatch.setattr(netguard, "is_offline", lambda: True)
    seen = []
    netguard.uninstall()
    monkeypatch.setitem(netguard._real_byname, "gethostbyname", lambda h: seen.append(h) or "1.2.3.4")
    monkeypatch.setitem(netguard._real_byname, "gethostbyname_ex", lambda h: seen.append(h) or ("x", [], []))
    netguard.install()
    try:
        for f in (socket.gethostbyname, socket.gethostbyname_ex):
            with pytest.raises(OSError):
                f("invented.invalid")
        assert seen == []
        assert socket.gethostbyname("localhost") == "1.2.3.4"
    finally:
        netguard.uninstall()
        monkeypatch.undo()
        netguard.install()


def test_a_phone_is_not_answered_by_an_online_provider(monkeypatch):
    class Req:
        model, provider = "gpt-x", "openai"
    monkeypatch.setattr(netguard, "is_phone_request", lambda: True)
    with pytest.raises(HTTPException) as e:
        chat._chat_model(Req, "qwen2.5:7b")
    assert e.value.status_code == 403
    monkeypatch.setattr(netguard, "is_phone_request", lambda: False)
    assert chat._chat_model(Req, "qwen2.5:7b") == "gpt-x"


def test_a_state_of_the_protection_that_cannot_be_read_stays_locked(tmp_path):
    p = Protection(str(tmp_path))
    assert p.enabled is False
    for text in ("{", "", "[1"):
        (tmp_path / "state.json").write_text(text)
        p = Protection(str(tmp_path))
        assert p.enabled and p.locked
    (tmp_path / "state.json").write_text(json.dumps({"version": 1, "enabled": False}))
    assert p.enabled is False, "looked at again when it can be read"
    assert protection is not p
