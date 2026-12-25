"""The rows "Search the web" and "Read web pages" (docs/design/safe-agent.md 5.1): set only by the desktop app, read by
deep research through services/web_access.py, never more than the privacy level allows."""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.api import auth
from app.api.auth import create_access_token, get_password_hash
from app.core import netguard
from app.db import models
from app.db.session import SessionLocal
from app.main import app
from app.services import web_access
from app_requests import app_request

client = TestClient(app)
URL = "/api/v1/privacy/web-access/desktop"


@pytest.fixture
def user(monkeypatch):
    monkeypatch.setattr(netguard, "level", lambda: "connected")
    monkeypatch.setattr(auth.settings, "SECRET_KEY", "a" * 64)
    name = f"web_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        uid = u.id
    finally:
        db.close()
    return uid, name, {"Authorization": f"Bearer {create_access_token({'sub': name})}"}


def test_ask_until_the_desktop_app_says_otherwise(user):
    uid, _, headers = user
    assert web_access.level(uid, "search") == "ask" and web_access.research_web_allowed(uid) == "ask"
    assert client.get("/api/v1/privacy/web-access", headers=headers).json() == {"search": "ask", "read": "ask", "research": "ask"}
    assert web_access.level(uid, "post") == "never"


def test_only_the_desktop_app_sets_the_rows(user):
    uid, name, headers = user
    body = {"account": name, "search": "allow", "read": "allow"}
    assert client.put(URL, json=body).status_code == 403
    assert client.put(URL, json=body, headers=headers).status_code == 403          # the page of the app cannot
    assert web_access.level(uid, "search") == "ask"
    assert app_request(client, "PUT", URL, body).json() == {"search": "allow", "read": "allow"}
    assert web_access.research_web_allowed(uid) == "allow"
    assert app_request(client, "PUT", URL, {"account": name, "search": "allow", "read": "never"}).status_code == 200
    assert web_access.research_web_allowed(uid) == "never"                          # the stricter of the two
    assert app_request(client, "PUT", URL, {"account": name, "search": "always", "read": "ask"}).status_code == 422
    assert app_request(client, "PUT", URL, {"account": "nobody-" + name, "search": "ask", "read": "ask"}).status_code == 404


def test_nothing_but_connected_lets_the_web_in(user, monkeypatch):
    uid, name, _ = user
    app_request(client, "PUT", URL, {"account": name, "search": "allow", "read": "allow"})
    for lvl in ("offline", "confidential"):
        monkeypatch.setattr(netguard, "level", lambda lvl=lvl: lvl)
        assert web_access.level(uid, "search") == "never" and web_access.research_web_allowed(uid) == "never"
