import logging
import time
from types import SimpleNamespace
from fastapi import APIRouter, Depends, HTTPException, Request, Response, BackgroundTasks
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db import models
from app.services.llm_service import llm_service  # noqa: F401  (tests reach it through this module)
from app.services.rag_service import rag_service  # noqa: F401  (tests reach it through this module)
from app.services import untrusted  # noqa: F401  (tests reach it through this module)
from app.services.language_detect import language_of  # noqa: F401  (tests import it here)
from app.services.date_question import DATE_QUESTION  # noqa: F401  (questions about what is due when; tests import it here)
from app.services.neighbours import with_neighbours as _with_neighbours  # noqa: F401 (tests patch it here)
from app.services.payments_overview import relative_time as relative_time
from app.services import web_page
from app.services import cloud_keys
from app.services import chat_trace, chat_settings
from app.services.date_list import dates_block as _dates_block  # noqa: F401  (the dates list of the prompt; tests read it here)
from app.api.auth import get_current_user
from pydantic import Field, field_validator
from typing import Optional

# moved to app/services/chat_pipeline (issue #564); imported here for the routes below, other modules and tests
from app.services.chat_pipeline.web_search import (  # noqa: F401
    WEB_SEARCH_ENGINES, WIKIPEDIA_AGENT, _SEARCH_REGIONS, search_regions, _QUESTION_WORDS, wiki_keywords, wikipedia_search, search_query,
)
from app.services.chat_pipeline.citations import (  # noqa: F401
    _citation_filename, _build_citation_label, EVIDENCE_CHARS, EVIDENCE_PER_SOURCE, _sources_used, _citation_evidence, _TOOL_FENCE_RE, _strip_tool_fences, _CHUNK_ID, _source_of, _solar_letter_dates, _answers_whole, _passage_text, _letter_texts, _mark_replaced, DATES_IN_PROMPT,
)
from app.services.chat_pipeline.answer_text import (  # noqa: F401
    local_today, _LANGUAGE_CODES, NATIVE_REMINDERS, _measured, _with_speed, _rule_answer, answer_language_code, APP_LANGUAGES, notice_language, IMAGE_LINE, image_of_question, history_text, _with_language, _warning_files, _named_warnings, _image_before, _follow_up_context, _model_read_block, _letter_evidence, DEADLINE_RULES, _safety_section, _chat_model, _EXT_NAME, _external_tools, _BAD_ROOT, _question_before_tool_result, chat_language, message_language,
)
from app.services.chat_pipeline.letter_checks import (  # noqa: F401
    _GENERIC_NOUNS, _SYNONYMS, _terms_missing, _topic_lookup, NO_GOOD_SOURCE_NOTE, _NAMES_A_LETTER, _QUESTION_FILLER, _AUTHENTICITY, SCAM_QUESTION, is_scam_question, _judged_letter_only, _COMMON_ACRONYMS, _WORD, _lower, _question_words, _CJK_LETTERS, _common_word, _matched, _title, _about_words, _is_about, _vague, _SUM, _calculation, _numbers, _mentions, _starts_document, _document_heads, _document_warnings, _unasked_scams, _with_unasked, _waiting,
)


router = APIRouter()
logger = logging.getLogger(__name__)

# the routes around an answer (web task, Word export, picture question, keep answer, save part, Stop) are in
# api/chat_extras.py; imported here for older imports and tests
from app.api.chat_extras import (  # noqa: E402,F401
    ExportDocxRequest, ExportMessage, KeepAnswerRequest, SavePartialRequest, StopRequest, _ollama_show, export_docx,
    image_question, keep_compared_answer, record_web_task, save_partial_message, stop_answer,
)


# the two pieces of the answer that read the letters of the inbox are in api/chat_letters.py; imported here for the
# answer below, api/web_pages.py and tests (a test that replaces one replaces it here and there: tests/chat_code.py)
from app.api.chat_letters import _dates_section, _flagged_letters  # noqa: E402,F401


class ChatRequest(web_page.WithPage):
    workspace_id: int
    chat_id: Optional[int] = None
    message: str = Field(..., max_length=100_000)
    stream: bool = True
    use_knowledge_base: bool = False  # toggle: query personal KB in addition to workspace
    use_web_search: bool = False      # toggle: query web via DDG
    use_hybrid_search: Optional[bool] = None
    use_query_rewriting: Optional[bool] = None
    use_context_compression: Optional[bool] = None
    model: Optional[str] = None
    temperature: Optional[float] = None
    top_p: Optional[float] = None
    max_tokens: Optional[int] = None
    provider: Optional[str] = "ollama"
    language: Optional[str] = None  # the interface language ("de", "en", ...): the answer language when the message is too short to tell
    today: Optional[str] = None  # the PC's local date (YYYY-MM-DD): "today" and every day count follow the user's day
    # a second answer from another model, to compare (docs/roadmap-2026-12.md, R4): the question and the first answer
    # are in the chat already; nothing of this request is saved and the first answer is not shown to this model
    compare: bool = False
    # tools of MCP servers on this PC that the user turned on in the desktop app (docs/roadmap-2026-12.md, R6); the
    # desktop app runs them after the user's yes in the chat, the engine only names them in the prompt
    extra_tools: list[dict] = Field(default_factory=list, max_length=30)
    # an id the page makes up for this question: POST /chat/stop with it stops its answer, also before the page knows
    # the chat (services/answer_runs.py)
    request_id: Optional[str] = Field(None, max_length=80)
    # the page understands status notes in the stream (llm_service.status_marker): "The model is loading…" while the
    # model has not written its first word (2.8.1). Off for every other client (the phone apps, older pages), which
    # would show the note as text.
    stream_status: bool = False
    # the uploads the page showed in this chat since its last answer: "this letter" means them (services/this_document.py)
    fresh_document_ids: Optional[list[int]] = Field(None, max_length=20)

    @field_validator("message")
    @classmethod
    def _message_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Message must not be empty")
        return v
    api_key: Optional[str] = Field(None, repr=False)
    base_url: Optional[str] = None


class ChatTurn(SimpleNamespace):
    """One answer of POST /chat/ on its way through the stages of chat(): the request, and what each stage found
    for the stages after it (the names are the ones the code of chat() always had)."""


# moved to api/chat_gather.py (split plan for 2.11); imported here for the answer below and tests
from app.api.chat_gather import _gather_chat, _gather_turn, _gather_documents  # noqa: E402,F401


# moved to api/chat_retrieve.py (split plan for 2.11); imported here for the answer below and tests
from app.api.chat_retrieve import DDGS, _retrieve_documents, _retrieve_web, _retrieve, _retrieve_checks  # noqa: E402,F401


# moved to api/chat_fit.py (split plan for 2.11); imported here for the answer below and tests
from app.api.chat_fit import _fit_sections, _fit_mode, _fit_tools, _fit_prompt, _fit_messages  # noqa: E402,F401


# moved to api/chat_call.py (split plan for 2.11); imported here for the answer below and tests
from app.api.chat_call import _call_prepare, _call_streamed, _call_json, _post_json  # noqa: E402,F401


@router.post("/")
async def chat(
    req: ChatRequest,
    request: Request,
    response: Response,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """POST /chat/: one answer, in stages (issue #564): gather, retrieve, fit, call, post-process. Each stage
    reads and writes the turn (ct); a stage that answers already (an answer by rule) returns the response."""
    ct = ChatTurn(req=cloud_keys.attach(req, current_user.id), request=request, response=response, background_tasks=background_tasks, db=db,
                  current_user=current_user)
    ct.run = None  # the answer of this request, from the moment its question is saved
    ct.handed_over = False  # its worker ends it
    chat_trace.start(ct, chat_settings.read(current_user))  # the local trace for testers, off by default (#563)
    try:
        for stage in (_gather_chat, _gather_turn, _gather_documents, _retrieve, _retrieve_checks, _fit_sections,
                      _fit_mode, _fit_tools, _fit_prompt, _fit_messages, _call_prepare):
            _began = time.perf_counter()
            answer = await stage(ct)
            chat_trace.stage(ct, stage.__name__.lstrip("_"), _began)
            if answer is not None:
                return answer
        if req.stream:
            return await _call_streamed(ct)
        _began = time.perf_counter()
        await _call_json(ct)
        chat_trace.stage(ct, "call_json", _began)
        out = await _post_json(ct)
        chat_trace.finish(ct, ct.content, {"prompt_tokens": getattr(ct, "prompt_tokens", None)})
        return out
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Chat endpoint error", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if ct.run is not None and not ct.handed_over:
            ct.run.finish()  # no answer is being written: nobody waits for one


# the routes of chat sessions and messages are in api/chat_sessions.py; imported here for older imports and tests
from app.api.chat_sessions import (  # noqa: E402,F401
    ChatSummarizeRequest, DirectMessageCreate, MessageEditRequest, MessageFeedbackRequest, PinChatRequest, RenameChatRequest,
    TruncateRequest, create_chat, create_direct_message, delete_chat, edit_message_content, get_chat_messages, get_session,
    list_chats, pin_chat, rename_chat, set_message_feedback, summarize_chat, trigger_summarization, truncate_chat,
)
