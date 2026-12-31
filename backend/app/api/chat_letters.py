"""The two pieces of the answer that read the letters of the inbox (app/api/dashboard.py): the dates and payments block of
the prompt, and the letters with the scam badge. Moved from api/chat.py unchanged (split plan for 2.11, step 4)."""
import logging
from datetime import date
from typing import Optional

from app.services import date_list, injected_names, one_letter
from app.services.chat_pipeline.answer_text import _model_read_block
from app.services.chat_pipeline.citations import DATES_IN_PROMPT
from app.services.payments_overview import asked_period, letter_rows, named_letters, overview_block, replaced_rows

logger = logging.getLogger("app.api.chat")


# the two pieces of the answer that read the inbox of app/api/dashboard.py stay in the api layer
def _dates_section(db, user_id: int, workspace_id: int, include_kb: bool, message: str = "",
                   payment_question: bool = False, today: Optional[date] = None, lang: Optional[str] = None, only_files=None):
    """(prompt block, letters listed): the deadlines, payments and appointments in the user's letters.
    A question about what to pay or what is due over all letters ("What do I have to pay by the end of the year?")
    gets every letter with its amounts, dates, status and scam flag (payments_overview.overview_block); its letters
    are returned so they become sources of the answer. Any other date question gets the dates list."""
    from app.api.dashboard import HOME_PAST_DAYS, document_dates, index_state
    asked = asked_period(message, today or date.today()) if payment_question and message else None
    # "Was musste ich im Oktober zahlen?": the dates of that month are read too, also the ones marked done
    more = ({"with_overdue": True, "past_days": max(HOME_PAST_DAYS, (date.today() - asked[0]).days if asked else 0)}
            if payment_question else {})
    try:
        engine_today, items, dates = document_dates(db, user_id, workspace_id=workspace_id, include_kb=include_kb, **more)
    except Exception as e:
        logger.warning(f"dates for the prompt skipped: {e}")
        return "", []
    unread = _model_read_block(items)
    if index_state(items)["state"] != "ok":
        # never "nothing is due" when the letters could not be read
        damaged = index_state(items)["documents"]
        return (f"\nTHE SEARCH INDEX COULD NOT BE READ: the dates and amounts of {damaged} document(s) are not known now. "
                "If the user asks what is due or what to pay, say that StarkLLM cannot read its search index at the "
                "moment, that the list would be incomplete, and that closing and opening StarkLLM may help. Never say "
                "that nothing is due.\n"), []
    today = today or engine_today
    rows = letter_rows(items, dates)
    # "Wie viel muss ich ans Finanzamt nachzahlen und bis wann?": only the dates of the letters the question names
    # (by sender or file name); a small model otherwise took another letter's date from the list. Question words
    # never name a letter: "antes" and "payer" did, and a French and a Spanish answer missed two bills (N50).
    named = named_letters(message, rows) if message else []
    if only_files:  # the one letter the turn is about (services/one_letter.py): its dates, not every letter's
        return one_letter.dates_block(dates, only_files, lambda ds: date_list.for_period(today, ds, message, DATES_IN_PROMPT)) + unread, []
    # a question about a period ("What do I have to pay in December?") is about every letter with a payment in it,
    # whatever words of it look like a sender (§49: two to three bills of four to six were missing)
    period = asked_period(message, today) if payment_question and message else None
    if payment_question and rows and (period or not (named and len(named) < len(rows))):
        return overview_block(today, rows, lang, message=message, replaced=replaced_rows(items)) + unread, rows
    if not dates:
        return unread, []
    if named:
        dates = [d for d in dates if d["filename"] in named] or dates
    return date_list.for_period(today, dates, message, DATES_IN_PROMPT) + unread, []  # "this week": its dates only


def _flagged_letters(db, user_id: int, workspace_id: int, include_kb: bool) -> list:
    """The letters with the inbox's scam badge (dashboard.dates_of_letters: "suspicious"), as passages {"file", "text"}
    with their whole text. Release test \u00a755 (ar-02, zh-02): "Which letters are scams?" retrieved only an unrelated
    letter, so the red box for the fake letter that the inbox marks did not appear."""
    from datetime import date as _date
    from app.api.dashboard import documents_with_pages, dates_of_letters, date_choices
    items, pages_of = documents_with_pages(db, user_id, workspace_id, include_kb)
    dates_of_letters(items, pages_of, date_choices(db, user_id), _date.today())
    out = []
    for item, pages in zip(items, pages_of):
        if item.get("suspicious") and not item.get("replaced"):
            out.append({"file": injected_names.shown(item["filename"]), "text": "\n".join(t for _, t in sorted(pages.items()))})
            if "scam_signs" in item.get("model_warnings", []):
                out.append({"file": injected_names.shown(item["filename"]), "read_by_model": True,
                            "text": "\n".join(text for _, text in sorted(pages.model.items()))})
    return out
