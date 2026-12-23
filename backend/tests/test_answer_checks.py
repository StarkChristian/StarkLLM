"""The list of answer checks of the chat (services/answer_checks.py): the order api/chat.py always had, the locked checks,
and with every switch at its default the same answer, character for character, as the nested calls it replaces."""
from datetime import date
from types import SimpleNamespace

import pytest

from app.services import (about_question, answer_checks, change_claims, date_check, empty_answer, genuine_claim,
                          guard_registry, language_guard, pasted_demand, scam_aside, scam_contacts, sum_facts, weekday_fix)
from app.services.about_facts import model_info
from app.services.answer_guard import AnswerStream
from app.services.answer_sanitizer import AnswerSanitizer, sanitize_answer

SCAM = "Account name: B. Wave Services\nIBAN: GB29 NWBK 6016 1331 9268 19\n"
READ = "Stadtwerke: 120,00 EUR bis 18.12.2026 auf IBAN DE89 3704 0044 0532 0130 00."

CASES = {
    "plain": dict(answer="The bill of the Stadtwerke is 120,00 EUR."),
    "weekday": dict(answer="Please pay by Tuesday, 18 December 2026. After that a reminder follows."),
    "scam_contact": dict(answer="Send it to B. Wave Services, IBAN GB29 NWBK 6016 1331 9268 19.",
                         keys=scam_contacts.payment_details(SCAM)),
    "genuine": dict(answer="This letter is genuine and you can pay it.", genuine=["12_email_payment_failed.txt"]),
    "payment": dict(answer="Pay 120,00 EUR to DE89 3704 0044 0532 0130 01 by Friday, 18 December 2026.", read=READ),
    "about": dict(answer="I was made by OpenAI.", question="Who made you?", about=True),
    "language": dict(answer="The bill is due on Friday. Please pay it in time, the amount is small.",
                     question="Wann muss ich die Rechnung bezahlen?", language="de", code="de"),
}


def _ct(answer, question="When do I have to pay the bill?", keys=(), genuine=(), read=None, about=False, language=None,
        code="en"):
    ct = SimpleNamespace(
        req=SimpleNamespace(message=question, compare=False, extra_tools=None), run=None,
        _today=date(2026, 12, 14), _answer_code=code, _passages="", _user_dates=None, _day_meant=SimpleNamespace(sure=None),
        _scam_keys=set(keys), _genuine=list(genuine), about_denial=None,
        about_turn=about_question.turn(question, model_info("m"), code) if about else None,
        _language=language_guard.Check(language, question), messages=[{"role": "user", "content": question}],
        unreadable_account=False, calendar_rule="", ws_context=read or "", kb_context="", warnings=[], read_by_file={},
        waiting_warnings=[], scam=False, scam_files=[], _premise=None, demands=[], demand_now=False, ext_tools=None,
        _sum=None, _steps=[], _only_answers=[])
    return ct, answer, read


def _old_text(ct, text):   # api/chat.py _call_json before the list
    return about_question.fix(genuine_claim.scrub_answer(scam_contacts.scrub_answer(weekday_fix.fix(
        sanitize_answer(text), ct._today, ct._answer_code, ct.req.message, passages=ct._passages, mine=ct._user_dates,
        meant=ct._day_meant.sure), ct._scam_keys, ct._answer_code), ct._genuine, ct._answer_code), ct)


def _old_stream(ct, again=False):   # api/chat.py _call_prepare before the list
    return AnswerStream((language_guard.UNCHECKED if again else ct._language).wrap(about_question.wrap(genuine_claim.wrap(
        scam_contacts.wrap(weekday_fix.wrap(AnswerSanitizer(), ct._today, ct._answer_code, ct.req.message,
                                            passages=ct._passages, mine=ct._user_dates, meant=ct._day_meant.sure),
                           ct._scam_keys, ct._answer_code), ct._genuine, ct._answer_code), ct)), None, ct._answer_code)


def _old_notes(ct, code, read):   # api/chat.py _call_prepare before the list
    return empty_answer.after_notes(ct, code, about_question.after_notes(ct, sum_facts.after_notes(ct, code, change_claims.after_notes(
        ct, code, pasted_demand.after_notes(ct, code, scam_aside.after_notes(ct, code, date_check.notes_after(
            ct.messages, read, code, ct.unreadable_account, ct.calendar_rule, ct.req.message,
            f"{ct.ws_context or ''}\n{ct.kb_context or ''}", ct._today)))))))


def _streamed(stream, text, size):
    out = "".join(stream.feed(text[i:i + size]) for i in range(0, len(text), size)) + stream.finish(note=False)
    return out, language_guard.wrong(stream)


def test_the_order_chat_always_had():
    assert [g.name for g in guard_registry.listed("stream")] == [
        "weekday_fix", "scam_contacts", "genuine_claim", "about_question", "language_guard"]
    assert [g.name for g in guard_registry.listed("text")] == ["weekday_fix", "scam_contacts", "genuine_claim", "about_question"]
    assert [g.name for g in guard_registry.listed("after")] == [
        "date_check", "payment_check", "scam_aside", "pasted_demand", "change_claims", "sum_facts", "about_question", "empty_answer"]
    assert {g.name for g in guard_registry.listed("gate")} == {"tool_honesty", "odd_answer", "retry_once"}


def test_checks_against_scams_and_made_up_tool_results_cannot_be_switched_off(monkeypatch):
    locked = {"tool_honesty", "scam_contacts", "genuine_claim", "scam_aside", "pasted_demand"}
    assert {g.name for g in guard_registry.listed() if g.locked} == locked
    monkeypatch.setenv(guard_registry.ENV, "all")
    assert all(guard_registry.on(n) for n in locked)
    ct, answer, _ = _ct(**CASES["scam_contact"])
    assert "GB29" not in answer_checks.text(ct, sanitize_answer(answer))


@pytest.mark.parametrize("case", sorted(CASES))
def test_whole_answer_unchanged_by_default(case):
    ct, answer, _ = _ct(**CASES[case])
    old = _old_text(ct, answer)
    ct2, _, _ = _ct(**CASES[case])
    assert answer_checks.text(ct2, sanitize_answer(answer)) == old


@pytest.mark.parametrize("size", [1, 7, 4000])
@pytest.mark.parametrize("again", [False, True])
@pytest.mark.parametrize("case", sorted(CASES))
def test_streamed_answer_unchanged_by_default(case, again, size):
    ct, answer, _ = _ct(**CASES[case])
    old = _streamed(_old_stream(ct, again), answer, size)
    ct2, _, _ = _ct(**CASES[case])
    new = _streamed(AnswerStream(answer_checks.stream(ct2, AnswerSanitizer(), again), None, ct2._answer_code), answer, size)
    assert new == old


@pytest.mark.parametrize("case", sorted(CASES))
def test_notes_after_unchanged_by_default(case):
    ct, answer, read = _ct(**CASES[case])
    old = _old_notes(ct, ct._answer_code, read)(answer)
    ct2, _, _ = _ct(**CASES[case])
    assert answer_checks.after_notes(ct2, ct2._answer_code, read)(answer) == old


def test_the_cases_do_reach_the_checks():
    """The fixed cases above are not all no-ops: several checks change them, and the line says which."""
    changed = {}
    for case in CASES.values():
        ct, answer, read = _ct(**case)
        answer_checks.text(ct, sanitize_answer(answer))
        answer_checks.after_notes(ct, ct._answer_code, read)(answer)
        _streamed(AnswerStream(answer_checks.stream(ct, AnswerSanitizer()), None, ct._answer_code), answer, 7)
        changed.update(guard_registry.finish(ct)["changed"])
    assert {"weekday_fix", "scam_contacts", "genuine_claim", "about_question", "payment_check"} <= set(changed), changed


def test_one_check_off_only_that_one(monkeypatch):
    ct, answer, _ = _ct(**CASES["weekday"])
    with_fix = answer_checks.text(ct, sanitize_answer(answer))
    assert "Tuesday" not in with_fix
    monkeypatch.setenv(guard_registry.ENV, "weekday_fix")
    ct2, _, _ = _ct(**CASES["weekday"])
    assert answer_checks.text(ct2, sanitize_answer(answer)) == sanitize_answer(answer)
    assert guard_registry.finish(ct2)["off"] == ["weekday_fix"]
