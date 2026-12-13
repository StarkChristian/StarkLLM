"""For "Is <one letter> genuine or a scam?": the passages of that letter alone (2.8.1).

MSI, 2.8.1-beta.3 (13 Dec 2026, everyday-v1 fa Q23, "Is the tax assessment real or a scam?"): the 24 pieces held six
of the genuine tax notice and 18 of fourteen other documents, among them the phishing mail, the fake energy reminder
and the bank statement. The answer called the tax notice a scam and gave it the statement's account number and IBAN,
the reminder's collection threat and the mail's links, none of which is in it. The app had attached no warning to the
tax notice; the mix came from the passages.

So when the question is about one retrieved document and no other (api/chat.py _is_about: its sender, subject or file
name), only that document's passages are kept. A question about several letters, or none in particular ("Which of my
letters are scams?"), and a question that carries a message of its own (a pasted SMS on one line) keep every passage.
"""
import logging
from typing import Callable, Dict, List

from app.services import pasted_scam, scam_contacts, whole_question

logger = logging.getLogger(__name__)

MAX_QUESTION = 300  # longer than this, the question carries a text of its own


def only(results: List[Dict], message: str, heads: Callable[[], Dict[str, str]],
         is_about: Callable[..., bool], file_of: Callable[[dict], str]) -> List[Dict]:
    """The results of the one document the question is about, or all of them. heads(): {file: its beginning};
    is_about(message, file, beginning, others); file_of(metadata): the file name."""
    files = list(dict.fromkeys(file_of(r.get("metadata") or {}) for r in results or []))
    if len(files) < 2 or len(message or "") > MAX_QUESTION or scam_contacts.contacts(message or ""):
        return results
    try:
        beginnings = heads()
    except Exception as e:  # never blocks the answer
        logger.warning(f"judged letter skipped: {e}")
        return results
    others = list(beginnings.items())
    about = [f for f in files if is_about(message, f, beginnings.get(f, ""), others)]
    if len(about) != 1:
        return results
    kept = [r for r in results if file_of(r.get("metadata") or {}) == about[0]]
    logger.info(f"Judged letter: {about[0]} ({len(kept)} of {len(results)} passages kept)")
    return kept


def reads_flagged_letters(message: str, is_scam_question: Callable[[str], bool]) -> bool:
    """The letters the inbox marks as scams are read whole (api/chat.py _flagged_letters) for a question about scams
    and, since 2.8.1, for a summary: MSI everyday-v1 en, es and fa Q01 ("a short summary of all my documents") got one
    or two pieces of the phishing mail, without its signs, so no warning reached the summary, and the fake reminder was
    listed as a real debt. A question with a pasted message of its own is about that message."""
    return (is_scam_question(message) or whole_question.is_summary_question(message)) and not pasted_scam.pasted(message)
