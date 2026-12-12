"""The notices written by rule in front of an answer: a replaced letter, web search off, no live information, another
model than the chosen one, a scam warning (moved here from api/chat.py: chat(), unchanged)."""
import logging

from app.db import models
from app.services import model_choice, replaced_notice, scam_alert, web_off_notice

# the log lines of the chat stages keep the name of api/chat.py, where they were written before
logger = logging.getLogger("app.api.chat")


def answer_notice(db, chat_id: int, *, replaced_named: dict, notice_code: str, web_off_level: str, current_notice: str,
                  wanted_model: str, model_name: str, scam: bool, scam_code: str, scam_files: list) -> str:
    """The notices in front of the answer, in their order (the scam warning first); empty when there is none."""
    # written by rule in front of the answer; with the first words of the answer, so an answer that fails is not
    # saved as a notice alone
    _notice = replaced_notice.notice([(file, by, text) for file, (by, text) in sorted(replaced_named.items())],
                                     notice_code)
    # a question about current information has its own notice, which also names the privacy level
    if web_off_level and not current_notice:
        _notice = web_off_notice.notice(web_off_level, notice_code) + _notice
    _notice = current_notice + _notice  # live information the answer does not have (services/current_info.py)
    if model_name != wanted_model:
        _line = model_choice.notice(wanted_model, model_name, notice_code)
        # once in a chat, not in front of every answer
        if not any(scam_alert.strip(c or "").startswith(_line.strip()) for (c,) in db.query(models.Message.content).filter(
                models.Message.chat_id == chat_id, models.Message.role == "assistant")):
            _notice = _line + _notice
    if scam:
        # first of all, in the language of the answer: the one the user names, else the question's
        _notice = scam_alert.line(scam_code, scam_files) + _notice
        logger.info(f"Scam alert in front of the answer ({'documents' if scam_files else 'question'})")
    return _notice
