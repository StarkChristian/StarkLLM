"""#633, the remainder: the computed last day and day count are said again behind the question.

MSI 2.8.1 everyday-v1.1 (15 Dec 2026): de Q10 said "Anfang Dezember 2026" and it Q10 "fine gennaio 2027" although the
DATE FACTS held the last day to object; fa Q08 said 25 days to the debit on 8 January 2027 (24). The letters and
questions are those of the kit (tests/fixtures/objection_deadline, tests/fixtures/fake_reminder).
"""
import json
from datetime import date
from pathlib import Path

import pytest

from app.services import answer_facts, date_facts, weekday_calendar
from test_objection_deadline_589 import EXPECTED, LANGUAGES, QUESTIONS as Q10, _passages
from test_leading_scam_and_self_talk_281 import _passage, chat_env  # noqa: F401  (the fixture)

TODAY = date(2026, 12, 15)  # the day of the MSI run
REMINDER = Path(__file__).parent / "fixtures" / "fake_reminder"
Q08 = {code: q["Q08"] for code, q in json.loads((REMINDER / "questions.json").read_text(encoding="utf-8")).items()}
BILL = "10_energy_annual_bill.txt"


def _bill(code):
    return f"[Document: {BILL} (Chunk 1)]\n" + (REMINDER / f"{code}-{BILL}").read_text(encoding="utf-8")


def _reminder(question, passages):
    prompt = weekday_calendar.prompt_part(TODAY, question, passages)
    return answer_facts.reminder(prompt, question, passages, TODAY)


@pytest.mark.parametrize("code", LANGUAGES)
def test_q10_the_last_day_to_object_is_said_behind_the_question(code):
    _, result, other = EXPECTED[code]
    lines = _reminder(Q10[code], _passages(code))
    assert len(lines) == 1
    cal = date_facts.calendar_of(Q10[code], _passages(code))
    assert f"worked out by StarkLLM: {date_facts.say(result, cal)}." in lines[0]
    assert "never only the period" in lines[0]
    assert ("next working day" in lines[0]) == bool(other)
    if other:
        assert date_facts.say(other, cal) in lines[0]


@pytest.mark.parametrize("code", LANGUAGES)
def test_q08_the_days_until_the_debit_are_said_behind_the_question(code):
    assert answer_facts.DAYS_UNTIL.search(Q08[code]), Q08[code]
    lines = _reminder(Q08[code], _bill(code))
    cal = date_facts.calendar_of(Q08[code], _bill(code))
    assert any(f"to {date_facts.say(date(2027, 1, 8), cal)}: 24 days" in line for line in lines), lines


def test_fa_q08_counts_24_days_in_the_solar_hijri_calendar():
    line = _reminder(Q08["fa"], _bill("fa"))[-1]
    assert "18 \u062f\u06cc 1405" in line and ": 24 days" in line and "25 days" not in line


@pytest.mark.parametrize("question", [
    "How many vacation days do I have left this year?", "How many days of holiday do I have left this year?",
    "Wie viele Urlaubstage habe ich noch?", "Combien de jours de congé me reste-t-il ?",
    "How much do I pay back for electricity and gas?", "Wann wird die Nachzahlung abgebucht?",
])
def test_other_questions_get_no_day_count(question):
    assert not answer_facts.DAYS_UNTIL.search(question)
    assert answer_facts.days_until(question, _bill("en"), TODAY, "gregorian") == ""


def test_no_question_no_today_no_reminder():
    assert answer_facts.reminder("", "", _bill("en"), TODAY) == []
    assert answer_facts.reminder("", Q08["en"], _bill("en"), None) == []
    assert answer_facts.reminder("", "What is the weather?", "", TODAY) == []


def test_de_q10_through_the_chat(chat_env):
    from test_objection_deadline_589 import LETTER, _letter
    state, prompts, store, ask = chat_env
    store({LETTER: _letter("de")})
    state["found"] = [_passage(LETTER, _letter("de"))]
    state["reply"] = "Bis zum 24. Dezember 2026."
    ask(Q10["de"], language="de")
    sent = json.dumps(prompts[-1], ensure_ascii=False)
    assert "The last day the question asks for, worked out by StarkLLM: Thursday, 24 December 2026." in sent
