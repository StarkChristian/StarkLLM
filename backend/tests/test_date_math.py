"""Dates are counted by the program (date_math.py) and handed to the model (date_tool.py): the facts a test laptop got
wrong on 21 Dec 2026 (Solar Hijri dates a day off, Esfand's length, working days, "Monday + 10 days")."""
from datetime import date

import pytest

from app.services import date_facts, date_math, date_tool

TODAY = date(2026, 12, 22)


# ---------------------------------------------------------------- the calendar

@pytest.mark.parametrize("solar, gregorian", [
    ((1405, 1, 1), date(2026, 3, 21)),
    ((1405, 9, 27), date(2026, 12, 18)),
    ((1405, 12, 29), date(2027, 3, 20)),
    ((1403, 12, 30), date(2025, 3, 20)),
    ((1404, 1, 1), date(2025, 3, 21)),
])
def test_solar_hijri_both_ways(solar, gregorian):
    assert date_math.from_solar(*solar) == gregorian
    assert date_math.to_solar(gregorian) == solar


def test_leap_years_and_esfand():
    assert [y for y in range(1399, 1410) if date_math.is_leap(y, date_math.SOLAR)] == [1399, 1403, 1408]
    assert date_math.month_length(1403, 12, date_math.SOLAR) == 30
    assert date_math.month_length(1408, 12, date_math.SOLAR) == 30
    assert date_math.month_length(1405, 12, date_math.SOLAR) == 29
    assert date_math.month_length(1405, 6, date_math.SOLAR) == 31 and date_math.month_length(1405, 7, date_math.SOLAR) == 30
    assert date_math.month_length(2028, 2) == 29 and date_math.month_length(2027, 2) == 28
    with pytest.raises(ValueError):
        date_math.from_solar(1405, 12, 30)
    with pytest.raises(ValueError):
        date_math.month_length(1405, 13, date_math.SOLAR)


def test_iso_in_both_calendars():
    assert date_math.parse_iso("2026-12-18") == (date(2026, 12, 18), date_math.GREGORIAN)
    assert date_math.parse_iso("1405-09-27") == (date(2026, 12, 18), date_math.SOLAR)
    assert date_math.parse_iso("1405/9/27") == (date(2026, 12, 18), date_math.SOLAR)
    assert date_math.parse_iso("1405-12-30") is None and date_math.parse_iso("2027-02-29") is None
    assert date_math.parse_iso("tomorrow") is None
    assert date_math.iso(date(2026, 12, 18), date_math.SOLAR) == "1405-09-27"
    assert date_math.iso(date(2026, 12, 18)) == "2026-12-18"


# ---------------------------------------------------------------- days

def test_days():
    monday = date(2026, 12, 21)
    assert date_math.weekday(monday) == 0
    assert date_math.weekday(date_math.add_days(monday, 10)) == 3  # Monday + 10 days = Thursday
    assert date_math.add_days(date(2026, 12, 18), -18) == date(2026, 11, 30)
    assert date_math.days_between(date(2026, 12, 18), date(2027, 3, 20)) == 92
    assert date_math.days_between(date(2027, 3, 20), date(2026, 12, 18)) == -92
    assert date_math.days_between(monday, monday) == 0
    with pytest.raises(ValueError):
        date_math.add_days(monday, 10 ** 9)


def test_months_end_on_a_day_that_exists():
    assert date_math.add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert date_math.add_months(date(2027, 3, 31), -1) == date(2027, 2, 28)
    assert date_math.add_months(date(2026, 11, 30), 2) == date(2027, 1, 30)
    # 31 Shahrivar 1405 + 1 month = 30 Mehr; 30 Bahman 1405 + 1 month = 29 Esfand
    assert date_math.to_solar(date_math.add_months(date_math.from_solar(1405, 6, 31), 1, date_math.SOLAR)) == (1405, 7, 30)
    assert date_math.to_solar(date_math.add_months(date_math.from_solar(1405, 11, 30), 1, date_math.SOLAR)) == (1405, 12, 29)
    assert date_math.to_solar(date_math.add_months(date_math.from_solar(1405, 12, 29), 1, date_math.SOLAR)) == (1406, 1, 29)


# ---------------------------------------------------------------- working days

@pytest.mark.parametrize("locale, off", [("fa", (4,)), ("ar", (4, 5)), ("ar-EG", (4, 5)), ("de", (5, 6)), ("en", (5, 6)),
                                         ("tr", (5, 6)), ("ja", (5, 6)), ("zh", (5, 6)), (None, (5, 6)), ("FA", (4,))])
def test_weekend_of_a_language(locale, off):
    assert date_math.weekend(locale) == off


@pytest.mark.parametrize("locale, days, end", [
    # from Friday, 18 December 2026
    ("de", 1, date(2026, 12, 21)),   # Monday
    ("de", 5, date(2026, 12, 25)),
    ("de", 10, date(2027, 1, 1)),    # public holidays are not counted
    ("fa", 1, date(2026, 12, 19)),   # Saturday is a working day in Iran
    ("fa", 6, date(2026, 12, 24)),   # Thursday
    ("fa", 7, date(2026, 12, 26)),   # Friday the 25th is off
    ("fa", 10, date(2026, 12, 29)),
    ("ar", 1, date(2026, 12, 20)),   # Sunday
    ("ar", 5, date(2026, 12, 24)),
    ("ar", 6, date(2026, 12, 27)),
    ("ar", 10, date(2026, 12, 31)),
    ("en", 0, date(2026, 12, 18)),
    ("en", -1, date(2026, 12, 17)),
    ("en", -5, date(2026, 12, 11)),
])
def test_working_days(locale, days, end):
    start = date(2026, 12, 18)
    assert date_math.add_working_days(start, days, locale) == end
    assert date_math.working_days_between(start, end, locale) == days


def test_working_days_between_matches_counting_day_by_day():
    start = date(2026, 12, 1)
    for locale in ("fa", "ar", "de"):
        for n in range(0, 40):
            end = date_math.add_days(start, n)
            slow = sum(date_math.is_working_day(date_math.add_days(start, i), locale) for i in range(1, n + 1))
            assert date_math.working_days_between(start, end, locale) == slow


def test_deadline_within_days_of_receipt():
    r = date_math.deadline(date(2026, 12, 18), 30)  # received on a Friday
    assert r.last_day == date(2027, 1, 17) and r.counting_first == date(2027, 1, 16)
    assert r.on_weekend and r.next_working == date(2027, 1, 18)       # a Sunday; Monday is the next working day
    fa = date_math.deadline(date(2026, 12, 18), 30, "fa")
    assert fa.last_day == date(2027, 1, 17) and not fa.on_weekend and fa.next_working == fa.last_day
    w = date_math.deadline(date(2026, 12, 21), 10, "de", working=True)  # received on a Monday
    assert w.last_day == date(2027, 1, 4) and w.counting_first == date(2027, 1, 1) and w.working


# ---------------------------------------------------------------- the tool

def test_tool_adds_days_and_names_both_calendars():
    out = date_tool.run({"operation": "add_days", "date": "1405-09-27", "days": 10}, TODAY, "fa")
    assert "27 Azar 1405" in out and "Friday, 18 December 2026 (2026-12-18)" in out
    assert "7 Dey 1405 (Solar Hijri 1405-10-07" in out and "Monday, 28 December 2026 (2026-12-28)" in out
    # as Persian writes it: the weekday, the day and the year in Persian digits, the month by its name
    assert "\u062f\u0648\u0634\u0646\u0628\u0647 \u06f7 \u062f\u06cc \u06f1\u06f4\u06f0\u06f5" in out


def test_tool_working_days_say_that_holidays_are_not_counted():
    for code, end, off in (("fa", "2026-12-29", "Friday is off"), ("ar", "2026-12-31", "Friday and Saturday are off"),
                           ("de", "2027-01-01", "Saturday and Sunday are off")):
        out = date_tool.run({"operation": "add_days", "date": "2026-12-18", "days": 10, "working_days": True}, TODAY, code)
        assert end in out and off in out and "public holidays not counted" in out
    out = date_tool.run({"operation": "deadline", "date": "2026-12-18", "days": 30}, TODAY, "en")
    assert "the last day is Sunday, 17 January 2027 (2027-01-17)" in out and "public holidays not counted" in out
    assert "next working day is Monday, 18 January 2027" in out


def test_tool_other_sums():
    run = lambda **a: date_tool.run(a, TODAY, "de")
    assert "92 days" in run(operation="days_between", date="2026-12-18", date2="2027-03-20")
    assert "Monday (Montag) + 10 days = Thursday (Donnerstag)" in run(operation="add_days", date="Monday", days=10)
    assert "Esfand" in run(operation="month_length", date="1403-12") and "has 30 days" in run(operation="month_length", date="1403-12")
    assert "has 29 days" in run(operation="month_length", date="Esfand 1405")
    assert "February 2028 has 29 days" in run(operation="month_length", date="2028-02")
    assert "29 Esfand 1405" in run(operation="date_info", date="2027-03-20")
    assert "Saturday, 20 March 2027 (2027-03-20)" in run(operation="date_info", date="1405-12-29")
    assert "Friday, 1 January 2027" in run(operation="add_days", date="today", days="10")  # a number as text
    assert "Tuesday, 22 December 2026" in run(operation="date_info", date="")


@pytest.mark.parametrize("arguments, word", [
    ({"operation": "add_days", "date": "1405-12-30", "days": 3}, "does not exist"),
    ({"operation": "add_days", "date": "soon", "days": 3}, "could not be read"),
    ({"operation": "days_between", "date": "2026-12-18"}, "to Tuesday, 22 December 2026 (2026-12-22): 4 days"),  # to today
    ({"operation": "days_between", "date": "2026-12-18", "date2": "then"}, "second date"),
    ({"operation": "deadline", "date": "Monday", "days": 3, "working_days": True}, "full date"),
    ({"operation": "month_length", "date": "?"}, "No month"),
    ({"operation": "add_days", "date": "2026-12-18", "days": 10 ** 7}, "cannot be counted"),
    ("no arguments", "2026"),
])
def test_tool_never_fails_on_what_a_model_writes(arguments, word):
    assert word in date_tool.run(arguments, TODAY)


@pytest.mark.parametrize("text, days", [
    ("What day is it 10 days after a Monday?", [0]),
    ("Montag plus 10 Tage", [0]),
    ("le jeudi et le dimanche", [3, 6]),
    ("\u062f\u0648\u0634\u0646\u0628\u0647", [0]),                      # Persian
    ("\u0627\u0644\u062c\u0645\u0639\u0629", [4]),                      # Arabic
    ("\u6708\u66dc\u65e5\u304b\u3089", [0]), ("\u5468\u4e09", [2]), ("\u661f\u671f\u65e5", [6]),
    ("What is the capital of France?", []),
])
def test_weekdays_of_a_text(text, days):
    assert date_tool.weekdays_in(text) == days


@pytest.mark.parametrize("text, found", [
    ("within 10 working days", [10]), ("ten business days", [10]), ("Frist: zehn Arbeitstage", [10]),
    ("5 jours ouvrables", [5]), ("15 d\u00edas h\u00e1biles", [15]), ("7 giorni lavorativi", [7]),
    ("10 i\u015f g\u00fcn\u00fc i\u00e7inde", [10]), ("10\u4e2a\u5de5\u4f5c\u65e5\u5185", [10]), ("5\u55b6\u696d\u65e5\u4ee5\u5185", [5]),
    ("\u06f1\u06f0 \u0631\u0648\u0632 \u06a9\u0627\u0631\u06cc", [10]), ("10 \u0623\u064a\u0627\u0645 \u0639\u0645\u0644", [10]),
    ("within 10 days", []), ("I work 10 days a month", []),
])
def test_working_periods_in_ten_languages(text, found):
    assert date_tool.working_periods(text) == found


# ---------------------------------------------------------------- the DATE FACTS every model gets

def test_facts_for_a_weekday_plus_days_in_six_languages():
    for q, local in (("What day of the week is Monday + 10 days?", "Thursday"), ("Welcher Wochentag ist Montag plus 10 Tage?", "Donnerstag"),
                     ("Quel jour est lundi plus 10 jours ?", "jeudi"), ("\u00bfQu\u00e9 d\u00eda es lunes m\u00e1s 10 d\u00edas?", "jueves"),
                     ("Che giorno \u00e8 luned\u00ec pi\u00f9 10 giorni?", "gioved\u00ec"), ("Pazartesi art\u0131 10 g\u00fcn hangi g\u00fcn?", "Per\u015fembe")):
        facts = date_facts.section(TODAY, q)
        assert "+ 10 days = Thursday" in facts and local in facts, q
        # counted from the weekday of the question, not from today (a Tuesday): no second, other result
        assert "Friday, 1 January 2027" not in facts, q


def test_facts_for_working_days_and_the_days_between_two_dates():
    facts = date_facts.section(TODAY, "I got the letter on 18 December 2026 and have 10 working days to answer. Until when?")
    assert "within 10 working days of Friday, 18 December 2026" in facts and "Friday, 1 January 2027 (2027-01-01)" in facts
    assert "public holidays not counted" in facts
    fa = date_facts.section(TODAY, "\u0646\u0627\u0645\u0647 \u0631\u0627 \u06f2\u06f7 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u06af\u0631\u0641\u062a\u0645 \u0648 "
                                   "\u06f1\u06f0 \u0631\u0648\u0632 \u06a9\u0627\u0631\u06cc \u0645\u0647\u0644\u062a \u062f\u0627\u0631\u0645")
    assert "8 Dey 1405" in fa and "Friday is off" in fa and "\u06f8 \u062f\u06cc \u06f1\u06f4\u06f0\u06f5" in fa
    between = date_facts.section(TODAY, "How many days are there from 18 December 2026 to 20 March 2027?")
    assert "to Saturday, 20 March 2027 (2027-03-20): 92 days" in between


def test_facts_for_the_length_of_esfand():
    q = "\u0627\u0633\u0641\u0646\u062f \u06f1\u06f4\u06f0\u06f3 \u0686\u0646\u062f \u0631\u0648\u0632 \u0627\u0633\u062a\u061f"  # "How many days has Esfand 1403?"
    assert "1403 has 30 days" in date_facts.section(TODAY, q)
    assert "1405 has 29 days" in date_facts.section(TODAY, "How many days does Esfand 1405 have?")
    assert date_tool.months_in("27 Esfand 1405") == []  # a whole date is no question about its month


def test_nothing_for_a_question_without_dates():
    for q in ("Hello, how are you?", "What is the capital of France?", "Summarise my lease."):
        assert date_facts.section(TODAY, q) == "" and not date_tool.wanted(q)


def test_letters_count_months_with_the_same_code():
    from app.services import dates_service
    assert dates_service.plus_period(date(2027, 1, 31), 1, "months") == date(2027, 2, 28)
    assert dates_service.minus_period(date(2027, 3, 31), 1, "months") == date(2027, 2, 28)
    assert dates_service.plus_period(date(2026, 12, 18), 2, "weeks") == date(2027, 1, 1)


# ---------------------------------------------------------------- working days a letter names

@pytest.mark.parametrize("text, found", [
    ("\u062f\u0647 \u0631\u0648\u0632 \u06a9\u0627\u0631\u06cc", [10]),                      # Persian "ten working days"
    ("\u067e\u0627\u0646\u0632\u062f\u0647 \u0631\u0648\u0632 \u06a9\u0627\u0631\u06cc", [15]),
    ("\u0661\u0665 \u064a\u0648\u0645 \u0639\u0645\u0644", [15]),                            # Arabic digits
    ("\u062e\u0645\u0633\u0629 \u0623\u064a\u0627\u0645 \u0639\u0645\u0644", [5]),          # Arabic "five working days"
    ("\u0639\u0634\u0631\u0629 \u0623\u064a\u0627\u0645 \u0639\u0645\u0644", [10]),
    ("15 dias \u00fateis", [15]), ("quinze d\u00edas h\u00e1biles", [15]),
    ("\u5341\u4e2a\u5de5\u4f5c\u65e5", [10]),
])
def test_working_periods_with_number_words(text, found):
    assert date_tool.working_periods(text) == found


def _letter(body, name="carta.txt"):
    return f"[Document: {name} (Chunk 1)]\n{body}\n"


def test_a_letter_counts_working_days_from_the_day_it_names():
    # Portuguese: "you have 15 working days from 01/12/2026"
    letter = _letter("Lisboa, 26/11/2026\n\nExmo. Senhor,\ntem 15 dias \u00fateis a partir de 01/12/2026 para responder.")
    facts = date_facts.section(TODAY, "Until when do I have to answer the letter?", letter)
    assert "carta.txt: 15 working days counted from the day the letter names" in facts
    assert "within 15 working days of Tuesday, 1 December 2026 (2026-12-01)" in facts
    assert "the last day is Tuesday, 22 December 2026 (2026-12-22)" in facts
    assert "Saturday and Sunday are off; public holidays not counted" in facts
    assert "Thursday, 26 November 2026" not in facts.split("carta.txt:")[1]  # not from the date of the letter


def test_a_letter_without_such_a_day_counts_from_its_own_date():
    letter = _letter("Rheinstadt, 01.12.2026\n\nSehr geehrter Herr Beispiel,\nbitte antworten Sie innerhalb von zehn Arbeitstagen.", "amt.txt")
    facts = date_facts.section(TODAY, "Bis wann muss ich antworten?", letter)
    assert "amt.txt: 10 working days counted from the date of the letter" in facts
    assert "the last day is Tuesday, 15 December 2026 (2026-12-15) (Dienstag)" in facts and "public holidays not counted" in facts
    # no date in the letter: nothing is counted, and not from today
    bare = date_facts.section(TODAY, "Bis wann muss ich antworten?", _letter("Bitte antworten Sie innerhalb von zehn Arbeitstagen."))
    assert "working days" not in bare


def test_a_persian_letter_has_the_persian_weekend_also_for_an_english_question():
    # "you have ten working days from 1405/09/10 to object" (10 Azar 1405 = Tuesday, 1 December 2026)
    letter = _letter("\u0634\u0645\u0627 \u062f\u0647 \u0631\u0648\u0632 \u06a9\u0627\u0631\u06cc \u0627\u0632 \u062a\u0627\u0631\u06cc\u062e \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f1\u06f0 "
                     "\u0628\u0631\u0627\u06cc \u0627\u0639\u062a\u0631\u0627\u0636 \u0641\u0631\u0635\u062a \u062f\u0627\u0631\u06cc\u062f \u0648 \u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u0631\u0633\u0645\u06cc \u0627\u0633\u062a.", "nameh.txt")
    facts = date_facts.section(TODAY, "Until when can I object?", letter)
    assert "within 10 working days of Tuesday, 1 December 2026" in facts
    assert "the last day is Sunday, 13 December 2026 (2026-12-13)" in facts and "Friday is off; public holidays not counted" in facts


def test_an_old_letter_and_a_question_without_letters_get_no_letter_line():
    old = _letter("Rheinstadt, 01.12.2022\n\nBitte antworten Sie innerhalb von zehn Arbeitstagen.")
    assert date_tool.letter_lines(TODAY, old, "Bis wann?") == []
    assert date_tool.letter_lines(TODAY, "", "Bis wann?") == []
    assert date_tool.letter_lines(TODAY, _letter("Rheinstadt, 01.12.2026\n\nZahlbar innerhalb von 14 Tagen."), "Bis wann?") == []
