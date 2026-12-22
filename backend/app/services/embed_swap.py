"""A question is not embedded when that would push the chat model out of memory.

On a small PC (8 GB, no graphics card) Ollama holds one model at a time: nomic-embed-text (0.3 GB as a file) does not
fit next to a chat model of 2.5 to 3.3 GB, whose loaded size with its window already is what model_fit.ram_budget
leaves of 8 GB (4 GB). Every question about the documents then loaded the embedding model, which unloaded the chat
model, and the answer loaded the chat model again, which unloaded the embedding model. A chat model that was unloaded
has lost the prompt it had read (prompt_cache.py), so the whole chat was read again on the processor for every answer,
and the first word did not come within the wait for it.

The first answer to that is a window that fits: on such a PC a chat gets 8192 tokens, not 16384
(context_budget.memory_window), which leaves room for the embedding model next to qwen3:4b-instruct. What follows here
is the last resort for the PCs where even that is not enough (gemma3:4b with 8192 is about 4.7 GiB by itself).

Nothing is guessed from sizes: Ollama is watched. When the chat model is loaded and the embedding model is not, the
loaded models are read again after the embedding. Is the chat model gone and the embedding model there, SEEN_TIMES
questions in a row, the two do not fit together on this PC; a warning in the log says so, and for REMEMBER_SECONDS a
question in that state is searched by its words only (the search by words, the small search model and the pinned
memories work without Ollama). The chat model stays loaded and reads only what is new. A PC that holds both models
never gets there: its questions are embedded as before.

A question is always embedded when the embedding model is loaded already, or when the chat model is not loaded (it has
to be loaded for the answer anyway). Reading documents is not touched: passages are always embedded.
"""
import logging
import time
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger(__name__)

REMEMBER_SECONDS = 3600      # then one question finds out again: the user may have closed a big program
LEAVING_SECONDS = 60         # a chat model Ollama unloads this soon by itself teaches nothing
PS_TIMEOUT = (0.5, 2)       # connect, read: an Ollama that is not there costs a question half a second
SEEN_TIMES = 2               # questions in a row that unloaded the chat model, before a question is not embedded
_seen: dict = {}             # (embedding model, chat model) -> {"at": the last time the one unloaded the other, "times"}


def _loaded(base_url: str) -> Optional[dict]:
    """The models Ollama holds now, {name: its entry of /api/ps}, or None when it does not say."""
    from app.core import netguard
    from app.services import model_window
    try:
        running = netguard.get(f"{base_url}/api/ps", feature="ollama", timeout=PS_TIMEOUT).json().get("models") or []
        return {model_window._name(m.get("name") or m.get("model")): m for m in running}
    except Exception as e:
        logger.debug(f"loaded models not read: {type(e).__name__}")
        return None


def _leaving(entry: dict, now: float) -> bool:
    """Ollama unloads this model within LEAVING_SECONDS anyway (the end of its own idle time)."""
    try:
        until = datetime.fromisoformat(str(entry.get("expires_at")).replace("Z", "+00:00"))
        if until.tzinfo is None:
            until = until.replace(tzinfo=timezone.utc)
        return until.timestamp() - now < LEAVING_SECONDS
    except (TypeError, ValueError):
        return False


def chat_model_at_risk(base_url: str, embedder: str, now: float = None) -> Optional[str]:
    """The chat model that is loaded while the embedding model is not: loading the one may unload the other. None when
    there is nothing to lose or to learn (no chat yet, a cloud model, an Ollama on another device, both loaded)."""
    from app.core import netguard
    from app.services import model_window
    from app.services.llm_service import on_this_pc
    chat = (model_window.last_chat_call() or {}).get("model")
    if not chat or not on_this_pc(base_url) or netguard.is_cloud_model(chat):
        return None
    chat, embedder = model_window._name(chat), model_window._name(embedder)
    if chat == embedder:
        return None
    loaded = _loaded(base_url)
    if not loaded or chat not in loaded or embedder in loaded:
        return None
    return None if _leaving(loaded[chat], time.time() if now is None else now) else chat


def known(embedder: str, chat: str, now: float = None) -> bool:
    from app.services import model_window
    seen = _seen.get((model_window._name(embedder), chat))
    return bool(seen) and seen["times"] >= SEEN_TIMES and (time.time() if now is None else now) - seen["at"] < REMEMBER_SECONDS


def learn(base_url: str, embedder: str, chat: str, now: float = None) -> bool:
    """After an embedding: True, and counted, when Ollama unloaded the chat model to load the embedding model."""
    from app.services import model_window
    embedder, loaded = model_window._name(embedder), _loaded(base_url)
    if loaded is None or chat in loaded or embedder not in loaded:
        _seen.pop((embedder, chat), None)
        return False
    now = time.time() if now is None else now
    before = _seen.get((embedder, chat)) or {}
    times = before.get("times", 0) + 1 if now - before.get("at", 0) < REMEMBER_SECONDS else 1
    _seen[(embedder, chat)] = {"at": now, "times": times}
    if times == SEEN_TIMES:
        logger.warning(f"Ollama unloaded {chat} to load {embedder} for {times} questions in a row: they do not fit "
                       f"together in the memory of this PC. For the next hour, questions asked while {chat} is loaded "
                       f"are searched by their words, not by meaning.")
    else:
        logger.info(f"Ollama unloaded {chat} to load {embedder} for this question.")
    return True


def embed_question(llm, model: str, text: str, timeout=None) -> Optional[list]:
    """The embedding of a question, or None when it is left out to keep the chat model loaded (search by words)."""
    chat = None
    try:
        chat = chat_model_at_risk(llm.base_url, model)
    except Exception as e:                                   # the watch never stops a search
        logger.debug(f"chat model not watched: {type(e).__name__}")
    if chat and known(model, chat):
        return None
    vector = llm.generate_embeddings(model, text, timeout=timeout)
    if chat:
        try:
            learn(llm.base_url, model, chat)
        except Exception as e:
            logger.debug(f"loaded models not compared: {type(e).__name__}")
    return vector


def forget() -> None:
    _seen.clear()
