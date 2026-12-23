"""The DATE FACTS of plain chat (no documents) for the Persian date questions of the Topol test of 2.9.0-beta.1
(23 Dec 2026, gemma3:4b, knowledge base off). Five of twenty were answered with a wrong sum:

* q02, q04 (the days between two Solar Hijri dates): the facts had the right count (54, 29), but the SOLAR HIJRI DATES
  wrote "in 102 days" and "in 88 days" (from today) beside the two dates, and the answers were 102 and 88;
* q06, q09 (a reply "within N days", the day of the letter not counted): both ways of counting were given; q09 also got
  "+ 28 months" (the Arabic word for month read inside the Persian month Shahrivar);
* q11 (15 working days, "only Fridays are off"): the weekend of the question was never read, only the one of the
  language (the same here, so the day was right; with Thursday and Friday off it was not).

Also: "27" at the end of a weekday row of a month table and the month name of the next table were read as a date.
"""
from datetime import date

import pytest

from app.services import answer_facts, date_facts, date_tool, weekday_calendar

TODAY = date(2026, 12, 23)
ANSWER_LINE = "\n\u0641\u0642\u0637 \u06cc\u06a9 \u062e\u0637 \u0622\u062e\u0631 \u0628\u0646\u0648\u06cc\u0633 \u0628\u0647 \u0627\u06cc\u0646 \u0634\u06a9\u0644: ANSWER: <\u067e\u0627\u0633\u062e>"
Q02 = "\u0627\u0632 \u06f2\u06f0 \u0628\u0647\u0645\u0646 \u06f1\u06f4\u06f0\u06f5 \u062a\u0627 \u06f1\u06f5 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u06f1\u06f4\u06f0\u06f6 \u0686\u0646\u062f \u0631\u0648\u0632 \u0641\u0627\u0635\u0644\u0647 \u0627\u0633\u062a\u061f (\u0631\u0648\u0632 \u0627\u0648\u0644 \u0631\u0627 \u062d\u0633\u0627\u0628 \u0646\u06a9\u0646\u060c \u0631\u0648\u0632 \u0622\u062e\u0631 \u0631\u0627 \u062d\u0633\u0627\u0628 \u06a9\u0646) (\u0639\u062f\u062f \u0635\u062d\u06cc\u062d)" + ANSWER_LINE
Q04 = "\u0627\u0632 \u06f1 \u0627\u0633\u0641\u0646\u062f \u06f1\u06f4\u06f0\u06f5 \u062a\u0627 \u06f1 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u06f1\u06f4\u06f0\u06f6 \u0686\u0646\u062f \u0631\u0648\u0632 \u0641\u0627\u0635\u0644\u0647 \u0627\u0633\u062a\u061f (\u0631\u0648\u0632 \u0627\u0648\u0644 \u0631\u0627 \u062d\u0633\u0627\u0628 \u0646\u06a9\u0646\u060c \u0631\u0648\u0632 \u0622\u062e\u0631 \u0631\u0627 \u062d\u0633\u0627\u0628 \u06a9\u0646) (\u0639\u062f\u062f \u0635\u062d\u06cc\u062d)" + ANSWER_LINE
Q06 = "\u0646\u0627\u0645\u0647\u200c\u0627\u06cc \u0628\u0647 \u062a\u0627\u0631\u06cc\u062e \u06f2\u06f5 \u0627\u0633\u0641\u0646\u062f \u06f1\u06f4\u06f0\u06f5 \u0645\u06cc\u200c\u06af\u0648\u06cc\u062f \u0628\u0627\u06cc\u062f \u0638\u0631\u0641 \u06f1\u06f0 \u0631\u0648\u0632 \u067e\u0627\u0633\u062e \u0628\u062f\u0647\u0645. \u0622\u062e\u0631\u06cc\u0646 \u0631\u0648\u0632 \u0645\u0647\u0644\u062a \u0686\u0647 \u062a\u0627\u0631\u06cc\u062e\u06cc \u0627\u0633\u062a\u061f (\u0631\u0648\u0632 \u0646\u0627\u0645\u0647 \u0631\u0627 \u062d\u0633\u0627\u0628 \u0646\u06a9\u0646) (\u062a\u0627\u0631\u06cc\u062e \u0634\u0645\u0633\u06cc \u0628\u0647 \u0634\u06a9\u0644 YYYY/MM/DD \u0628\u0627 \u0627\u0631\u0642\u0627\u0645 \u0644\u0627\u062a\u06cc\u0646)" + ANSWER_LINE
Q09 = "\u0646\u0627\u0645\u0647\u200c\u0627\u06cc \u0628\u0647 \u062a\u0627\u0631\u06cc\u062e \u06f2\u06f8 \u0634\u0647\u0631\u06cc\u0648\u0631 \u06f1\u06f4\u06f0\u06f5 \u0645\u06cc\u200c\u06af\u0648\u06cc\u062f \u0628\u0627\u06cc\u062f \u0638\u0631\u0641 \u06f5 \u0631\u0648\u0632 \u067e\u0627\u0633\u062e \u0628\u062f\u0647\u0645. \u0622\u062e\u0631\u06cc\u0646 \u0631\u0648\u0632 \u0645\u0647\u0644\u062a \u0686\u0647 \u062a\u0627\u0631\u06cc\u062e\u06cc \u0627\u0633\u062a\u061f (\u0631\u0648\u0632 \u0646\u0627\u0645\u0647 \u0631\u0627 \u062d\u0633\u0627\u0628 \u0646\u06a9\u0646) (\u062a\u0627\u0631\u06cc\u062e \u0634\u0645\u0633\u06cc \u0628\u0647 \u0634\u06a9\u0644 YYYY/MM/DD \u0628\u0627 \u0627\u0631\u0642\u0627\u0645 \u0644\u0627\u062a\u06cc\u0646)" + ANSWER_LINE
Q11 = "\u06f2\u06f7 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0631\u0648\u0632 \u062c\u0645\u0639\u0647 \u0627\u0633\u062a. \u0645\u0647\u0644\u062a \u0645\u0646 \u06f1\u06f5 \u0631\u0648\u0632 \u06a9\u0627\u0631\u06cc \u067e\u0633 \u0627\u0632 \u0627\u06cc\u0646 \u062a\u0627\u0631\u06cc\u062e \u0627\u0633\u062a. \u0641\u0642\u0637 \u062c\u0645\u0639\u0647\u200c\u0647\u0627 \u062a\u0639\u0637\u06cc\u0644 \u0627\u0633\u062a \u0648 \u062a\u0639\u0637\u06cc\u0644\u0627\u062a \u0631\u0633\u0645\u06cc \u0631\u0627 \u062f\u0631 \u0646\u0638\u0631 \u0646\u06af\u06cc\u0631. \u0622\u062e\u0631\u06cc\u0646 \u0631\u0648\u0632 \u0645\u0647\u0644\u062a \u0686\u0647 \u062a\u0627\u0631\u06cc\u062e\u06cc \u0627\u0633\u062a\u061f (\u062a\u0627\u0631\u06cc\u062e \u0634\u0645\u0633\u06cc \u0628\u0647 \u0634\u06a9\u0644 YYYY/MM/DD \u0628\u0627 \u0627\u0631\u0642\u0627\u0645 \u0644\u0627\u062a\u06cc\u0646)" + ANSWER_LINE
Q11_THU_FRI = "\u06f2\u06f7 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0631\u0648\u0632 \u062c\u0645\u0639\u0647 \u0627\u0633\u062a. \u0645\u0647\u0644\u062a \u0645\u0646 \u06f1\u06f5 \u0631\u0648\u0632 \u06a9\u0627\u0631\u06cc \u067e\u0633 \u0627\u0632 \u0627\u06cc\u0646 \u062a\u0627\u0631\u06cc\u062e \u0627\u0633\u062a. \u067e\u0646\u062c\u0634\u0646\u0628\u0647\u200c\u0647\u0627 \u0648 \u062c\u0645\u0639\u0647\u200c\u0647\u0627 \u062a\u0639\u0637\u06cc\u0644 \u0627\u0633\u062a \u0648 \u062a\u0639\u0637\u06cc\u0644\u0627\u062a \u0631\u0633\u0645\u06cc \u0631\u0627 \u062f\u0631 \u0646\u0638\u0631 \u0646\u06af\u06cc\u0631. \u0622\u062e\u0631\u06cc\u0646 \u0631\u0648\u0632 \u0645\u0647\u0644\u062a \u0686\u0647 \u062a\u0627\u0631\u06cc\u062e\u06cc \u0627\u0633\u062a\u061f"
AR_30_DAYS = "\u064a\u062c\u0628 \u0627\u0644\u0631\u062f \u062e\u0644\u0627\u0644 \u0663\u0660 \u064a\u0648\u0645\u0627 \u0645\u0646 \u062a\u0627\u0631\u064a\u062e \u0661\u0668/\u0661\u0662/\u0662\u0660\u0662\u0666\u060c \u0648\u0645\u062f\u0629 \u0627\u0644\u0639\u0642\u062f \u0661\u0662 \u0634\u0647\u0631\u064b\u0627\u060c \u0648\u0627\u0644\u0625\u0634\u0639\u0627\u0631 \u0642\u0628\u0644 \u0634\u0647\u0631\u064a\u0646"


def _prompt(question: str) -> str:
    return weekday_calendar.prompt_part(TODAY, question, "", "", "", "")


def _solar_lines(question: str) -> str:
    part = _prompt(question)
    return part[part.index("SOLAR HIJRI DATES"):]


@pytest.mark.parametrize("question, days, from_today", [(Q02, 54, 102), (Q04, 29, 88)])
def test_the_days_between_two_solar_dates_stand_alone(question, days, from_today):
    facts = date_facts.section(TODAY, question)
    assert f": {days} days, the first day not counted and the last day counted, as the question asks" in facts
    solar = _solar_lines(question)
    assert f"in {from_today} days" not in solar and " days ago" not in solar and "in " not in solar.split("\n", 2)[2], solar
    assert answer_facts.reminder(_prompt(question), question, "", TODAY) == []


def test_a_date_alone_keeps_its_days_from_today():
    assert ", in 83 days" in _solar_lines(Q06)  # 25 Esfand 1405: no count between two dates asked


@pytest.mark.parametrize("question", [
    "How many days are there from 20 February 2027 until 4 April 2027?",
    "Wie viele Tage sind es vom 20.02.2027 bis 04.04.2027?",
])
def test_no_count_from_today_for_a_question_between_two_dates(question):
    assert answer_facts.days_until(question, "", TODAY, "gregorian") == ""
    assert "Days from today" in answer_facts.days_until("How many days until 4 April 2027?", "", TODAY, "gregorian")


@pytest.mark.parametrize("question, last, other", [
    (Q06, "day 10 is 6 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 1406 (= Friday, 26 March 2027)", "Thursday, 25 March 2027"),
    (Q09, "day 5 is 2 \u0645\u0647\u0631 1405 (= Thursday, 24 September 2026)", "Wednesday, 23 September 2026"),
])
def test_a_deadline_with_the_day_of_the_letter_not_counted_gets_that_one_day(question, last, other):
    facts = date_facts.section(TODAY, question)
    assert f"the day itself not counted, as the question asks: {last}" in facts, facts
    assert other not in facts and "counting the day itself as day 1" not in facts
    assert other not in _solar_lines(question)


def test_the_persian_month_shahrivar_is_no_period_of_months():
    assert date_facts.periods(Q09) == [(5, "days")]
    assert "months" not in date_facts.section(TODAY, Q09)


def test_arabic_periods_are_still_read():
    assert date_facts.periods(AR_30_DAYS) == [(30, "days"), (12, "months"), (2, "months")]


@pytest.mark.parametrize("question, weekend, last", [
    (Q11, (4,), "14 Dey 1405 (Solar Hijri 1405-10-14"),
    (Q11_THU_FRI, (3, 4), "16 Dey 1405 (Solar Hijri 1405-10-16"),
])
def test_working_days_with_the_weekend_the_question_names(question, weekend, last):
    assert date_tool.asked_weekend(question) == weekend
    facts = date_facts.section(TODAY, question)
    assert f"the last day is {last}" in facts and "as the question says" in facts, facts
    got = date_tool.run({"operation": "deadline", "date": "1405-09-27", "days": 15, "working_days": True}, TODAY, "fa", question)
    assert f"the last day is {last}" in got


@pytest.mark.parametrize("question, weekend", [
    ("Letter of 18 December 2026: reply within 10 working days. Only Sundays are off.", (6,)),
    ("Brief vom 18.12.2026, Frist 10 Arbeitstage. Bei uns sind Freitag und Samstag frei.", (4, 5)),
    ("Lettre du 18/12/2026 : 10 jours ouvrables. Le dimanche est ferm\u00e9.", (6,)),
    ("Brief vom 18.12.2026, Frist 10 Arbeitstage.", None),
    ("27 \u0622\u0630\u0631 1405 \u0631\u0648\u0632 \u062c\u0645\u0639\u0647 \u0627\u0633\u062a. \u0645\u0647\u0644\u062a \u06f1\u06f5 \u0631\u0648\u0632 \u06a9\u0627\u0631\u06cc.", None),
])
def test_the_weekend_a_question_names_in_other_languages(question, weekend):
    assert date_tool.asked_weekend(question) == weekend


def test_sunday_off_moves_the_last_working_day():
    line = date_tool.fact_lines(TODAY, "Letter of 18 December 2026: reply within 10 working days. Only Sundays are off.")[0]
    assert "the last day is Wednesday, 30 December 2026" in line and "Sunday is off, as the question says" in line


@pytest.mark.parametrize("question, counted", [
    (Q06, False), (Q09, False), (Q02, False),
    ("Reply within 10 days of the letter of 18 December 2026; do not count the day of the letter.", False),
    ("Reply within 10 days of the letter of 18 December 2026.", None),
    ("From 1 March 2027 to 3 March 2027: the last day counted, the day of the letter not counted.", False),
    ("From 1 March 2027 to 3 March 2027: do not count the last day.", None),
])
def test_start_counted(question, counted):
    assert date_tool.start_counted(question) is counted


def test_no_date_is_read_across_two_month_tables():
    facts = date_facts.section(TODAY, Q02)
    assert date(2027, 2, 16) not in date_facts.dates_in(facts)  # "..., 27" + "<Bahman> 1405 (30 days ..."
    calendar = weekday_calendar.calendar_section(TODAY, "Was ist am 15. Januar 2027?")
    assert set(date_facts.dates_in(calendar)) <= {TODAY}, calendar
