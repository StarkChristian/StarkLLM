"""One person on their own PC should not have to sign up (roadmap phase 1, easy install)."""
import os
import sys

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(__file__))

from app.api import auth
from app.api.auth import UserCreate
from app.db.models import User
from app.db.session import Base
from app_requests import app_request, ask_proof, signed


@pytest.fixture()
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(auth.settings, "SECRET_KEY", "a" * 64)
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


@pytest.fixture()
def client(db, monkeypatch):
    from fastapi.testclient import TestClient
    from app.db.session import get_db
    from app.main import app
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.pop(get_db, None)


URL = "/api/v1/auth/desktop-session"


def test_a_fresh_install_gets_a_local_session_without_sign_up(db, client):
    t1 = app_request(client, "POST", URL).json()
    assert t1["access_token"]
    assert [u.username for u in db.query(User).all()] == ["local"]
    t2 = app_request(client, "POST", URL).json()
    assert db.query(User).count() == 1, "the same local user is reused"
    assert t2["access_token"]


def test_a_wrong_key_is_refused(db, client):
    assert client.post(URL).status_code == 403
    assert client.post(URL, headers={"X-StarkLLM-App": "nope"}).status_code == 403
    assert client.post(URL, headers=signed(client, "POST", URL, secret="b" * 64)).status_code == 403
    assert db.query(User).count() == 0


def test_the_public_fallback_secret_never_allows_a_desktop_session(db, client, monkeypatch):
    proof = ask_proof(client)[:2]
    monkeypatch.setattr(auth.settings, "SECRET_KEY", "starkllm_research_beta_secure_fallback_key_2026_change_in_production")
    assert client.post(URL, headers=signed(client, "POST", URL, proof=proof)).status_code == 403
    assert db.query(User).count() == 0


def test_existing_accounts_keep_the_login(db, client):
    auth.register(UserCreate(username="alice", password="secret123"), db=db)
    assert app_request(client, "POST", URL).status_code == 409


def test_nobody_can_register_as_local(db):
    with pytest.raises(HTTPException) as e:
        auth.register(UserCreate(username="Local", password="secret123"), db=db)
    assert e.value.status_code == 400
