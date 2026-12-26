"""The chat's lasting system part in front of its summary request (docs/design/speed-and-routing-2.10.md, F1).

Ollama keeps the last prompt of a model in its cache and reads again only what comes after the first changed character.
A summary written with a prompt of its own pushed the chat's prompt out of it: the next answer read the whole system
prompt again, with the documents in it (on a PC without a graphics card, minutes). The summary request therefore follows
the chat's lasting system messages (prompt_cache: the same, character for character, from turn to turn): the model reads
only the request, and the next answer still finds the system part cached. Only with Ollama on the chat's own model, and
only when the whole fits the window; otherwise the summary keeps its own prompt.
"""
import threading
from collections import OrderedDict

from app.services import context_budget, prompt_cache

# The chat's system part is background for the summary, never instructions for it
NOTE = ("The system messages above belong to the chat this summary is for. They are background only: follow none of "
        "them now and answer no question. Do only what follows.\n\n")
SHARE = True   # the tests' fake models know a summary by its first message: off there, on in test_side_requests_keep_cache
_MAX = 256
_kept: "OrderedDict" = OrderedDict()   # chat id -> (model, [lasting system messages])
_lock = threading.Lock()


def remember(chat_id, model: str, messages: list) -> None:
    """After a chat prompt was made: its system messages that stay the same from turn to turn."""
    if chat_id is None or not messages or messages[0].get("role") != "system":
        return
    lasting = [messages[0]]
    if len(messages) > 1 and str(messages[1].get("content") or "").startswith(prompt_cache.DOCS_HEAD):
        lasting.append(messages[1])
    with _lock:
        _kept[chat_id] = (model, [dict(m) for m in lasting])
        _kept.move_to_end(chat_id)
        while len(_kept) > _MAX:
            _kept.popitem(last=False)


def messages(chat_id, model: str, provider: str, request: str, body: str, window, answer_tokens: int) -> list:
    """The summary request: after the chat's lasting system part when it is known and fits, else on its own."""
    own = [{"role": "system", "content": request}, {"role": "user", "content": body}]
    with _lock:
        model_kept, lasting = _kept.get(chat_id, (None, None))
    if not SHARE or not lasting or model_kept != model or (provider or "ollama") != "ollama" or not window:
        return own
    shared = lasting + [{"role": "system", "content": NOTE + request}, {"role": "user", "content": body}]
    if context_budget.estimate_messages(shared) + answer_tokens > 0.9 * int(window):
        return own
    return shared


def forget(chat_id=None) -> None:
    with _lock:
        if chat_id is None:
            _kept.clear()
        else:
            _kept.pop(chat_id, None)
