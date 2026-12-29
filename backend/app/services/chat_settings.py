"""Chat settings of an account (Settings > Chat, 2.8.1, proposal P5): whether StarkLLM summarises a long chat by itself,
at which fill level of the conversation memory it does, how many of the newest turns always stay word for word, and a
context size per model (within what the engine allows on this PC).

Stored as JSON in users.chat_settings; read with for_user(), written with save(). The engine applies them in
services/chat_compaction.py (trigger, kept turns, window) and llm_service gets the window as num_ctx.
"""
import json
import logging

from app.services import context_budget

logger = logging.getLogger(__name__)

# trigger_percent: measured with tests/test_long_chat_context.py (16384 window, 40 turns): see the PR for the numbers
# trace: a local trace of every answer for testers (services/chat_trace.py, #563), off unless the user turns it on
# route_by_language: the chat model chosen by the language of each message among the PC's own models (services/model_route.py)
# route_hints: the languages whose better model (not installed) was already named once in a tip (services/model_route.py)
# route_tips: False once the user chose "Don't show again" under such a tip
DEFAULTS = {"auto_summary": True, "trigger_percent": 75, "keep_turns": 3, "context_sizes": {}, "trace": False,
            "route_by_language": True, "route_hints": [], "route_tips": True}
TRIGGER_RANGE = (50, 95)
KEEP_RANGE = (1, 10)
CONTEXT_CEILING = 262144     # no model we offer reads more; the engine limit on the PC is applied when it is used
MAX_MODELS = 50


def _int_in(value, low: int, high: int, default: int) -> int:
    try:
        return max(low, min(high, int(value)))
    except (TypeError, ValueError):
        return default


def clean(data) -> dict:
    """The settings with every value checked and in its range; unknown keys dropped."""
    data = data if isinstance(data, dict) else {}
    sizes = {}
    raw = data.get("context_sizes") if isinstance(data.get("context_sizes"), dict) else {}
    for model, size in list(raw.items())[:MAX_MODELS]:
        name = str(model or "").strip()[:200]
        if not name or size in (None, "", 0, "0"):
            continue
        sizes[name] = _int_in(size, context_budget.MIN_CONTEXT, CONTEXT_CEILING, context_budget.DEFAULT_CONTEXT)
    auto = data.get("auto_summary", DEFAULTS["auto_summary"])
    return {
        "auto_summary": auto if isinstance(auto, bool) else DEFAULTS["auto_summary"],
        "trigger_percent": _int_in(data.get("trigger_percent"), *TRIGGER_RANGE, DEFAULTS["trigger_percent"]),
        "keep_turns": _int_in(data.get("keep_turns"), *KEEP_RANGE, DEFAULTS["keep_turns"]),
        "context_sizes": sizes,
        "trace": data.get("trace") is True,
        "route_by_language": data.get("route_by_language") is not False,
        "route_hints": [str(c)[:8] for c in data.get("route_hints") or [] if isinstance(c, str)][:20]
        if isinstance(data.get("route_hints"), list) else [],
        "route_tips": data.get("route_tips") is not False,
    }


def read(user) -> dict:
    try:
        return clean(json.loads(getattr(user, "chat_settings", None) or "{}"))
    except (TypeError, ValueError):
        return clean({})


def for_user(db, user_id) -> dict:
    """The settings of an account (the defaults when it has none or cannot be read). Never raises."""
    try:
        from app.db import models
        user = db.get(models.User, user_id) if user_id else None
        return read(user)
    except Exception as e:
        logger.warning(f"chat settings not read: {e}")
        return clean({})


def save(db, user, data) -> dict:
    out = clean(data)
    user.chat_settings = json.dumps(out)
    db.commit()
    return out


def use_window(prefs: dict, model: str, provider: str = "ollama", base_url: str = None) -> None:
    """For a question beside the chat (a side question, a picture, the help): the window the chats of this account use
    for the model, also when no chat was asked yet since the start. Another one would load the model again."""
    from app.services import model_window
    try:
        top = context_budget.window_for(model, provider, base_url)
        model_window.choose_window(model, window(prefs, model, top) if context_size(prefs, model) else None,
                                   context_budget.first_chat_window(model, top))
    except Exception as e:
        logger.warning(f"chat window not applied: {e}")


def context_size(settings: dict, model: str):
    """The window the user chose for this model, or None (the engine decides)."""
    return ((settings or {}).get("context_sizes") or {}).get(str(model or "")) or None


def engine_limit(model: str, provider: str = "ollama", base_url: str = None) -> dict:
    """What the engine allows for a model on this PC: {"model", "max", "min", "default"} (the window it uses unless the
    user chose another)."""
    try:
        top = context_budget.window_for(model, provider or "ollama", base_url)
    except Exception as e:
        logger.warning(f"context size of {model} unknown: {e}")
        top = context_budget.DEFAULT_CONTEXT
    return {"model": model, "max": int(top), "min": context_budget.smallest_chat_window(model, top),
            "default": int(top)}


def window(settings: dict, model: str, engine_window: int) -> int:
    """The window a chat uses: the user's choice for the model, never above what the engine allows and
    never below what a chat needs (context_budget.smallest_chat_window)."""
    chosen = context_size(settings, model)
    if not chosen:
        return int(engine_window)
    return int(min(max(chosen, context_budget.smallest_chat_window(model, engine_window)), engine_window))
