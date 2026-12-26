"""The days until a date counted from today, days written without a year, and the Solar Hijri calendar against a table.

Test PC, 22 Dec 2026 (the real app, German and Persian, 20 questions each): a count of days came out one too many and a
Solar Hijri day about ten days off. The calendar itself was right (the table below); the lines of the prompt were not
there: "how many days until ..." had no count from today (only "through the last day of the month: 14 days counting
both", which the model added up), "from today until 1 February" made 1 February the day called today, the line with
the days between two dates offered the bigger number behind the right one, and a day without its year ("15 Bahman"),
"today" or Nowruz got no line in the other calendar, so the model worked it out itself.
"""
from datetime import date, timedelta

import pytest

from app.services import answer_facts, date_facts, date_math, date_tool

TODAY = date(2026, 12, 22)  # 1 Dey 1405
FA_TODAY_IS = "\u0627\u0645\u0631\u0648\u0632 \u06f2\u06f7 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0627\u0633\u062a. "  # today is 27 Azar 1405.
FA_UNTIL = "\u062a\u0627 \u06f1\u06f5 \u0628\u0647\u0645\u0646 \u06f1\u06f4\u06f0\u06f5 \u0686\u0646\u062f \u0631\u0648\u0632 \u0645\u0627\u0646\u062f\u0647 \u0627\u0633\u062a\u061f"  # how many days are left until 15 Bahman 1405?
FA_FROM_TODAY = "\u0627\u0632 \u0627\u0645\u0631\u0648\u0632 \u062a\u0627 \u06f1\u06f5 \u0628\u0647\u0645\u0646 \u06f1\u06f4\u06f0\u06f5 \u0686\u0646\u062f \u0631\u0648\u0632 \u0627\u0633\u062a\u061f"  # from today to 15 Bahman 1405, how many days?
FA_BAHMAN = "\u06f1\u06f5 \u0628\u0647\u0645\u0646 \u0628\u0647 \u0645\u06cc\u0644\u0627\u062f\u06cc \u0686\u0647 \u062a\u0627\u0631\u06cc\u062e\u06cc \u0627\u0633\u062a\u061f"  # 15 Bahman in Gregorian?
FA_TODAY = "\u0627\u0645\u0631\u0648\u0632 \u0628\u0647 \u0645\u06cc\u0644\u0627\u062f\u06cc \u0686\u0647 \u062a\u0627\u0631\u06cc\u062e\u06cc \u0627\u0633\u062a\u061f"  # today in Gregorian?
FA_NOWRUZ = "\u0646\u0648\u0631\u0648\u0632 \u06f1\u06f4\u06f0\u06f6 \u0628\u0647 \u0645\u06cc\u0644\u0627\u062f\u06cc \u0686\u0647 \u0631\u0648\u0632\u06cc \u0627\u0633\u062a\u061f"  # Nowruz 1406 in Gregorian?

# ---------------------------------------------------------------- the calendar against known days

NOWRUZ = {1399: (2020, 3, 20), 1400: (2021, 3, 21), 1401: (2022, 3, 21), 1402: (2023, 3, 21), 1403: (2024, 3, 20),
          1404: (2025, 3, 21), 1405: (2026, 3, 21), 1406: (2027, 3, 21), 1407: (2028, 3, 20), 1408: (2029, 3, 20),
          1409: (2030, 3, 21)}
LEAP = {1399, 1403, 1408}  # Esfand has 30 days
PAIRS = [((1399, 12, 30), (2021, 3, 20)), ((1400, 12, 29), (2022, 3, 20)), ((1403, 12, 29), (2025, 3, 19)),
         ((1403, 12, 30), (2025, 3, 20)), ((1404, 12, 29), (2026, 3, 20)), ((1405, 12, 29), (2027, 3, 20)),
         ((1408, 12, 30), (2030, 3, 20)), ((1403, 10, 1), (2024, 12, 21)), ((1404, 10, 1), (2025, 12, 22)),
         ((1405, 10, 1), (2026, 12, 22)), ((1406, 10, 1), (2027, 12, 22)), ((1405, 9, 30), (2026, 12, 21)),
         ((1405, 11, 15), (2027, 2, 4)), ((1405, 6, 31), (2026, 9, 22)), ((1405, 7, 1), (2026, 9, 23)),
         ((1357, 11, 22), (1979, 2, 11)), ((1300, 1, 1), (1921, 3, 21))]


@pytest.mark.parametrize("year, day", sorted(NOWRUZ.items()))
def test_nowruz_2020_to_2030(year, day):
    assert date_math.from_solar(year, 1, 1) == date(*day)
    assert date_math.to_solar(date(*day)) == (year, 1, 1)
    assert date_math.to_solar(date(*day) - timedelta(days=1)) == (year - 1, 12, 30 if year - 1 in LEAP else 29)
    assert date_math.is_leap(year, date_math.SOLAR) == (year in LEAP)
    assert date_math.month_length(year, 12, date_math.SOLAR) == (30 if year in LEAP else 29)


@pytest.mark.parametrize("solar, gregorian", PAIRS)
def test_known_days_both_ways(solar, gregorian):
    assert date_math.from_solar(*solar) == date(*gregorian)
    assert date_math.to_solar(date(*gregorian)) == solar


def test_today_is_1_dey_1405():
    assert date_math.to_solar(TODAY) == (1405, 10, 1)


def test_every_day_from_2019_to_2031_follows_the_day_before():
    """No day twice, none left out, the months 31 x 6, 30 x 5 and Esfand; and back to the same Gregorian day."""
    day, (y, m, d) = date(2019, 3, 21), (1398, 1, 1)
    while day < date(2031, 3, 21):
        assert date_math.to_solar(day) == (y, m, d) and date_math.from_solar(y, m, d) == day
        length = 31 if m <= 6 else 30 if m <= 11 else (30 if y in LEAP else 29)
        y, m, d = (y, m, d + 1) if d < length else (y, m + 1, 1) if m < 12 else (y + 1, 1, 1)
        day += timedelta(days=1)


def test_a_day_esfand_does_not_have_is_no_day():
    with pytest.raises(ValueError):
        date_math.from_solar(1405, 12, 30)


# ---------------------------------------------------------------- "today" beside the end of a span

@pytest.mark.parametrize("question", [
    "Wie viele Tage sind es von heute bis zum 1. Februar 2027?",
    "How many days from today until 1 February 2027?",
    "How many days are there between today and 1 February 2027?",
    "Combien de jours entre aujourd'hui et le 1 f\u00e9vrier 2027 ?",
    "\u00bfCu\u00e1ntos d\u00edas hay desde hoy hasta el 1 de febrero de 2027?",
    "Quanti giorni ci sono da oggi fino al 1 febbraio 2027?",
    "Quantos dias de hoje at\u00e9 1 de fevereiro de 2027?",
    "Bug\u00fcn ile 1 \u015eubat 2027 aras\u0131nda ka\u00e7 g\u00fcn var?",
    "\u4ece\u4eca\u5929\u52302027\u5e742\u67081\u65e5\u6709\u591a\u5c11\u5929\uff1f",
    "\u4eca\u65e5\u304b\u30892027\u5e742\u67081\u65e5\u307e\u3067\u4f55\u65e5\u3067\u3059\u304b\uff1f",
    FA_FROM_TODAY,
])
def test_the_end_of_a_span_is_not_the_day_called_today(question):
    assert date_facts.stated_today(question) is None
    assert "the question says today is" not in date_facts.section(TODAY, question)


@pytest.mark.parametrize("question, day", [
    ("Heute ist der 18. Dezember 2026. Wie viele Tage sind es noch bis zum 1. Januar 2027?", date(2026, 12, 18)),
    ("Today is Friday, December 18, 2026 and I leave on 1 January 2027.", date(2026, 12, 18)),
    ("Hoje \u00e9 18 de dezembro de 2026. Quantos dias faltam para 15/01/2027?", date(2026, 12, 18)),
    (FA_TODAY_IS + FA_UNTIL, date(2026, 12, 18)),
])
def test_a_day_the_question_calls_today_is_still_read(question, day):
    assert date_facts.stated_today(question) == day


# ---------------------------------------------------------------- the days until a date

def _between(question, today=TODAY):
    section = date_facts.section(today, question)
    lines = [l for l in section.splitlines() if l.startswith("- from ")]
    assert len(lines) == 1, section
    return lines[0], section


@pytest.mark.parametrize("question, days", [
    ("Heute ist der 18. Dezember 2026. Wie viele Tage sind es noch bis zum 1. Januar 2027?", 14),
    ("Today is 18 December 2026. How many days until 1 January 2027?", 14),
    ("Hoje \u00e9 18 de dezembro de 2026. Quantos dias faltam para 15/01/2027?", 28),
    (FA_TODAY_IS + FA_UNTIL, 48),
    ("Wie viele Tage sind es noch bis zum 24. Dezember 2026?", 2),
    ("Wie viele Tage sind es von heute bis zum 1. Februar 2027?", 41),
    ("How many days are left until 15 January 2027?", 24),
    ("Quantos dias faltam at\u00e9 15 de janeiro de 2027?", 24),
    (FA_UNTIL, 44),
    (FA_FROM_TODAY, 44),
])
def test_the_days_until_a_date_are_counted_from_today(question, days):
    line, section = _between(question)
    assert line.startswith("- from today, ") and f": {days} days, the first day not counted and the last day counted" in line
    assert str(days + 1) not in line.split(": ", 1)[1]  # one number
    assert "counting both" not in section  # no days to the end of a month beside it, to be added up


def test_the_reminder_counts_from_the_day_the_question_calls_today():
    question = "Heute ist der 18. Dezember 2026. Wie viele Tage sind es noch bis zum 1. Januar 2027?"
    out = answer_facts.days_until(question, "", TODAY, "gregorian")
    assert "Days from today, Friday, 18 December 2026" in out and "to Friday, 1 January 2027: 14 days" in out


def test_a_date_behind_and_a_question_with_a_period_get_no_count_from_today():
    assert "- from " not in date_facts.section(TODAY, "How many days do I have to answer the letter of 3 December 2026?")
    assert "- from " not in date_facts.section(TODAY, "The letter of 4 January 2027 gives me 14 days. How many days is that from now?")


def test_other_questions_keep_the_days_to_the_end_of_the_month():
    assert "counting both" in date_facts.section(TODAY, "Welcher Wochentag ist der 17. Januar 2027?")


# ---------------------------------------------------------------- days without a year

@pytest.mark.parametrize("question, first, second, days", [
    ("Wie viele Tage liegen zwischen dem 1. M\u00e4rz und dem 3. M\u00e4rz?", "2027-03-01", "2027-03-03", 2),
    ("How many days are there between March 1 and March 3?", "2027-03-01", "2027-03-03", 2),
    ("Wie viele Tage sind es vom 20. Dezember bis zum 5. Januar?", "2026-12-20", "2027-01-05", 16),
    ("Quantos dias h\u00e1 entre 1 de mar\u00e7o e 3 de mar\u00e7o de 2027?", "2027-03-01", "2027-03-03", 2),
    ("Wie viele Tage sind es noch bis zum 24. Dezember?", "2026-12-22", "2026-12-24", 2),
    ("How many days until March 1st?", "2026-12-22", "2027-03-01", 69),
    ("12\u670824\u65e5\u307e\u3067\u3042\u3068\u4f55\u65e5\u3067\u3059\u304b\uff1f", "2026-12-22", "2026-12-24", 2),
    ("\u062a\u0627 \u06f1\u06f5 \u0628\u0647\u0645\u0646 \u0686\u0646\u062f \u0631\u0648\u0632 \u0645\u0627\u0646\u062f\u0647 \u0627\u0633\u062a\u061f", "2026-12-22", "2027-02-04", 44),
    ("How many days until Nowruz?", "2026-12-22", "2027-03-21", 89),
])
def test_days_without_a_year_are_counted(question, first, second, days):
    line, _ = _between(question)
    assert f"({first})" in line and f"({second})" in line and line.index(first) < line.index(second)
    assert f": {days} days, the first day not counted and the last day counted" in line


def test_a_day_with_its_year_is_not_read_a_second_time_without_it():
    assert date_tool.loose_days("am 3. M\u00e4rz 2027, on March 3, 2027, 15 Bahman 1405, 3 de mar\u00e7o de 2027", TODAY) == []
    assert [x.day for x in date_tool.loose_days("am 3. M\u00e4rz und am 15 Bahman", TODAY)] == [date(2026, 3, 3), date(2027, 2, 4)]
    assert date_tool.loose_days("30. Februar", TODAY) == []
    assert date_tool.loose_days("Ich brauche 5 mehr.", TODAY) == []  # not 5 Mehr
    assert "calendar conversion" not in date_facts.section(TODAY, "Am 15 Mehr habe ich Geburtstag.")  # no question about it


# ---------------------------------------------------------------- the other calendar for a day not written in full

@pytest.mark.parametrize("question", ["Welches gregorianische Datum ist der 15. Bahman?", "What is 15 Bahman in the Gregorian calendar?",
                                      "Que data \u00e9 15 Bahman no calend\u00e1rio gregoriano?", FA_BAHMAN])
def test_a_solar_hijri_day_without_its_year(question):
    section = date_facts.section(TODAY, question)
    assert "15 Bahman 1405 (month 11 of the Solar Hijri calendar, 1405-11-15;" in section
    assert "is Thursday, 4 February 2027 (2027-02-04)" in section
    assert "the question names no year: 1405 in the Solar Hijri calendar is taken" in section


@pytest.mark.parametrize("question", ["Welches Datum ist heute im persischen Kalender?", "What is today's date in the Persian calendar?",
                                      "Que dia \u00e9 hoje no calend\u00e1rio persa?", FA_TODAY])
def test_today_in_the_other_calendar(question):
    section = date_facts.section(TODAY, question)
    assert "- today: " in section and "Tuesday, 22 December 2026 (2026-12-22)" in section
    assert "1 Dey 1405 (month 10 of the Solar Hijri calendar, 1405-10-01;" in section


@pytest.mark.parametrize("question, solar, gregorian", [
    ("Nowruz 1406: welches gregorianische Datum?", "1406-01-01", "Sunday, 21 March 2027 (2027-03-21)"),
    ("When is Nowruz 2028?", "1407-01-01", "Monday, 20 March 2028 (2028-03-20)"),
    ("When is Norooz?", "1406-01-01", "Sunday, 21 March 2027 (2027-03-21)"),
    (FA_NOWRUZ, "1406-01-01", "Sunday, 21 March 2027 (2027-03-21)"),
])
def test_nowruz_is_1_farvardin(question, solar, gregorian):
    section = date_facts.section(TODAY, question)
    assert "- Nowruz, the Persian new year, is 1 Farvardin: " in section and solar in section and gregorian in section


def test_the_calculator_reads_such_days_and_is_offered_for_them():
    assert "Thursday, 4 February 2027 (2027-02-04)" in date_tool.run({"operation": "date_info", "date": "15 Bahman"}, TODAY, "de")
    assert "Sunday, 21 March 2027 (2027-03-21)" in date_tool.run({"operation": "date_info", "date": "Nowruz 1406"}, TODAY, "de")
    for question in ("Welches Datum ist heute im persischen Kalender?", "Welches gregorianische Datum ist der 15. Bahman?",
                     "When is Nowruz?", "Wie viele Tage sind es noch bis zum 24. Dezember?", FA_TODAY, FA_BAHMAN):
        assert date_tool.wanted(question), question
    for question in ("What is the capital of France?", "Der Brief vom 3. Dezember: was steht drin?", "You may 5 times try it."):
        assert not date_tool.wanted(question), question


# ---------------------------------------------------------------- Portuguese

def test_portuguese_date_questions_are_read():
    both = "Quantos dias de 5 de mar\u00e7o de 2027 a 20 de mar\u00e7o de 2027, incluindo ambos os dias?"
    one = "Quantos dias entre 5/3/2027 e 20/3/2027, sem contar o primeiro dia?"
    assert date_tool.counting(both) == date_tool.BOTH_DAYS and ": 16 days, the first day and the last day both counted" in _between(both)[0]
    assert date_tool.counting(one) == date_tool.ONE_DAY and ": 15 days, the first day not counted" in _between(one)[0]
    assert date_tool.counting("Quantos dias entre 5/3/2027 e 20/3/2027, n\u00e3o contando o primeiro dia?") == date_tool.ONE_DAY
    assert answer_facts.DAYS_UNTIL.search("Quantos dias faltam at\u00e9 15 de janeiro de 2027?")
    assert date_tool.code_of("Quantos dias faltam at\u00e9 15 de janeiro de 2027?") == "pt"
    section = date_facts.section(TODAY, "Que data \u00e9 17 de janeiro de 2027 no calend\u00e1rio persa?")
    assert "is 27 Dey 1405 (month 10 of the Solar Hijri calendar, 1405-10-27;" in section and "(domingo)" in section
    assert "Friday, 1 January 2027 (2027-01-01) (sexta-feira)" in date_facts.section(TODAY, "Que data \u00e9 10 dias \u00fateis depois de 18/12/2026?")
    assert "Monday (segunda-feira) + 10 days = Thursday (quinta-feira)" in date_facts.section(TODAY, "segunda-feira mais 10 dias \u00e9 que dia?")


# ---------------------------------------------------------------- Russian

RU_SPAN = "Сколько дней от сегодня до 1 февраля 2027 года?"


def test_russian_date_questions_are_read():
    both = "Сколько дней между 5 марта 2027 и 20 марта 2027, включая оба дня?"
    one = "Сколько дней между 05.03.2027 и 20.03.2027, не считая первого дня?"
    assert date_tool.counting(both) == date_tool.BOTH_DAYS and ": 16 days, the first day and the last day both counted" in _between(both)[0]
    assert date_tool.counting(one) == date_tool.ONE_DAY and ": 15 days, the first day not counted" in _between(one)[0]
    assert answer_facts.DAYS_UNTIL.search("Сколько дней осталось до 15 января 2027 года?")
    assert not answer_facts.DAYS_UNTIL.search("Сколько дней отпуска у меня осталось?")
    assert date_tool.code_of("Сколько дней осталось до 15 января 2027 года?") == "ru"
    # the end of a span is not the day called today; a day the question calls today is still read
    assert date_facts.stated_today(RU_SPAN) is None and date_facts.stated_today("Сколько дней между сегодня и 1 февраля 2027 года?") is None
    assert date_facts.stated_today("Сегодня 18 декабря 2026 года. Сколько дней осталось до 15.01.2027?") == date(2026, 12, 18)
    for question, days in ((RU_SPAN, 41), ("Сколько дней осталось до 15 января 2027 года?", 24), ("Сколько дней до 24 декабря?", 2),
                           ("Сегодня 18 декабря 2026 года. Сколько дней осталось до 15.01.2027?", 28)):
        line = _between(question)[0]
        assert line.startswith("- from today, ") and f": {days} days, the first day not counted and the last day counted" in line
    assert "(2027-03-01) (понедельник) to Wednesday, 3 March 2027" in _between("Сколько дней между 1 марта и 3 марта 2027 года?")[0]
    section = date_facts.section(TODAY, "Какая дата 17 января 2027 года по персидскому календарю?")
    assert "is 27 Dey 1405 (month 10 of the Solar Hijri calendar, 1405-10-27;" in section and "(воскресенье)" in section
    assert "- today: Tuesday, 22 December 2026" in date_facts.section(TODAY, "Какое сегодня число по персидскому календарю?")
    assert "Friday, 1 January 2027 (2027-01-01) (пятница)" in date_facts.section(TODAY, "Какая дата будет через 10 рабочих дней после 18.12.2026?")
    assert date_tool.working_periods("в течение десяти рабочих дней") == [10]
    assert "Monday (понедельник) + 10 days = Thursday (четверг)" in date_facts.section(TODAY, "понедельник плюс 10 дней — это какой день?")


# ---------------------------------------------------------------- Hindi

HI_UNTIL = "15 जनवरी 2027 तक कितने दिन बचे हैं?"
HI_SPAN = "आज से 1 फ़रवरी 2027 तक कितने दिन हैं?"
HI_TODAY_IS = "आज 18 दिसंबर 2026 है। 15/01/2027 तक कितने दिन बचे हैं?"


def test_hindi_date_questions_are_read():
    both = "5 मार्च 2027 से 20 मार्च 2027 तक कितने दिन हैं, दोनों दिन शामिल करके?"
    one = "05/03/2027 और 20/03/2027 के बीच कितने दिन हैं, पहला दिन छोड़कर?"
    assert date_tool.counting(both) == date_tool.BOTH_DAYS and ": 16 days, the first day and the last day both counted" in _between(both)[0]
    assert date_tool.counting(one) == date_tool.ONE_DAY and ": 15 days, the first day not counted" in _between(one)[0]
    assert answer_facts.DAYS_UNTIL.search(HI_UNTIL) and not answer_facts.DAYS_UNTIL.search("मेरी छुट्टी के कितने दिन बचे हैं?")
    assert date_tool.code_of(HI_UNTIL) == "hi"
    # the end of a span is not the day called today; a day the question calls today is still read
    assert date_facts.stated_today(HI_SPAN) is None and date_facts.stated_today("आज और 1 फ़रवरी 2027 के बीच कितने दिन हैं?") is None
    assert date_facts.stated_today(HI_TODAY_IS) == date(2026, 12, 18)
    for question, days in ((HI_SPAN, 41), (HI_UNTIL, 24), ("24 दिसंबर तक कितने दिन बचे हैं?", 2), (HI_TODAY_IS, 28)):
        line = _between(question)[0]
        assert line.startswith("- from today, ") and f": {days} days, the first day not counted and the last day counted" in line
    assert "(2027-03-01) (सोमवार) to Wednesday, 3 March 2027" in _between("1 मार्च और 3 मार्च 2027 के बीच कितने दिन हैं?")[0]
    section = date_facts.section(TODAY, "17 जनवरी 2027 फ़ारसी कैलेंडर में कौन सी तारीख है?")
    assert "is 27 Dey 1405 (month 10 of the Solar Hijri calendar, 1405-10-27;" in section and "(रविवार)" in section
    assert "- today: Tuesday, 22 December 2026" in date_facts.section(TODAY, "फ़ारसी कैलेंडर में आज कौन सी तारीख है?")
    assert "Friday, 1 January 2027 (2027-01-01) (शुक्रवार)" in date_facts.section(TODAY, "18/12/2026 के 10 कार्य दिवस बाद कौन सी तारीख होगी?")
    assert "Monday (सोमवार) + 10 days = Thursday (गुरुवार)" in date_facts.section(TODAY, "सोमवार से 10 दिन बाद कौन सा दिन होगा?")
