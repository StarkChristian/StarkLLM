"""#589: the last day to object to a letter, counted from the letter's date, in all ten languages.

MSI, 2.8.1 everyday-v1.1 (14 Dec 2026), Q10 "Until what date can I object?" to the tax notice of the kit: most answers
gave no date ("within 60 days") or a wrong one (it 13 Feb, tr 29 Dec, de 25.12, fa 15 Dey). The DATE FACTS of the
prompt counted the letter's period from today ("Monday, 14 December 2026 + 60 days = Friday, 12 February 2027").

Now (services/letter_periods.py) a period the letter counts from its own date is counted from that date, with the way
of counting the letter names (the day of the letter not counted; Japanese "起算して" counts it as day 1; German
"vierter Tag nach Aufgabe zur Post"; a weekend end the letter moves to the next working day), and date_check writes the
right day after an answer that gives none or another one.

The letters and questions are those of the kit (tests/fixtures/objection_deadline).
"""
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from app.services import date_check, date_facts, letter_periods, replaced_notice, weekday_calendar
from app.services.dates_service import letter_date
from test_leading_scam_and_self_talk_281 import _passage, chat_env  # noqa: F401  (the fixture)

FIXTURES = Path(__file__).parent / "fixtures" / "objection_deadline"
LANGUAGES = ("en", "zh", "es", "ar", "fr", "de", "ja", "tr", "fa", "it")
LETTER = "07_tax_notice.txt"
QUESTIONS = json.loads((FIXTURES / "questions.json").read_text(encoding="utf-8"))
TODAY = date(2026, 12, 14)  # the day of the MSI run
# (the date of the letter, the last day the program gives, the other day an answer may name: the next working day
# when the last day falls on a weekend and the letter does not say what happens then)
EXPECTED = {
    "en": (date(2026, 11, 20), date(2027, 1, 19), None),    # 60 days from the date of this letter
    "zh": (date(2026, 11, 20), date(2027, 1, 19), None),    # 自本通知书落款日期起60日内
    "es": (date(2026, 11, 20), date(2026, 12, 20), date(2026, 12, 21)),  # un mes, a Sunday: the law moves it
    "ar": (date(2026, 11, 19), date(2026, 12, 19), date(2026, 12, 20)),  # 30 days; a Saturday, the Egyptian weekend
    "fr": (date(2026, 11, 20), date(2027, 1, 20), None),    # deux mois à compter de la date d'établissement
    "de": (date(2026, 11, 20), date(2026, 12, 24), None),   # one month from the fourth day after posting
    "ja": (date(2026, 11, 20), date(2027, 2, 19), None),    # 日付から起算して3か月: the day of the letter is day 1
    "tr": (date(2026, 11, 20), date(2026, 12, 21), None),   # 30 days end on Sunday 20 Dec; the letter moves it
    "fa": (date(2026, 11, 17), date(2026, 12, 17), None),   # 30 days from 26 Aban 1405: 26 Azar 1405
    "it": (date(2026, 11, 20), date(2027, 1, 19), None),    # 60 giorni dalla data della presente comunicazione
}


def _letter(code):
    return (FIXTURES / f"{code}-{LETTER}").read_text(encoding="utf-8")


def _passages(code):
    return f"[Document: {LETTER} (Chunk 1)]\n{_letter(code)}"


def _prompt(code, today=TODAY):
    return weekday_calendar.prompt_part(today, QUESTIONS[code], _passages(code))


def _check(code, answer):
    return date_check.check(answer, _prompt(code), QUESTIONS[code], _passages(code) + "\n" + QUESTIONS[code], TODAY, code)


# ---- the period and its last day -------------------------------------------------------------------------------------

@pytest.mark.parametrize("code", LANGUAGES)
def test_the_letters_date_is_read(code):
    assert letter_date(_letter(code)) == EXPECTED[code][0].isoformat()


@pytest.mark.parametrize("code", LANGUAGES)
def test_the_objection_period_is_counted_from_the_letter(code):
    found = letter_periods.found(_passages(code))
    assert len(found) == 1
    p = found[0]
    letter, result, other = EXPECTED[code]
    assert (p.file, p.letter, p.result, p.other) == (LETTER, letter, result, other)


@pytest.mark.parametrize("code", LANGUAGES)
@pytest.mark.parametrize("today", [TODAY, date(2026, 11, 25), date(2027, 1, 5)])
def test_the_date_facts_give_the_last_day_and_never_count_the_letters_period_from_today(code, today):
    facts = date_facts.section(today, QUESTIONS[code], _passages(code))
    _, result, other = EXPECTED[code]
    row = next(line for line in facts.splitlines() if "counted from the letter" in line)
    # the calendar of the facts: an Arabic letter with Islamic dates is said in them (with hijridate installed)
    cal = date_facts.calendar_of(QUESTIONS[code], _passages(code))
    assert f"the period ends on {date_facts.say(result, cal)}" in row
    if other:
        assert f"that is {date_facts.say(other, cal)}" in row
    p = letter_periods.found(_passages(code))[0]
    assert f"{date_facts.say(today)} + {p.n} {p.unit}" not in facts
    assert "notice period of the documents" not in facts
    assert date_check.letter_expected(_prompt(code, today), QUESTIONS[code]) == (result, other)


# ---- after the answer ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("code", LANGUAGES)
def test_an_answer_with_the_right_day_gets_no_line(code):
    _, result, other = EXPECTED[code]
    assert _check(code, f"{date_check.say(result, code)}.") == ""
    if other:
        assert _check(code, f"{date_check.say(other, code)}.") == ""


@pytest.mark.parametrize("code", LANGUAGES)
def test_an_answer_without_a_day_gets_the_last_day_in_its_language(code):
    _, result, _ = EXPECTED[code]
    out = _check(code, "Within the period the letter names.")
    assert out == "\n\n" + date_check.LETTER_TEXTS[code].format(date=date_check.say(result, code))
    # an earlier answer as the model reads it again: without the note
    assert replaced_notice.strip("Answer." + out) == "Answer."


@pytest.mark.parametrize("code", LANGUAGES)
def test_an_answer_with_another_day_gets_the_correction(code):
    _, result, _ = EXPECTED[code]
    wrong = result + timedelta(days=7)
    out = _check(code, f"{date_check.say(wrong, code)}.")
    assert out.startswith("\n\n" + date_check.line(code, result, "period").strip()), out
    assert replaced_notice.strip("Answer." + out) == "Answer."


@pytest.mark.parametrize("code", LANGUAGES)
def test_an_answer_that_gives_the_payment_day_gets_the_last_day_to_object(code):
    _, result, _ = EXPECTED[code]
    # the payment day is a date of the letter: it is never taken for the wrong result, but the right one is missing
    pay = {"en": "31 January 2027", "de": "28.12.2026", "ja": "2027年1月29日", "tr": "29 Ocak 2027", "es": "5 de enero de 2027"}
    if code in pay:
        assert date_check.say(result, code) in _check(code, f"{pay[code]}.")


@pytest.mark.parametrize("code", ["en", "de", "zh", "fa"])
def test_a_question_about_paying_gets_no_line_about_objecting(code):
    question = {"en": "When do I have to pay the tax?", "de": "Bis wann muss ich die Steuer zahlen?",
                "zh": "我什么时候要缴税？", "fa": "When do I have to pay?"}[code]
    prompt = weekday_calendar.prompt_part(TODAY, question, _passages(code))
    assert date_check.letter_expected(prompt, question) is None
    assert date_check.check("By the date in the letter.", prompt, question, _passages(code), TODAY, code) == ""


def test_a_japanese_era_date_with_the_gregorian_year_behind_it_is_read():
    assert date_facts.dates_in("納期限：令和9年（2027年）1月29日") == [date(2027, 1, 29)]
    assert date_facts.dates_in("令和8年(2026年)11月20日") == [date(2026, 11, 20)]


def test_a_period_from_the_day_of_receipt_is_not_counted_from_the_letter():
    text = "Date: 20 November 2026\n\nYou can appeal within 30 days from the day you receive this letter."
    assert letter_periods.found(text) == []


def test_without_a_date_of_the_letter_nothing_is_counted():
    text = "You can appeal within 30 days from the date of this letter."
    assert letter_periods.found(text) == []
    assert "+ 30 days" not in date_facts.section(TODAY, "Until when can I appeal?", text)


# ---- through the chat ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("code", LANGUAGES)
@pytest.mark.parametrize("stream", [False, True])
def test_q10_through_the_chat(chat_env, code, stream):  # noqa: F811
    state, prompts, store, ask = chat_env
    store({LETTER: _letter(code)})
    state["found"] = [_passage(LETTER, _letter(code))]
    state["reply"] = "You can object within the period the letter names."
    shown, _, _ = ask(QUESTIONS[code], stream=stream, language=code)
    system = prompts[-1][0]["content"]
    _, result, _ = EXPECTED[code]
    cal = date_facts.calendar_of(QUESTIONS[code], _passages(code))
    assert f"the period ends on {date_facts.say(result, cal)}" in system
    assert date_check.LETTER_TEXTS[code].format(date=date_check.say(result, code)) in shown
