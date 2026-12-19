"""The user's own key of an official search service (Settings > Answers and AI model > For experts), as the engine knows it
(docs/search-key.md).

Kept like the key of an online AI service (services/cloud_keys.py): the desktop app has it in the key store of the computer
and hands it to this memory before a question with web search. It is never written to the database, a file or a log, and
no endpoint gives it out. Every key belongs to one account and one service; a request of a phone never gets one.
"""
import threading
from typing import Dict, Optional, Tuple

from app.core import netguard
from app.services import search_service
from app.services.cloud_keys import KEY

_keys: Dict[int, Tuple[str, str]] = {}          # account -> (service, key)
_lock = threading.Lock()


def remember(user_id: int, service: str, key: str) -> bool:
    if service not in search_service.SERVICES or not KEY.fullmatch(key or ""):
        return False
    with _lock:
        _keys[int(user_id)] = (service, key)
    return True


def forget(user_id: Optional[int] = None) -> None:
    with _lock:
        if user_id is None:
            _keys.clear()
        else:
            _keys.pop(int(user_id), None)


def of(user_id: int) -> Tuple[str, str]:
    """(service, key) of this account, ("", "") without one."""
    if netguard.is_phone_request():
        return "", ""
    with _lock:
        return _keys.get(int(user_id), ("", ""))
