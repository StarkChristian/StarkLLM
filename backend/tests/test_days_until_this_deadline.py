""""How many days until this deadline?" with the date of today in the question and the deadline only in the letter.

Mac smoke test of 2.9.0-beta.1 (22 Dec 2026, qwen2.5:1.5b): the DATE FACTS held only "22 December 2026 through the last
day of December 2026: 10 days counting both", and the answer was 10 days instead of 24 (deadline 15.01.2027).
"""
from datetime import date

from app.services import date_facts, date_tool

TODAY = date(2026, 12, 22)
LETTER = ("Stadtwerke Musterstadt, 10.12.2026\nRechnung Nr. 4711\nBitte zahlen Sie den Betrag von 49,18 EUR "
          "bis zum 15.01.2027.\n")


def counts(facts):
    return [line for line in facts.splitlines() if line.startswith(date_tool.BETWEEN)]


def test_days_until_the_deadline_of_the_letter():
    facts = date_facts.section(TODAY, "Wie viele Tage sind es heute (22.12.2026) noch bis zu dieser Frist?", LETTER)
    lines = counts(facts)
    assert len(lines) == 1 and ": 24 days" in lines[0]
    assert ": 10 days" not in facts  # the month end of today is gone beside the count


def test_without_a_stated_today():
    lines = counts(date_facts.section(TODAY, "How many days are left until this deadline?", LETTER))
    assert len(lines) == 1 and ": 24 days" in lines[0]


def test_a_date_of_its_own_keeps_its_one_count():
    lines = counts(date_facts.section(TODAY, "Wie viele Tage sind es noch bis zum 15.01.2027?", LETTER))
    assert len(lines) == 1 and ": 24 days" in lines[0]


def test_no_count_question_no_line():
    assert counts(date_facts.section(TODAY, "Was steht in diesem Brief?", LETTER)) == []


def test_a_letter_with_no_later_date_gets_no_line():
    old = "Stadtwerke Musterstadt, 10.12.2026\nBitte zahlen Sie bis zum 18.12.2026.\n"
    assert counts(date_facts.section(TODAY, "How many days until this deadline?", old)) == []
