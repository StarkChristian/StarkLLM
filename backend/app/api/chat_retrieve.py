"""The retrieve stage of the answer: passages from the documents (with their neighbours and replaced letters marked),
results from the web, and the checks on letters and scams. Moved from api/chat.py unchanged (split plan for 2.11,
step 9)."""
import asyncio
import json
import logging

from app.api.chat_letters import _flagged_letters
from app.core import netguard
from app.db import models
from app.services import (
    chat_pins, chat_recall, chat_reference, chat_settings, current_info, date_list, document_need, household,
    image_notice, judged_letter, named_files, one_letter, pasted_scam, replaced_notice, retrieval_plan, scam_alert,
    search_rank, small_cpu, solar_hijri, source_quality, summaries, tool_scope, untrusted, web_failed_notice,
    web_page, web_relevance,
)
from app.services.chat_pipeline import own_search, web_search
from app.services.chat_pipeline.answer_text import (
    _image_before, _LANGUAGE_CODES, _letter_evidence, _named_warnings, _rule_answer, answer_language_code,
    notice_language,
)
from app.services.chat_pipeline.citations import (
    _answers_whole, _build_citation_label, _citation_evidence, _citation_filename, _mark_replaced, _passage_text,
    _solar_letter_dates,
)
from app.services.chat_pipeline.intent import names_documents
from app.services.chat_pipeline.letter_checks import (
    _document_heads, _document_warnings, _judged_letter_only, _topic_lookup, _waiting, _with_unasked,
    is_scam_question, NO_GOOD_SOURCE_NOTE,
)
from app.services.chat_pipeline.web_search import search_query, search_regions, WEB_SEARCH_ENGINES, wikipedia_search
from app.services.language_detect import language_of
from app.services.language_wish import asked_languages
from app.services.llm_service import answer_host
from app.services.locale_rules import language_name
from app.services.neighbours import with_neighbours as _with_neighbours
from app.services.rag_service import rag_service

try:
    from ddgs import DDGS
except ImportError:
    try:
        from duckduckgo_search import DDGS
    except ImportError:
        DDGS = None

logger = logging.getLogger("app.api.chat")


async def _retrieve_documents(ct):
    """Retrieve: the passages of the workspace's documents and of the knowledge base.
    Returns (ws_results, kb_results, ws_context, kb_context)."""
    req, db, current_user = ct.req, ct.db, ct.current_user
    summaries.note_chat(req.workspace_id)  # the background summaries wait while the user chats
    if ct.no_documents:
        return [], [], "", ""
    if not (ct.is_rag_intent or ct.matched_filepaths or ct.docs_available):
        logger.info("Skipped RAG vector search: GENERAL intent and no indexed documents.")
        return [], [], "", ""
    try:
        import json
        rag_filters = None
        use_kb_for_this_request = req.use_knowledge_base

        # the folder choice is the owner's (their folders); in a shared workspace a member asks with their own whole knowledge base
        if use_kb_for_this_request and ct.ws.active_kb_dir_ids and ct.ws.user_id == current_user.id:
            try:
                active_ids = json.loads(ct.ws.active_kb_dir_ids)
                if isinstance(active_ids, list):
                    if len(active_ids) == 0:
                        use_kb_for_this_request = False
                    else:
                        rag_filters = {"folder_id": {"$in": active_ids}}
            except Exception as e:
                logger.warning(f"Failed to parse active_kb_dir_ids for workspace {ct.ws.id}: {e}")

        # the files of the workspace the question names, in any script (services/named_files.py)
        by_name = {}
        for name, path in (db.query(models.Document.filename, models.Document.filepath)
                           .filter(models.Document.workspace_id == req.workspace_id).all()):
            by_name.setdefault(name, []).append(path)
        named_sources = [p for n in named_files.named(req.message, by_name) | ct.fresh_names for p in by_name.get(n, [])]

        # the whole workspace when it fits the model's window, else the best passages of every document
        # (services/retrieval_plan.py)
        ws_res, kb_res = await asyncio.to_thread(
            retrieval_plan.retrieve, rag_service, model=ct.model_name, provider=req.provider, base_url=req.base_url,
            overview=bool(ct.overview_rows), num_predict=req.max_tokens or getattr(current_user, "max_tokens", None), prefs=chat_settings.read(current_user),
            few=document_need.FEW_PASSAGES if ct.doc_need == document_need.FEW and not (named_sources or ct.overview_rows) else 0,
            workspace_id=req.workspace_id, user_id=current_user.id,
            query_text=ct.retrieval_query,
            use_kb=use_kb_for_this_request,
            filters=rag_filters,
            preferred_sources=list(dict.fromkeys(ct.matched_filepaths + ct.focus_paths + chat_pins.document_paths(db, ct.chat_obj))),  # + pinned (P6)
            named_sources=named_sources,
            use_hybrid_search=req.use_hybrid_search,
            use_query_rewriting=False if getattr(req, "use_web_search", False) else req.use_query_rewriting,
            use_context_compression=req.use_context_compression,
            # a question in another script than the documents is also searched in their language, translated
            # by the chat model (services/query_bridge.py); only a local model, never a cloud provider's
            translate_model=ct.translate_model,
            status=ct.search_status,
        )
        ws_res = ws_res if ct.doc_need == document_need.FEW else await asyncio.to_thread(_with_neighbours, ws_res, req.workspace_id, current_user.id)
        # a small PC without a graphics card: the passages and their neighbours within its token budget (small_cpu.py)
        if small_cpu.active(req.provider, req.base_url) and not any(r.get("_whole_workspace") for r in ws_res):
            ws_res = small_cpu.fit_workspace(ws_res, kb_res, ct.retrieval_query or req.message,
                                             small_cpu.passage_tokens(retrieval_plan.window(ct.model_name, req.provider, req.base_url, chat_settings.read(current_user))))
        ws_res = await asyncio.to_thread(_mark_replaced, ws_res, req.workspace_id, current_user.id)
        # a replaced letter's text is left out: small models still quoted its old amount when it was only
        # labelled outdated; the note keeps the model aware that it exists
        replaced_notes = sorted({f"[Document: {_citation_filename(r.get('metadata') or {})}] was replaced by the "
                                 f"later letter {r['replaced_by']}; its amounts and dates are no longer valid."
                                 for r in ws_res if r.get("replaced_by")})
        for r in ws_res:
            if r.get("replaced_text"):
                ct.replaced_named[_citation_filename(r.get("metadata") or {})] = (r["replaced_by"], r["replaced_text"])
        ws_res = _judged_letter_only([r for r in ws_res if not r.get("replaced_by")], req.message,
                                     req.workspace_id, current_user.id)
        ws_res = one_letter.narrow(ct, ws_res, lambda rs: _document_heads(rs, req.workspace_id, current_user.id), _citation_filename)  # one letter: the others are not sent along
        # only a letter the question names gets the notice in front of the answer (services/replaced_notice.py)
        for file in set(ct.replaced_named) - named_files.named(
                req.message, set(ct.replaced_named) | {_citation_filename(r.get("metadata") or {}) for r in ws_res}):
            ct.replaced_named.pop(file)
        written = await asyncio.to_thread(_solar_letter_dates, ws_res, kb_res, req.workspace_id, current_user.id)
        ct.letter_dates.update(written)
        for r in ws_res:  # the valid letter often repeats the old amount; the model does not read it there either
            for by, old_text in ct.replaced_named.values():
                if by == _citation_filename(r.get("metadata") or {}):
                    r["for_model"] = replaced_notice.without_old_amount(r.get("for_model") or r["content"], old_text,
                                                                        r["content"])
        ws_ctx = "\n\n".join(replaced_notes + [
            f"[Document: {_build_citation_label(r)[0]}]\n{_passage_text(r, written)}" for r in ws_res])
        # the search's order, for the passages a small window cannot hold (context_budget.trim_documents)
        ct.chat_obj._passage_order = {_build_citation_label(r)[0]: (i, _citation_filename(r.get("metadata") or {}))
                                      for i, r in enumerate(search_rank.best_first(ws_res) + list(kb_res or []))}
        # a question about a whole document (summary, ending, all people ...): its layered summaries first
        if summaries.is_whole_document_question(req.message):
            _tokens = retrieval_plan.summary_budget(ct.model_name, req.provider, req.base_url, req.max_tokens, chat_settings.read(current_user))  # #560
            summary_ctx, labels = await asyncio.to_thread(summaries.context_for, req.workspace_id, req.message, _tokens)
            if summary_ctx:
                ws_ctx = solar_hijri.annotate(summary_ctx) + ("\n\n" + ws_ctx if ws_ctx else "")
                ct.summary_sources.extend(labels)
        elif ws_res and ct.doc_need != document_need.FEW:
            # any other question about a large document: its short overview first (what it is, who is who),
            # so "Effi's husband" or "the dog" can be named when the passages miss the name
            overview = await asyncio.to_thread(
                summaries.overview_for, req.workspace_id, [(r.get("metadata") or {}).get("source") for r in ws_res])
            if overview:
                ws_ctx = solar_hijri.annotate(overview) + "\n\n" + ws_ctx
        kb_ctx = "\n\n".join(f"[Personal KB Document: {_build_citation_label(r)[0]}]\n{_passage_text(r, written)}" for r in kb_res)
        retrieval_plan.log_prompt(logger, db, req.workspace_id, current_user.id, ws_res, kb_res, ws_ctx, kb_ctx)
        return ws_res, kb_res, ws_ctx, kb_ctx
    except Exception as e:
        logger.error(f"Error querying RAG: {e}", exc_info=True)
        return [], [], "", ""


async def _retrieve_web(ct):
    """Retrieve: the web search of the answer, when it is on and allowed.
    Returns (web_sources, web_source_urls, web_context)."""
    req = ct.req
    if req.page is not None or not getattr(req, "use_web_search", False):
        return web_page.for_answer(req)  # the page the user let StarkLLM read, or nothing; no search
    logger.info(f"Web Search enabled for a query of {len(req.message)} characters")
    try:
        def do_web_search():
            if DDGS is None:
                logger.warning("DDGS library not available. Skipping web search.")
                return []
            results = []
            # the search library has its own HTTP client: the network layer records the request and refuses it
            # while the app is fully offline. One engine only (DuckDuckGo): the library's default "auto" sends
            # the question to several search engines at once.
            reasons = []  # why each service gave nothing (web_search.BLOCKED, NOTHING, UNREACHABLE)
            query = search_query(req.message)
            own = own_search.first(ct, query, answer_language_code(req.message, getattr(req, "language", None)))
            if own is not None:
                return own
            language = language_of(req.message) or language_name(getattr(req, "language", None))
            regions = search_regions(language)
            for backend, host in WEB_SEARCH_ENGINES:
                if web_search.is_paused(host):
                    reasons.append(web_search.BLOCKED)
                    continue
                for region in regions:
                    pages, error = [], None
                    try:
                        with netguard.external("web_search", host, purpose="Web search the user switched on for this question"):
                            with DDGS() as ddgs:
                                pages = web_search.watch(ddgs, backend)
                                for r in ddgs.text(query, max_results=5, backend=backend, region=web_search.region_for(backend, region)):
                                    if not str(r.get('href', '')).startswith(('https://', 'http://')):
                                        continue  # an ad's redirect ("/clev?...") is no source
                                    results.append({
                                        'title': r.get('title', 'Unknown'),
                                        'href': r.get('href', ''),
                                        'body': r.get('body', '')
                                    })
                    except Exception as e:
                        if isinstance(e, netguard.OfflineBlocked):
                            raise
                        error = e
                    if results:
                        break
                    reasons.append(web_search.note_failure(host, region, pages, error))
                    if web_search.is_paused(host):
                        break  # it asks for a human: not asked again for the other region either
                if results:
                    break
            if not results:
                # no engine answered (they refuse automated requests at times): Wikipedia's own API, in the
                # question's language first
                wiki_langs = list(dict.fromkeys([_LANGUAGE_CODES.get(language or "", "en"), "en"]))
                for lang in wiki_langs:
                    try:
                        results = wikipedia_search(query, lang)
                    except Exception as e:
                        if isinstance(e, netguard.OfflineBlocked):
                            raise
                        logger.warning(f"Web search with {lang}.wikipedia.org did not work: {type(e).__name__}")
                        continue
                    if results:
                        break
            if not results:
                ct.web_failed[0] = web_search.overall(reasons)
            return results

        web_res = await asyncio.to_thread(do_web_search)
        if web_res:
            # results that share no words with the question are no source (Topol, 2.8: pages about something
            # else came as chips under an invented answer; services/web_relevance.py)
            kept = web_relevance.relevant(search_query(req.message), web_res)
            if len(kept) < len(web_res):
                logger.info(f"Web search: {len(web_res) - len(kept)} of {len(web_res)} result(s) left out, "
                            f"not about the question")
            web_res = kept
        w_sources = []
        w_urls = []
        w_ctx = ""
        if web_res:
            parts = []
            for idx, r in enumerate(web_res, 1):
                title = untrusted.sanitize_passage(r.get('title', 'Unknown'))
                url = r.get('href', '')
                snippet = untrusted.sanitize_passage(r.get('body', ''))
                if untrusted.addressed_to_ai(f"{title}\n{snippet}"):
                    logger.warning("A web result addressed to AI assistants was left out.")
                    continue
                parts.append(f"[Source {idx}: {title}]\nURL: {url}\nContent: {snippet}")
                w_sources.append(title)
                w_urls.append(url)
            w_ctx = "\n\n".join(parts)
            logger.info(f"Web Search found {len(web_res)} results.")
        return w_sources, w_urls, w_ctx
    except Exception as e:
        logger.error(f"Web Search failed: {type(e).__name__}")
        ct.web_failed[0] = web_search.UNREACHABLE
        return [], [], ""


async def _retrieve(ct):
    """Retrieve: the passages of the documents, the web and the memory at the same time; the sources found."""
    req, request, response, db, current_user = ct.req, ct.request, ct.response, ct.db, ct.current_user

    async def fetch_memory():
        if ct.temporary:
            return "", []  # a temporary chat starts fresh: no memory and no earlier chats
        try:
            # the memories used, and with "Look into earlier chats" on dated quotes of them: source chips (2.8: memory the user can see)
            return await asyncio.to_thread(chat_recall.for_answer, req.message, ct.ws.id if ct.ws else 0, household.memory_scope(ct.ws, current_user.id),
                                           current_user.id, ct.chat_obj.id, ct.model_name, req.provider, req.base_url)
        except Exception as e:
            logger.error(f"Error querying memory: {e}", exc_info=True)
            return "", []

    # Execute concurrently
    (rag_data, web_data, (ct.memory_context, ct.memory_sources)) = await asyncio.gather(
        _retrieve_documents(ct), _retrieve_web(ct), fetch_memory()
    )
    # Unpack RAG
    ct.ws_results, ct.kb_results, ct.ws_context, ct.kb_context = rag_data

    # No passage answers the question well (best reranker score or similarity under the threshold of
    # services/source_quality.py): the answer must not guess from them. The passages are left out, so neither the
    # model nor the source chips use them, the model is told to say so, and the app shows a notice with what the
    # user can do (2.7, option 5). 2.8: also when the subject of the question is in no document at all
    # (source_quality.absent_topic); not with web search or the user's own tools on, which are asked for exactly
    # such things ("Which files are in the folder?").
    ct.no_source = source_quality.no_good_source(
        list(ct.ws_results or []) + list(ct.kb_results or []), req.message,
        strict_document_mode=bool(ct.is_rag_intent and not getattr(req, "use_web_search", False)), chat_answers=chat_reference.answers(ct),
        whole_document=_answers_whole(ct.summary_sources, ct.ws_results, req.message), named_files=bool(ct.matched_filepaths or ct.fresh_names or ct.focus_kept),
        overview=bool(ct.overview_rows), present=(None if getattr(req, "use_web_search", False) or ct.ext_tools
                 else _topic_lookup(req.workspace_id, current_user.id, bool(req.use_knowledge_base))))
    if ct.no_source:
        # the passages of a file the question names stay: an English question shares no word with the German letter
        # it names, and yet it is about that letter. The other passages are left out all the same.
        asked = named_files.named(req.message, {_citation_filename(r.get("metadata") or {})
                                                for r in list(ct.ws_results or []) + list(ct.kb_results or [])}) | ct.fresh_names | ct.focus_kept
        asked |= {by for by, _ in ct.replaced_named.values()}  # the valid letter instead of the replaced one it names
        ct.ws_results, ct.kb_results = ([r for r in (results or []) if _citation_filename(r.get("metadata") or {}) in asked]
                                  for results in (ct.ws_results, ct.kb_results))
        ct.ws_context, ct.kb_context = ("\n\n".join(
            f"[{prefix}: {_build_citation_label(r)[0]}]\n{_passage_text(r, ct.letter_dates)}" for r in results)
            for prefix, results in (("Document", ct.ws_results), ("Personal KB Document", ct.kb_results)))
        logger.info(f"No good source: best {ct.no_source['signal']} score {ct.no_source['score']}; passages left out"
                    + (f" except those of {len(asked)} named file(s)" if ct.ws_results or ct.kb_results else ""))
        if ct.ws_results or ct.kb_results:
            ct.no_source = None
        else:
            ct.no_source["web"] = bool(getattr(req, "use_web_search", False))
            ct.missing_section += NO_GOOD_SOURCE_NOTE
    ct.ext_tools = tool_scope.for_question(ct.ext_tools, req.message, bool(ct.ws_context or ct.kb_context or ct.dates_section or ct.overview_section), ct.tool_result_turn, db, ct.chat_obj.id)
    ct.ws_sources = []
    for r in search_rank.best_first(ct.ws_results):  # the search's best first, also in a workspace read whole
        if r.get("metadata"):
            ct._, ui_lbl = _build_citation_label(r)
            if ui_lbl not in ct.ws_sources:
                ct.ws_sources.append(ui_lbl)

    ct.ws_sources = ct.summary_sources + ct.ws_sources
    ct.kb_sources = []
    for r in (ct.kb_results or []):
        if r.get("metadata"):
            ct._, ui_lbl = _build_citation_label(r)
            if ui_lbl not in ct.kb_sources:
                ct.kb_sources.append(ui_lbl)
    ct.dates_section = date_list.for_question(ct.dates_section, req.message, ct.ws_sources + ct.kb_sources, ct._today)  # one letter: its lines

    # Unpack Web
    ct.web_sources, ct.web_source_urls, ct.web_context = web_data
    if getattr(req, "use_web_search", False) and not (ct.web_context or names_documents(req.message)):
        # nothing found: the same rules as without web search, so nobody hears of documents who did not ask about them
        ct.is_rag_intent = False

    # a question about current information (see above): the web results answer it, named by their sites; without
    # usable results the app says so by rule, and the model answers only another part of the question, if there is one
    ct._current_notice = ""
    if ct._current:
        if ct._current_web and ct.web_context:
            ct.missing_section += current_info.WEB_NOTE
        elif ct._current_web and not ct._current_mixed:
            logger.info("Current information asked and the web search found nothing usable: answered by rule")
            ct.handed_over = ct.run is not None
            _line = (web_failed_notice.text(ct.web_failed[0], ct._current_code) if web_failed_notice.broken(ct.web_failed[0])
                     else current_info.notice("empty", ct._current_code))
            return _rule_answer(request, response, ct.run, db, ct.chat_obj, ct.user_msg, ct.question_id,
                                _line, ct._current_code, ct.chat_renamed,
                                bool(req.compare))
        else:
            _kind = "empty" if ct._current_web else "off" if ct._current_level == "connected" else "offline"
            ct._current_notice = (web_failed_notice.notice(ct.web_failed[0], ct._current_code) if web_failed_notice.broken(ct.web_failed[0])
                                  else current_info.notice(_kind, ct._current_code, ct._current_level, part=True) + "\n\n")
            ct.missing_section += current_info.NO_LIVE_NOTE


async def _retrieve_checks(ct):
    """Retrieve: the evidence of the passages, the letters marked as scams and the warnings about the documents."""
    req, db, current_user = ct.req, ct.db, ct.current_user

    ws_paths = {(r.get("metadata") or {}).get("source") for r in (ct.ws_results or [])} - {None, ""}
    doc_ids = {}
    if ws_paths:
        for d in db.query(models.Document).filter(models.Document.workspace_id == req.workspace_id,
                                                  models.Document.filepath.in_(ws_paths)).all():
            doc_ids[d.filepath] = d.id
    evidence = _citation_evidence(ct.ws_results, "ws", doc_ids) + _citation_evidence(ct.kb_results, "kb", {})
    if ct.overview_rows:
        # the letters of the overview are sources of the answer, also those no passage was retrieved from
        known = {e["label"] for e in evidence}
        for e in _letter_evidence(ct.overview_rows):
            if e["label"] not in known:
                evidence.append(e)
            target = ct.kb_sources if e["scope"] == "kb" else ct.ws_sources
            if e["ui"] not in target:
                target.append(e["ui"])
    flagged = []
    if ct.docs_available and not ct.focus_kept and judged_letter.reads_flagged_letters(req.message, is_scam_question):
        try:
            flagged = await asyncio.to_thread(_flagged_letters, db, current_user.id, req.workspace_id,
                                              bool(req.use_knowledge_base))
        except Exception as e:  # never blocks the answer
            logger.warning(f"flagged letters skipped: {e}")
    ct.scam_removal, scam_unasked = [], []  # scams that are no warning of this answer (contacts removed; _with_unasked)
    ct.warnings, ct.waiting_warnings = _waiting(await asyncio.to_thread(_document_warnings, ct.ws_results, ct.kb_results, req.workspace_id, current_user.id,
                                    req.message, bool(getattr(req, "use_web_search", False)),
                                    {r["filename"] for r in ct.overview_rows or []}, flagged, ct.scam_removal, scam_unasked)
                if (ct.ws_results or ct.kb_results or flagged) else [])
    # 2.8.1: an account number the reader of a scan got wrong, in a document of this answer: said by the note after
    # the answer (payment_check), in its language; the warning box has no text of its own for it
    ct.unreadable_account = any(w.get("kind") == "unreadable_account" for w in ct.warnings)
    ct.warnings = [w for w in ct.warnings if w.get("kind") != "unreadable_account"]
    ct.waiting_warnings = _with_unasked(ct.waiting_warnings, scam_unasked)
    if ct.no_source:
        # The answer uses no document: a warning may only name a document the question itself names. Topol, 2.8.0:
        # "Is this letter a scam?" after a question with an image found no passage, and the red box named the one
        # letter of the workspace that the inbox marks (07-….pdf), as if the question had been about it.
        ct.warnings = _named_warnings(ct.warnings, req.message)
        # The question before was asked with an image (it went to a vision model once and is not among the
        # documents): the notice says that the image was not read, instead of "no passage answers this"
        # (services/image_notice.py). The model is told the same.
        earlier_image = (_image_before(db, ct.chat_obj.id, ct.question_id)
                         if req.chat_id and not req.compare and not ct.tool_result_turn else None)
        if earlier_image:
            ct.no_source = {**ct.no_source, "image": earlier_image, "note": image_notice.text(
                notice_language(req.message, req.language, (asked_languages(req.message) or [None])[0]), earlier_image)}
            ct.missing_section += image_notice.PROMPT_NOTE.format(name=earlier_image)
        ct.warnings = ct.warnings + [ct.no_source]
    # a scam text pasted into the question gets the red box like a document (services/pasted_scam.py). 2.8: a scam's
    # payment demand in a document or the question: the answer starts with a warning by rule (services/scam_alert.py)
    ct.warnings = ct.warnings + pasted_scam.warnings(req.message, answer_language_code(req.message, req.language))
    ct.scam_files = scam_alert.flagged_files(ct.warnings)
    if ct.no_source and not scam_alert.asked_in_question(req.message):
        # no passage is left for the answer ("not in your documents"): a warning line about a letter in front of it
        # would be about something the question did not ask (2.8.0-p3, un-en-04); the warning box stays
        ct.scam_files = []
    ct.scam = bool(ct.scam_files) or (not ct.tool_result_turn and scam_alert.asked_in_question(req.message))

    # How sure it is that the question is about the documents (the same test that picks the prompt mode below):
    # "documents" (strict mode), "maybe" (passages offered, the model decides), "none". With "maybe" the app shows
    # sources only for files the answer names: a code answer listed every retrieved file (MSI test §15).
    # A question about the letter just added to this chat ("Wie viel muss ich bezahlen?", this_document.py) is about
    # that document, whatever its words are: a short answer that shares one amount with it keeps it as its source
    # (Mac hand test, 22 Dec 2026: "Sie müssen 128,40 EUR bezahlen." was shown without any source).
    ct.sources_mode = ("documents" if (ct.is_rag_intent or ct.matched_filepaths or ct.fresh_names)
                    else "maybe" if ct.docs_available else "none")
    ct.cloud = await asyncio.to_thread(answer_host, req.provider or "ollama", req.base_url, ct.model_name) or ""   # who writes the answer, when not this PC
    ct.sources_json = json.dumps({
        "mode": ct.sources_mode,
        "kb_used": bool(req.use_knowledge_base and ct.kb_results),
        "kb": ct.kb_sources,
        "ws": ct.ws_sources,
        "evidence": evidence,
        "warnings": ct.warnings, "waiting_warnings": ct.waiting_warnings,
        **own_search.saved(ct),
        "cloud": ct.cloud or None,
        "memory": ct.memory_sources,
    })
