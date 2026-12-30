"""The subject of the question is in no document: the answer says so and takes nothing from another one (D66).

When the answer reads the whole workspace (retrieval_plan "whole"), "no good source"
(source_quality.no_good_source) never leaves passages out, and so the model was not told that the subject of the
question is missing. StarkEval-1 R1 (28 Dec 2026, en-self-assessment): asked what to pay HMRC, the model gave the
amount of the energy bill instead. By rule, in those answers:

* when the subject words of the question (source_quality.absent_topic, with the short names of abbreviations.py) are
  in no document of the workspace, the prompt says so: answer that it was not found, and never give an amount, date or
  account of another document;
* when the question uses a short name or a full name of the table, the prompt names both, so the model finds the
  letter that writes the other one.
"""
import logging

from app.services import abbreviations, source_quality

logger = logging.getLogger(__name__)

NOT_FOUND = (
    "\nNOT IN THE DOCUMENTS (checked by StarkLLM): no document of the user names {words}. Say plainly that you did not "
    "find it in the documents. Never give an amount, a date or an account of another document as the answer. Do not "
    "mention or quote this check.\n")
SAME = "\nSAME NAME (checked by StarkLLM): {pairs}.\n"


def _whole(ct) -> bool:
    """The answer reads the whole workspace for a question that is not about all documents, names no file, is no list
    of all letters and points back at nothing of the chat: the questions no_good_source would judge if it could."""
    from app.services import chat_reference, whole_question
    if not any(r.get("_whole_workspace") for r in getattr(ct, "ws_results", None) or []):
        return False
    if whole_question.is_summary_question(ct.req.message) or getattr(ct, "overview_rows", None):
        return False
    if getattr(ct, "matched_filepaths", None) or getattr(ct, "fresh_names", None) or getattr(ct, "focus_kept", None):
        return False
    return not chat_reference.answers(ct)


def prompt_fact(ct) -> str:
    """The facts for the instructions, "" when there are none. Never raises."""
    try:
        req = ct.req
        if getattr(ct, "tool_result_turn", False) or getattr(req, "use_web_search", False) or getattr(ct, "ext_tools", None):
            return ""
        named = abbreviations.groups(req.message)
        out = SAME.format(pairs="; ".join(f"{s} = {f[0]}" for s, f in named)) if named else ""
        results = list(getattr(ct, "ws_results", None) or []) + list(getattr(ct, "kb_results", None) or [])
        if getattr(ct, "no_source", None) or not results or not _whole(ct):
            return out
        # a question that names an office of the table ("How much do I have to pay HMRC?") asks about the user's own
        # letters from it, even without a word like "letter" or "my"
        asks_office = bool(named) and bool(source_quality._QUESTION.search((req.message or "").strip().lower()))
        if not asks_office and not source_quality.about_documents(req.message, bool(getattr(ct, "is_rag_intent", False))):
            return out
        from app.services.chat_pipeline.letter_checks import _topic_lookup
        absent = source_quality.absent_topic(req.message, results, _topic_lookup(
            req.workspace_id, ct.current_user.id, bool(getattr(req, "use_knowledge_base", False))))
        if absent:
            logger.info(f"Subject of the question in no document: {absent}")
            out += NOT_FOUND.format(words=", ".join(f'"{w}"' for w in absent))
        return out
    except Exception as e:
        logger.warning(f"subject check skipped: {e}")
        return ""
