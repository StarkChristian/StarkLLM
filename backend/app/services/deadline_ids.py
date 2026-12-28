"""Opaque deadline ids for the phone's copy of the next 30 days (docs/design/proactive.md, 7.3).

A deadline's own key holds its document, date and kind, and for a bill also the amount ("ws:12:2027-01-03:deadline:
96.00EUR"). The phone keeps what /brief/ahead sends while the computer is off, so it gets an id that says nothing:
an HMAC-SHA-256 of the account and the key, with a secret derived from this installation's SECRET_KEY. The same
deadline has the same id at every sync. The computer turns the id back into the key by computing the ids of the
account's own deadlines (/dashboard/deadlines/done and /reminders accept either form); it never stores the ids.
"""
import hashlib
import hmac
from typing import Dict, Iterable

from app.core.config import settings

PREFIX = "d:"
LENGTH = 32          # hex digits kept of the HMAC (128 bits)


def _secret() -> bytes:
    return hashlib.sha256(b"starkllm-deadline-ids|" + settings.SECRET_KEY.encode("utf-8")).digest()


def opaque(user_id: int, key: str) -> str:
    """The id of one deadline key for one account, "d:" and 32 hex digits."""
    mac = hmac.new(_secret(), f"{user_id}|{key}".encode("utf-8"), hashlib.sha256).hexdigest()
    return PREFIX + mac[:LENGTH]


def is_opaque(key) -> bool:
    return isinstance(key, str) and key.startswith(PREFIX) and len(key) == len(PREFIX) + LENGTH


def internal(user_id: int, key: str, deadlines: Iterable[Dict]) -> str:
    """The deadline key behind an opaque id, among the account's deadlines; any other key comes back as it is (and an
    id of no deadline of the account too, so the usual check refuses it)."""
    if not is_opaque(key):
        return key
    for d in deadlines:
        for k in d.get("keys") or [d["key"]]:
            if hmac.compare_digest(opaque(user_id, k), key):
                return k
    return key
