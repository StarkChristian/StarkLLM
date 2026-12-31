"""The gather stage of the answer: the chat and its history, the turn (language, dates, what is asked) and the documents
it is about. Moved from api/chat.py unchanged (split plan for 2.11, step 8)."""
import asyncio
import logging

from fastapi import HTTPException

from app.api.chat_letters import _dates_section
from app.core import netguard
from app.db import models
from app.services import (
    about_question, answer_runs, chat_reference, current_info, document_need, household, injected_names,
    model_route, one_letter, reading_notice, refused_calls, temporary_chat, this_document, whole_text, world_time,
)
from app.services.chat_pipeline.answer_text import (
    _chat_model, _external_tools, _follow_up_context, _question_before_tool_result, _rule_answer,
    answer_language_code, chat_language, local_today,
)
from app.services.chat_pipeline.intent import names_documents
from app.services.chat_pipeline.letter_checks import _terms_missing
from app.services.chat_title import chat_title
from app.services.date_question import DATE_QUESTION
from app.services.follow_up import is_follow_up
from app.services.language_wish import asked_languages
from app.services.llm_service import llm_service
from app.services.memory_service import is_tool_result
from app.services.payments_overview import is_payment_question
from app.services.rag_service import rag_service
from app.services.without_documents import asked_without_documents

logger = logging.getLogger("app.api.chat")


async def _gather_chat(ct):
    """Gather: the workspace, the chat (new or continued) and the user's question, saved."""
    req, db, current_user = ct.req, ct.db, ct.current_user
    ct.ws = (
        db.query(models.Workspace)
        .filter(
            models.Workspace.id == req.workspace_id,
            household.ws_visible(current_user.id),
        )
        .first()
    )
    if not ct.ws:
        raise HTTPException(status_code=404, detail="Workspace not found")

    # ---- Create or fetch chat session
    ct.chat_renamed = False
    if req.compare and not req.chat_id:
        raise HTTPException(status_code=400, detail="A comparison needs the chat of the first answer")
    if req.chat_id:
        ct.chat_obj = (
            db.query(models.Chat)
            .filter(
                models.Chat.id == req.chat_id,
                models.Chat.workspace_id == req.workspace_id, household.chat_owned(ct.ws, current_user.id),
            )
            .first()
        )
        if not ct.chat_obj:
            raise HTTPException(status_code=404, detail="Chat not found")
        if not req.compare and (not ct.chat_obj.title or ct.chat_obj.title in ("New Chat", "Untitled Chat")):
            ct.chat_obj.title = chat_title(req.message)
            db.commit()
            db.refresh(ct.chat_obj)
            ct.chat_renamed = True
    else:
        ct.chat_obj = models.Chat(
            workspace_id=req.workspace_id, user_id=current_user.id, title=chat_title(req.message)
        )
        db.add(ct.chat_obj)
        db.commit()
        db.refresh(ct.chat_obj)

    # ---- A stopped answer of this chat is saved before the new question
    if req.chat_id and not req.compare:
        await asyncio.to_thread(answer_runs.wait_for_stopped, ct.chat_obj.id)

    # ---- Persist user message (a comparison asks the question that is saved already)
    if not req.compare:
        ct.user_msg = models.Message(
            chat_id=ct.chat_obj.id, role="user", content=req.message
        )
        db.add(ct.user_msg)
        db.commit()
    else:
        ct.user_msg = (db.query(models.Message)
                    .filter(models.Message.chat_id == ct.chat_obj.id, models.Message.role == "user")
                    .order_by(models.Message.created_at.desc(), models.Message.id.desc()).first())
        if not ct.user_msg:
            raise HTTPException(status_code=409, detail="The question to compare is not the last one of the chat")
    ct.question_id, ct.question_at = ct.user_msg.id, ct.user_msg.created_at
    if req.stream:
        ct.run = answer_runs.register(answer_runs.AnswerRun(
            ct.chat_obj.id, current_user.id, ct.question_id, ct.question_at, request_id=req.request_id, compare=bool(req.compare)))
    temporary_chat.begin(ct)  # a chat kept only while it is open: no memory, no trace (services/temporary_chat.py)


async def _gather_turn(ct):
    """Gather: a tool result or a cancelled tool, the user's tools, a question about today's news (answered by rule
    without the model when the web cannot answer it) and the model of the answer."""
    req, request, response, db, current_user = ct.req, ct.request, ct.response, ct.db, ct.current_user

    # ---- The result of a tool the model asked for (ToolCallCard sends it as the next message, after the user's yes):
    # answered from that result, not searched in the documents (its words "file", ".pdf" made it a document question)
    ct.tool_result_turn = False
    if req.chat_id and not req.compare and is_tool_result(req.message):
        try:
            _prev = (db.query(models.Message)
                     .filter(models.Message.chat_id == ct.chat_obj.id, models.Message.role == "assistant")
                     .order_by(models.Message.created_at.desc(), models.Message.id.desc()).first())
            _pc = (_prev.content or "") if _prev else ""
            ct.tool_result_turn = "```tool_call" in _pc or "<tool_call>" in _pc
        except Exception as e:
            logger.warning(f"tool result check skipped: {e}")
    ct._tool_question = ""
    if ct.tool_result_turn:
        try:
            ct._tool_question = _question_before_tool_result(db, ct.chat_obj.id)
        except Exception as e:
            logger.warning(f"question before the tool result not found: {e}")
    # the chat's language for a message too short to tell (answer_text.chat_language): not the interface language
    ct._chat_lang = chat_language(db, ct.chat_obj.id, ct._tool_question or req.message) if req.chat_id else None
    # Cancel on the approval card: the model answers without the tool (services/refused_calls.py)
    ct.tool_cancelled = ct.tool_result_turn and refused_calls.is_cancelled_result(req.message)
    # the tools of MCP servers the user turned on in the desktop app (R6), checked and cleaned
    ct.ext_tools = _external_tools(req.extra_tools)

    if getattr(req, "use_web_search", False) and req.page is None and not ct.tool_result_turn and (
            about_question.only_about_app(req.message) or world_time.known_in_chat(ct)):
        req.use_web_search = False  # "Who made you?", "What time is it in Tokyo?": the app knows it, no search service is asked

    # "Show me the whole speech as it is now": the stored message itself, without the model (services/whole_text.py)
    if shown := whole_text.answer(ct):
        ct.handed_over = ct.run is not None
        return _rule_answer(request, response, ct.run, db, ct.chat_obj, ct.user_msg, ct.question_id, *shown, ct.chat_renamed, False)

    # ---- A question about today's news, events, weather, prices or scores (services/current_info.py): a model on
    # this PC knows nothing of today (2.8, owner: qwen3 said "today's important news in the world is about me").
    # With web search on and allowed by the privacy level it is answered from the web; otherwise by rule, with a
    # notice in the question's language and without the model. A question with another part as well is answered
    # by the model for that part, with the notice in front of it. Not with the user's own tools on: they may reach it.
    ct._current = None if (ct.tool_result_turn or ct.ext_tools) else current_info.detect(req.message)
    ct._current_code = (current_info.notice_language(req.message, req.language, ct._current,
                                                  (asked_languages(req.message) or [None])[0])
                     if ct._current else "en")
    ct._current_level = netguard.level() if ct._current else "connected"
    ct._current_web = bool(ct._current and getattr(req, "use_web_search", False) and ct._current_level == "connected")
    ct._current_mixed = bool(ct._current) and current_info.has_other_part(req.message)
    if ct._current and not ct._current_web and not ct._current_mixed:
        logger.info(f"Current information asked ({ct._current}) without web search: answered by rule, privacy level "
                    f"{ct._current_level}")
        ct.handed_over = ct.run is not None
        return _rule_answer(request, response, ct.run, db, ct.chat_obj, ct.user_msg, ct.question_id, current_info.notice(
            "off" if ct._current_level == "connected" else "offline", ct._current_code, ct._current_level), ct._current_code,
            ct.chat_renamed, bool(req.compare))

    # Offline or Confidential with web search on (an old client, a race with the switch): no web search is made and no
    # connection is tried; the answer comes from the documents and says so (services/web_off_notice.py)
    ct._web_off_level = ""
    if getattr(req, "use_web_search", False) and netguard.is_offline():
        ct._web_off_level = netguard.level()
        req.use_web_search = False
        logger.info(f"Web search asked for while the privacy level is {ct._web_off_level}: not made")

    # ---- Determine active model early for routing
    ct.model_name = await asyncio.to_thread(_chat_model, req, current_user.default_model)
    ct.wanted_model = ct.model_name
    if not req.compare and (req.provider or "ollama") == "ollama" and not req.base_url:
        # the chosen model is not installed (any more): the best installed one answers, and the answer says so; the
        ct.model_name = await asyncio.to_thread(  # tier's better writer of the message's language answers (model_route.py)
            lambda: model_route.for_turn(ct, llm_service.get_detailed_models()))


async def _gather_documents(ct):
    """Gather: what the question is about (documents or not, a follow-up), the documents there are, the words no
    document has and the dates and payments of the letters."""
    req, db, current_user = ct.req, ct.db, ct.current_user

    # ---- Intent Classification (Routing)
    ct.is_rag_intent = False
    # "Do not use documents" (the word alone made it a document question): nothing is searched, no source is shown
    ct.no_documents = not ct.tool_result_turn and (req.page is not None or asked_without_documents(req.message) or about_question.only_about_app(req.message)
                                                   or world_time.asked_in_chat(ct))
    if ct.tool_result_turn:
        logger.info("Intent Classification: TOOL RESULT")
    elif ct.no_documents and not getattr(req, "use_web_search", False):
        logger.info("Intent Classification: GENERAL (the user asks not to use the documents)")
    elif not getattr(req, "use_web_search", False):
        if names_documents(req.message):
            ct.is_rag_intent = True
            logger.info("Intent Classification: RAG (keyword match)")
        else:
            logger.info("Intent Classification: GENERAL (no keyword match)")
    else:
        ct.is_rag_intent = True  # Web search behaves like RAG intent

    ct.matched_filepaths = []
    # a follow-up ("Und wie viel mehr kostet sie dann als bisher?") is searched with the question before it, and
    # the documents of the answer before it stay preferred sources (services/follow_up.py; §49 de-04 lost its
    # sources and invented an amount)
    ct.retrieval_query = req.message
    if req.chat_id and not ct.tool_result_turn and not ct.no_documents and is_follow_up(req.message):
        try:
            ct.retrieval_query, ct.matched_filepaths, ct.follow_up_question = _follow_up_context(db, ct.chat_obj.id, req.workspace_id, req.message)
            if ct.matched_filepaths:
                logger.info(f"Follow-up question: {len(ct.matched_filepaths)} document(s) of the previous answer kept")
        except Exception as e:
            logger.warning(f"follow-up context skipped: {e}")
            ct.retrieval_query, ct.matched_filepaths = req.message, []
    this_document.prepare(ct)  # "this letter" right after an upload: that letter, as if named
    one_letter.prepare(ct, lambda: _follow_up_context(db, ct.chat_obj.id, req.workspace_id, req.message)[1])
    ct.doc_need = document_need.decide(ct)  # a turn about the chat itself: no letter, or only a few passages

    # ---- Do we have any documents the question could be about?
    # Retrieval must not depend on English trigger words in the message: as soon as the user has indexed
    # documents (workspace, or personal KB when toggled) we retrieve and let the model decide.
    ws_indexed_docs = (
        db.query(models.Document)
        .filter(models.Document.workspace_id == req.workspace_id,
                models.Document.status == models.DocStatus.INDEXED)
        .count()
    )
    ct.kb_docs = []
    if req.use_knowledge_base:
        ct.kb_docs = (
            db.query(models.KnowledgeBaseDocument)
            .join(models.KnowledgeBaseFolder, models.KnowledgeBaseDocument.folder_id == models.KnowledgeBaseFolder.id)
            .filter(models.KnowledgeBaseFolder.user_id == current_user.id,
                    models.KnowledgeBaseDocument.status == "indexed")
            .order_by(models.KnowledgeBaseDocument.indexed_at.desc())
            .all()
        )
    ct.docs_available = (ws_indexed_docs > 0 or len(ct.kb_docs) > 0) and not ct.tool_result_turn and not ct.no_documents and ct.doc_need != document_need.NONE
    # a document still being read is not searchable: the answer says so, and the model does not call it empty
    ct.reading_docs = [] if ct.tool_result_turn or ct.no_documents else reading_notice.reading(db, req.workspace_id, req.message, ct.is_rag_intent)
    missing_terms = (await asyncio.to_thread(_terms_missing, req.message, req.workspace_id, current_user.id,
                                             bool(req.use_knowledge_base)) if ct.docs_available else [])
    ct.told = chat_reference.told(ct)  # what the user wrote earlier: figures of it are no proof that a passage was used
    missing_terms = chat_reference.unseen(ct, missing_terms)  # a word the chat itself uses is not missing from the documents
    # The model must not quote this note, and general knowledge must be marked and short (MSI night test of 2.3.0,
    # N41: "the text explicitly notes that no document contains this term", then a novel's landlord got an invented wife).
    ct.missing_section = ("\nNOT IN THE DOCUMENTS (checked by StarkLLM): no document contains the word(s) "
                       + ", ".join(f'"{t}"' for t in missing_terms)
                       + ". Answer about them only if a document clearly covers the same thing under another name "
                         "(for example \"Kfz-Versicherung\" for \"Autoversicherung\"). Otherwise say plainly, in your own words, that "
                         "you did not find it in the documents; do not mention or quote this check. If you add something "
                         "from general knowledge, say that it is not from the documents, keep it to one or two sentences "
                         "and add no names, numbers or details you are not sure of. "
                         "Never take a number from a document about something else.\n"
                       if missing_terms else "") + reading_notice.prompt_note(ct.reading_docs)
    # a question in another script than the letters ("我十二月需要付哪些账单？" about English letters) is also read in
    # their language: the chat model translates it once (services/query_bridge.py, cached; the search reuses it), so
    # the payment overview and the dates list are not missed. Only with a local model; None for any other question.
    ct.translate_model = ct.model_name if (req.provider or "ollama") == "ollama" and not req.base_url else ""
    bridged = None
    if ct.docs_available:
        try:
            bridged = await asyncio.to_thread(rag_service.bridge_query, req.message, req.workspace_id,
                                              current_user.id, bool(req.use_knowledge_base), ct.translate_model)
        except Exception as e:
            logger.warning(f"query bridge skipped: {e}")
    payment_question = is_payment_question(req.message) or bool(bridged and is_payment_question(bridged))
    ct._today = local_today(req.today)  # one date for "Today is" and every day count in the prompt
    injected_names.answer_in(answer_language_code(req.message, req.language))  # names that speak to an AI (#599)
    ct.dates_section, ct.overview_rows = (
        _dates_section(db, current_user.id, req.workspace_id, bool(req.use_knowledge_base), req.message,
                       payment_question, ct._today, answer_language_code(req.message, req.language), ct.focus_names if ct.focus_sure else None)
        if ct.docs_available and (payment_question or DATE_QUESTION.search(req.message)
                               or (bridged and DATE_QUESTION.search(bridged))) else ("", []))
    # a question about what to pay over all letters: the list of every letter goes in front of the passages
    ct.overview_section = ct.dates_section if ct.overview_rows else ""
    if ct.overview_rows:
        ct.dates_section = ""

    # ---- Concurrent Data Fetching (RAG, Web, Memory)
    ct.summary_sources = []   # labels of the layered summaries used (services/summaries.py)

    ct.replaced_named = {}    # {replaced letter the question names: (the letter that replaced it, its whole text)}
    ct.letter_dates = {}      # {source: date of the letter} for the Solar Hijri dates of the passages
    ct.search_status = {}     # what did not work in the search (rag_service.query_merged)

    ct.web_failed = [False]   # why the web search gave nothing (web_search.overall); False: it worked
