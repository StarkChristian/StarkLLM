"""The CALENDAR the program gives the model (services/weekday_calendar.py): MSI test 11 Dec 2026, qwen3.8 counted the
weekdays of a deadline itself and got them wrong. Every letter text here is invented."""
from datetime import date

from app.services import weekday_calendar as w

TODAY = date(2026, 12, 11)  # a Friday


def test_the_weekdays_the_model_got_wrong():
    text = w.calendar_section(TODAY, "Aufgabe zur Post am 23.11.2026. Der Bescheid gilt am vierten Tag als bekannt gegeben.")
    assert "today is Friday, 2026-12-11" in text
    november, december = text.split("December 2026:")
    assert "Monday: 2, 9, 16, 23, 30" in november  # 23.11.2026 is a Monday
    assert "Friday: 6, 13, 20, 27" in november
    assert "Monday: 7, 14, 21, 28" in december  # 28.12.2026, one month after 28.11., is a Monday


def test_the_month_after_a_date_is_shown_for_a_period_of_one_month():
    text = w.calendar_section(TODAY, "Einspruch innerhalb eines Monats nach dem 30.12.2026")
    assert "December 2026:" in text and "January 2027:" in text
    assert "Saturday: 2, 9, 16, 23, 30" in text.split("January 2027:")[1]


def test_no_date_no_block():
    assert w.calendar_section(TODAY, "Wie hoch ist meine Miete?", None, "") == ""


def test_far_dates_are_history():
    assert w.calendar_section(TODAY, "geboren am 01.02.1980, Vertrag vom 3. März 2019") == ""


def test_written_dates_in_other_forms():
    assert sorted(w.dates_in("due on December 15, 2026 or 2026-12-20")) == [date(2026, 12, 15), date(2026, 12, 20)]


def test_at_most_four_months_nearest_today():
    text = w.calendar_section(TODAY, "01.06.2026, 01.09.2026, 01.12.2026, 01.03.2027, 01.06.2027")
    assert text.count(":\n  Monday") == w.MAX_MONTHS
    assert "December 2026:" in text


def test_the_chat_prompt_carries_the_rule_and_the_calendar():
    import inspect
    import re
    from app.api import chat
    source = inspect.getsource(chat)
    # the question and the passages, then keyword arguments if any (#634: workspace= for the whole payslips)
    assert re.search(r"weekday_calendar\.prompt_part\(ct\._today, ct\._tool_question or req\.message, ct\._tool_question and req\.message, ct\.ws_context, ct\.kb_context[,)]", source)
    assert "{ct.calendar_rule}" in source


def test_the_prompt_part_is_the_rule_and_the_calendar_or_nothing():
    assert w.prompt_part(TODAY, "Frist bis 28.12.2026").startswith(w.RULE + "CALENDAR")
    assert w.prompt_part(TODAY, "keine Daten") == ""
