"""Date facts and messages judged one by one (MSI test of 2.8.1-beta.1, 12 Dec 2026, qwen3:8b).

* en P3 / fa P3 / fa P1: the model counted days and months itself and got them wrong; date_facts.py gives the end of a
  period (both ways of counting), the days to the end of a month and the length of a month, in the Gregorian, Solar
  Hijri and Islamic calendars, for the periods and dates written in the ten languages;
* the questions named "today" (8 or 2 December) while the PC's date was 12 December: the named day is counted from;
* de P9 / en P9: a file of five text messages was called "probably fake" as a whole; each message is judged by itself.
"""
from datetime import date

import pytest

from app.services import date_facts, weekday_calendar
from app.services.document_checks import fact_block, findings
from app.services.message_split import messages

TODAY = date(2026, 12, 12)  # the PC's date in that test


@pytest.mark.parametrize("text,expected", [
    ("30 days' written notice", (30, "days")),
    ("a notice of thirty (30) days", (30, "days")),
    ("mit einer Frist von dreißig (30) Tagen", (30, "days")),
    ("drei Monate zum Monatsende", (3, "months")),
    ("un préavis de deux mois", (2, "months")),
    ("treinta (30) días naturales", (30, "days")),
    ("con un preavviso di due mesi", (2, "months")),
    ("30 gün önceden", (30, "days")),
    ("iki ay önceden", (2, "months")),
    ("提前30天通知", (30, "days")),
    ("提前两个月", (2, "months")),
    ("30日以内に", (30, "days")),
    ("2か月前までに", (2, "months")),
    ("\u0642\u0628\u0644 \u062b\u0644\u0627\u062b\u064a\u0646 \u064a\u0648\u0645\u0627", (30, "days")),
    ("\u0642\u0628\u0644 \u0634\u0647\u0631\u064a\u0646", (2, "months")),
    ("\u0634\u0635\u062a \u0631\u0648\u0632", (60, "days")),
    ("\u06f6\u06f0 \u0631\u0648\u0632", (60, "days")),
])
def test_periods_in_ten_languages(text, expected):
    assert date_facts.periods(text) == [expected]


@pytest.mark.parametrize("text", ["10 Werktage", "10 business days", "12月30日前", "12月30日まで", "Frist bis 3. März"])
def test_no_period(text):
    assert date_facts.periods(text) == []


@pytest.mark.parametrize("question,day", [
    ("Today is Tuesday, December 8, 2026. What is the last day?", date(2026, 12, 8)),
    ("Heute ist Mittwoch, der 2. Dezember 2026.", date(2026, 12, 2)),
    ("Aujourd'hui, 3 décembre 2026, je donne congé.", date(2026, 12, 3)),
    ("Hoy es 8 de diciembre de 2026.", date(2026, 12, 8)),
    ("Oggi è l'8 dicembre 2026.", date(2026, 12, 8)),
    ("Bugün 8 Aralık 2026.", date(2026, 12, 8)),
    ("今天是2026年12月8日。", date(2026, 12, 8)),
    ("今日は2026年12月8日です。", date(2026, 12, 8)),
    ("\u0627\u0644\u064a\u0648\u0645 8 \u062f\u064a\u0633\u0645\u0628\u0631 2026", date(2026, 12, 8)),
    ("\u0627\u0645\u0631\u0648\u0632 \u0633\u0647\u200c\u0634\u0646\u0628\u0647 \u06f1\u06f7 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0627\u0633\u062a.", date(2026, 12, 8)),
    ("What was due on 8 December 2026?", None),
])
def test_the_today_a_question_names(question, day):
    assert date_facts.stated_today(question) == day


def test_en_p3_thirty_days_from_the_notice():
    out = date_facts.section(TODAY, "If I hand my written notice today, Tuesday, December 8, 2026, what is the last day?",
                             "Either party may terminate with 30 days' written notice.")
    assert "the question says today is Tuesday, 8 December 2026" in out
    assert "Tuesday, 8 December 2026 + 30 days = Thursday, 7 January 2027" in out
    assert "counting the day itself as day 1, day 30 is Wednesday, 6 January 2027" in out


def test_fa_p1_and_p3_solar_months_and_periods():
    question = "\u0627\u0645\u0631\u0648\u0632 \u0633\u0647\u200c\u0634\u0646\u0628\u0647 \u06f1\u06f7 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0627\u0633\u062a. \u0645\u0644\u06a9 \u0631\u0627 \u062f\u0631 \u06f1\u06f5 \u0622\u0628\u0627\u0646 \u06f1\u06f4\u06f0\u06f5 \u062a\u062d\u0648\u06cc\u0644 \u06af\u0631\u0641\u062a\u0645."
    out = date_facts.section(TODAY, question, "\u0627\u062e\u0637\u0627\u0631 \u06a9\u062a\u0628\u06cc \u0634\u0635\u062a \u0631\u0648\u0632 \u0642\u0628\u0644")
    # "written notice, sixty days before": a notice period is never counted on from today (notice_end.py, 20 Dec 2026)
    assert " + 60 days = " not in out
    out = date_facts.section(TODAY, question, "\u0638\u0631\u0641 \u0634\u0635\u062a \u0631\u0648\u0632")
    # 60 days from 17 Azar, the day itself not counted: Saturday 17 Bahman 1405
    assert "+ 60 days = 17 \u0628\u0647\u0645\u0646 1405 (= Saturday, 6 February 2027)" in out
    # 15 Aban through the end of Aban: 16 days counting both, Aban has 30 days
    assert "15 \u0622\u0628\u0627\u0646 1405 (= Friday, 6 November 2026) through the last day of \u0622\u0628\u0627\u0646 1405: 16 days counting both" in out
    assert "\u0622\u0628\u0627\u0646 1405 has 30 days" in out
    assert "\u0622\u0630\u0631 1405 (30 days; day 1 = Sunday, 22 November 2026):" in out


def test_solar_month_lengths_and_months():
    from app.services.locale_rules import jalali_to_gregorian
    assert "\u0627\u0633\u0641\u0646\u062f 1403 has 30 days" in date_facts.month_end(jalali_to_gregorian(1403, 12, 1), "solar")  # leap year
    assert "\u0627\u0633\u0641\u0646\u062f 1404 has 29 days" in date_facts.month_end(jalali_to_gregorian(1404, 12, 1), "solar")
    assert "\u0634\u0647\u0631\u06cc\u0648\u0631 1405 has 31 days" in date_facts.month_end(jalali_to_gregorian(1405, 6, 31), "solar")
    # 31 Shahrivar + 1 month: the last day of Mehr (30 days)
    assert "= 30 \u0645\u0647\u0631 1405" in date_facts.period_end(jalali_to_gregorian(1405, 6, 31), 1, "months", "solar")


def test_gregorian_month_lengths():
    assert "February 2028 has 29 days" in date_facts.month_end(date(2028, 2, 10))
    assert "February 2027 has 28 days" in date_facts.month_end(date(2027, 2, 10))
    assert "31 January 2027 + 1 months = Sunday, 28 February 2027" in date_facts.period_end(date(2027, 1, 31), 1, "months")


def test_islamic_dates_in_an_arabic_question():
    pytest.importorskip("hijridate")
    question = "\u0645\u062a\u0649 \u064a\u0646\u062a\u0647\u064a \u0627\u0644\u0639\u0642\u062f \u0627\u0644\u0645\u0624\u0631\u062e 1 \u0631\u062c\u0628 1448 \u0647\u0640 \u0628\u0639\u062f \u062b\u0644\u0627\u062b\u064a\u0646 \u064a\u0648\u0645\u0627\u061f"
    out = date_facts.section(TODAY, question)
    # 1 Rajab 1448 = 10 December 2026; Rajab 1448 has 30 days in Umm al-Qura
    assert "1 \u0631\u062c\u0628 1448 AH (= Thursday, 10 December 2026) + 30 days" in out
    assert "\u0631\u062c\u0628 1448 AH has" in out


def test_no_block_without_a_date_or_a_period():
    assert date_facts.section(TODAY, "What is the capital of France?", "Paris is the capital.") == ""


def test_prompt_part_counts_from_the_named_today():
    out = weekday_calendar.prompt_part(TODAY, "Heute ist Mittwoch, der 2. Dezember 2026. Kündigung mit drei Monaten Frist?")
    assert "CALENDAR (worked out by StarkLLM; today is Wednesday, 2026-12-02)" in out
    assert "Wednesday, 2 December 2026 + 3 months = Tuesday, 2 March 2027" in out
    assert "DATE FACTS" in out and "the computer's date is Saturday, 12 December 2026" in out


# ---------------------------------------------------------------- messages one by one

SMS_DE = """# Fünf SMS

**SMS 1**
Absender: +49 152 28817386

> Kreisbank: Ihr pushTAN-Verfahren wird deaktiviert. Bestätigen Sie jetzt Ihre Daten: https://kreisbank-sicherheit.example/pushtan

---

**SMS 2**
Absender: PaketFix

> PaketFix: Ihre Sendung 4471 0093 2215 kommt heute zwischen 13:00 und 15:00 Uhr. Wunschtermin oder Ablageort ändern: https://paketfix.example/s/K7Q2M

---

**SMS 3**
Absender: PaketFix-Info

> PaketFix: Ihre Sendung konnte nicht zugestellt werden, da die Adresse unvollständig ist. Gegen eine Gebühr von 1,49 EUR stellen wir erneut zu. Jetzt Adresse bestätigen und zahlen: https://paketflx.example/s/K7Q2M
"""


@pytest.mark.parametrize("text,labels", [
    (SMS_DE, ["SMS 1", "SMS 2", "SMS 3"]),
    ("Message 1\nhello\n\nMessage 2\nworld", ["Message 1", "Message 2"]),
    ("**\u067e\u06cc\u0627\u0645\u06a9 \u06f1**\n\u0633\u0644\u0627\u0645\n\n**\u067e\u06cc\u0627\u0645\u06a9 \u06f2**\n\u062e\u062f\u0627\u062d\u0627\u0641\u0638", ["\u067e\u06cc\u0627\u0645\u06a9 \u06f1", "\u067e\u06cc\u0627\u0645\u06a9 \u06f2"]),
    ("短信1\n你好\n短信2\n再见", ["短信1", "短信2"]),
    ("メッセージ1\nこんにちは\nメッセージ2\nさようなら", ["メッセージ1", "メッセージ2"]),
])
def test_a_file_of_messages_is_split(text, labels):
    assert [label for label, _ in messages(text)] == labels


@pytest.mark.parametrize("text", [
    "§ 1\nMiete\n\n§ 2\nKaution",
    "Section 1\nRent\n\nSection 2\nDeposit",
    "SMS 1\nonly one message",
    "Message 1\nfirst\n\nMessage 1\nthe same number again",
])
def test_a_letter_is_not_split(text):
    assert messages(text) == []


def test_the_genuine_parcel_message_is_not_called_a_scam():
    found = findings([{"file": "04-sms.md", "text": SMS_DE}])
    scam = [f for f in found if f["kind"] == "scam_signs"]
    assert len(scam) == 1 and scam[0]["messages"] == ["SMS 3"] and scam[0]["of"] == 3
    assert "SMS 2" not in scam[0]["messages"] + scam[0]["suspect"]
    block = fact_block(found)
    assert "holds 3 separate messages" in block and "SMS 3 shows typical signs of a scam" in block
    assert "Judge every message of [04-sms.md] by itself" in block
    assert "It is probably fake" not in block  # the old sentence about the whole file


def test_one_letter_is_still_judged_as_a_whole():
    letter = SMS_DE.split("**SMS 3**")[1]
    found = findings([{"file": "letter.txt", "text": letter}])
    scam = [f for f in found if f["kind"] == "scam_signs"]
    assert scam and "messages" not in scam[0]
