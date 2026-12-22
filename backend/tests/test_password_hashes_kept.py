"""Passwords saved by an earlier version still sign in after the password library (passlib, argon2-cffi) is updated.

The hashes below were made by StarkLLM 2.8.5's own code (app.api.auth.get_password_hash) with passlib 1.7.4 and
argon2-cffi 25.1.0, the versions it ships, and by its fallback (pbkdf2_sha256, used when argon2 cannot be loaded).
They are fixed strings on purpose: a new library must read what is already stored in the users' databases."""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.api import auth
from app.db import models
from app.db.session import SessionLocal
from app.main import app

PASSWORD = "Fixture-pass 1"
OTHER = "P\u00e4sswort \u0645\u0631\u062d\u0628\u0627 72chars"   # umlaut and Arabic letters
SAVED = {
    "argon2": "$argon2id$v=19$m=65536,t=3,p=4$5rz3PicEICRESOkdg1CqtQ$yZ5WPdf0dXhHmfB6r8WI4efsz/trXkuUtP32BS8+/CE",
    "pbkdf2_sha256": "$pbkdf2-sha256$29000$Ycw5B.C8F4KQUqpVCsH4vw$yCgtFIFQ19Gz48zyHuMOT/bUOPE2ocpKXAEizmdkKrA",
}
SAVED_OTHER = "$argon2id$v=19$m=65536,t=3,p=4$r1UqBWCsVQqhtJbyPuc8Zw$C6W/h+iLJQHiICN7Zwi6rUAurKhOMY1ViUbwbqKv5Uo"


@pytest.mark.parametrize("scheme", sorted(SAVED))
def test_a_saved_hash_still_verifies(scheme):
    assert auth.verify_password(PASSWORD, SAVED[scheme])
    assert not auth.verify_password(PASSWORD + "x", SAVED[scheme])


def test_a_saved_hash_of_letters_from_other_scripts_still_verifies():
    assert auth.verify_password(OTHER, SAVED_OTHER)
    assert not auth.verify_password(PASSWORD, SAVED_OTHER)


def test_new_hashes_are_argon2_with_the_same_settings():
    """A new hash has the form 2.8.5 can read too (going back to an older version keeps the password working)."""
    new = auth.get_password_hash(PASSWORD)
    assert new.startswith("$argon2id$v=19$m=65536,t=3,p=4$")
    assert auth.verify_password(PASSWORD, new)


@pytest.mark.parametrize("scheme", sorted(SAVED))
def test_an_account_with_a_saved_hash_signs_in(scheme, monkeypatch):
    monkeypatch.setattr(auth.settings, "SECRET_KEY", "k" * 64)
    name = f"kept_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        db.add(models.User(username=name, hashed_password=SAVED[scheme]))
        db.commit()
    finally:
        db.close()
    client = TestClient(app)
    ok = client.post("/api/v1/auth/login", data={"username": name, "password": PASSWORD})
    assert ok.status_code == 200, ok.text
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer " + ok.json()["access_token"]}).status_code == 200
    assert client.post("/api/v1/auth/login", data={"username": name, "password": "wrong-one"}).status_code == 401
