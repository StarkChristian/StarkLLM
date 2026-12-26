"""The weekday of a Solar Hijri day, worked out by the app in plain chat, without documents (roadmap, planned item).

"What weekday is 15 Bahman?" and the Persian "which day is 1 Dey?" name a Solar Hijri day without its year: no line of
the DATE FACTS gave its weekday, only a question about days or calendars was read that way, and the model counted the
weekday itself. Now such a question gets one calendar line with the weekday (the year of today taken and said); a day
with its year keeps the one line it had, nothing is said twice.
"""
from datetime import date

import pytest

from app.services import date_facts, date_tool, weekday_calendar

TODAY = date(2026, 12, 23)  # 2 Dey 1405
FA_DEY_WHICH_DAY = "\u06f1 \u062f\u06cc \u0686\u0647 \u0631\u0648\u0632\u06cc \u0627\u0633\u062a\u061f"  # 1 Dey is which day?
FA_BAHMAN_WEEKDAY = "\u06f1\u06f5 \u0628\u0647\u0645\u0646 \u0686\u0646\u062f\u0634\u0646\u0628\u0647 \u0627\u0633\u062a\u061f"  # 15 Bahman is which weekday?
AR_DEY_WHICH_DAY = "\u0623\u064a \u064a\u0648\u0645 \u0647\u0648 1 Dey\u061f"  # which day is 1 Dey?
FA_TUESDAY = "\u0633\u0647\u200c\u0634\u0646\u0628\u0647"
FA_THURSDAY = "\u067e\u0646\u062c\u0634\u0646\u0628\u0647"


@pytest.mark.parametrize("question, weekday, persian", [
    ("What day of the week is 1 Dey?", "Tuesday, 22 December 2026", FA_TUESDAY),
    ("Which weekday is 15 Bahman?", "Thursday, 4 February 2027", FA_THURSDAY),
    ("Welcher Wochentag ist der 15. Bahman?", "Thursday, 4 February 2027", FA_THURSDAY),
    ("Quel jour de la semaine est le 1 Dey ?", "Tuesday, 22 December 2026", FA_TUESDAY),
    ("1 Dey haftan\u0131n hangi g\u00fcn\u00fc?", "Tuesday, 22 December 2026", FA_TUESDAY),
    (FA_DEY_WHICH_DAY, "Tuesday, 22 December 2026", FA_TUESDAY),
    (FA_BAHMAN_WEEKDAY, "Thursday, 4 February 2027", FA_THURSDAY),
    (AR_DEY_WHICH_DAY, "Tuesday, 22 December 2026", FA_TUESDAY),
])
def test_a_solar_day_without_its_year_gets_its_weekday(question, weekday, persian):
    facts = date_facts.section(TODAY, question)
    lines = [line for line in facts.splitlines() if weekday in line]
    assert len(lines) == 1, facts
    assert persian in lines[0] and "the question names no year: 1405" in lines[0]
    assert date_tool.wanted(question)  # the calculator is offered as well


@pytest.mark.parametrize("question", ["1 Dey 1405 is which weekday?", "Which weekday is 1405/10/01?"])
def test_a_day_with_its_year_keeps_one_line(question):
    facts = date_facts.section(TODAY, question)
    assert sum("calendar conversion: 1 Dey 1405" in line for line in facts.splitlines()) == 1, facts


@pytest.mark.parametrize("question", [
    "We meet on 15 Bahman.",                          # no question for a weekday: no line, as before
    "Which weekday is 24 December?",                  # a Gregorian day: the CALENDAR has it, no conversion
    "Ich habe 5 mehr Tage Urlaub, welcher Wochentag ist heute?",  # "5 mehr" is German, not a day of Mehr
])
def test_other_questions_get_no_solar_line(question):
    assert "calendar conversion" not in date_facts.section(TODAY, question)


def test_the_persian_list_of_days_has_it_too():
    part = weekday_calendar.prompt_part(TODAY, FA_DEY_WHICH_DAY)
    assert f"{FA_TUESDAY} 1 \u062f\u06cc 1405" in part
