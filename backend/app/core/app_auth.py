"""How the desktop app and its engine know each other (desktop/engine-trust.js is the other side).

Both know the engine's SECRET_KEY; it never travels.

1. The app sends a random challenge; the engine answers with a nonce and
   HMAC(SECRET_KEY, "starkllm-engine-proof-v1", challenge, nonce, port). The port is the one the engine itself listens
   on, so the answer counts for the address the app asked and for no other.
2. A request of the app carries X-StarkLLM-App: <challenge>.<nonce>.<HMAC(SECRET_KEY, "starkllm-app-request-v1", method,
   path, challenge, nonce, SHA-256 of the body)>. It is good for that one request, once, for a minute, at this start of
   the engine.
3. The data key and the mail passwords are encrypted for that request (AES-256-GCM, key from the same HMAC): only the
   engine reads them.

Only with a SECRET_KEY of the installation's own, not with one that is published as an example."""
import hashlib
import hmac
import os
import re
import secrets
import socket
import threading
import time
from typing import Optional

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import HTTPException, Request
from pydantic import BaseModel, Field

from app.core import netguard
from app.core.config import settings

PROOF_CONTEXT = "starkllm-engine-proof-v1"
REQUEST_CONTEXT = "starkllm-app-request-v1"
SEAL_CONTEXT = "starkllm-app-seal-v1"
NONCE_SECONDS = 60
# published as examples (docker-compose.yml, .env.example of earlier versions)
EXAMPLE_SECRETS = ("starkllm_research_beta_secure_fallback_key", "dev_secret_key_please_change")
HEX64 = re.compile(r"[0-9a-f]{64}")
NONCE = re.compile(r"[0-9a-f]{96}")

_BOOT_KEY = secrets.token_bytes(32)      # nonces count for this start of the engine
_used: dict = {}                         # nonces that were used, until they expire (only valid requests get in here)
_lock = threading.Lock()


def available() -> bool:
    return bool(settings.SECRET_KEY) and not settings.SECRET_KEY.startswith(EXAMPLE_SECRETS)


def _mac(context: str, *parts: str) -> bytes:
    return hmac.new(settings.SECRET_KEY.encode(), "\n".join((context, *parts)).encode(), hashlib.sha256).digest()


def _nonce_tag(stamp: str, rand: str, challenge: str) -> str:
    return hmac.new(_BOOT_KEY, f"{stamp}{rand}{challenge}".encode(), hashlib.sha256).hexdigest()[:40]


def _now() -> int:
    return int(time.monotonic())


def new_nonce(challenge: str) -> str:
    """16 hex time, 40 hex random, 40 hex tag: the engine keeps nothing until the nonce is used."""
    stamp, rand = f"{_now():016x}", secrets.token_hex(20)
    return stamp + rand + _nonce_tag(stamp, rand, challenge)


def _nonce_fresh(nonce: str, challenge: str) -> bool:
    stamp, rand, tag = nonce[:16], nonce[16:56], nonce[56:]
    if not hmac.compare_digest(tag, _nonce_tag(stamp, rand, challenge)):
        return False
    age = _now() - int(stamp, 16)
    return 0 <= age <= NONCE_SECONDS


def _use_once(nonce: str) -> bool:
    now = _now()
    with _lock:
        for old in [n for n, until in _used.items() if until < now]:
            del _used[old]
        if nonce in _used:
            return False
        _used[nonce] = now + NONCE_SECONDS + 5
        return True


# --- which port the request came to -------------------------------------------------------------------------------

def _published_ports() -> Optional[tuple]:
    """In Docker the engine cannot see the ports of the PC: docker-compose.yml names them ("8000,5173": API, web UI)."""
    m = re.fullmatch(r"\s*(\d{1,5})\s*,\s*(\d{1,5})\s*", os.getenv("STARKLLM_PUBLISHED_PORTS", ""))
    return (int(m.group(1)), int(m.group(2))) if m else None


ADDRESS_SECONDS = 5     # so long the looked-up addresses of the web UI's container count
_addresses = (None, set())   # (when, addresses)


def _frontend_addresses() -> set:
    global _addresses
    if addresses_known():
        return _addresses[1]
    try:
        found = {info[4][0] for info in netguard._real_getaddrinfo("frontend", None, proto=socket.IPPROTO_TCP)}
    except OSError:
        return set()
    _addresses = (time.monotonic(), found)
    return found


def addresses_known() -> bool:
    return _addresses[0] is not None and time.monotonic() - _addresses[0] < ADDRESS_SECONDS


def port_of(request: Request) -> int:
    """The port of this PC the request came to: the engine's own socket, never a header. In Docker: the web UI's port
    when it came from the web UI's container, else the API's port."""
    ports = _published_ports()
    if ports:
        host = request.client.host if request.client else ""
        return ports[1] if host and host in _frontend_addresses() else ports[0]
    server = request.scope.get("server") or ("", 0)
    return int(server[1] or 0)


class Challenge(BaseModel):
    challenge: str = Field(..., max_length=64)


def prove(request: Request, challenge: str) -> dict:
    if not HEX64.fullmatch(challenge):
        raise HTTPException(status_code=422, detail="Not a challenge.")
    if not available():
        raise HTTPException(status_code=403, detail="This engine runs with a published example key. Set a SECRET_KEY of its own (docs/docker.md).")
    nonce, port = new_nonce(challenge), port_of(request)
    return {"v": 1, "nonce": nonce, "port": port,
            "proof": _mac(PROOF_CONTEXT, challenge, nonce, str(port)).hex()}


# --- requests of the desktop app ----------------------------------------------------------------------------------

class SealedBody(BaseModel):
    iv: str = Field(..., max_length=32)
    data: str = Field(..., max_length=2_000_000)


class AppCall:
    """A request that the desktop app made; opens what it encrypted for this request."""

    def __init__(self, path: str, challenge: str, nonce: str):
        self.path, self._key = path, _mac(SEAL_CONTEXT, challenge, nonce)

    def open(self, sealed: SealedBody) -> bytes:
        try:
            return AESGCM(self._key).decrypt(bytes.fromhex(sealed.iv), bytes.fromhex(sealed.data), self.path.encode())
        except (InvalidTag, ValueError):
            raise HTTPException(status_code=400, detail="The content cannot be opened.")


def verify(header: str, method: str, path: str, body: bytes) -> Optional[AppCall]:
    parts = (header or "").split(".")
    if not available() or len(parts) != 3:
        return None
    challenge, nonce, mac = parts
    if not (HEX64.fullmatch(challenge) and NONCE.fullmatch(nonce) and HEX64.fullmatch(mac)):
        return None
    want = _mac(REQUEST_CONTEXT, method.upper(), path, challenge, nonce, hashlib.sha256(body or b"").hexdigest()).hex()
    if not hmac.compare_digest(mac, want) or not _nonce_fresh(nonce, challenge) or not _use_once(nonce):
        return None
    return AppCall(path, challenge, nonce)


async def require_app(request: Request) -> AppCall:
    """FastAPI dependency: only the desktop app of this PC."""
    call = verify(request.headers.get("x-starkllm-app", ""), request.method, request.url.path, await request.body())
    if call is None:
        raise HTTPException(status_code=403, detail="Only the StarkLLM desktop app may do this.")
    return call
