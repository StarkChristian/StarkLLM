"""One system message, at the start of the request (21 Dec 2026, app 2.8.5 on a real PC).

Some models accept only ONE system message, and only as the first message: their chat template stops with "System
message must be at the beginning" (hf.co/mradermacher/Qwen3.5-Queen-27B-GGUF; checked on Ollama directly: [system,
user] works, [system, system, user] and [system, user, system] fail with HTTP 500). StarkLLM sends several: the lasting
system prompt, the documents of a workspace, and notes close to the question (prompt_cache.py: the part of this turn
next to the question, so the engine can take the long history from its cache; empty_answer.NUDGE and
ollama_first_token.ANSWER_NOW for a second request). Every chat with such a model failed, also an empty one.

So every request to a model goes through for_model() just before it is sent:
  - system messages at the start are always joined into one (this costs nothing: they stay at the start, in order);
  - system messages later in the chat stay where they are for most models, because a note next to the question is read
    better and keeps the engine's cache of the history (about 5 s per answer in a long chat, prompt_cache.py);
  - for a model that refused them once (learn()), they are joined too: all system parts in their order, so the notes
    that were next to the question become the END of the one system message, the place in it that is read last.
The request that the model refused is asked once more in this form (ollama_first_token.first_line).
"""
import logging
import re

logger = logging.getLogger(__name__)

# what a chat template says when it wants a single system message at the start (Jinja templates of GGUF models, LM Studio)
REFUSES_LATE_SYSTEM = re.compile(
    r"system (?:message|prompt|role)s?\b[^\n]{0,80}?\b(?:beginning|first|start|only one|single)"
    r"|only one system|single system message",
    re.I,
)
_only_one: set = set()   # models that refused a system message after the first message (for the life of the app)


def _text(content) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):  # OpenAI-style parts
        return "\n".join(str(p.get("text") or "") for p in content if isinstance(p, dict)).strip()
    return str(content or "").strip()


def _join(parts: list) -> dict:
    return {"role": "system", "content": "\n\n".join(t for t in (_text(m.get("content")) for m in parts) if t)}


def leading_joined(messages: list) -> list:
    """The system messages at the start as one; every other message as it is."""
    if not messages:
        return messages
    n = 0
    while n < len(messages) and isinstance(messages[n], dict) and messages[n].get("role") == "system":
        n += 1
    if n < 2:
        return messages
    return [_join(messages[:n]), *messages[n:]]


def all_joined(messages: list) -> list:
    """Exactly one system message, first (when there is any system text): all system parts in their order."""
    if not messages:
        return messages
    system = [m for m in messages if isinstance(m, dict) and m.get("role") == "system"]
    rest = [m for m in messages if not (isinstance(m, dict) and m.get("role") == "system")]
    if not system:
        return messages
    one = _join(system)
    return [one, *rest] if one["content"] else rest


def needs_one(model) -> bool:
    return bool(model) and str(model) in _only_one


def for_model(payload: dict) -> dict:
    """The request as the model takes it (see the top of this file)."""
    messages = payload.get("messages")
    if not isinstance(messages, list):
        return payload
    joined = all_joined(messages) if needs_one(payload.get("model")) else leading_joined(messages)
    return payload if joined is messages else dict(payload, messages=joined)


def learn(payload: dict, error_text: str) -> bool:
    """True when the model refused this request because of a later system message, and it would now be sent in another
    form (the caller asks once more); the model is remembered."""
    model = str(payload.get("model") or "")
    if not model or needs_one(model) or not REFUSES_LATE_SYSTEM.search(error_text or ""):
        return False
    _only_one.add(model)
    again = for_model(payload)
    if again.get("messages") == payload.get("messages"):
        return False   # it was already one system message: something else is wrong
    logger.warning(f"Model '{model}' takes only one system message at the start; its requests are sent that way now")
    return True
