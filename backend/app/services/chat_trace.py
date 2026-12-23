"""A local trace of each chat answer, for testers (issue #563): what the prompt was made of, which tools and files
were offered, the tokens and the time of every stage.

Off by default: on with Settings > Chat "trace" (chat_settings), or for every account with STARKLLM_CHAT_TRACE=1
(settings.CHAT_TRACE). The trace never leaves the PC: it is written to a file of the engine's own data folder
(settings.CHAT_TRACE_DIR, one JSON line per answer, one file per account; a full file of MAX_LINES answers becomes
user-<id>.1.jsonl, so the newest MAX_LINES to 2 x MAX_LINES are kept, STARKLLM_CHAT_TRACE_LINES) and read only
through GET /chat/trace by the account itself. It holds sizes, names and times, never the text of the question, the
documents or the answer.
"""
import json
import logging
import os
import threading
import time

from app.core.config import settings

logger = logging.getLogger(__name__)

MAX_LINES = settings.CHAT_TRACE_LINES   # answers per file; the full file before it is kept as well (#639)
_lock = threading.Lock()


def enabled(prefs: dict) -> bool:
    return bool(getattr(settings, "CHAT_TRACE", False) or (prefs or {}).get("trace"))


def _path(user_id) -> str:
    return os.path.join(settings.CHAT_TRACE_DIR, f"user-{int(user_id)}.jsonl")


def _older(user_id) -> str:
    return os.path.join(settings.CHAT_TRACE_DIR, f"user-{int(user_id)}.1.jsonl")


def start(ct, prefs: dict) -> None:
    """ct.trace: a new trace of this answer when tracing is on, else None."""
    ct.trace = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "stages": {}, "_t0": time.perf_counter()} \
        if enabled(prefs) else None


def stage(ct, name: str, began: float) -> None:
    """The time of one stage of chat(), in milliseconds."""
    trace = getattr(ct, "trace", None)
    if trace is not None:
        trace["stages"][name] = round((time.perf_counter() - began) * 1000, 1)


def _tokens(text) -> int:
    from app.services import context_budget
    return context_budget.estimate_tokens(text)


def _parts(ct) -> dict:
    """The parts of the prompt of this answer: characters and estimated tokens, and what they came from."""
    from app.services import context_budget, prompt_cache, prompt_skills
    system = str(getattr(ct, "system_prompt", "") or "")
    lasting, _, turn = system.partition(prompt_cache.TURN_PART)
    head, history, tail = context_budget.split_prompt(list(getattr(ct, "messages", None) or []))
    sized = {"system_lasting": lasting, "system_turn": turn, "documents": getattr(ct, "ws_context", ""),
             "knowledge_base": getattr(ct, "kb_context", ""), "memory": getattr(ct, "memory_context", ""),
             "web": getattr(ct, "web_context", ""), "dates": getattr(ct, "dates_section", ""),
             "tools": getattr(ct, "_tools_section", "")}
    parts = {k: {"chars": len(v or ""), "tokens": _tokens(v)} for k, v in sized.items() if v}
    parts["history"] = {"messages": len(history), "tokens": context_budget.estimate_messages(history)}
    parts["extra_system"] = {"messages": max(0, len(head) - 1) + len(tail),
                             "tokens": context_budget.estimate_messages(head[1:] + tail)}
    parts["prompt_tokens_estimated"] = context_budget.estimate_messages(getattr(ct, "messages", None) or [])
    files = prompt_skills.files_in(f"{getattr(ct, 'ws_context', '')}\n{getattr(ct, 'kb_context', '')}")
    return {"parts": parts, "files_read": sorted(files),
            "tools_offered": [t.get("name") for t in getattr(ct, "active_tools", None) or [] if isinstance(t, dict)]}


def finish(ct, answer: str = "", engine: dict = None) -> None:
    """Writes the trace of this answer (when tracing is on). engine: what the engine said ({"prompt_tokens", "tokens",
    "seconds"}). Never raises: a trace must never cost the answer. The line of the answer checks is logged always."""
    from app.services import guard_registry
    guards = guard_registry.finish(ct)   # which checks ran and changed: names and counts, no text
    trace = getattr(ct, "trace", None)
    if trace is None or trace.get("_done"):
        return
    try:
        trace["_done"] = True
        req = getattr(ct, "req", None)
        engine = dict(engine or {})
        if engine.get("call_ms") is not None:   # the streamed call, from its start to the saved answer
            trace["stages"]["call_streamed"] = engine.pop("call_ms")
        engine = {k: v for k, v in engine.items() if k in ("prompt_tokens", "tokens", "seconds", "cut") and v}
        record = {"at": trace["at"], "chat_id": getattr(getattr(ct, "chat_obj", None), "id", None),
                  "model": getattr(ct, "model_name", None), "stream": bool(getattr(req, "stream", False)),
                  "window": (getattr(ct, "options", None) or {}).get("num_ctx"),
                  "stages_ms": trace["stages"], "total_ms": round((time.perf_counter() - trace["_t0"]) * 1000, 1),
                  "answer_chars": len(answer or ""), "engine": engine}
        record.update(_parts(ct))
        if guards:
            record["guards"] = guards
        user_id = getattr(getattr(ct, "current_user", None), "id", None)
        if user_id is not None:
            write(user_id, record)
    except Exception as e:  # pragma: no cover
        logger.warning(f"chat trace not written: {e}")


def write(user_id, record: dict) -> None:
    path = _path(user_id)
    with _lock:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if len(read_lines(path)) >= MAX_LINES:
            os.replace(path, _older(user_id))   # a full file is kept as the one before (a long test session, #639)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_lines(path: str) -> list:
    try:
        with open(path, encoding="utf-8") as f:
            return [ln for ln in f.read().splitlines() if ln.strip()]
    except FileNotFoundError:
        return []


def read(user_id, limit: int = 50) -> list:
    """The newest traces of an account, newest first."""
    out = []
    lines = read_lines(_older(user_id)) + read_lines(_path(user_id))
    for ln in reversed(lines[-max(1, min(int(limit), 2 * MAX_LINES)):]):
        try:
            out.append(json.loads(ln))
        except ValueError:
            continue
    return out


def clear(user_id) -> None:
    with _lock:
        for path in (_path(user_id), _older(user_id)):
            try:
                os.remove(path)
            except FileNotFoundError:
                pass
