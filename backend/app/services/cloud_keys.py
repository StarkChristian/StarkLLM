"""The key of an online AI service (Settings > Model), as the engine knows it (docs/cloud-key.md).

The desktop app keeps the key in the key store of the computer (desktop/cloud-key.js) and hands it to this memory through
an internal endpoint (api/cloud_key.py) before a question that needs it. It is never written to the database, a file or a
log, and no endpoint gives it out.

Every key belongs to one account and to one server: attach() puts it on a request of that account to that server
(scheme, host and port) and to no other. A request of a phone never gets one. A page without the desktop app sends the key
it holds itself, as before.
"""
import re
import threading
from typing import Dict, Optional, Tuple
from urllib.parse import urlsplit

from fastapi import HTTPException

from app.core import netguard

DEFAULT_ADDRESS = "https://api.openai.com/v1"   # llm_service: no base URL means this one
KEY = re.compile(r"[\x21-\x7e]{1,4096}")        # what a header may carry; anything else would end up in an error text
# plain addresses only: programs read "\\", "@" and spaces in an address in different ways
_ADDRESS = re.compile(r"https?://(?:[A-Za-z0-9.-]+|\[[0-9A-Fa-f:.]+\])(?::\d{1,5})?(?:[/?#][\x21-\x3f\x41-\x5b\x5d-\x7e]*)?", re.IGNORECASE)

_keys: Dict[int, Tuple[str, str]] = {}          # account -> (server, key)
_lock = threading.Lock()


def server_of(address: Optional[str]) -> str:
    """"https://api.example.org:443" of an address, "" when it is not a plain one."""
    text = (address or "").strip() or DEFAULT_ADDRESS
    if not _ADDRESS.fullmatch(text):
        return ""
    try:
        parts = urlsplit(text)
        port = parts.port or (443 if parts.scheme.lower() == "https" else 80)
        return f"{parts.scheme.lower()}://{(parts.hostname or '').lower()}:{port}"
    except ValueError:
        return ""


def remember(user_id: int, address: Optional[str], key: str) -> bool:
    server = server_of(address)
    if not server or not KEY.fullmatch(key or ""):
        return False
    with _lock:
        _keys[int(user_id)] = (server, key)
    return True


def forget(user_id: Optional[int] = None) -> None:
    with _lock:
        if user_id is None:
            _keys.clear()
        else:
            _keys.pop(int(user_id), None)


def attach(req, user_id: int):
    """The request with the key of this account, when it goes to the server the key was saved for. Returns req."""
    from app.services.llm_service import uses_openai_compatible
    if req.api_key is not None:
        req.api_key = req.api_key.strip() or None
        if req.api_key and not KEY.fullmatch(req.api_key):
            raise HTTPException(status_code=400, detail="The API key has characters that no key has. Enter it again in the model settings.")
    if req.api_key or netguard.is_phone_request() or not uses_openai_compatible(req.provider or "ollama", req.base_url):
        return req
    with _lock:
        server, key = _keys.get(int(user_id), ("", ""))
    if key and server == server_of(req.base_url):
        req.api_key = key
    return req
