"""Document cards: a short, stored note per document for questions about many documents at once (harness idea F).

"Summarise my 15 letters" sent every piece of every letter to the model (retrieval_plan "whole") or a few pieces of
each: on a laptop the long prompt ran into the first-token timeout, and letters in the middle were left out of the
answer. A card is about 80 tokens per document:

    kind, sender, date of the letter, the amounts and dates the rules found (facts_service: every value stands in the
    letter), the reference numbers, and a gist of at most two sentences written once by the model.

Cards are built in the background, one document at a time, at the same gentle pace as the layered summaries and never
while the user chats (summaries._ask). For a large document whose layered summaries are done, the start of its
whole-document summary is the gist and no model call is needed. A gist whose numbers are not in the document is
dropped (the facts stay). Each card keeps a hash of the document's indexed text: after a new reading (OCR fix,
re-index) the old card is not used and a new one is built.

A question that asks for a summary of several documents (whole_question.is_summary_question + names_several) in a
workspace with at least MIN_DOCS documents gets the cards instead of the passages, when every document has a current
card; otherwise the answer goes the old way and the missing cards are queued. A follow-up about one letter is a normal
question and reads that letter's passages.

Switch: STARKLLM_DOC_CARDS=on (default off until the eval has measured it). With it off nothing is built or used.
The card is document text: it is stored next to the upload through the vault (<file>.card.json), like the summaries.
"""
import hashlib
import json
import logging
import os
import re
import threading
import time
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

VERSION = 1
MIN_DOCS = 3              # fewer documents: their passages are short enough
MIN_TOKENS = 4_000        # all documents together smaller than this: the whole text is better than the cards
GIST_TEXT_CHARS = 6_000   # the start of a document the gist is written from (a letter is shorter)
GIST_WORDS = 45
GIST_CHARS = 400
MAX_AMOUNTS, MAX_DATES, MAX_REFS = 4, 4, 3
LOCATOR = "Overview card"

GIST_INSTRUCTION = ("In at most two short sentences: what is this document, and what does it ask of the reader "
                    "(a payment, a deadline, an action), if anything? Copy names, amounts and dates exactly as "
                    "written. No heading, no list.")


def enabled() -> bool:
    return os.environ.get("STARKLLM_DOC_CARDS", "off").strip().lower() in ("1", "on", "true", "yes")


def card_path(filepath: str) -> str:
    return filepath + ".card.json"


# ------------------------------------------------------------------------------------------------------ pure parts
def _order(meta: dict) -> tuple:
    def num(v):
        try:
            return int(v)
        except (TypeError, ValueError):
            return 0
    return num(meta.get("page")), num(meta.get("chunk") or meta.get("chunk_index"))


def by_source(texts, metas) -> Dict[str, List[tuple]]:
    """{source: [(text, metadata)] in reading order}; the stored summaries of the index are not document text."""
    out: Dict[str, List[tuple]] = {}
    for text, meta in zip(texts or [], metas or []):
        meta = meta or {}
        if meta.get("type") == "summary" or not meta.get("source"):
            continue
        out.setdefault(meta["source"], []).append((text or "", meta))
    for rows in out.values():
        rows.sort(key=lambda r: _order(r[1]))
    return out


def text_hash(rows) -> str:
    return hashlib.sha1("\n".join(t for t, _ in rows).encode("utf-8", "replace")).hexdigest()


def pages_of(rows) -> Dict[int, str]:
    """{page (1-based): text}, as facts_service reads a document."""
    pages: Dict[int, List[str]] = {}
    for text, meta in rows:
        page = _order(meta)[0] + 1 if meta.get("page") is not None else 1
        pages.setdefault(page, []).append(text)
    return {p: "\n".join(t) for p, t in pages.items()}


def grounded_gist(gist: str, document_text: str) -> Optional[str]:
    """The gist, or None when one of its values (amount, date, code, IBAN, long number) is not in the document: the
    card must not carry a made-up amount or date. The same value in other digits or separators counts
    (chat_values, as the chat summaries are checked)."""
    from app.services import chat_values
    gist = re.sub(r"\s+", " ", (gist or "")).strip()
    if not gist:
        return None
    found = chat_values.values(document_text)
    if not all(chat_values.find(v, found) for v in chat_values.values(gist) if chat_values.worth_keeping(v)):
        return None
    return gist[:GIST_CHARS]


def make_card(name: str, facts: dict, gist: Optional[str], digest: str) -> dict:
    """The stored card from facts_service.document_facts and the gist."""
    def value(f):
        return (f or {}).get("value") if isinstance(f, dict) else None
    amounts = [a for a in facts.get("amounts") or [] if a.get("role") not in ("old", "rate")]
    dates = [d for d in facts.get("dates") or [] if not d.get("impossible")]
    return {
        "version": VERSION, "hash": digest, "name": name,
        "kind": value(facts.get("type")), "sender": value(facts.get("sender")), "date": value(facts.get("date")),
        "amounts": [{"value": a.get("value"), "fee": a.get("role") == "fee", "total": bool(a.get("total"))}
                    for a in amounts[:MAX_AMOUNTS]],
        "dates": [{"value": str(d.get("value")), "kind": d.get("kind")} for d in dates[:MAX_DATES]],
        "references": [value(r) for r in (facts.get("references") or [])[:MAX_REFS] if value(r)],
        "warnings": list(facts.get("warnings") or []),
        "gist": gist,
        "built": time.strftime("%Y-%m-%d"),
    }


def render(card: dict) -> str:
    """The card as the model reads it (one passage); labelled as StarkLLM's words, not a quote."""
    head = [f"Kind: {card['kind']}" if card.get("kind") else "",
            f"From: {card['sender']}" if card.get("sender") else "",
            f"Dated: {card['date']}" if card.get("date") else ""]
    lines = ["(StarkLLM's card of the whole document, from its text; not a quote. Values are as written in it.)"]
    if any(head):
        lines.append("; ".join(h for h in head if h))
    if card.get("amounts"):
        lines.append("Amounts: " + "; ".join(
            a["value"] + (" (total)" if a.get("total") else "") + (" (fee)" if a.get("fee") else "")
            for a in card["amounts"] if a.get("value")))
    if card.get("dates"):
        lines.append("Dates: " + "; ".join(d["value"] + (f" ({d['kind']})" if d.get("kind") else "") for d in card["dates"]))
    if card.get("references"):
        lines.append("References: " + "; ".join(card["references"]))
    if card.get("warnings"):
        lines.append("Checks: " + ", ".join(card["warnings"]))
    if card.get("gist"):
        lines.append("Gist: " + card["gist"])
    return "\n".join(lines)


def is_overview_question(message: str) -> bool:
    """A summary of several documents at once ("summarise my 15 letters", "fasse alle Briefe zusammen")."""
    from app.services import whole_question
    return whole_question.is_summary_question(message) and whole_question.names_several(message)


def piece(source: str, rows, card: dict) -> dict:
    """The card as one workspace passage: the answer's sources stay the documents, and "no good source" does not drop
    it (it stands for the whole document, like retrieval_plan's whole workspace)."""
    meta = dict(rows[0][1]) if rows else {"source": source}
    meta.pop("page", None)
    meta.update({"source": source, "locator": LOCATOR, "_collection_type": "workspace"})
    return {"id": f"card:{source}", "content": render(card), "metadata": meta, "_whole_workspace": True, "_card": True}


# --------------------------------------------------------------------------------------------------- stored cards
def load(filepath: str) -> Optional[dict]:
    from app.services import vault
    path = card_path(filepath)
    if not os.path.exists(path):
        return None
    try:
        data = json.loads(vault.read_text(path, encoding="utf-8"))
        return data if data.get("version") == VERSION else None
    except Exception as e:  # locked, damaged
        logger.warning(f"Card of {os.path.basename(filepath)} not readable: {e}")
        return None


def save(filepath: str, card: dict) -> None:
    from app.services import vault
    tmp = card_path(filepath) + ".part"
    vault.write_text(tmp, json.dumps(card, ensure_ascii=False))
    os.replace(tmp, card_path(filepath))


def remove(filepath: str) -> None:
    for p in (card_path(filepath), card_path(filepath) + ".part"):
        try:
            os.remove(p)
        except OSError:
            pass


# ------------------------------------------------------------------------------------------------- the chat hook
def overview_pieces(collection, message: str, enqueue_missing=None) -> Optional[List[dict]]:
    """The cards of every document of the workspace as passages, or None for the usual passages: the switch is off,
    the question is no summary of several documents, the workspace is small, or a document has no current card (then
    enqueue_missing(sources) is called so they are built)."""
    if not enabled() or not is_overview_question(message):
        return None
    got = collection.get(include=["documents", "metadatas"])
    docs = by_source(got.get("documents"), got.get("metadatas"))
    if len(docs) < MIN_DOCS:
        return None
    from app.services import context_budget
    tokens = sum(context_budget.estimate_tokens(t) for rows in docs.values() for t, _ in rows)
    if tokens < MIN_TOKENS:
        return None
    out, missing = [], []
    for source, rows in docs.items():
        card = load(source)
        if not card or card.get("hash") != text_hash(rows):
            missing.append(source)
            continue
        out.append(piece(source, rows, card))
    if missing:
        logger.info(f"Document cards: {len(missing)} of {len(docs)} missing or old; the passages are used, cards queued")
        if enqueue_missing is not None:
            try:
                enqueue_missing(missing)
            except Exception as e:
                logger.warning(f"Document cards could not be queued: {e}")
        return None
    logger.info(f"Document cards: {len(out)} cards (~{sum(context_budget.estimate_tokens(p['content']) for p in out)} "
                f"tokens) instead of {tokens} tokens of passages")
    return out


def enqueue_sources(workspace_id: int, sources) -> None:
    from app.db import models
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        ids = [d.id for d in db.query(models.Document).filter(models.Document.workspace_id == workspace_id,
                                                              models.Document.filepath.in_(list(sources))).all()]
    finally:
        db.close()
    for doc_id in ids:
        enqueue(doc_id)


# --------------------------------------------------------------------------------------------- background building
def _gist(rows, filepath: str, ask) -> Optional[str]:
    from app.services import summaries
    text = "\n".join(t for t, _ in rows)
    stored = summaries.load(filepath)
    if stored and stored.get("document"):
        # the first two sentences of the whole-document summary (StarkLLM's own words already)
        parts = re.split(r"(?<=[.!?\u3002\u061f])\s+", stored["document"].strip())
        return grounded_gist(" ".join(parts[:2]), text)
    return grounded_gist(ask(GIST_INSTRUCTION, text[:GIST_TEXT_CHARS], GIST_WORDS), text)


def build_card(name: str, rows, filepath: str, added=None, ask=None) -> dict:
    """The card of one document from its indexed pieces; ask(instruction, text, max_words) is the model call."""
    from app.services import facts_service
    pages = pages_of(rows)
    facts = facts_service.document_facts(pages, name, added)
    try:
        gist = _gist(rows, filepath, ask) if ask is not None else None
    except (InterruptedError, KeyboardInterrupt):
        raise
    except Exception as e:  # no gist: the facts alone still make a card
        logger.info(f"Card of {name}: no gist ({type(e).__name__}: {e})")
        gist = None
    return make_card(name, facts, gist, text_hash(rows))


def card_document(doc_id: int) -> None:
    from app.core import netguard
    from app.core.protection import protection
    from app.db import models
    from app.db.session import SessionLocal
    from app.services import summaries
    from app.services.rag_service import rag_service
    while protection.locked and not _stop.is_set():
        time.sleep(30)
    db = SessionLocal()
    try:
        doc = db.query(models.Document).filter(models.Document.id == doc_id).first()
        if not doc or doc.status != "indexed" or not doc.filepath:
            return
        ws = db.query(models.Workspace).filter(models.Workspace.id == doc.workspace_id).first()
        netguard.set_phone_request(bool(doc.by_phone))   # a document from a phone: only models on this PC
        user_id, workspace_id, filepath, name, added = ws.user_id, doc.workspace_id, doc.filepath, doc.filename, doc.created_at
    finally:
        db.close()
    got = rag_service.get_or_create_collection(workspace_id, user_id).get(
        where={"source": filepath}, include=["documents", "metadatas"])
    rows = by_source(got.get("documents"), got.get("metadatas")).get(filepath)
    if not rows:
        return
    old = load(filepath)
    if old and old.get("hash") == text_hash(rows):
        return

    def ask(instruction, text, max_words):
        with summaries.MODEL_LOCK:   # one background model call at a time (the summaries use the same lock)
            return summaries._ask(instruction, text, max_words, stop=_stop)
    card = build_card(name, rows, filepath, added, ask)
    if os.path.exists(filepath):   # not deleted meanwhile
        save(filepath, card)
        logger.info(f"Card of document {doc_id} written{'' if card.get('gist') else ' (facts only)'}")


_pending: List[int] = []
_queued: set = set()
_worker = None
_stop = threading.Event()
_lock = threading.Lock()
_wake = threading.Condition(_lock)


def enqueue(doc_id: int) -> None:
    if not enabled():
        return
    with _lock:
        if doc_id in _queued:
            return
        _queued.add(doc_id)
        _pending.append(doc_id)
        _wake.notify()
    _start()


def _start():
    global _worker
    with _lock:
        if _worker is None or not _worker.is_alive():
            _stop.clear()
            _worker = threading.Thread(target=_run, name="document-cards", daemon=True)
            _worker.start()


def stop():
    _stop.set()
    with _lock:
        _wake.notify_all()


def _run():
    while not _stop.is_set():
        with _lock:
            if not _pending:
                _wake.wait(5.0)
            doc_id = _pending.pop(0) if _pending else None
        if doc_id is None:
            continue
        try:
            card_document(doc_id)
        except InterruptedError:
            return
        except Exception as e:
            logger.error(f"Card of document {doc_id} failed: {e}", exc_info=True)
        finally:
            with _lock:
                _queued.discard(doc_id)


def resume_on_start():
    """Every indexed document without a current card is queued (a current one is skipped after one index read)."""
    if not enabled():
        return
    from app.db import models
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        ids = [d.id for d in db.query(models.Document).filter(models.Document.status == "indexed").all()]
    finally:
        db.close()
    for doc_id in ids:
        enqueue(doc_id)


def for_chat(ct, named_sources) -> Optional[List[dict]]:
    """api/chat.py: the cards of every document for a summary of many documents, or None (named files and the payment
    overview keep their own way)."""
    if not enabled() or named_sources or getattr(ct, "overview_rows", None):
        return None
    try:
        from app.services.rag_service import rag_service
        collection = rag_service.get_or_create_collection(ct.req.workspace_id, ct.current_user.id)
        return overview_pieces(collection, ct.req.message, lambda sources: enqueue_sources(ct.req.workspace_id, sources))
    except Exception as e:
        logger.warning(f"document cards skipped: {e}")
        return None
