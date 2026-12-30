"""The context window (num_ctx) of a request to a model on this PC: one per model, for everything the app asks it.

Ollama loads a model again when the next request asks for another size, which takes seconds and throws its cache away. The
chat, the summary of a long chat, a side question and a title therefore use the same size; how large it may get is worked
out in context_budget.py."""
import contextlib
import contextvars
import logging
import time
from collections import deque

from app.services import context_budget

logger = logging.getLogger(__name__)

# Ollama's default context window is small (2048 or 4096 tokens, depending on version and memory). A longer prompt is
# cut from the front without an error: the system prompt with the retrieved document passages is lost and the model
# answers "not found" (seen in scenario tests: "truncating input prompt limit=2050 prompt=4263"). Every request asks
# for a window that holds its prompt and the answer.
CONTEXT_MIN, CONTEXT_MAX = 4096, context_budget.DEFAULT_CONTEXT
ANSWER_TOKENS = context_budget.ANSWER_TOKENS


_context_used: dict = {}
_chosen: dict = {}            # model -> the size the user chose for it in Settings > Chat, as the last chat used it
_smallest: dict = {}         # model -> the smallest window a chat with it gets (context_budget.first_chat_window)
_loaded: dict = {}            # model -> (the size it is loaded with, when it was read)
LOADED_SECONDS = 20
_calls: deque = deque(maxlen=100)      # the last requests to a model on this PC: what the size cost (calls_since)
_counted = [0]
_last_chat: dict = {}         # the last request to a model the chats use: {"model", "window", "at"} (model_stay.py)


# what a request to the chat model is for, as the test programs count it: "chat" (the answer, or another request of the
# turn that is not named), "summary", "bridge" (the question translated for the search), "suggest" (memory suggestions)
_kind = contextvars.ContextVar("model_request_kind", default="chat")


@contextlib.contextmanager
def request_kind(kind: str):
    """The requests to a model made inside this block are counted as kind (note_call)."""
    token = _kind.set(kind)
    try:
        yield
    finally:
        _kind.reset(token)


def _seconds(nanoseconds) -> float:
    try:
        return round(float(nanoseconds or 0) / 1e9, 2)
    except (TypeError, ValueError):
        return 0.0


def note_call(payload: dict, data: dict) -> None:
    """Ollama's own numbers for this request: time for loading the model, the prompt (tokens, how many of them came from
    Ollama's cache where it says so, seconds to read the rest) and the answer (tokens, seconds). Only sizes and times,
    never a text; for the test programs (eval/long-chat), which count loads, prompts read again and side requests."""
    _counted[0] += 1
    if _name(payload.get("model")) in _smallest:
        _last_chat.update(model=payload["model"], window=(payload.get("options") or {}).get("num_ctx"), at=time.time())
    _calls.append({"n": _counted[0], "model": payload.get("model"), "window": (payload.get("options") or {}).get("num_ctx"),
                   "kind": _kind.get(), "load_seconds": _seconds(data.get("load_duration")),
                   "prompt_tokens": data.get("prompt_eval_count"), "cached_tokens": data.get("prompt_eval_cached_count"),
                   "prompt_seconds": _seconds(data.get("prompt_eval_duration")),
                   "answer_tokens": data.get("eval_count"), "answer_seconds": _seconds(data.get("eval_duration"))})


def note_embed(model: str, texts: int, data: dict = None, kind: str = "embed") -> dict:
    """A request to an embedding model: how many texts and Ollama's time for loading it (where the answer says it).
    kind: "embed" for a question, "embed_batch" for passages of a document. Returns data (or {}); never raises."""
    data = data if isinstance(data, dict) else {}
    try:
        _counted[0] += 1
        _calls.append({"n": _counted[0], "model": model, "window": None, "kind": kind, "texts": int(texts or 0),
                       "load_seconds": _seconds(data.get("load_duration"))})
    except Exception as e:  # pragma: no cover - a count must never cost a search
        logger.debug(f"embedding not counted: {type(e).__name__}")
    return data


def used_by_chats(model: str) -> bool:
    """The model answers chats (a chat chose its window): not a picture or embedding model."""
    return _name(model) in _smallest


def last_chat_call() -> dict:
    return dict(_last_chat)


def calls_since(n: int) -> list:
    return [c for c in list(_calls) if c["n"] > n]


def _name(model: str) -> str:
    """"m" and "m:latest" are one model."""
    return str(model or "").removesuffix(":latest")


def choose_window(model: str, size, smallest: int = CONTEXT_MIN) -> None:
    """The window the chat uses for this model because the user chose it (None: automatic); every other request with the
    model then uses the same. smallest: what the chat needs at least, so that it does not start in a small
    window and load the model again a few questions later."""
    model = _name(model)
    _smallest[model] = int(smallest)
    if size:
        _chosen[model] = int(size)
    else:
        _chosen.pop(model, None)


def room_for(model: str, messages: list, num_predict=None) -> int:
    """How many tokens a background request can still add to these messages without a larger window than the chat's."""
    model = _name(model)
    window = chosen_window(model) or max(_context_used.get(model, 0), _smallest.get(model, CONTEXT_MIN))
    return int((window - context_budget.needed_window(messages, num_predict)) / context_budget.correction(model, messages))


def chosen_window(model: str):
    return _chosen.get(_name(model))


def loaded_window(model: str, now: float = None) -> int:
    """The window the model is loaded with in Ollama now (/api/ps), also when a web task or another program loaded it;
    0 when it is not loaded or Ollama does not say."""
    now = time.time() if now is None else now
    hit = _loaded.get(model)
    if hit and now - hit[1] < LOADED_SECONDS:
        return hit[0]
    size = 0
    try:
        from app.core import netguard
        from app.services.llm_service import llm_service
        r = netguard.get(f"{llm_service.base_url}/api/ps", feature="ollama", timeout=2)
        r.raise_for_status()
        for m in (r.json() or {}).get("models") or []:
            if model in (m.get("name"), m.get("model")) or f"{model}:latest" == m.get("name"):
                size = context_budget._positive_int(m.get("context_length")) or 0
    except Exception as e:
        logger.debug(f"loaded window of {model} unknown: {type(e).__name__}")
    _loaded[model] = (size, now)
    return size


def note_loaded(model: str, size: int) -> None:
    _loaded[model] = (int(size), time.time())


def context_window(messages: list, num_predict=None, max_size: int = CONTEXT_MAX, model=None) -> int:
    """The smallest of 4096, 8192, 16384, ... that holds the prompt and the answer (context_budget's estimate), at
    most max_size: the model's window from context_budget.max_context, or 16384 when the prompt fits in that."""
    need = context_budget.needed_window(messages, num_predict, model=model)
    size = CONTEXT_MIN
    while size < need and size < max_size:
        size *= 2
    return max(1, min(size, max_size))


def request_window(model: str, messages: list, num_predict=None) -> int:
    """The window (num_ctx) of a request that brings none of its own. One per model: another size makes Ollama load the
    model again. The size the user chose for the chat, else the one that grew with the prompts so far, else the size the
    model is already loaded with (a web task); only a prompt that would not fit gets more, so that none of it is lost."""
    need = context_budget.needed_window(messages, num_predict, model=model)
    model = _name(model)
    chosen = chosen_window(model)
    if chosen and need <= chosen:
        size = chosen
    else:
        # more than 16384 only when the prompt needs it and the model and the PC allow it (context_budget)
        # and less than 16384 on a PC whose memory does not hold that window (context_budget.memory_window): the chat
        # was fitted to the smaller one, and a larger one would not be the window we fitted to
        limit = context_budget.max_context(model) if need > CONTEXT_MAX else min(CONTEXT_MAX, context_budget.known_context(model) or CONTEXT_MAX)
        size = max(context_window(messages, num_predict, limit, model), chosen or _context_used.get(model, 0), _smallest.get(model, 0))
        if not chosen:
            _context_used[model] = size
            size = max(size, loaded_window(model))
    note_loaded(model, size)
    return size
