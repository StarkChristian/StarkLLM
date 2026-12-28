"""The session of a paired phone (owner, 22 Nov 2026): only the desktop app gets it, and a new password ends it."""
import os
import sys

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(__file__))

from app.api import auth
from app.api.auth import UserCreate, ChangePasswordRequest
from app.db.models import User
from app.db.session import Base, get_db
from app_requests import app_request


@pytest.fixture()
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(auth.settings, "SECRET_KEY", "b" * 64)
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


def _user(db, name="anna"):
    auth.register(UserCreate(username=name, password="secret123"), db=db)
    return db.query(User).filter(User.username == name).first()


def test_only_the_desktop_app_gets_a_phone_session(db):
    anna = _user(db)
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)
    url, bearer = "/api/v1/auth/phone-session", {"Authorization": "Bearer " + auth.session_token(anna)}
    app.dependency_overrides[get_db] = lambda: db
    try:
        assert client.post(url, headers=bearer).status_code == 403
        assert client.post(url, headers={**bearer, "X-StarkLLM-App": "nope"}).status_code == 403
        assert app_request(client, "POST", url).status_code == 401, "the app needs the account's session too"
        tok = app_request(client, "POST", url, headers=bearer).json()["access_token"]
    finally:
        app.dependency_overrides.pop(get_db, None)
    assert auth.get_current_user(token=tok, db=db).username == "anna"


def test_a_new_password_ends_the_phone_session_and_the_windows_one(db):
    anna = _user(db)
    phone = auth.phone_session(current_user=anna)["access_token"]
    window = auth.session_token(anna)
    new = auth.change_password(ChangePasswordRequest(new_password="another456", current_password="secret123"), current_user=anna, db=db)
    for ended in (phone, window, auth.create_access_token(data={"sub": "anna"})):
        with pytest.raises(HTTPException) as e:
            auth.get_current_user(token=ended, db=db)
        assert e.value.status_code == 401
    assert auth.get_current_user(token=new["access_token"], db=db).username == "anna"


def test_a_phone_session_lasts_90_days_and_the_desktop_app_renews_it_with_the_phone_session(db):
    import time
    import jwt
    anna = _user(db)
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)
    url = "/api/v1/auth/phone-session"
    app.dependency_overrides[get_db] = lambda: db
    try:
        first = app_request(client, "POST", url, headers={"Authorization": "Bearer " + auth.session_token(anna)}).json()["access_token"]
        renewed = app_request(client, "POST", url, headers={"Authorization": "Bearer " + first}).json()["access_token"]
        assert client.post(url, headers={"Authorization": "Bearer " + first}).status_code == 403, "only the desktop app renews it"
    finally:
        app.dependency_overrides.pop(get_db, None)
    for tok in (first, renewed):
        claims = jwt.decode(tok, options={"verify_signature": False})
        assert claims["kind"] == auth.PHONE_KIND
        assert abs(claims["exp"] - time.time() - 90 * 86400) < 120
    assert auth.get_current_user(token=renewed, db=db).username == "anna"
