"""The days between two dates the way the question counts them, and a day in the other calendar.

Test PC with 8 GB, 22 Dec 2026 (German, a 4 GB model): "first day not counted, last day counted" was answered with the
number that counts both days (55 for 54, 30 for 29), a question that counts both got the other number (15 for 16), and
"which Gregorian date is 27 Dey 1405?" was answered with the day of the calculator's own example (18 December 2026).
"""
from datetime import date
from types import SimpleNamespace

import pytest

from app.services import date_facts, date_tool

TODAY = date(2026, 12, 22)
FA_BETWEEN = ("\u0627\u0632 \u06f9 \u0641\u0648\u0631\u06cc\u0647 \u06f2\u06f0\u06f2\u06f7 \u062a\u0627 \u06f4 \u0622\u0648\u0631\u06cc\u0644 \u06f2\u06f0\u06f2\u06f7 "
              "\u0686\u0646\u062f \u0631\u0648\u0632 \u0627\u0633\u062a\u061f")  # from 9 February 2027 to 4 April 2027, how many days?
FA_BOTH = FA_BETWEEN + " \u0647\u0631 \u062f\u0648 \u0631\u0648\u0632 \u0631\u0627 \u062d\u0633\u0627\u0628 \u06a9\u0646."  # count both days
FA_DEY = "\u06f2\u06f7 \u062f\u06cc \u06f1\u06f4\u06f0\u06f5 \u0628\u0647 \u0645\u06cc\u0644\u0627\u062f\u06cc \u0686\u0647 \u0631\u0648\u0632\u06cc \u0627\u0633\u062a\u061f"  # 27 Dey 1405 in Gregorian?


def _between(question):
    lines = [l for l in date_facts.section(TODAY, question).splitlines() if l.startswith("- from ")]
    assert len(lines) == 1, lines
    return lines[0]


@pytest.mark.parametrize("question, days", [
    ("Wie viele Tage liegen zwischen dem 9. Februar 2027 und dem 4. April 2027 (ersten Tag nicht mitz\u00e4hlen, letzten Tag mitz\u00e4hlen)?", 54),
    ("How many days are there between 9 February 2027 and 4 April 2027, not counting the first day but counting the last?", 54),
])
def test_the_first_day_not_counted_gives_one_number_only(question, days):
    line = _between(question)
    assert f": {days} days, the first day not counted and the last day counted, as the question asks" in line
    assert str(days + 1) not in line.split(": ", 1)[1]  # the number that counts both days is not offered at all


@pytest.mark.parametrize("question, days", [
    ("Wie viele Tage liegen zwischen dem 20. Februar 2027 und dem 21. M\u00e4rz 2027?", 29),
    ("How many days are there between 20 February 2027 and 21 March 2027?", 29),
    (FA_BETWEEN, 54),
])
def test_a_question_that_does_not_say_gets_the_days_between_first(question, days):
    line = _between(question)
    assert f": {days} days, the first day not counted and the last day counted: this is the number of days between" in line
    assert "counting both days" not in line and "working days" not in line
    assert str(days + 1) not in line.split(": ", 1)[1]  # one number: the count that adds the first day is not offered


@pytest.mark.parametrize("question, days", [
    ("Wie viele Tage sind es vom 5. M\u00e4rz 2027 bis einschlie\u00dflich 20. M\u00e4rz 2027?", 16),
    ("How many days from 5 March 2027 to 20 March 2027 inclusive?", 16),
    ("Combien de jours du 5 mars 2027 au 20 mars 2027 inclus ?", 16),
    (FA_BOTH, 55),
])
def test_a_question_that_counts_both_days_gets_that_number_first(question, days):
    assert f": {days} days, the first day and the last day both counted, as the question asks" in _between(question)


def test_counting_reads_the_wording():
    assert date_tool.counting("vom 1. bis einschlie\u00dflich 5. Mai") == date_tool.BOTH_DAYS
    assert date_tool.counting("bis einschlie\u00dflich 5. Mai, den ersten Tag nicht mitz\u00e4hlen") == date_tool.ONE_DAY
    assert date_tool.counting("zwischen dem 1. und dem 5. Mai") is None


def test_the_calculator_counts_as_the_question_does():
    args = {"operation": "days_between", "date": "2027-03-05", "date2": "2027-03-20"}
    assert ": 16 days, the first day and the last day both counted" in date_tool.run(
        args, TODAY, "de", "Wie viele Tage vom 5. M\u00e4rz 2027 bis einschlie\u00dflich 20. M\u00e4rz 2027?")
    assert ": 15 days, the first day not counted" in date_tool.run(args, TODAY, "de", "Wie viele Tage liegen dazwischen?")
    assert "working days" in date_tool.run(dict(args, working_days=True), TODAY, "de", "Wie viele Arbeitstage?")


@pytest.mark.parametrize("question", [
    "Welches gregorianische Datum ist der 27 Dey 1405 (Solar Hijri)?",
    "What Gregorian date is 27 Dey 1405 (Solar Hijri)?",
    "What date is 27 Dey 1405?",  # not Persian and written in the Solar Hijri calendar: no calendar word needed
    FA_DEY,
])
def test_a_solar_hijri_day_is_given_in_the_gregorian_calendar(question):
    section = date_facts.section(TODAY, question)
    assert ("- calendar conversion: 27 Dey 1405 (month 10 of the Solar Hijri calendar, 1405-10-27;" in section
            and "in the Solar Hijri (Persian) calendar is Sunday, 17 January 2027 (2027-01-17)" in section)


@pytest.mark.parametrize("question", [
    "Welches Datum im persischen Kalender ist der 17. Januar 2027?",
    "Which Solar Hijri date is 17 January 2027?",
    "\u06f1\u06f7 \u0698\u0627\u0646\u0648\u06cc\u0647 \u06f2\u06f0\u06f2\u06f7 \u0628\u0647 \u0634\u0645\u0633\u06cc \u0686\u0647 \u0631\u0648\u0632\u06cc \u0627\u0633\u062a\u061f",
])
def test_a_gregorian_day_is_given_in_the_solar_hijri_calendar(question):
    section = date_facts.section(TODAY, question)
    assert "- calendar conversion: Sunday, 17 January 2027 (2027-01-17)" in section
    assert "in the Gregorian calendar is 27 Dey 1405 (month 10 of the Solar Hijri calendar, 1405-10-27;" in section


def test_a_question_without_a_calendar_gets_no_conversion():
    assert "calendar conversion" not in date_facts.section(TODAY, "Welcher Wochentag ist der 17. Januar 2027?")


def test_the_day_of_the_example_is_not_taken_for_the_day_of_the_question():
    """A small model copies the call of the example (2026-12-18, 1405-09-27): the day the question names is counted."""
    question = "Welches gregorianische Datum ist der 27 Dey 1405 (Solar Hijri)?"
    for copied in ("1405-09-27", "2026-12-18"):
        args = date_tool.own_dates({"operation": "date_info", "date": copied}, question)
        assert args["date"] == "1405-10-27"
        assert "Sunday, 17 January 2027 (2027-01-17)" in date_tool.run(args, TODAY, "de", question)
    own = "Welcher Wochentag ist der 18. Dezember 2026?"  # the question's own day stays
    assert date_tool.own_dates({"operation": "date_info", "date": "2026-12-18"}, own)["date"] == "2026-12-18"


def test_the_answer_of_a_call_uses_the_question(monkeypatch):
    question = "Wie viele Tage sind es vom 5. M\u00e4rz 2027 bis einschlie\u00dflich 20. M\u00e4rz 2027?"
    ct = SimpleNamespace(req=SimpleNamespace(message=question), _today=TODAY, active_tools=[date_tool.SCHEMA], messages=[])
    call = '```tool_call\n{"name": "date_calculator", "arguments": {"operation": "days_between", "date": "2027-03-05", "date2": "2027-03-20"}}\n```'
    out = date_tool.answered(ct, call, lambda msgs: list(msgs))
    assert out and ": 16 days, the first day and the last day both counted" in out[-1]["content"]
