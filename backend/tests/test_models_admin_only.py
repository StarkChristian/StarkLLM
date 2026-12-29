"""AI models are shared by all accounts of a PC: only the administrator installs and deletes them (up to 2.7.0 every
signed-in account could delete a model the others were using)."""
import uuid

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api import models_router
from app.api.auth import create_access_token, get_password_hash
from app.db.models import User
from app.db.session import Base, SessionLocal
from app.main import app

client = TestClient(app)
API = "/api/v1/chat/models"


@pytest.fixture()
def db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


def _user(db, name):
    user = User(username=name, hashed_password="x")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


# ---------------------------------------------------------------- who may

def test_the_first_account_manages_the_models_and_the_others_do_not(db):
    anna, ben, cem = _user(db, "anna"), _user(db, "ben"), _user(db, "cem")
    assert models_router.can_manage_models(anna, db)
    assert not models_router.can_manage_models(ben, db)
    assert not models_router.can_manage_models(cem, db)


def test_everyone_else_is_refused_with_a_reason(db):
    anna, ben = _user(db, "anna"), _user(db, "ben")
    assert models_router.models_admin(current_user=anna, db=db) is anna
    with pytest.raises(HTTPException) as e:
        models_router.models_admin(current_user=ben, db=db)
    assert e.value.status_code == 403 and "administrator" in e.value.detail


def test_first_local_account_can_manage_models(db):
    local, anna, ben = _user(db, "local"), _user(db, "anna"), _user(db, "ben")
    assert models_router.can_manage_models(local, db)
    assert models_router.can_manage_models(anna, db)          # the local one cannot be signed in to any more
    assert not models_router.can_manage_models(ben, db)
    assert models_router.models_admin(current_user=anna, db=db) is anna
    with pytest.raises(HTTPException):
        models_router.models_admin(current_user=ben, db=db)


def test_a_local_account_made_later_gets_nothing(db):
    anna, local = _user(db, "anna"), _user(db, "local")
    assert models_router.can_manage_models(anna, db)
    assert not models_router.can_manage_models(local, db)


# ---------------------------------------------------------------- the routes

@pytest.fixture()
def headers():
    name = f"models_{uuid.uuid4().hex[:6]}"
    session = SessionLocal()
    try:
        session.add(User(username=name, hashed_password=get_password_hash("x" * 12)))
        session.commit()
    finally:
        session.close()
    return {"Authorization": f"Bearer {create_access_token({'sub': name})}"}


@pytest.fixture()
def ollama(monkeypatch):
    calls = []
    monkeypatch.setattr(models_router.llm_service, "pull_model_stream", lambda name: calls.append(("pull", name)) or iter(['{"status":"success"}\n']))
    monkeypatch.setattr(models_router.llm_service, "delete_model", lambda name: calls.append(("delete", name)) or True)
    monkeypatch.setattr(models_router.llm_service, "get_available_models", lambda: ["qwen3:8b"])
    monkeypatch.setattr(models_router.llm_service, "get_detailed_models", lambda: [{"name": "qwen3:8b"}])
    return calls


def test_an_ordinary_account_neither_installs_nor_deletes(headers, ollama, monkeypatch):
    monkeypatch.setattr(models_router, "is_admin", lambda user, db: False)
    monkeypatch.setattr("app.api.system.is_admin", lambda user, db: False)
    assert client.post(f"{API}/pull", json={"model_name": "qwen3:8b"}, headers=headers).status_code == 403
    assert client.delete(f"{API}/qwen3:8b", headers=headers).status_code == 403
    assert ollama == []  # Ollama was not asked


def test_an_ordinary_account_still_sees_and_chooses_models(headers, ollama, monkeypatch):
    monkeypatch.setattr(models_router, "can_manage_models", lambda user, db: False)
    assert client.get(API, headers=headers).json() == {"models": ["qwen3:8b"], "places": {"qwen3:8b": "local"}}
    assert client.get(f"{API}/hardware", headers=headers).json()["can_manage"] is False


def test_the_administrator_installs_and_deletes(headers, ollama, monkeypatch):
    monkeypatch.setattr(models_router, "can_manage_models", lambda user, db: True)
    monkeypatch.setattr("app.api.system.is_admin", lambda user, db: True)
    assert client.get(f"{API}/hardware", headers=headers).json()["can_manage"] is True
    assert client.post(f"{API}/pull", json={"model_name": "qwen3:8b"}, headers=headers).status_code == 200
    assert client.delete(f"{API}/qwen3:8b", headers=headers).status_code == 200
    assert ollama == [("pull", "qwen3:8b"), ("delete", "qwen3:8b")]


def test_without_signing_in_nothing_works(ollama):
    assert client.post(f"{API}/pull", json={"model_name": "qwen3:8b"}).status_code == 401
    assert client.delete(f"{API}/qwen3:8b").status_code == 401
    assert ollama == []
