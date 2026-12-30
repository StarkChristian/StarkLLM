"""Background work that waits for a quiet chat on a small PC (docs/design/speed-and-routing-2.10.md, F1).

Memory suggestions and the index of earlier chats ask the language model or the embedding model. On a PC without a
graphics card and with little memory, Ollama holds one model at a time and keeps one prompt in its cache: such a request
while the user reads an answer pushes the chat out, and the next question waits until the chat model is loaded and its
prompt read again (Topol, 8 GB sandbox, 2.9.0: up to 212 s for an Arabic question). There this work runs once no chat
question has come for QUIET_S seconds; a newer request of the same kind replaces one still waiting. On other PCs it
runs at once, as before.
"""
import logging
import threading
import time

from app.services import small_cpu, summaries

logger = logging.getLogger(__name__)

QUIET_S = 180
_timer = threading.Timer   # replaced in the tests
_waiting = {}              # key -> (the timer that will run it, its token)
_lock = threading.Lock()


def later(key, fn, *args, **kwargs) -> bool:
    """True when fn(*args, **kwargs) now waits for a quiet chat (a small PC); False: the caller runs it as before."""
    if not small_cpu.active():
        return False
    with _lock:
        old = _waiting.pop(key, None)
        if old is not None:
            old[0].cancel()
        _arm(key, fn, args, kwargs, QUIET_S)
    return True


def add(background_tasks, key, fn, *args, **kwargs) -> None:
    """After the answer: at once (as before), or on a small PC once the chat is quiet."""
    if not later(key, fn, *args, **kwargs):
        background_tasks.add_task(fn, *args, **kwargs)


def _arm(key, fn, args, kwargs, delay) -> None:
    token = object()
    timer = _timer(delay, _fire, (key, token, fn, args, kwargs))
    timer.daemon = True
    _waiting[key] = (timer, token)
    timer.start()


def _fire(key, token, fn, args, kwargs) -> None:
    with _lock:
        if (_waiting.get(key) or (None, None))[1] is not token:
            return   # replaced by a newer request meanwhile
        left = QUIET_S - (time.time() - summaries._last_chat)
        if left > 1:   # a question came meanwhile: wait again from it
            _arm(key, fn, args, kwargs, left)
            return
        _waiting.pop(key, None)
    try:
        fn(*args, **kwargs)
    except Exception as e:
        logger.warning(f"Background work after a quiet chat failed: {type(e).__name__}: {e}")


def waiting() -> list:
    with _lock:
        return list(_waiting)


def clear() -> None:
    with _lock:
        for timer, _ in _waiting.values():
            timer.cancel()
        _waiting.clear()
