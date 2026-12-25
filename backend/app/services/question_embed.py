"""One embedding per question (2.10, fix F2 of docs/design/speed-and-routing-2.10.md).

A chat question is embedded by up to three searches at the same time: the documents (rag_service), the memories
(memory_service) and the earlier chats (chat_recall). Each asked Ollama on its own, so the embedding model answered
the same text up to three times, and on a PC where the chat model and the embedding model do not fit together each
request could push the chat model out again. Now the first request for a text is made and the others wait for its
answer; for a short while (TTL) the same text is answered from memory.

Only the vector is kept, in memory, never written. Only for requests with Ollama's normal keep_alive (the questions);
the batches of a document and requests with their own keep_alive go to Ollama as before. A failed request is not kept:
the requests that waited for it ask Ollama themselves.
"""
import functools
import threading
import time
from collections import OrderedDict

TTL = 30.0            # seconds an answer is used again: one chat turn
WAIT = 120.0          # longest wait for the request that runs (QUERY_EMBED_TIMEOUT is 90 s of reading)
MAX_KEPT = 32

_lock = threading.Lock()
_done: "OrderedDict[tuple, tuple]" = OrderedDict()     # key -> (when, vector)
_running: dict = {}                                    # key -> threading.Event of the request that runs


def _fresh(key, now: float):
    hit = _done.get(key)
    return list(hit[1]) if hit is not None and now - hit[0] < TTL else None


def once(key: tuple, make):
    """make() for this key, made once by whoever asks first; the others get a copy of its answer."""
    with _lock:
        hit = _fresh(key, time.monotonic())
        if hit is not None:
            return hit
        running = _running.get(key)
        if running is None:
            running = _running[key] = threading.Event()
            mine = True
        else:
            mine = False
    if not mine:
        running.wait(WAIT)
        with _lock:
            hit = _fresh(key, time.monotonic())
        return hit if hit is not None else make()
    try:
        value = make()
        if isinstance(value, list) and value:
            with _lock:
                _done[key] = (time.monotonic(), list(value))
                _done.move_to_end(key)
                while len(_done) > MAX_KEPT:
                    _done.popitem(last=False)
        return value
    finally:
        with _lock:
            _running.pop(key, None)
        running.set()


def shared(fn):
    """For LLMService.generate_embeddings: one request per (Ollama address, model, text) for the questions."""
    @functools.wraps(fn)
    def embed(self, model, prompt, timeout=None, keep_alive=None):
        if keep_alive is not None or not isinstance(prompt, str) or not prompt:
            return fn(self, model, prompt, timeout, keep_alive)
        return once((getattr(self, "base_url", None), model, prompt), lambda: fn(self, model, prompt, timeout, None))
    return embed


def clear() -> None:
    with _lock:
        _done.clear()
