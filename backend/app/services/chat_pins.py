"""Long chats, step 3 (proposal P6 of 29 Nov 2026): what the user pins in a chat survives the summary.

The running summary (chat_compaction.py) keeps what matters of the older turns, in short. Some things must stay
whole: the exact wording of a clause the user pasted, the letter the whole chat is about. The user pins them:

- a pinned message is never left out of the prompt and never shortened while it fits in PIN_SHARE of the window
  (context_budget.fit_history keeps it in its place in the conversation, also when older and newer turns go);
- a pinned document is named in every prompt of the chat, the search prefers its passages (rag_service's
  preferred_sources, as for a follow-up question), and for a large document its whole-document summary
  (summaries.py) goes along, so "which letter are we talking about" is never lost in a long chat;
- when a summary is made, the names of the files the folded answers used are written into it (DOCUMENTS AND FILES),
  so the summary itself remembers them too.

Pins live on the chat (Chat.pins, JSON); deleting a message or a document drops its pin. Nothing else changes.
"""
import json
import logging

from app.services import context_budget, summary_sections, untrusted

logger = logging.getLogger(__name__)

MAX_MESSAGES = 10
MAX_DOCUMENTS = 5
PIN_SHARE = 0.2              # share of the window pinned messages and documents may fill together
DOC_SUMMARY_CHARS = 1500     # the whole-document summary of one pinned document, at most
EXCERPT_CHARS = 160

DOCS_HEAD = ("Documents the user pinned to this chat. Questions in this chat are often about them: prefer their "
             "passages, and name them when you use them.")


# ------------------------------------------------------------------------------------------------ stored pins

def read(chat) -> dict:
    try:
        data = json.loads(chat.pins or "{}")
    except (TypeError, ValueError):
        data = {}
    ids = lambda k: [int(x) for x in (data.get(k) or []) if isinstance(x, int) or str(x).isdigit()]
    return {"messages": ids("messages"), "documents": ids("documents")}


def _write(db, chat, pins: dict) -> None:
    chat.pins = json.dumps({"messages": pins["messages"], "documents": pins["documents"]}) \
        if (pins["messages"] or pins["documents"]) else None
    db.commit()


class PinRefused(ValueError):
    """reason: 'not found' or 'too many'."""


def pin(db, chat, message_id: int = None, document_id: int = None) -> dict:
    from app.db import models
    pins = read(chat)
    if message_id is not None:
        if not db.query(models.Message.id).filter(models.Message.id == message_id, models.Message.chat_id == chat.id).first():
            raise PinRefused("not found")
        if message_id not in pins["messages"]:
            if len(pins["messages"]) >= MAX_MESSAGES:
                raise PinRefused("too many")
            pins["messages"].append(message_id)
    if document_id is not None:
        if not db.query(models.Document.id).filter(models.Document.id == document_id,
                                                   models.Document.workspace_id == chat.workspace_id).first():
            raise PinRefused("not found")
        if document_id not in pins["documents"]:
            if len(pins["documents"]) >= MAX_DOCUMENTS:
                raise PinRefused("too many")
            pins["documents"].append(document_id)
    _write(db, chat, pins)
    return pins


def unpin(db, chat, message_id: int = None, document_id: int = None) -> dict:
    pins = read(chat)
    pins["messages"] = [m for m in pins["messages"] if m != message_id]
    pins["documents"] = [d for d in pins["documents"] if d != document_id]
    _write(db, chat, pins)
    return pins


def _documents(db, chat) -> list:
    from app.db import models
    ids = read(chat)["documents"]
    if not ids:
        return []
    rows = db.query(models.Document).filter(models.Document.id.in_(ids),
                                            models.Document.workspace_id == chat.workspace_id).all()
    by_id = {r.id: r for r in rows}
    return [by_id[i] for i in ids if i in by_id]   # a deleted document has no pin any more


def document_paths(db, chat) -> list:
    """The files of the pinned documents: the search prefers their passages (preferred_sources)."""
    try:
        return [d.filepath for d in _documents(db, chat) if d.filepath] if chat is not None else []
    except Exception as e:
        logger.warning(f"pinned documents not read: {e}")
        return []


# ------------------------------------------------------------------------------------------------ the prompt

def _doc_summary(filepath: str) -> str:
    from app.services import summaries
    data = summaries.load(filepath) or {}
    text = str(data.get("document") or "").strip()
    return text[:DOC_SUMMARY_CHARS].rsplit(" ", 1)[0] + " …" if len(text) > DOC_SUMMARY_CHARS else text


def documents_message(db, chat, room_tokens: int) -> list:
    """[] or one system message naming the pinned documents (with the whole-document summary of large ones, while
    they fit in room_tokens)."""
    docs = _documents(db, chat)
    if not docs:
        return []
    lines, used = [DOCS_HEAD], 0
    for d in docs:
        name = untrusted.safe_name(d.filename)
        lines.append(f"- {name}")
        try:
            summary = _doc_summary(d.filepath) if d.filepath else ""
        except Exception:
            summary = ""
        cost = context_budget.estimate_tokens(summary)
        if summary and used + cost <= room_tokens:
            lines.append(untrusted.data_block(untrusted.frame(f"Summary of the whole document {name}", summary)))
            used += cost
    return [{"role": "system", "content": "\n".join(lines)}]


def pinned_rows(db, chat, history: list) -> list:
    """History with the pinned messages that are older than the loaded rows put in front (in their order)."""
    from app.db import models
    ids = read(chat)["messages"]
    have = {m.id for m in history}
    missing = [i for i in ids if i not in have]
    if not missing:
        return history
    rows = (db.query(models.Message).filter(models.Message.chat_id == chat.id, models.Message.id.in_(missing))
            .order_by(models.Message.created_at, models.Message.id).all())
    return rows + list(history)


REMIND_CHARS = 400   # a pinned question of the user up to this long is also repeated at the end of the prompt


def reminder(chat, history: list) -> list:
    """[] or one reminder line with the user's own short pinned messages (a style or a rule they asked for). Small
    models follow what they read last: a pinned instruction stays whole in its place AND is repeated at the end, so a
    document in the prompt does not push it away (Topol, 9 Dec: the style of turn 1 faded at turn 14 with a document)."""
    pinned = set(read(chat)["messages"])
    said = [" ".join(untrusted.strip_markers(str(m.content or "")).split()) for m in history
            if m.id in pinned and m.role == "user" and len(str(m.content or "")) <= REMIND_CHARS]
    said = [s for s in said if s][:3]
    return [("The user pinned these words of this chat; keep to them: " + " / ".join(f"\"{s}\"" for s in said))] if said else []


def kept_positions(chat, n_history: int) -> set:
    """Positions (in the history part of the prompt) of the pinned messages; chat._history_ids is set by
    chat_compaction.for_prompt for this turn."""
    ids = getattr(chat, "_history_ids", None)
    if not ids or len(ids) != n_history:
        return set()
    pinned = set(read(chat)["messages"])
    return {i for i, mid in enumerate(ids) if mid in pinned}


# ------------------------------------------------------------------------------------------------ the summary (P6 c)

def files_of(rows) -> list:
    """The names of the files the answers among rows used (their source chips), in order, without repeats."""
    out = []
    for r in rows:
        if r.role != "assistant" or not r.sources:
            continue
        try:
            src = json.loads(r.sources)
        except (TypeError, ValueError):
            continue
        if not isinstance(src, dict):
            continue
        for scope in ("ws", "kb"):
            for label in src.get(scope) or []:
                name = str(label.get("file") or label.get("name") or label.get("label") or "") if isinstance(label, dict) else str(label)
                name = name.split(" (", 1)[0].strip()
                if name and name not in out:
                    out.append(name)
    return out


def with_files(summary: str, files: list) -> str:
    """The summary with the file names the model left out added under DOCUMENTS AND FILES."""
    files = [untrusted.safe_name(f, 120) for f in files]
    # a warning that names the file is not the list of files
    named = "\n".join(ln for name, lines in summary_sections.read(summary).items() if name != summary_sections.WARNINGS for ln in lines)
    missing = [f for f in files if f and f not in named]
    if not missing:
        return summary
    lines = (summary or "").rstrip().split("\n")
    head = next((i for i, ln in enumerate(lines) if ln.strip().strip("*# ").rstrip(":").upper() == "DOCUMENTS AND FILES"), None)
    add = [f"- {f}" for f in missing]
    if head is None:
        return "\n".join(lines + ["DOCUMENTS AND FILES:"] + add)
    end = head + 1
    while end < len(lines) and lines[end].strip().startswith(("-", "*", "•")):
        end += 1
    body = [ln for ln in lines[head + 1:end] if ln.strip().lstrip("-*• ").lower().rstrip(".") not in ("none", "nothing")]
    return "\n".join(lines[:head + 1] + body + add + lines[end:])


# ------------------------------------------------------------------------------------------------ the user's side

def state(db, chat) -> dict:
    from app.db import models
    pins = read(chat)
    msgs = []
    if pins["messages"]:
        rows = db.query(models.Message).filter(models.Message.chat_id == chat.id, models.Message.id.in_(pins["messages"])).all()
        by_id = {r.id: r for r in rows}
        for i in pins["messages"]:
            if i in by_id:
                text = " ".join(str(by_id[i].content or "").split())
                msgs.append({"id": i, "role": by_id[i].role,
                             "excerpt": text if len(text) <= EXCERPT_CHARS else text[:EXCERPT_CHARS - 1] + "…",
                             "tokens": context_budget.estimate_tokens(by_id[i].content)})
    docs = [{"id": d.id, "filename": d.filename} for d in _documents(db, chat)]
    return {"messages": msgs, "documents": docs, "tokens": sum(m["tokens"] for m in msgs)}
