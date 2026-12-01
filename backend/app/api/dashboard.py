"""
Dashboard aggregate stats endpoint.
Returns all summary statistics in a single request to avoid N+1 frontend queries.
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from app.db.session import get_db
from app.db import models
from app.api.auth import get_current_user
from app.services.deadlines_service import LABELS, ics_text as _ics_text, ics_fold as _ics_fold
from app.core import netguard
import asyncio
import json
import logging
import re
import requests
from app.core.protection import protection
from app.services import household

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/stats")
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Return workspace count, document count, KB stats and chat count in one query."""
    user_id = current_user.id

    # Workspace count
    workspace_count = (
        db.query(func.count(models.Workspace.id))
        .filter(household.ws_visible(user_id))
        .scalar()
    )

    # Document count (across all workspaces)
    doc_count = (
        db.query(func.count(models.Document.id))
        .join(models.Workspace, models.Document.workspace_id == models.Workspace.id)
        .filter(household.ws_visible(user_id), models.Document.status == models.DocStatus.INDEXED)
        .scalar()
    )

    # Chat count (across all workspaces)
    chat_count = (
        db.query(func.count(models.Chat.id))
        .join(models.Workspace, models.Chat.workspace_id == models.Workspace.id)
        .filter(household.chat_visible(user_id))
        .scalar()
    )

    # Message count
    message_count = (
        db.query(func.count(models.Message.id))
        .join(models.Chat, models.Message.chat_id == models.Chat.id)
        .join(models.Workspace, models.Chat.workspace_id == models.Workspace.id)
        .filter(household.chat_visible(user_id))
        .scalar()
    )

    # KB folders count
    kb_folder_count = (
        db.query(func.count(models.KnowledgeBaseFolder.id))
        .filter(models.KnowledgeBaseFolder.user_id == user_id)
        .scalar()
    )

    # KB documents count (indexed ones)
    kb_doc_count = (
        db.query(func.count(models.KnowledgeBaseDocument.id))
        .join(models.KnowledgeBaseFolder, models.KnowledgeBaseDocument.folder_id == models.KnowledgeBaseFolder.id)
        .filter(
            models.KnowledgeBaseFolder.user_id == user_id,
            models.KnowledgeBaseDocument.status == "indexed",
        )
        .scalar()
    )

    return {
        "workspaces": workspace_count or 0,
        "documents": doc_count or 0,
        "chats": chat_count or 0,
        "messages": message_count or 0,
        "kb_folders": kb_folder_count or 0,
        "kb_documents": kb_doc_count or 0,
    }

from fastapi import HTTPException


def _fetch_market_json(feature: str, url: str, headers: dict = None) -> dict:
    resp = netguard.get(url, feature=feature, headers=headers or {}, timeout=5.0)
    resp.raise_for_status()
    return resp.json()


@router.get("/market-prices")
async def get_market_prices(symbol: str, consent: int = 0, current_user: models.User = Depends(get_current_user)):
    """Proxy Yahoo Finance API to avoid frontend CORS issues.

    This is the only dashboard call that leaves the PC, so it only runs after the user switched live prices on
    in the widget (the widget then sends consent=1). Without consent nothing is requested from the internet."""
    if consent != 1:
        raise HTTPException(status_code=403, detail="Live market prices are off. Turn them on in the dashboard widget to allow this external request.")
    if symbol not in ["GC=F", "BZ=F"]:
        raise HTTPException(status_code=400, detail="Invalid symbol")

    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    try:
        return await asyncio.to_thread(_fetch_market_json, "market_prices", url, {"User-Agent": "Mozilla/5.0"})
    except netguard.OfflineBlocked as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch market data: {str(e)}")


@router.get("/crypto-prices")
async def get_crypto_prices(ids: str, consent: int = 0, current_user: models.User = Depends(get_current_user)):
    """CoinGecko prices for the dashboard widget, fetched by the engine so that the request is recorded in the network
    activity list and refused in fully offline mode (the browser used to ask CoinGecko directly)."""
    if consent != 1:
        raise HTTPException(status_code=403, detail="Live market prices are off. Turn them on in the dashboard widget to allow this external request.")
    wanted = [i for i in ids.split(",") if re.fullmatch(r"[a-z0-9-]{1,40}", i)]
    if not wanted or len(wanted) > 30:
        raise HTTPException(status_code=400, detail="Invalid ids")
    url = f"https://api.coingecko.com/api/v3/simple/price?ids={','.join(wanted)}&vs_currencies=usd&include_24hr_change=true"
    try:
        return await asyncio.to_thread(_fetch_market_json, "market_prices", url)
    except netguard.OfflineBlocked as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch market data: {str(e)}")


import time as _time

# Ollama before 0.17.1 has the "Bleeding Llama" flaw (CVE-2026-7482: memory of the server readable over its API;
# research notes, SecurityWeek, May 2026). StarkLLM installs a current Ollama itself, but an Ollama the user
# installed earlier stays old; the status says so.
MIN_OLLAMA = "0.17.1"


def _version_tuple(v: str):
    try:
        parts = tuple(int(p) for p in str(v).lstrip("v").split("-")[0].split(".")[:3])
        return parts if len(parts) == 3 and parts != (0, 0, 0) else None
    except ValueError:
        return None


def ollama_outdated(version: str) -> bool:
    """True only for a real version below MIN_OLLAMA; unknown or development versions are not flagged."""
    have = _version_tuple(version)
    return bool(have) and have < _version_tuple(MIN_OLLAMA)


@router.get("/system-status")
async def get_system_status(
    current_user: models.User = Depends(get_current_user),
):
    """
    Lightweight health probe of all local services.
    Returns status for: backend, Ollama, text model, embedding model.
    This endpoint is NOT auth-gated for health data but IS token-gated to prevent abuse.
    """
    from app.core.config import settings as app_settings

    result = {
        "backend": {"status": "online", "latency_ms": 0, "error": None},
        "ollama": {"status": "unknown", "latency_ms": None, "url": app_settings.OLLAMA_BASE_URL, "error": None},
        "text_model": {
            "name": app_settings.DEFAULT_TEXT_MODEL,
            "status": "unknown",
            "error": None
        },
        "embedding_model": {
            "name": app_settings.DEFAULT_EMBEDDING_MODEL,
            "status": "unknown",
            "error": None
        },
        "available_models": [],
        # protection at rest: locked = the key has not reached the engine, protected data cannot be read
        "protection": {"enabled": protection.enabled, "locked": protection.locked},
    }

    # Probe Ollama
    ollama_url = app_settings.OLLAMA_BASE_URL
    t0 = _time.monotonic()
    try:
        def probe_ollama():
            tags = netguard.get(f"{ollama_url}/api/tags", feature="ollama", timeout=4.0)
            tags.raise_for_status()
            latency_ms = round((_time.monotonic() - t0) * 1000)
            try:
                version = netguard.get(f"{ollama_url}/api/version", feature="ollama", timeout=4.0).json().get("version", "")
            except Exception:
                version = ""
            return tags, latency_ms, version

        tags_resp, latency, version = await asyncio.to_thread(probe_ollama)
        result["ollama"]["status"] = "online"
        result["ollama"]["latency_ms"] = latency
        result["ollama"]["error"] = None
        result["ollama"]["version"] = version or None
        result["ollama"]["min_version"] = MIN_OLLAMA
        result["ollama"]["outdated"] = ollama_outdated(version)

        models_raw = tags_resp.json().get("models", [])
        available = [m.get("name", "") for m in models_raw]
        result["available_models"] = available

        # Check if configured models are present
        text_model = app_settings.DEFAULT_TEXT_MODEL
        embed_model = app_settings.DEFAULT_EMBEDDING_MODEL

        def _model_present(name: str, available: list[str]) -> bool:
            """Exact match; a name without a tag means ':latest' (Ollama's own rule).
            'qwen2.5:7b' must NOT be satisfied by 'qwen2.5vl:7b'."""
            norm = lambda n: n if ":" in n else n + ":latest"
            return norm(name) in {norm(a) for a in available}

        text_model_present = _model_present(text_model, available)
        embed_model_present = _model_present(embed_model, available)

        result["text_model"]["status"] = "online" if text_model_present else "missing"
        result["text_model"]["error"] = None if text_model_present else f"Model '{text_model}' is missing. Run 'ollama pull {text_model}' in your terminal."

        result["embedding_model"]["status"] = "online" if embed_model_present else "missing"
        result["embedding_model"]["error"] = None if embed_model_present else f"Model '{embed_model}' is missing. Run 'ollama pull {embed_model}' in your terminal."

    except requests.exceptions.ConnectionError:
        result["ollama"]["status"] = "offline"
        result["ollama"]["error"] = "Ollama is unreachable. Ensure Ollama is installed and running (e.g. 'ollama serve')."
        result["text_model"]["status"] = "offline"
        result["text_model"]["error"] = "Cannot check model (Ollama is offline)."
        result["embedding_model"]["status"] = "offline"
        result["embedding_model"]["error"] = "Cannot check model (Ollama is offline)."
    except Exception as e:
        result["ollama"]["status"] = "degraded"
        result["ollama"]["error"] = f"Ollama connection error: {str(e)}"
        result["text_model"]["status"] = "unknown"
        result["embedding_model"]["status"] = "unknown"

    return result



# ---------------------------------------------------------------- the document home (overview page)

CALENDAR_LANG = "^(" + "|".join(LABELS) + ")$"  # every UI language: fa, ar, zh and ja got 422 (A14)
HOME_RECENT = 8
HOME_SCAN = 5000        # documents searched for dates (all of a household; the text is read once per collection)
HOME_PAST_DAYS = 14     # dates that passed lately stay visible, marked as passed
HOME_DATES = 20


def _pages_by_document(collection):
    """All indexed text of a collection, joined per document and page: ({source: {page: text}}, {document_id: {...}})."""
    got = collection.get(include=["documents", "metadatas"])
    parts_source, parts_id = {}, {}
    for text, meta in zip(got.get("documents") or [], got.get("metadatas") or []):
        meta = meta or {}
        try:
            page = int(meta["page"]) + 1 if meta.get("page") is not None else 1
        except (TypeError, ValueError):
            page = 1
        entry = (meta.get("chunk") or meta.get("chunk_index") or 0, text or "")
        if meta.get("source"):
            parts_source.setdefault(meta["source"], {}).setdefault(page, []).append(entry)
        if meta.get("document_id") is not None:
            parts_id.setdefault(meta["document_id"], {}).setdefault(page, []).append(entry)

    def join(parts):
        return {doc: {p: "\n\n".join(t for _, t in sorted(items, key=lambda x: x[0])) for p, items in pages.items()}
                for doc, pages in parts.items()}
    return join(parts_source), join(parts_id)


def _pages_by_where(collection, where: dict) -> dict:
    """Indexed text of one document, joined per page (1-based)."""
    try:
        got = collection.get(where=where, include=["documents", "metadatas"])
    except Exception:
        return {}
    parts = {}
    for text, meta in zip(got.get("documents") or [], got.get("metadatas") or []):
        meta = meta or {}
        try:
            page = int(meta["page"]) + 1 if meta.get("page") is not None else 1
        except (TypeError, ValueError):
            page = 1
        parts.setdefault(page, []).append((meta.get("chunk") or meta.get("chunk_index") or 0, text or ""))
    return {p: "\n\n".join(t for _, t in sorted(items, key=lambda x: x[0])) for p, items in parts.items()}


def mark_incoming(dates: list, pages: dict) -> list:
    """The dates with incoming=True where the user gets the money (a refund, a credit): no payment to make (A8)."""
    from app.services.money_direction import is_incoming
    return [{**d, "incoming": True}
            if d.get("kind") in ("payment", "deadline") and not d.get("notice") and not d.get("cancel")
            and is_incoming(d.get("text"), d.get("amount"), (pages or {}).get(d.get("page"))) else d
            for d in dates]


def _decided(db, user_id: int) -> dict:
    """What the user marked done: {"dates": {(scope, document id, ISO date, kind)}, "letters": {(scope, document id)}}."""
    done = db.query(models.DeadlineDone).filter(household.decisions_visible(models.DeadlineDone, user_id)).all()
    letters = db.query(models.DocumentReview).filter(
        household.decisions_visible(models.DocumentReview, user_id), models.DocumentReview.status == "done").all()
    return {"dates": {(r.scope, r.document_id, r.due_date, r.kind) for r in done},
            "letters": {(r.scope, r.document_id) for r in letters}}


def _marks(read: list):
    """For the (page, date) pairs of one letter: a function that gives the kinds a done mark of a date is stored under, as
    deadlines_service.build_deadlines makes them (several amounts on one day: "payment:45.00EUR", the first also plain)."""
    from app.services.dates_service import amount_value
    listed = {}
    for _, d in read:
        if d.get("amount") and not d.get("ambiguous"):
            here = listed.setdefault((d["kind"], d["date"]), [])
            if amount_value(d["amount"]) not in here:
                here.append(amount_value(d["amount"]))

    def kinds(d):
        here = listed.get((d["kind"], d["date"]), [])
        if len(here) < 2:
            return [d["kind"]]
        amount = amount_value(d.get("amount")) or here[0]
        return [f"{d['kind']}:{amount}"] + ([d["kind"]] if amount == here[0] else [])
    return kinds


def _still_owed(item: dict, d: dict, written) -> bool:
    """A payment whose day passed long ago and that nobody marked done is still open: a bill due after its letter was
    written, not a direct debit (the bank took it) and not money the user gets."""
    from app.services.money_direction import is_debit
    from app.services.payments_overview import is_money_due
    return (is_money_due(d) and not d.get("ambiguous") and not d.get("done")
            and item.get("letter_kind") not in ("payslip", "receipt") and (not written or d["date"] > written)
            and not is_debit(d.get("text")))


_DATES_CACHE: dict = {}


def _dates_cached(text: str, order_hint=None, written=None, reference=None):
    """find_dates for a page text, computed once per text (the home page is opened often, letters rarely change).
    order_hint: how the whole document writes slash dates, when the page alone does not show it. written: the date the
    letter was written (ISO, from its first page), so page 2 also leaves out what happened before the letter. reference:
    the day a date without a year is counted from (dates_service.letter_dates)."""
    from app.services.dates_service import find_dates
    import hashlib
    from datetime import date
    # a date without a year ("bis zum 15.12.") is read relative to today only when nothing else is known
    key = (str(reference or date.today()) + str(order_hint) + str(written)
           + hashlib.sha1(text.encode("utf-8", "ignore")).hexdigest())
    if key not in _DATES_CACHE:
        if len(_DATES_CACHE) > 20000:
            _DATES_CACHE.clear()
        _DATES_CACHE[key] = find_dates(text, reference, order_hint, written)
    return _DATES_CACHE[key]


def date_choices(db, user_id: int) -> dict:
    """The user's readings of ambiguous dates: {(scope, document_id, "03/04/2026"): "dmy" | "mdy"}."""
    return {(c.scope, c.document_id, c.literal): c.reading
            for c in db.query(models.DateChoice).filter(household.decisions_visible(models.DateChoice, user_id)).all()}


def second_readings(db, user_id: int) -> dict:
    """What the second reader found, per (scope, document id) (services/second_reader_store.py). Never in the way of the
    rules: without it the lists are as before."""
    from app.core.protection import ProtectionLocked
    from app.services import second_reader_store
    try:
        return second_reader_store.load(db, user_id)
    except ProtectionLocked:
        raise
    except Exception as e:
        logger.error("The second readings could not be loaded: %s", type(e).__name__)
        return {}


def documents_with_pages(db, user_id: int, workspace_id: int = None, include_kb: bool = True):
    """The user's indexed documents, newest first, each with its indexed text per page: (items, pages_of).
    workspace_id limits it to one workspace (and the knowledge base when include_kb).
    A document whose search index cannot be read has item["unreadable"] = True: its dates are unknown, which is not
    the same as none (see index_state)."""
    from app.core.protection import ProtectionLocked
    from app.services.dates_service import day_of
    from app.services.rag_service import rag_service

    q = (db.query(models.Document, models.Workspace)
         .join(models.Workspace, models.Document.workspace_id == models.Workspace.id)
         .filter(household.ws_visible(user_id), models.Document.status == models.DocStatus.INDEXED))
    if workspace_id is not None:
        q = q.filter(models.Workspace.id == workspace_id)
    ws_docs = q.order_by(models.Document.created_at.desc()).limit(HOME_SCAN).all()
    kb_docs = []
    if include_kb:
        kb_docs = (
            db.query(models.KnowledgeBaseDocument)
            .join(models.KnowledgeBaseFolder, models.KnowledgeBaseDocument.folder_id == models.KnowledgeBaseFolder.id)
            .filter(models.KnowledgeBaseFolder.user_id == user_id,
                    # a changed file that waits to be read again keeps its old text, and so its deadlines
                    or_(models.KnowledgeBaseDocument.status == "indexed", models.KnowledgeBaseDocument.indexed_at.isnot(None)))
            .order_by(models.KnowledgeBaseDocument.indexed_at.desc())
            .limit(HOME_SCAN)
            .all()
        )

    items = []
    for doc, ws in ws_docs:
        items.append({"scope": "ws", "id": doc.id, "workspace_id": ws.id, "workspace": ws.name, "filename": doc.filename,
                      "file_type": doc.file_type, "added": doc.created_at.isoformat() if doc.created_at else None,
                      "day": day_of(doc.created_at),
                      "shared": bool(ws.shared), "added_by_id": doc.added_by,
                      "_where": ("ws", ws.id, {"source": doc.filepath})})
    for doc in kb_docs:
        added = doc.indexed_at or doc.created_at
        items.append({"scope": "kb", "id": doc.id, "workspace_id": None, "workspace": None, "filename": doc.file_name,
                      "file_type": doc.file_type, "added": added.isoformat() if added else None,
                      "day": day_of(doc.created_at),  # not indexed_at: that moves with every re-indexing
                      "_waits": doc.status != "indexed", "_where": ("kb", None, {"document_id": doc.id})})
    # newest first; at the same time stamp the later row first (Windows clocks tick in steps of about 15 ms, so two
    # documents added together can carry the same time on the engine without Docker)
    items.sort(key=lambda i: (i["added"] or "", i["id"]), reverse=True)
    items = items[:HOME_SCAN]

    # one read per collection, not one per document: the home page stayed limited to the newest 60 documents, and a
    # household with more letters lost their deadlines (long test with 120 letters: 65 of 127 dates missing)
    pages_by_collection = {}
    pages_of, kept = [], []
    for item in items:
        scope, ws_id, where = item.pop("_where")
        waits = item.pop("_waits", False)
        key = (scope, ws_id)
        if key not in pages_by_collection:
            try:
                col = (rag_service.get_or_create_kb_collection(user_id) if scope == "kb"
                       else rag_service.get_or_create_collection(ws_id, user_id))
                pages_by_collection[key] = _pages_by_document(col)
            except ProtectionLocked:
                raise
            except Exception as e:
                logger.error(f"The search index of {scope} {ws_id or user_id} cannot be read: {e}")
                pages_by_collection[key] = None
        read = pages_by_collection[key]
        if read is None:
            item["unreadable"] = True
        by_source, by_doc_id = read or ({}, {})
        field, value = next(iter(where.items()))
        pages = (by_doc_id if field == "document_id" else by_source).get(value, {})
        if waits and not pages:
            continue  # nothing of it is in the index
        kept.append(item)
        pages_of.append(pages)
    return kept, pages_of


def index_state(items) -> dict:
    """Whether the dates of these documents could be read: {"state": "ok" | "unreadable", "documents": how many not}.
    "unreadable": the vector store is damaged or cannot be opened. The lists then say so instead of "nothing due"."""
    missing = sum(1 for i in items if i.get("unreadable"))
    return {"state": "unreadable" if missing else "ok", "documents": missing}


def _readable_or_503(index: dict):
    """A calendar file without the dates of some documents would look complete."""
    if index["state"] != "ok":
        raise HTTPException(status_code=503, detail="The search index could not be read, so dates are missing. "
                            "Close StarkLLM and open it again.")


def replaced_documents(pages_of) -> list:
    """For each document: True when a later letter of the same sender says it replaces it, by the old letter's number
    or date ("ersetzt die Rechnung Nr. ZM-2026-1187 vom 12.11.2026", "annule et remplace la facture n° FB-2611-30482",
    "sostituisce e annulla la bolletta n. LE-26-0918832"); services/corrections.py has the rules."""
    from app.services.corrections import replaced_flags
    from app.services.facts_service import is_long_document
    # a book is no letter: reading all of it on every home page cost seconds
    return replaced_flags([None if is_long_document(pages) else "\n".join(text for _, text in sorted(pages.items()))
                           for pages in pages_of])


def _describe_letter(item: dict, facts: dict, pages: dict):
    """Sender, kind and first page of a letter, for the chat's list of all letters (services/payments_overview.py)."""
    item["sender"] = (facts.get("sender") or {}).get("value")
    item["letter_kind"] = (facts.get("type") or {}).get("value")
    item["first_page"] = min(pages) if pages else 1


def letter_amount(facts: dict):
    """The amount a letter is about, for the phone's list of new documents: the amount of its first deadline or payment
    date (what is due: "Nachzahlung von 412,00 EUR ist fällig am ..."), else its first amount that is neither a fee nor
    a replaced one. Not asked_amount, which only a suspicious letter gets (and which the chat's payment overview reads)."""
    for d in facts.get("dates", []):
        if d.get("amount"):
            return d["amount"]
    return next((a["value"] for a in facts.get("amounts", []) if a.get("value") and a.get("role") not in ("fee", "old")), None)


def document_dates(db, user_id: int, workspace_id: int = None, include_kb: bool = True, past_days: int = HOME_PAST_DAYS,
                   with_overdue: bool = False):
    """Newest documents and the dates found in them (deadlines, payments, appointments), oldest date first.
    workspace_id limits the search to one workspace (and the knowledge base when include_kb). Used by the home page
    and by the chat, which hands these dates to the model for questions like "what is due in the next two weeks?".
    with_overdue (the chat's questions about payments): also unpaid bills that were due longer ago than past_days, and
    what the user marked done is marked so (A7)."""
    from datetime import date
    items, pages_of = documents_with_pages(db, user_id, workspace_id, include_kb)
    today = date.today()
    dates = dates_of_letters(items, pages_of, date_choices(db, user_id), today, past_days,
                             _decided(db, user_id) if with_overdue else None, second_readings(db, user_id))
    return today, items, dates


def dates_of_letters(items: list, pages_of: list, choices: dict, today, past_days: int = HOME_PAST_DAYS,
                     decided: dict = None, second: dict = None) -> list:
    """The dates of document_dates for these documents (items as documents_with_pages gives them, with their pages):
    marks each item (replaced, suspicious, is_letter, duplicate, sender, kind, amounts) and returns the dates, oldest
    first. No database: the tests run it over the letters of the scenario kit. decided (_decided): also list payments
    due longer ago than past_days that nobody marked done, and mark those the user did. second (second_readings): deadlines
    of the second reader the user confirmed, and check=True on those the two readers disagree about."""
    from datetime import timedelta
    from app.services.document_checks import findings
    from app.services.facts_service import is_long_document, is_machine_document

    first = today - timedelta(days=past_days)

    # a corrected letter ("ersetzt die Abrechnung vom 20.10.2026") replaces the earlier one from the same sender: the
    # earlier letter's dates and amounts are no longer valid and are not shown
    # The same rules as the deadlines list (deadlines_service): only letters have dates (a log file's timestamps are
    # none), and a letter, its copy and the photo of it are one date, read from the oldest of them.
    from app.services.deadlines_service import counts_as_letter, same_deadline, _norm_ref
    from app.services import bill_identity
    from app.services.facts_service import document_facts_cached
    dates, seen_fp = [], {}
    replaced = replaced_documents(pages_of)
    order = sorted(range(len(items)), key=lambda i: (items[i]["added"] or "", items[i]["scope"], items[i]["id"]))
    for i in order:
        item, pages = items[i], pages_of[i]
        if replaced[i]:
            item["replaced"] = True
            # the amount it asked for is void: the chat's payment overview names it as such (§50 de-01: the old
            # dentist bill 286,83 EUR was listed next to the corrected 217,88 EUR)
            try:
                old = document_facts_cached(pages, item["filename"], item.get("day"))
                item["sender"] = (old.get("sender") or {}).get("value")
                item["void_amount"] = letter_amount(old)
            except Exception:
                pass
            continue
        if is_long_document(pages):
            continue  # a book, manual or report (N30/N31: four books made the home page take 9 s, and got scam badges)
        if is_machine_document(pages, item["filename"]):
            continue  # a log, table, JSON or note: its timestamps and dates are not deadlines
        full = "\n".join(text for _, text in sorted(pages.items()))
        kinds = {f["kind"] for f in findings([{"file": item["filename"], "text": full}])}
        if kinds & {"ai_instructions", "hidden_text"}:
            item["ai_note"] = True  # the note is ignored: the letter's own dates and amounts stay (MSI §43)
        if "scam_signs" in kinds:
            item["suspicious"] = True  # a scam's "deadline" is not something to do
            facts = document_facts_cached(pages, item["filename"], item.get("day"))
            _describe_letter(item, facts, pages)
            item["is_letter"] = bool(facts.get("letter"))
            # the sum asked for: the labelled total comes first, a fee only when nothing else is asked, never a price per unit
            asked = [a for a in facts.get("amounts", []) if a.get("value") and a.get("role") != "rate"]
            item["asked_amount"] = next((a["value"] for a in asked if not a.get("role")), asked[0]["value"] if asked else None)
            item["excerpt"] = (pages.get(item["first_page"]) or "")[:700]
            continue
        facts = document_facts_cached(pages, item["filename"], item.get("day"))
        _describe_letter(item, facts, pages)
        if not counts_as_letter({"facts": facts, "file_type": item.get("file_type")}):
            continue
        item["is_letter"] = True
        item["letter_amount"] = letter_amount(facts)
        if decided is not None:  # only for the chat: the home page sends its items to the browser
            item["bill"] = {"facts": facts, "day": (facts.get("date") or {}).get("value")}
        bill = bill_identity.numbers(facts)
        fp = facts.get("fingerprint")
        if fp and fp in seen_fp:
            item["duplicate"] = True
            continue  # the same text as an earlier document: its dates are already there
        if fp:
            seen_fp[fp] = i
        refs = {_norm_ref(r["value"]) for r in facts.get("references", [])}
        from app.services.dates_service import choose_reading, letter_dates
        read = [(page, choose_reading({**f.__dict__}, choices.get((item["scope"], item["id"], f.literal))))
                for page, f in letter_dates(pages, item.get("day"), _dates_cached)]
        read += _second_dates(second, item, pages, facts, choices)
        torn = _torn_days(second, item, pages, facts)
        read = [(page, {**d, "check": True} if d["date"] in torn and not d.get("confirmed")
                 and d["kind"] in ("deadline", "payment", "objection") else d) for page, d in read]
        marks = _marks(read)
        for page, d in read:
            latest = max([d["date"], *(d.get("readings") or {}).values()])  # an open date counts by its later reading
            d = mark_incoming([{**d, "page": page}], pages)[0]
            if decided is not None and ((item["scope"], item["id"]) in decided["letters"]
                                        or any((item["scope"], item["id"], d["date"], k) in decided["dates"] for k in marks(d))):
                d["done"] = True
            if latest < first.isoformat() and not (decided is not None and _still_owed(
                    item, d, (facts.get("date") or {}).get("value"))):
                item["passed_date"] = max(item.get("passed_date") or "", latest)
                continue
            entry = {**d, "page": page, "passed": latest < today.isoformat(),
                     "scope": item["scope"], "document_id": item["id"], "workspace_id": item["workspace_id"],
                     "filename": item["filename"]}
            reading = {"kind": d["kind"], "date": d["date"], "amount": d.get("amount"), "case": facts.get("case"), "refs": refs,
                       "notice": bool(d.get("notice")), "bill": bill}
            if any(same_deadline(reading, x["_reading"]) and bill_identity.compare(bill, x["_reading"]["bill"]) != "different"
                   for x in dates):  # two bills with their own numbers are two, also on one day (A11)
                continue  # the photo of a letter, read slightly differently
            dates.append({**entry, "_reading": reading})
    for d in dates:
        d.pop("_reading")
    dates.sort(key=lambda d: (d["date"], d["filename"]))
    return dates


def _second_dates(second, item: dict, pages: dict, facts: dict, choices: dict) -> list:
    """The deadlines of the second reader the user confirmed, as (page, date) like those of the rules."""
    from app.services import second_reader_store as store
    from app.services.dates_service import choose_reading
    entry = (second or {}).get((item["scope"], item["id"]))
    if not entry or not entry["decisions"]:
        return []
    added = [d for d in store.apply(facts, pages, store.current(entry, pages)).get("dates", []) if d.get("confirmed")]
    out = []
    for d in added:
        d = choose_reading({**d, "date": d["value"]}, choices.get((item["scope"], item["id"], d.get("literal"))))
        d["date"] = d.pop("value")
        out.append((d["page"], d))
    return out


def _torn_days(second, item: dict, pages: dict, facts: dict) -> set:
    """The days on which the rules and the second reader disagree and the user has not decided."""
    from app.services import second_reader_store as store
    entry = (second or {}).get((item["scope"], item["id"]))
    if not entry or not entry["rows"]:
        return set()
    return store.torn_days(store.apply(facts, pages, store.current(entry, pages)).get("second", {}).get("items", []))


@router.get("/home")
def get_document_home(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """The newest documents (workspaces and knowledge-base folders) and the deadlines and payment dates in them.
    Dates come from fixed rules over the indexed text, so each one is in the document, with its sentence and page."""
    today, items, dates = document_dates(db, current_user.id)
    return {"today": today.isoformat(), "recent": items[:HOME_RECENT], "dates": dates[:HOME_DATES],
            "index": index_state(items)}


INBOX_NEW_DAYS = 30  # documents without a decision count as new when added in the last 30 days (older ones were
                     # there before the inbox existed; they are in their cases, not in the list of new letters)
CASE_KINDS = ("deadline", "payment", "appointment", "objection")
# (user id, scope, document id) -> whether the document is a letter (facts_service: "letter"). Filled by
# document_inbox, read by the sidebar count, which runs every 30 s and should not read every document's text.
_IS_LETTER: dict = {}


def _next_date(facts: dict, today: str):
    # an ambiguous date ("03/04/2026") is never "next": the user has to choose how to read it first
    upcoming = [d for d in facts.get("dates", []) if d.get("kind") in CASE_KINDS and not d.get("ambiguous") and d["value"] >= today]
    return min(upcoming, key=lambda d: d["value"]) if upcoming else None


def document_inbox(db, user_id: int) -> dict:
    """Every indexed document with its facts (facts_service) and the user's decision; the new ones first; and the
    documents grouped into cases by sender."""
    from datetime import date, datetime, timedelta
    from app.services.facts_service import document_facts_cached

    items, pages_of = documents_with_pages(db, user_id)
    reviews = {(r.scope, r.document_id): r for r in
               db.query(models.DocumentReview).filter(household.decisions_visible(models.DocumentReview, user_id)).all()}
    # who added a shared document and who decided about it ("Added by Anna", "Marked done by Ben")
    who = household.names(db, [i.get("added_by_id") for i in items if i.get("shared")]
                          + [r.actor_id for r in reviews.values() if r.actor_id])
    today = date.today().isoformat()
    recent = (datetime.utcnow() - timedelta(days=INBOX_NEW_DAYS)).isoformat()
    choices = date_choices(db, user_id)
    second = second_readings(db, user_id)
    from app.services import second_reader_store
    docs = []
    for item, pages, is_replaced in zip(items, pages_of, replaced_documents(pages_of)):
        facts = document_facts_cached(pages, item["filename"], item.get("day"))
        reading = second_reader_store.current(second.get((item["scope"], item["id"])), pages)
        if reading["fields"] and not is_replaced:
            facts = second_reader_store.apply(facts, pages, reading)
        if any(d.get("ambiguous") for d in facts.get("dates", [])):  # the user's choice is not part of the cached facts
            from app.services.dates_service import choose_reading
            facts = {**facts, "dates": [choose_reading(d, choices.get((item["scope"], item["id"], d.get("literal"))))
                                        for d in facts["dates"]]}
        facts = {**facts, "dates": mark_incoming(facts.get("dates", []), pages)}
        review = reviews.get((item["scope"], item["id"]))
        # only real signs of a scam make a letter "suspicious"; a note to AI assistants or hidden text alone is ignored
        # and the letter stays a normal bill with its date, shown with a calm "check before paying" (2.6.1)
        warned = set(facts.get("warnings") or [])
        suspicious = "scam_signs" in warned
        ai_note = not suspicious and bool(warned & {"ai_instructions", "hidden_text"})
        _IS_LETTER[(user_id, item["scope"], item["id"])] = bool(facts.get("letter"))
        # a note, manual, spreadsheet or photo is listed under all documents, but not among the new letters
        status = review.status if review else ("new" if facts.get("letter") and (item["added"] or "") >= recent else "done")
        docs.append({**item, "facts": facts, "status": status, "title": review.title if review else None,
                     "case": (review.case_key if review and review.case_key else facts.get("case")),
                     "replaced": is_replaced, "suspicious": suspicious, "ai_note": ai_note,
                     "next": None if is_replaced or suspicious else _next_date(facts, today)})
        shared = docs[-1].pop("shared", False)
        added_by = docs[-1].pop("added_by_id", None)
        if shared:
            docs[-1].update({"shared": True, "added_by": who.get(added_by),
                             "status_by": who.get(review.actor_id) if review and review.actor_id else None})

    # the same letter twice (a photo and the PDF, or added twice): the same text after OCR noise is removed
    first_of = {}
    for doc in sorted(docs, key=lambda d: d["added"] or ""):
        fp = doc["facts"].get("fingerprint")
        if not fp:
            continue
        if fp in first_of:
            doc["duplicate_of"] = {"scope": first_of[fp]["scope"], "id": first_of[fp]["id"], "filename": first_of[fp]["filename"]}
        else:
            first_of[fp] = doc

    cases = {}
    for doc in docs:
        key = doc["case"]
        if not key:
            continue
        c = cases.setdefault(key, {"key": key, "name": None, "documents": [], "references": [], "next": None,
                                   "suspicious": 0, "latest": None})
        c["documents"].append({"scope": doc["scope"], "id": doc["id"]})
        sender = doc["facts"].get("sender")
        if sender and not c["name"]:
            c["name"] = sender["value"]  # docs are newest first: the newest letter names the case
        for r in doc["facts"].get("references", []):
            if r["value"] not in [x["value"] for x in c["references"]]:
                c["references"].append({"kind": r["kind"], "value": r["value"]})
        if doc["next"] and (not c["next"] or doc["next"]["value"] < c["next"]["value"]):
            c["next"] = {**doc["next"], "filename": doc["filename"]}
        c["suspicious"] += 1 if doc["suspicious"] else 0
        c["latest"] = max(filter(None, [c["latest"], doc["added"]]), default=None)
    ordered = sorted(cases.values(), key=lambda c: ((c["next"] or {}).get("value") or "9999", -(len(c["documents"]))))
    return {"today": today, "documents": docs, "cases": ordered, "new_count": sum(1 for d in docs if d["status"] == "new"),
            "index": index_state(items)}


@router.get("/inbox")
def get_inbox(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """The document inbox: every document with its facts, each fact with the page and line it was read from, the
    user's decision (new or done, own title, case) and the cases (letters of one sender). Made by rules on this PC."""
    return document_inbox(db, current_user.id)


@router.get("/inbox/count")
def get_inbox_count(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """How many documents are new in the inbox, for the number next to "Inbox" in the sidebar. Reads only the
    database (the same rule as document_inbox: a letter with no decision added in the last INBOX_NEW_DAYS days, or
    marked new). Whether a document is a letter comes from the last inbox build; an unknown one builds it once."""
    from datetime import datetime, timedelta
    recent = datetime.utcnow() - timedelta(days=INBOX_NEW_DAYS)
    reviews = {(r.scope, r.document_id): r.status for r in
               db.query(models.DocumentReview).filter(household.decisions_visible(models.DocumentReview, current_user.id)).all()}
    ws = (db.query(models.Document.id, models.Document.created_at)
          .join(models.Workspace, models.Document.workspace_id == models.Workspace.id)
          .filter(household.ws_visible(current_user.id), models.Document.status == models.DocStatus.INDEXED).all())
    kb = (db.query(models.KnowledgeBaseDocument.id, models.KnowledgeBaseDocument.indexed_at, models.KnowledgeBaseDocument.created_at)
          .join(models.KnowledgeBaseFolder, models.KnowledgeBaseDocument.folder_id == models.KnowledgeBaseFolder.id)
          .filter(models.KnowledgeBaseFolder.user_id == current_user.id, models.KnowledgeBaseDocument.status == "indexed").all())
    rows = [("ws", i, added) for i, added in ws] + [("kb", i, indexed or created) for i, indexed, created in kb]
    undecided = [(scope, i) for scope, i, added in rows if (scope, i) not in reviews and added and added >= recent]
    if any((current_user.id, scope, i) not in _IS_LETTER for scope, i in undecided):
        return {"new_count": document_inbox(db, current_user.id)["new_count"]}
    new = sum(1 for scope, i, _ in rows if reviews.get((scope, i)) == "new")
    new += sum(1 for scope, i in undecided if _IS_LETTER[(current_user.id, scope, i)])
    return {"new_count": new}


class DateChoiceIn(BaseModel):
    literal: str = Field(..., max_length=20)  # the date as written in the document, "03/04/2026"
    reading: Optional[str] = Field(None, pattern="^(dmy|mdy)$")  # day first, month first; none: choose again


class ReviewIn(BaseModel):
    status: Optional[str] = Field(None, pattern="^(new|done)$")
    title: Optional[str] = Field(None, max_length=200)
    case: Optional[str] = Field(None, max_length=120)


def _owns(db, user_id: int, scope: str, document_id: int) -> bool:
    if scope == "ws":
        return db.query(models.Document).join(models.Workspace, models.Document.workspace_id == models.Workspace.id) \
            .filter(models.Document.id == document_id, household.ws_visible(user_id)).first() is not None
    if scope == "kb":
        return db.query(models.KnowledgeBaseDocument) \
            .join(models.KnowledgeBaseFolder, models.KnowledgeBaseDocument.folder_id == models.KnowledgeBaseFolder.id) \
            .filter(models.KnowledgeBaseDocument.id == document_id, models.KnowledgeBaseFolder.user_id == user_id).first() is not None
    return False


def _review(db, user_id: int, scope: str, document_id: int):
    """The decision about a document, to change. For a document of a shared workspace it is the household's one decision
    (kept under the owner's id); actor_id records who changed it."""
    owner = household.decision_owner(db, scope, document_id, user_id)
    r = db.query(models.DocumentReview).filter_by(user_id=owner, scope=scope, document_id=document_id).first()
    if not r:
        r = models.DocumentReview(user_id=owner, scope=scope, document_id=document_id, status="new")
        db.add(r)
    r.actor_id = user_id
    return r


@router.post("/inbox/{scope}/{document_id}")
def set_review(
    scope: str,
    document_id: int,
    body: ReviewIn,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Mark a document done or new, give it the user's own title, or put it into another case. Only what is sent
    changes; an empty title or case goes back to StarkLLM's suggestion."""
    if not _owns(db, current_user.id, scope, document_id):
        raise HTTPException(status_code=404, detail="Document not found")
    r = _review(db, current_user.id, scope, document_id)
    sent = body.model_dump(exclude_unset=True)
    if "status" in sent and sent["status"]:
        if r.status != sent["status"] or r.id is None:
            household.log_document(db, scope, document_id, current_user.id,
                                   "marked_done" if sent["status"] == "done" else "marked_new")
        r.status = sent["status"]
    if "title" in sent:
        r.title = (sent["title"] or "").strip() or None
    if "case" in sent:
        r.case_key = (sent["case"] or "").strip().lower() or None
    if "title" in sent or "case" in sent:
        household.log_document(db, scope, document_id, current_user.id, "edited")
    db.commit()
    return {"scope": scope, "id": document_id, "status": r.status, "title": r.title, "case": r.case_key}


@router.post("/inbox/{scope}/{document_id}/date")
def set_date_choice(
    scope: str,
    document_id: int,
    body: DateChoiceIn,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """The user says how an ambiguous date of a document ("03/04/2026") is read: day first or month first. Without a
    reading the choice is taken back. Only then does the date count for the deadline list, reminders and calendar."""
    if not _owns(db, current_user.id, scope, document_id):
        raise HTTPException(status_code=404, detail="Document not found")
    rows = [c for c in db.query(models.DateChoice).filter(
        household.decisions_visible(models.DateChoice, current_user.id), models.DateChoice.scope == scope,
        models.DateChoice.document_id == document_id).all() if c.literal == body.literal]
    if not body.reading:
        for c in rows:
            db.delete(c)
    elif rows:
        rows[0].reading, rows[0].actor_id = body.reading, current_user.id
    else:   # a shared document's reading is the household's (kept under the owner's id)
        db.add(models.DateChoice(user_id=household.decision_owner(db, scope, document_id, current_user.id), scope=scope,
                                 document_id=document_id, literal=body.literal, reading=body.reading,
                                 actor_id=current_user.id))
    household.log_document(db, scope, document_id, current_user.id, "date_read")
    db.commit()
    return {"scope": scope, "id": document_id, "literal": body.literal, "reading": body.reading}


@router.post("/inbox/done")
def set_all_done(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Mark every new document done (for a start with many letters already in StarkLLM)."""
    inbox = document_inbox(db, current_user.id)
    changed = 0
    for doc in inbox["documents"]:
        if doc["status"] == "new":
            _review(db, current_user.id, doc["scope"], doc["id"]).status = "done"
            household.log_document(db, doc["scope"], doc["id"], current_user.id, "marked_done")
            changed += 1
    db.commit()
    return {"done": changed}


def _calendar_word(d: dict, words: dict) -> str:
    if d.get("notice") or d.get("cancel"):
        return words["notice"]
    return words["incoming"] if d.get("incoming") else words.get(d["kind"], words["date"])


def dates_calendar(today, dates, stamp: str, lang: str = "en") -> str:
    """The upcoming dates as an iCalendar file in the UI language: all-day events for deadlines, payments and changes, timed events for
    appointments, each with a reminder (3 days before a deadline or payment, 1 day before an appointment)."""
    import hashlib
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//StarkLLM//Document dates//EN", "CALSCALE:GREGORIAN",
             "X-WR-CALNAME:StarkLLM"]
    words = LABELS.get(lang, LABELS["en"])
    for d in dates:
        if d.get("passed"):
            continue
        if d.get("ambiguous") or d.get("check"):
            continue  # no calendar entry or reminder for a date the user has not read for us, or has to check
        day = d["date"].replace("-", "")
        title = f"{_calendar_word(d, words)}: {d['filename']}" + (f" ({d['amount']})" if d.get("amount") else "")
        uid = hashlib.sha256(f"{d['filename']}|{d['date']}|{d['kind']}".encode()).hexdigest()[:24] + "@starkllm.local"
        lines += ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{stamp}"]
        if d["kind"] == "appointment" and d.get("time"):
            hh, mm = d["time"].split(":")
            lines += [f"DTSTART:{day}T{hh}{mm}00", "DURATION:PT1H"]
            alarm = "-P1D"
        else:
            lines += [f"DTSTART;VALUE=DATE:{day}", "DURATION:P1D", "TRANSP:TRANSPARENT"]
            alarm = "-P3D"
        lines += [_ics_fold(f"SUMMARY:{_ics_text(title)}"), _ics_fold(f"DESCRIPTION:{_ics_text(d.get('text', ''))}"),
                  "BEGIN:VALARM", "ACTION:DISPLAY", f"TRIGGER:{alarm}", _ics_fold(f"DESCRIPTION:{_ics_text(title)}"),
                  "END:VALARM", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


@router.get("/dates.ics")
def get_dates_calendar(
    lang: str = Query("en", pattern=CALENDAR_LANG),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """The deadlines, payments and appointments of the home page as a calendar file (Outlook, Google, Apple, phone).
    Made on this PC; nothing is sent anywhere."""
    from datetime import datetime, timezone
    from fastapi.responses import Response
    today, items, dates = document_dates(db, current_user.id, past_days=0)
    _readable_or_503(index_state(items))
    body = dates_calendar(today, dates, datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"), lang)
    return Response(body, media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="StarkLLM-dates.ics"'})


# ---------------------------------------------------------------- deadlines, reminders, calendar (inbox step B5)

def _kb_folders(db, user_id: int, workspace_id: int, include_kb: bool):
    """Which knowledge-base documents count for a workspace's deadlines (deadlines_service.in_workspace): None when the
    knowledge base is off, else ({document id: folder id}, the folders the workspace uses or None for all). The same
    rule as the chat: the owner's folder choice for the workspace, an empty choice means no knowledge base."""
    if not include_kb:
        return None
    ws = db.query(models.Workspace).filter(models.Workspace.id == workspace_id, household.ws_visible(user_id)).first()
    active = None
    if ws is not None and ws.active_kb_dir_ids and ws.user_id == user_id:
        try:
            chosen = json.loads(ws.active_kb_dir_ids)
            if isinstance(chosen, list):
                if not chosen:
                    return None
                active = set(chosen)
        except ValueError:
            active = None
    folder_of = dict(db.query(models.KnowledgeBaseDocument.id, models.KnowledgeBaseDocument.folder_id)
                     .join(models.KnowledgeBaseFolder, models.KnowledgeBaseDocument.folder_id == models.KnowledgeBaseFolder.id)
                     .filter(models.KnowledgeBaseFolder.user_id == user_id).all())
    return folder_of, active


def _deadlines(db, user_id: int, workspace_id: int = None, include_kb: bool = False):
    """(today, deadlines with their reminders) for the user's inbox letters; with workspace_id only that workspace's
    letters (and the knowledge base's when include_kb, as in that workspace's chat)."""
    today, deadlines, _ = _deadlines_and_index(db, user_id, workspace_id, include_kb)
    return today, deadlines


def _deadlines_and_index(db, user_id: int, workspace_id: int = None, include_kb: bool = False):
    """_deadlines, and whether the search index of these letters could be read (index_state)."""
    from app.services.deadlines_service import add_done, add_reminders, build_deadlines, in_workspace
    inbox = document_inbox(db, user_id)
    if workspace_id is not None:
        inbox = in_workspace(inbox, workspace_id, _kb_folders(db, user_id, workspace_id, include_kb))
    # reminders are personal; a done mark on a shared letter is the household's ("Marked done by Anna")
    rows = db.query(models.DeadlineReminder).filter(models.DeadlineReminder.user_id == user_id).all()
    done = db.query(models.DeadlineDone).filter(household.decisions_visible(models.DeadlineDone, user_id)).all()
    shared_ids = {d["id"] for d in inbox["documents"] if d.get("shared")}
    who = household.names(db, [r.actor_id for r in done if r.scope == "ws" and r.document_id in shared_ids])
    deadlines = add_reminders(build_deadlines(inbox, inbox["today"]), rows, inbox["today"])
    incoming = {(doc["scope"], doc["id"], f["value"], f["kind"], f.get("text"), f.get("amount")) for doc in inbox["documents"]
                for f in doc["facts"].get("dates", []) if f.get("incoming")}
    for d in deadlines:  # money the user gets is no payment to make
        d["incoming"] = (d["scope"], d["document_id"], d["date"], d["kind"], d.get("text"), d.get("amount")) in incoming
    return inbox["today"], add_done(deadlines, done, who), index_state(inbox["documents"])


@router.get("/deadlines")
def get_deadlines(
    workspace_id: Optional[int] = Query(default=None),
    include_kb: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Every deadline, payment and appointment of the inbox letters, oldest first, each with the sentence it was read
    from, its page and line, what is due, and the reminders the user set. State: overdue, today, soon (within a
    week) or upcoming. Deadlines the user marked done are in the list with done=true (so the mark can be undone) and
    are not counted. Found by fixed rules in the document text; no model is asked. workspace_id: only the letters of
    the workspace the user has open (the knowledge base's too with include_kb, as in its chat); without it, all."""
    today, deadlines, index = _deadlines_and_index(db, current_user.id, workspace_id, include_kb)
    open_ones = [d for d in deadlines if not d["done"]]
    counts = {s: sum(1 for d in open_ones if d["state"] == s) for s in ("overdue", "today", "soon", "upcoming")}
    counts["done"] = len(deadlines) - len(open_ones)
    return {"today": today, "deadlines": deadlines, "counts": counts, "index": index,
            "reminders_due": sum(1 for d in deadlines if d["reminder_active"])}


class RemindersIn(BaseModel):
    key: str = Field(..., max_length=120)
    days_before: list[int] = Field(default_factory=list, max_length=20)


class AckIn(BaseModel):
    key: str = Field(..., max_length=120)


class DoneIn(BaseModel):
    key: str = Field(..., max_length=120)
    done: bool = True


def _checked_key(db, user_id: int, key: str) -> dict:
    from app.services.deadlines_service import parse_key
    parts = parse_key(key)
    if not parts:
        raise HTTPException(status_code=422, detail="Not a deadline key")
    if not _owns(db, user_id, parts["scope"], parts["document_id"]):
        raise HTTPException(status_code=404, detail="Document not found")
    return parts


def _group(db, user_id: int, key: str):
    """(the deadline's own key parts, the parts of every key in its duplicate group). A letter, its copy and the photo
    of it are one deadline: reminders and the done mark belong to the whole group, whichever document's key is sent."""
    from app.services.deadlines_service import parse_key
    _checked_key(db, user_id, key)
    _, deadlines = _deadlines(db, user_id)
    found = next((d for d in deadlines if key in d["keys"]), None)
    keys = found["keys"] if found else [key]
    return parse_key(found["key"] if found else key), [parse_key(k) for k in keys]


def _group_rows(db, model, visible, group: list):
    """Rows of `model` for the keys of a deadline group; visible: the clause of the rows the account may change (its own
    reminders; for done marks also the household's)."""
    from sqlalchemy import and_, or_
    return db.query(model).filter(visible, or_(*[
        and_(model.scope == g["scope"], model.document_id == g["document_id"], model.due_date == g["due"], model.kind == g["kind"])
        for g in group])).all()


def _to_check(db, user_id: int, key: str) -> bool:
    """The two readers of the letter disagree about this deadline and the user has not decided: no reminder from it."""
    _, deadlines = _deadlines(db, user_id)
    return any(d.get("check") for d in deadlines if key in d["keys"])


@router.put("/deadlines/reminders")
def set_deadline_reminders(
    body: RemindersIn,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Set the reminders of one deadline: remind me N days before (0 = on the day). The list replaces the earlier
    one; an empty list removes the reminders. Stored on this PC; the dashboard shows a reminder from its day."""
    from app.services.deadlines_service import MAX_REMINDER_DAYS, MAX_REMINDERS, clean_offsets
    offsets = clean_offsets(body.days_before)
    if offsets is None:
        raise HTTPException(status_code=422, detail=f"Reminders: up to {MAX_REMINDERS}, each 0 to {MAX_REMINDER_DAYS} days before")
    own, group = _group(db, current_user.id, body.key)
    if offsets and _to_check(db, current_user.id, body.key):
        raise HTTPException(status_code=409, detail={"code": "please_check"})
    kept = {}
    for row in _group_rows(db, models.DeadlineReminder, models.DeadlineReminder.user_id == current_user.id, group):
        if row.days_before in offsets and row.days_before not in kept:
            kept[row.days_before] = row
        else:
            db.delete(row)
    for days in offsets:
        if days not in kept:
            db.add(models.DeadlineReminder(user_id=current_user.id, scope=own["scope"], document_id=own["document_id"],
                                           due_date=own["due"], kind=own["kind"], days_before=days))
    db.commit()
    return {"key": body.key, "reminders": offsets}


@router.post("/deadlines/reminders/ack")
def acknowledge_deadline_reminders(
    body: AckIn,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """The user saw the reminder: it leaves the dashboard. Reminders for later days of the same deadline stay."""
    from datetime import date, timedelta
    own, group = _group(db, current_user.id, body.key)
    today, due = date.today(), date.fromisoformat(own["due"])
    changed = 0
    for r in _group_rows(db, models.DeadlineReminder, models.DeadlineReminder.user_id == current_user.id, group):
        if due - timedelta(days=r.days_before) <= today and not r.acknowledged:
            r.acknowledged = 1
            changed += 1
    db.commit()
    return {"key": body.key, "acknowledged": changed}


@router.put("/deadlines/done")
def set_deadline_done(
    body: DoneIn,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Mark one deadline done (a paid invoice) or take the mark back. Independent of the letter, which stays in the
    inbox; a done deadline leaves the dashboard and the calendar file. Stored on this PC."""
    own, group = _group(db, current_user.id, body.key)
    rows = _group_rows(db, models.DeadlineDone, household.decisions_visible(models.DeadlineDone, current_user.id), group)
    if body.done and not rows:
        # the mark goes on the deadline's own document and, if that one is private, also on a shared copy of the letter,
        # so that the other members see it (a shared document's mark is kept under the owner's id)
        targets = [own]
        if not household.is_shared_document(db, own["scope"], own["document_id"]):
            shared_copy = next((g for g in group if household.is_shared_document(db, g["scope"], g["document_id"])), None)
            if shared_copy:
                targets.append(shared_copy)
        for g in targets:
            db.add(models.DeadlineDone(user_id=household.decision_owner(db, g["scope"], g["document_id"], current_user.id),
                                       scope=g["scope"], document_id=g["document_id"], due_date=g["due"], kind=g["kind"],
                                       actor_id=current_user.id))
            household.log_document(db, g["scope"], g["document_id"], current_user.id, "deadline_done")
    elif not body.done:
        for row in rows:
            db.delete(row)
            household.log_document(db, row.scope, row.document_id, current_user.id, "deadline_open")
    db.commit()
    return {"key": body.key, "done": body.done}


@router.get("/deadlines.ics")
def get_deadlines_calendar(
    key: list[str] = Query(default=[]),
    lang: str = Query("en", pattern=CALENDAR_LANG),
    workspace_id: Optional[int] = Query(default=None),
    include_kb: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """The deadlines as a calendar file (RFC 5545) for Outlook, Google, Apple or a phone: the ones named with `key`
    (one or several), else every deadline from today on; deadlines marked done are left out. All-day events, each with an alarm (the reminders the user
    set, else 3 days before). Made on this PC; nothing is sent anywhere."""
    from datetime import datetime, timezone
    from fastapi.responses import Response
    from app.services.deadlines_service import deadlines_calendar
    today, deadlines, index = _deadlines_and_index(db, current_user.id, workspace_id, include_kb)
    deadlines = [d for d in deadlines if not d["done"]]
    if key:
        chosen = [d for d in deadlines if d["key"] in set(key)]
        if not chosen:
            _readable_or_503(index)
            raise HTTPException(status_code=404, detail="Deadline not found")
        if all(d.get("check") for d in chosen):
            raise HTTPException(status_code=409, detail={"code": "please_check"})
        name = "StarkLLM-deadline.ics" if len(chosen) == 1 else "StarkLLM-deadlines.ics"
    else:
        _readable_or_503(index)
        chosen = [d for d in deadlines if d["state"] != "overdue"]
        name = "StarkLLM-deadlines.ics"
    chosen = [d for d in chosen if not d.get("check")]  # no calendar entry from a date the two readers disagree about
    chosen = [{**d, "kind": "incoming"} if d["incoming"] else d for d in chosen]  # its own word in the calendar
    body = deadlines_calendar(chosen, datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"), lang)
    return Response(body, media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})
