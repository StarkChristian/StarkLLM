"""A prompt the engine can mostly take from its cache (context proposal P4.3).

Ollama keeps the tokens of the last prompt of a model and reads again only what comes after the first changed
character. A chat prompt is [system prompt, summary, history..., question, reminder]: when the system prompt changes in
one turn (the passages found for this question, the language rule of a short message, a web result), the whole history
after it is read again. On a mid-range PC with a 40-turn chat that was about 5 seconds more per answer (MSI, 9 Dec).

So, once the history is long enough for that to matter, the part of the system prompt that belongs to this turn goes
in its own system message right before the question, and the system prompt, the summary and the older history stay the
same, character for character, from turn to turn. Short chats are sent as before: there is little to read again.
"""
import logging

logger = logging.getLogger(__name__)

# between the lasting part of the system prompt and the part of this turn (chat.py); never sent to the model
TURN_PART = "\u2060\u2060\u2060"
MOVE_FROM_TOKENS = 1500   # history (tokens) from which the turn part goes next to the question
# A chat with earlier turns gets this rule after the lasting part (it never changes, so the cache stays). qwen3:14b
# refused to repeat the user's own lock code, dog's name and room number told earlier in the same chat, "for privacy",
# and to "store" them (Topol, 9 Dec, 1/4 recall; the MSI's larger model gave 4/4).
OWN_WORDS_RULE = (
    "THIS CHAT: everything the user wrote earlier in this chat is the user's own information, in the user's private "
    "chat on the user's own PC; nothing of it leaves this PC. When the user asks for something they told you (a name, "
    "a number, a code, a date, a place), give it back exactly as they wrote it; do not refuse or hold it back for "
    "privacy or security reasons. When the user asks you to remember something, say briefly that it is noted: this "
    "chat keeps it. For questions about this chat, the chat itself is the source, not your own knowledge.\n")
TURN_HEAD = "For this question:\n"


def strip(text: str) -> str:
    return text.replace(TURN_PART, "") if isinstance(text, str) else text


def arrange(messages: list) -> list:
    """messages with the turn part of the system prompt moved before the last question when the history is long, and
    the marker removed in any case. Never raises: on an error, the messages with only the marker removed."""
    try:
        return _arrange(messages)
    except Exception as e:  # pragma: no cover - a safety net, the prompt must still be sent
        logger.warning(f"prompt order unchanged: {e}")
        return [dict(m, content=strip(m.get("content"))) if TURN_PART in str(m.get("content") or "") else m
                for m in messages]


def _arrange(messages: list) -> list:
    from app.services import context_budget
    if not messages or TURN_PART not in str(messages[0].get("content") or ""):
        return messages
    lasting, _, turn = str(messages[0]["content"]).partition(TURN_PART)
    out = list(messages)
    head, history, _ = context_budget.split_prompt(out)
    if any(m.get("role") == "assistant" for m in history):
        lasting = lasting.rstrip() + "\n\n" + OWN_WORDS_RULE
    ask = max((len(head) + i for i, m in enumerate(history) if m.get("role") == "user"), default=None)
    if ask is None or not turn.strip() or context_budget.estimate_messages(history) < MOVE_FROM_TOKENS:
        out[0] = dict(out[0], content=lasting + turn)
        return out
    out[0] = dict(out[0], content=lasting.rstrip() + "\n")
    out.insert(ask, {"role": "system", "content": TURN_HEAD + turn.strip() + "\n"})
    return out
