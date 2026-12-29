"""Which document text a chat answer gets (retrieval plan, 2.8.1).

Until 2.8.0 every answer got the five best passages of the workspace search, about 3000 characters, whatever the size
of the workspace and of the model's window. The MSI model comparison of 9 Dec 2026 (qwen3.8:27b, four documents of
2.6k to 19k characters, 37k in all, knowledge base off) missed a needed passage in 21 of 30 answers: the model said
"not in the documents" or asked for the text. In Persian all five passages of one question came from the contract, but
not the one with the rent. Now:

- whole workspace: when every passage of the workspace fits in WHOLE_SHARE of the model's window, next to a fixed
  reserve for the system prompt, the history and the answer, the answer gets all of them, file by file and in the
  order of each file (page, piece). The search still runs: its passages keep their exact codes and bridge marks, and
  the knowledge base passages come from it as before. The "no good source" check (source_quality.py) does not leave a
  whole workspace out (MSI, 12 Dec 2026: "brief summary of my documents" shares no topic word with a rent contract,
  and the model got none of the four documents it was sent whole); the model reads everything and says what is not there.
  The order does not depend on the question, so the document text is the same in every turn.
- otherwise the best passages, as many as fit in PASSAGE_SHARE of the window (MIN_PASSAGES to MAX_PASSAGES), and for
  the local Ollama as many as fit in the budget the whole workspace would have had (at most MAX_LOCAL_PASSAGES), with at
  least one passage of every document among the search's best 2 x k, so one long document does not crowd out the
  others. A question that names files keeps the search's own order (rag_service._of_each_named does the same per file).
- a question about all letters (dates and payments overview) of a small workspace that does not fit whole: every
  piece, as before (SMALL_WORKSPACE_CHUNKS, SMALL_WORKSPACE_CHARS).

The whole workspace only goes to the local Ollama: a cloud provider gets the best passages, not every document.
The history needs no measuring here: context_budget.fit_chat_messages shortens it when the prompt would not fit, and
never cuts the system prompt that carries the documents.
"""
import logging
import os
import time
from typing import Dict, List, Optional, Tuple

from app.core.config import settings
from app.services import abbreviations, context_budget, focus_documents, small_cpu

logger = logging.getLogger(__name__)

WHOLE_SHARE = 0.5          # at most half of the window for whole documents
RESERVE_TOKENS = 6144      # system prompt without the documents (~3k) and the recent history
PASSAGE_SHARE = 0.125      # the best passages: an eighth of the window
PASSAGE_TOKENS = 250       # one piece of ~700 characters
MIN_PASSAGES, MAX_PASSAGES = 5, 10
# MSI score of 11 Dec 2026 (ae69acea, four letters of 38 to 51 pieces): at window 16384 the workspace did not fit whole
# (8192 tokens) and the answer got 8 passages, about 2000 tokens, while 6000 more were free. The three models at 16384
# said "not in the documents" for the rent, the fees and the deadlines; the one at 24576 read everything and scored
# 87 % against 38-48 %. So the local Ollama fills that budget with the best passages; a cloud provider does not.
MAX_LOCAL_PASSAGES = 24
PIECE_HEADER_TOKENS = 12   # "[Document: name (Chunk n)]" in front of every piece
MIN_PIECE_TOKENS = 40      # more pieces than budget / this: the workspace is not read whole (no get of thousands)
MIN_CANDIDATES = 20       # what the search took for five passages
SMALL_WORKSPACE_CHUNKS = 20
SMALL_WORKSPACE_CHARS = 14000


def window(model: str, provider: Optional[str], base_url: Optional[str], prefs: Optional[dict] = None) -> int:
    """The model's window as the chat uses it: the context size the user chose in Settings (prefs, chat_settings.window,
    as chat_compaction.fit applies it), else the engine's (context_budget.window_for, cached); the old 16384 when
    unknown. Topol, 2.9.0: the plan was made for the engine's 24576 while the chat ran in a chosen 8192, and the trim
    left documents out (left_out_notice.py)."""
    try:
        top = int(context_budget.window_for(model, provider or "ollama", base_url))
    except Exception as e:
        logger.warning(f"retrieval plan: window unknown ({type(e).__name__})")
        return context_budget.DEFAULT_CONTEXT
    try:
        from app.services import chat_settings
        if prefs and chat_settings.context_size(prefs, model):
            return int(chat_settings.window(prefs, model, top))
    except Exception as e:
        logger.warning(f"retrieval plan: chosen window not read ({type(e).__name__})")
    return top


def budget_window(model: str, provider: Optional[str], base_url: Optional[str], prefs: Optional[dict] = None) -> int:
    """window() in estimated tokens, as chat_compaction.fit counts it: divided by the engine's own counts of this model
    (context_budget.largest_correction, #561). The plan's budgets use it, so a workspace read whole is not cut later."""
    return int(window(model, provider, base_url, prefs) / context_budget.largest_correction(model))


def summary_budget(model: str, provider: Optional[str], base_url: Optional[str], num_predict=None, prefs=None) -> int:
    """Tokens the layered summaries of a whole-document question may take in this model's window (#560)."""
    win = budget_window(model, provider, base_url, prefs)
    budget = context_budget.section_budgets(win, num_predict)["summaries"]
    # a small PC without a graphics card reads a few dozen tokens per second (small_cpu.py)
    return min(budget, small_cpu.passage_tokens(win)) if small_cpu.active(provider, base_url) else budget


def whole_budget(window_tokens: int, num_predict=None) -> int:
    """Tokens the whole workspace may take: WHOLE_SHARE of the window, and never more than is left after the answer,
    the estimate's margin and the reserve."""
    free = (window_tokens - context_budget.answer_tokens(num_predict) - context_budget.safety_margin(window_tokens)
            - RESERVE_TOKENS)
    return max(0, min(int(window_tokens * WHOLE_SHARE), free))


def passages_for(window_tokens: int) -> int:
    """How many of the best passages an answer gets: grows with the window (16384: 8, 32768 and more: 10)."""
    return max(MIN_PASSAGES, min(MAX_PASSAGES, int(window_tokens * PASSAGE_SHARE) // PASSAGE_TOKENS))


def passages_in(window_tokens: int, num_predict=None, local: bool = True) -> int:
    """How many of the best passages an answer gets when the workspace does not fit whole: passages_for, and for the
    local Ollama as many as fit in whole_budget (16384: 24 instead of 8, 8192: still 5)."""
    k = passages_for(window_tokens)
    if not local:
        return k
    room = whole_budget(window_tokens, num_predict) // (PASSAGE_TOKENS + PIECE_HEADER_TOKENS)
    return max(k, min(MAX_LOCAL_PASSAGES, room))


def piece_chars() -> int:
    return int(getattr(settings, "RAG_CHUNK_SIZE", 700) or 700) + 100


def _number(value) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _file(meta: dict) -> str:
    return str(meta.get("file_name") or meta.get("source") or meta.get("file_path") or "")


def order_key(piece: Dict) -> tuple:
    """File by file (by name), then page and piece in the file."""
    meta = piece.get("metadata") or {}
    return (_file(meta).casefold(), str(meta.get("source") or ""), _number(meta.get("page")), _number(meta.get("chunk")),
            str(piece.get("id") or ""))


def whole_workspace(collection, budget_tokens: int) -> Optional[List[Dict]]:
    """Every piece of the workspace in document order, or None when they do not fit in budget_tokens."""
    count = collection.count()
    if not isinstance(count, int) or count <= 0 or count * MIN_PIECE_TOKENS > budget_tokens:
        return None
    got = collection.get(include=["documents", "metadatas"])
    texts, metas, ids = got.get("documents") or [], got.get("metadatas") or [], got.get("ids") or []
    pieces = [{"id": ids[i] if i < len(ids) else None, "content": text or "",
               "metadata": {**(metas[i] if i < len(metas) and metas[i] else {}), "_collection_type": "workspace"}}
              for i, text in enumerate(texts)]
    tokens = sum(context_budget.estimate_tokens(p["content"]) + PIECE_HEADER_TOKENS for p in pieces)
    if not pieces or tokens > budget_tokens:
        return None
    return sorted(pieces, key=order_key)


def in_document_order(pieces: List[Dict], ranked: List[Dict]) -> List[Dict]:
    """All pieces; a piece the search found is its search result (scores, marks), with the piece's full text."""
    by_id = {r.get("id"): r for r in ranked if r.get("id")}
    rank = {r.get("id"): n for n, r in enumerate(ranked) if r.get("id")}  # search_rank.py: the search's order is kept
    out = []
    for piece in pieces:
        hit = by_id.pop(piece["id"], None)
        if hit is None:
            out.append(piece)
            continue
        item = dict(hit)
        item["_rank"] = rank[piece["id"]]
        item["content"] = piece["content"]
        item["metadata"] = {**piece["metadata"], **(hit.get("metadata") or {})}
        out.append(item)
    return out + [r for r in ranked if r.get("id") in by_id or not r.get("id")]


def diverse(ranked: List[Dict], k: int) -> List[Dict]:
    """k of the ranked passages, in their order: the best of every document among them first (at most k documents),
    then the best of the rest. Passages with an exact code of the question always stay."""
    first: Dict[str, int] = {}
    for i, r in enumerate(ranked):
        first.setdefault(_file(r.get("metadata") or {}), i)
    must = set(sorted(first.values())[:k]) | {i for i, r in enumerate(ranked) if r.get("_exact_code")}
    keep = set(range(min(k, len(ranked)))) | must
    for i in sorted(keep - must, reverse=True):
        if len(keep) <= k:
            break
        keep.discard(i)
    return [ranked[i] for i in sorted(keep)]


def within(results: List[Dict], max_chars: int) -> List[Dict]:
    """The passages up to max_chars characters (the last one cut), as rag_service._truncate_context."""
    out, used = [], 0
    for r in results:
        text = r.get("content") or ""
        if used + len(text) <= max_chars:
            out.append(r)
            used += len(text)
            continue
        if max_chars - used > 50:
            out.append({**r, "content": text[:max_chars - used - 3] + "..."})
        break
    return out


def retrieve(rag, *, model: str, provider: Optional[str], base_url: Optional[str], overview: bool = False,
             num_predict=None, few: int = 0, prefs: Optional[dict] = None, **search) -> Tuple[List[Dict], List[Dict]]:
    """(workspace passages, knowledge base passages) for one answer. search: the keyword arguments of
    rag.query_merged (workspace_id, user_id, query_text, use_kb, ...) without n_results and max_ws_chars.
    few: a question the chat itself may answer gets only this many best passages, never the whole workspace
    (document_need.py). prefs: the user's chat settings (Settings > Chat), for the context size chosen there."""
    started = time.perf_counter()
    win = window(model, provider, base_url, prefs)
    est = int(win / context_budget.largest_correction(model))  # budget_window(): as chat_compaction.fit counts it
    local = (provider or "ollama") == "ollama" and not base_url
    k = min(few, passages_in(est, num_predict, local)) if few else passages_in(est, num_predict, local)
    # a small PC without a graphics card: fewer passages and a budget in tokens for all of them (small_cpu.py)
    small = small_cpu.active(provider, base_url)
    whole_tokens, room = whole_budget(est, num_predict), small_cpu.passage_tokens(est)
    if small:
        k = min(k, small_cpu.MAX_PASSAGES)
        share = 1 - small_cpu.KB_SHARE if search.get("use_kb") else 1
        whole_tokens = min(whole_tokens, int(room * share))
    pieces, count = None, 0
    try:
        collection = rag.get_or_create_collection(search["workspace_id"], search["user_id"])
        count = collection.count()
        if local and not few:
            pieces = whole_workspace(collection, whole_tokens)
    except Exception as e:  # the normal search instead
        logger.warning(f"retrieval plan: workspace size unknown ({type(e).__name__}: {e})")
    count = count if isinstance(count, int) else 0
    if pieces:
        mode, n, chars = "whole", k, None
    elif overview and 0 < count <= SMALL_WORKSPACE_CHUNKS:
        mode, n, chars = "all pieces", max(k, count), max(SMALL_WORKSPACE_CHARS, k * piece_chars())
    elif search.get("named_sources"):
        mode, n, chars = "named", k, k * piece_chars()
    else:
        mode, n, chars = "few" if few else "best", 2 * k, 2 * k * piece_chars()
    best = mode in ("best", "few")
    if best:  # a longer list of the same candidates (as many as for 3 x k), not a larger search
        search["n_candidates"] = max(MIN_CANDIDATES, 3 * k)
    # Repeated sentences are removed from the pieces the answer gets, not from the search's longer list: there a
    # sentence was taken out of a piece because an earlier candidate held it, and that candidate was then not among
    # the k (MSI, 12 Dec 2026: the German annex piece 697 > 607 characters). So compression runs after the choice.
    # The other modes keep what the search returns, compressed there as before.
    compress = search.get("use_context_compression")
    compress = getattr(settings, "RAG_CONTEXT_COMPRESSION", True) if compress is None else compress
    if best:
        search["use_context_compression"] = False
    # a short name of an office is searched with its full name too, and the other way round (abbreviations.py, D66)
    search["query_text"] = abbreviations.expanded(search.get("query_text") or "")
    ws, kb = rag.query_merged(n_results=n, max_ws_chars=chars, **search)
    if mode == "whole":
        # marked: the answer reads every document, so chat.py does not leave them out as "no good source"
        ws = [{**r, "_whole_workspace": True} for r in in_document_order(pieces, ws)]
    elif best:
        # the documents the question is about first (focus_documents), then the best of every document
        ws = diverse(focus_documents.focus(ws, k, lambda r: _file(r.get("metadata") or {})), k)
        if compress:
            ws, kb = rag._compress_context(ws), rag._compress_context(kb)
        ws = within(ws, k * piece_chars())
    if small:
        question = search.get("query_text") or ""
        if mode == "whole":  # every piece stays; the knowledge base gets what they leave free
            kb = small_cpu.fit(small_cpu.without_repeats(kb, [small_cpu._key(r.get("content")) for r in ws]), question,
                               room - small_cpu.used_tokens(ws))
        else:  # the workspace passages are fitted in chat.py, after their neighbouring pieces were added
            kb = small_cpu.fit(small_cpu.without_repeats(kb, [small_cpu._key(r.get("content")) for r in ws]), question,
                               int(room * small_cpu.KB_SHARE) if ws else room)
    for r in ws:  # log_prompt: the length after compression and the cut, before chat.py adds the neighbours
        r.setdefault("_raw_chars", len(r.get("content") or ""))
        r["_kept_chars"] = len(r.get("content") or "")
    logger.info(f"Retrieval plan: {mode}{' (small CPU)' if small else ''} | window={win}{f' (~{est} est.)' if est != win else ''} k={k} pieces={count} ws={len(ws)} "
                f"tokens~{sum(context_budget.estimate_tokens(r.get('content')) for r in ws)} "
                f"{(time.perf_counter() - started) * 1000:.0f} ms")
    return ws, kb


def _document_ids(db, workspace_id: int, user_id: int, ws: List[Dict], kb: List[Dict]) -> Dict[str, int]:
    """Database id of each passage's file (workspace documents, then the user's knowledge base files), by path."""
    from app.db import models
    out: Dict[str, int] = {}
    paths = {str((r.get("metadata") or {}).get("source") or "") for r in ws} - {""}
    if paths:
        out.update(db.query(models.Document.filepath, models.Document.id).filter(
            models.Document.workspace_id == workspace_id, models.Document.filepath.in_(paths)).all())
    paths = {str((r.get("metadata") or {}).get("source") or "") for r in kb} - {""}
    if paths:
        out.update(db.query(models.KnowledgeBaseDocument.file_path, models.KnowledgeBaseDocument.id)
                   .join(models.KnowledgeBaseFolder).filter(models.KnowledgeBaseFolder.user_id == user_id,
                                                            models.KnowledgeBaseDocument.file_path.in_(paths)).all())
    return out


def piece_line(ws: List[Dict], kb: List[Dict], doc_ids: Dict[str, int]) -> str:
    """Which pieces reach the prompt: scope, document id, page and piece, characters before compression > after
    compression and the cut > sent (with the neighbouring pieces). Never text, question or file names."""
    parts = []
    for scope, results in (("ws", ws), ("kb", kb)):
        for r in results:
            meta = r.get("metadata") or {}
            page = f"p{_number(meta.get('page'))}" if meta.get("page") is not None else ""
            sent = len(r.get("for_model") or r.get("content") or "")
            parts.append(f"{scope}:doc={doc_ids.get(str(meta.get('source') or ''), '?')} {page}c{_number(meta.get('chunk'))} "
                         f"chars={_number(r.get('_raw_chars', sent))}>{_number(r.get('_kept_chars', sent))}>{sent}")
    return f"RAG prompt pieces ({len(parts)}): " + ("; ".join(parts) or "none")


def log_prompt(log, db, workspace_id: int, user_id: int, ws: List[Dict], kb: List[Dict], ws_ctx: str, kb_ctx: str):
    """The passages are fixed for the prompt (chat.py): the counts as always, and at DEBUG which pieces they are."""
    log.info(f"DEBUG: RAG merged → {len(ws)} workspace ({len(ws_ctx)} chars) + {len(kb)} KB ({len(kb_ctx)} chars) result(s)")
    # STARKLLM_RAG_PIECES=1 writes the line at INFO, so a test PC sees it without debug logging (MSI, 12 Dec 2026)
    say = log.info if os.environ.get("STARKLLM_RAG_PIECES") == "1" else log.debug
    if say is log.debug and not log.isEnabledFor(logging.DEBUG):
        return
    try:
        doc_ids = _document_ids(db, workspace_id, user_id, ws, kb)
    except Exception as e:  # never block an answer for a log line
        say(f"RAG prompt pieces: document ids unknown ({type(e).__name__})")
        doc_ids = {}
    say(piece_line(ws, kb, doc_ids))
