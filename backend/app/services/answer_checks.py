"""The checks of the model's answer, in their order (services/guard_registry.py says how the list is used). api/chat.py
calls them through this module: stream(), text(), after_notes(), gate(), fired().

The order is the one api/chat.py always had: in the answer stream the weekdays are put right first, then scam
contacts, claims that a letter is genuine, questions about the app, and the language last (outermost); the notes after
the answer start with the dates and payment data, the checks after them wrap those. A new check is one register() line
here, with a free order number between its neighbours. Checks against scams and made-up tool results are locked: they
always run (guard_registry.register)."""
import logging
from typing import Optional

from app.services import (about_question, change_claims, date_check, empty_answer, genuine_claim, language_guard,
                          pasted_demand, payment_check, scam_aside, scam_contacts, sum_facts, weekday_fix)
from app.services.guard_registry import after_notes, fired, gate, register, stream, text  # noqa: F401 (api/chat.py)

_chat_log = logging.getLogger("app.api.chat")   # the lines these notes always wrote


def _dates(ct, language: Optional[str], notes):
    """A wrong result date or weekday, dates that do not exist (date_check.notes_after without the payment part)."""
    dates = date_check.notes_after(ct.messages, None, language, ct.unreadable_account, ct.calendar_rule, ct.req.message,
                                   f"{ct.ws_context or ''}\n{ct.kb_context or ''}", ct._today)
    return lambda answer: notes(answer) + dates(answer)


def _payment(ct, language: Optional[str], notes):
    """An account number or an amount the text read does not hold; only for answers about documents."""
    read = getattr(ct, "_pay_read", None)
    if read is None:
        return notes

    def run(answer: str) -> str:
        before, pay = notes(answer), payment_check.check(answer, read, language, unreadable=ct.unreadable_account)
        if pay:
            _chat_log.info("Payment data note after the answer")
        return before + pay
    return run


def _sure(ct):
    return dict(passages=ct._passages, mine=ct._user_dates, meant=ct._day_meant.sure)


register("tool_honesty", 5, "a made-up tool result or listing in place of the real tool call", gate=True, locked=True)
register("odd_answer", 6, "one odd word or a copied instruction as the answer: asked once more", gate=True)
register("weekday_fix", 10, "a wrong weekday beside its date put right",
         stream=lambda ct, s, again: weekday_fix.wrap(s, ct._today, ct._answer_code, ct.req.message, **_sure(ct)),
         text=lambda ct, t: weekday_fix.fix(t, ct._today, ct._answer_code, ct.req.message, **_sure(ct)))
register("scam_contacts", 20, "contact data of a scam letter taken out of the answer",
         stream=lambda ct, s, again: scam_contacts.wrap(s, ct._scam_keys, ct._answer_code),
         text=lambda ct, t: scam_contacts.scrub_answer(t, ct._scam_keys, ct._answer_code), locked=True)
register("genuine_claim", 30, "a letter called genuine or safe without proof",
         stream=lambda ct, s, again: genuine_claim.wrap(s, ct._genuine, ct._answer_code),
         text=lambda ct, t: genuine_claim.scrub_answer(t, ct._genuine, ct._answer_code), locked=True)
register("about_question", 40, "a question about the app or its languages: the app's own facts",
         stream=lambda ct, s, again: about_question.wrap(s, ct),
         text=lambda ct, t: about_question.fix(t, ct),
         after=lambda ct, code, notes: about_question.after_notes(ct, notes), at={"after": 110})  # wraps the notes up to sum_facts
register("language_guard", 50, "an answer in another language than the user's held back",
         stream=lambda ct, s, again: (language_guard.UNCHECKED if again else ct._language).wrap(s))
register("retry_once", 55, "nothing of the answer left or another language: asked once more without tools", gate=True)
register("date_check", 60, "after the answer: a wrong result date or weekday, dates that do not exist", after=_dates)
register("payment_check", 61, "after the answer: an IBAN or an amount the text read does not hold", after=_payment)
register("scam_aside", 70, "after the answer: a letter with scam signs the answer used",
         after=lambda ct, code, notes: scam_aside.after_notes(ct, code, notes), locked=True)
register("pasted_demand", 80, "after the answer: card data or a demand of a pasted message",
         after=lambda ct, code, notes: pasted_demand.after_notes(ct, code, notes), locked=True)
register("change_claims", 90, "after the answer: a change the answer claims but no tool made",
         after=lambda ct, code, notes: change_claims.after_notes(ct, code, notes))
register("sum_facts", 100, "after the answer: the total worked out by the program",
         after=lambda ct, code, notes: sum_facts.after_notes(ct, code, notes))
register("empty_answer", 120, "after the answer: the steps done, when a silent model claims a change",
         after=lambda ct, code, notes: empty_answer.after_notes(ct, code, notes))
