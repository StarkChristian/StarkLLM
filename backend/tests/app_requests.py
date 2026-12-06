"""The desktop app's side of core/app_auth.py, for tests: written here from the protocol's description, not from the
engine's code, so both sides are checked against each other (desktop/test/engine-trust.test.js has the same values)."""
import hashlib
import hmac
import json
import os
import secrets

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import settings


def mac(secret, *parts):
    return hmac.new(secret.encode(), "\n".join(parts).encode(), hashlib.sha256)


def ask_proof(client, challenge=None, port=80, secret=None):
    secret = secret or settings.SECRET_KEY
    challenge = challenge or secrets.token_hex(32)
    r = client.post("/api/v1/engine/proof", json={"challenge": challenge})
    assert r.status_code == 200, r.text
    a = r.json()
    want = mac(secret, "starkllm-engine-proof-v1", challenge, a["nonce"], str(port)).hexdigest()
    return challenge, a["nonce"], a["proof"] == want


def signed(client, method, path, body=b"", secret=None, proof=None):
    secret = secret or settings.SECRET_KEY
    challenge, nonce = proof or ask_proof(client)[:2]
    tag = mac(secret, "starkllm-app-request-v1", method, path, challenge, nonce, hashlib.sha256(body).hexdigest()).hexdigest()
    return {"X-StarkLLM-App": f"{challenge}.{nonce}.{tag}", "Content-Type": "application/json"}


def seal(secret, challenge, nonce, path, value):
    iv = os.urandom(12)
    key = mac(secret, "starkllm-app-seal-v1", challenge, nonce).digest()
    return {"iv": iv.hex(), "data": AESGCM(key).encrypt(iv, json.dumps(value).encode(), path.encode()).hex()}


def app_request(client, method, path, body=None, sealed=None, headers=None, secret=None):
    """One request the way the desktop app makes it."""
    secret = secret or settings.SECRET_KEY
    proof = ask_proof(client)[:2]
    if sealed is not None:
        body = seal(secret, *proof, path, sealed)
    data = b"" if body is None else json.dumps(body).encode()
    h = {**signed(client, method, path, data, secret=secret, proof=proof), **(headers or {})}
    return client.request(method, path, content=data, headers=h)
