"""Sessions are HS256 tokens signed with the engine's key: another algorithm, no signature, a session that has run out
or a phone session that was edited counts for nothing, in the account check and in the request size limit alike."""
import base64
import json
import os
import sys
from datetime import timedelta

import jwt
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.api import auth
from app.api.auth import UserCreate
from app.core import body_limit
from app.db.models import User
from app.db.session import Base

KEY = "k" * 64


@pytest.fixture()
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(auth.settings, "SECRET_KEY", KEY)
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    auth.register(UserCreate(username="anna", password="secret123"), db=session)
    yield session
    session.close()


def _anna(db):
    return db.query(User).filter(User.username == "anna").first()


def _b64(part: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(part, separators=(",", ":")).encode()).rstrip(b"=").decode()


def _claims(token: str) -> dict:
    return auth.unverified_claims(token)


def _refused(db, token: str):
    with pytest.raises(HTTPException) as e:
        auth.get_current_user(token=token, db=db)
    assert e.value.status_code == 401
    assert not body_limit._has_session("Bearer " + token)


def test_a_good_session_counts(db):
    token = auth.session_token(_anna(db))
    assert auth.get_current_user(token=token, db=db).username == "anna"
    assert body_limit._has_session("Bearer " + token)


@pytest.mark.parametrize("alg", ["HS384", "HS512"])
def test_another_algorithm_is_refused(db, alg):
    claims = _claims(auth.session_token(_anna(db)))
    _refused(db, jwt.encode(claims, KEY, algorithm=alg))


def test_a_session_without_a_signature_is_refused(db):
    claims = _claims(auth.session_token(_anna(db)))
    for alg in ("none", "None", "NONE"):
        _refused(db, _b64({"alg": alg, "typ": "JWT"}) + "." + _b64(claims) + ".")


def test_a_session_signed_with_another_key_is_refused(db):
    claims = _claims(auth.session_token(_anna(db)))
    _refused(db, jwt.encode(claims, "x" * 64, algorithm="HS256"))


def test_a_session_that_ran_out_is_refused(db):
    _refused(db, auth.session_token(_anna(db), timedelta(seconds=-5)))


def test_a_phone_session_cannot_widen_what_it_may_do(db, monkeypatch):
    anna = _anna(db)
    phone = auth.phone_session(current_user=anna)["access_token"]
    assert auth.is_phone_session("Bearer " + phone)
    assert auth.get_current_user(token=phone, db=db).username == "anna"

    # the same session with "kind" taken out, the signature kept: not a session at all
    head, _, rest = phone.partition(".")
    claims = _claims(phone)
    claims.pop("kind")
    _refused(db, head + "." + _b64(claims) + "." + rest.partition(".")[2])
    # signed again without the engine's key: neither
    _refused(db, jwt.encode(claims, "x" * 64, algorithm="HS256"))

    # the administrator's window session may create accounts, the same administrator's phone session may not
    monkeypatch.setattr(auth, "native_engine", lambda: True)
    assert auth.may_register(app_calls=False, authorization="Bearer " + auth.session_token(anna), db=db) is None
    with pytest.raises(HTTPException) as e:
        auth.may_register(app_calls=False, authorization="Bearer " + phone, db=db)
    assert e.value.status_code == 403


def test_reading_without_the_signature_never_raises_past_the_callers():
    assert auth.is_phone_session("Bearer not-a-token") is False
    assert auth.is_phone_session("") is False
    assert auth.is_phone_session("Bearer " + _b64({"alg": "HS256"}) + "." + base64.urlsafe_b64encode(b"[1]").decode() + ".x") is False
