"""The stage of chat() after retrieve: does a passage really answer the question? (services/answerable_check.py)

With STARKLLM_ANSWERABLE_CHECK on, one short check by the model with a quote the program finds word for word. Not
answerable: "not in your documents" by rule, in the language of the question, with the "no good source" notice;
answerable: the verified quote goes to the answer as KEY EVIDENCE. Off: nothing happens here."""
import asyncio
import logging

from app.services import answerable_check, chat_reference, source_quality
from app.services.chat_pipeline.answer_text import _rule_answer, notice_language
from app.services.chat_pipeline.citations import _answers_whole, _citation_filename
from app.services.language_wish import asked_languages

logger = logging.getLogger(__name__)


def _other_path(ct) -> bool:
    """The question is decided by other rules: an earlier "no good source", a tool result, a comparison, web search,
    the user's tools, an overview of all letters, a named or kept file, a chat reference or a whole document."""
    req = ct.req
    return bool(ct.no_source or ct.tool_result_turn or req.compare or getattr(req, "use_web_search", False)
                or ct.ext_tools or ct.overview_rows or ct.matched_filepaths or ct.fresh_names or ct.focus_kept
                or chat_reference.answers(ct) or _answers_whole(ct.summary_sources, ct.ws_results, req.message))


async def check_answerable(ct):
    req = ct.req
    if not answerable_check.enabled():
        return None
    results = list(ct.ws_results or []) + list(ct.kb_results or [])
    local = (req.provider or "ollama") == "ollama" and not req.base_url
    if not answerable_check.should_check(results, req.message, local=local, other_paths=_other_path(ct),
                                         about_documents=source_quality.about_documents(req.message, bool(ct.is_rag_intent))):
        return None
    verdict = await asyncio.to_thread(answerable_check.check, req.message, results, ct.model_name)
    if verdict is None:
        return None
    if verdict["answerable"]:
        ct.missing_section += answerable_check.evidence_note(
            verdict, _citation_filename(results[verdict["passage"]].get("metadata") or {}))
        return None
    logger.info("Answerable check: the documents do not answer the question; answered by rule")
    quality = source_quality.assess(results, req.message)
    warning = {"kind": "no_good_source", "signal": "answerable", "score": quality["best"], "web": False}
    code = notice_language(req.message, req.language, (asked_languages(req.message) or [None])[0])
    ct.handed_over = ct.run is not None
    return _rule_answer(ct.request, ct.response, ct.run, ct.db, ct.chat_obj, ct.user_msg, ct.question_id,
                        answerable_check.not_found_text(code), code, ct.chat_renamed, bool(req.compare),
                        warnings=[warning])
