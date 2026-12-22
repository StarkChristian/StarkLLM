"""2.8.1: the result date of a notice question, checked in the answer against the DATE FACTS (services/date_check.py).

Kit 2.8.1 on Topol (qwen3:14b, 2.8.1-beta.3, 13 Dec 2026), Arabic Q5: the contract gives two months' notice, the DATE
FACTS said "+ 2 months = Saturday, 13 February 2027", the answer said "two months from today" and then 20 February 2027.
Now a correction line follows such an answer, by rule and in its language. Negative controls: the right date in any
form, today, the start date and the date of another letter, several possible dates, a period in days. The contracts
are the kit's (tests/fixtures/kit281; the Arabic one, from the kit Topol used, inline); everything is invented. No network, no
model."""
from datetime import date
from pathlib import Path

import pytest

from app.services import date_check, date_facts, replaced_notice, weekday_calendar

FIX = Path(__file__).parent / "fixtures" / "kit281"
TODAY = date(2026, 12, 13)
AR_CONTRACT = (
    '\u0639\u0642\u062f \u0625\u064a\u062c\u0627\u0631\n'
    '\n'
    '\u0627\u0644\u0637\u0631\u0641 \u0627\u0644\u0623\u0648\u0644 (\u0627\u0644\u0645\u0624\u062c\u0650\u0651\u0631): \u0623\u062d\u0645\u062f \u062e\u0644\u064a\u0644\n'
    '\u0627\u0644\u0637\u0631\u0641 \u0627\u0644\u062b\u0627\u0646\u064a (\u0627\u0644\u0645\u0633\u062a\u0623\u062c\u0650\u0631): \u0633\u0627\u0631\u0629 \u0645\u0646\u0635\u0648\u0631\n'
    '\n'
    '\u0661) \u0627\u0644\u0639\u0642\u0627\u0631\n'
    '\u0627\u0644\u0639\u0646\u0648\u0627\u0646: \u062f\u0628\u064a\u060c \u0634\u0627\u0631\u0639 \u0627\u0644\u0627\u062e\u062a\u0628\u0627\u0631\u060c \u0645\u0628\u0646\u0649 \u0668\u0668\u060c \u0634\u0642\u0629 \u0663 (\u0647\u0630\u0627 \u0627\u0644\u0645\u0633\u062a\u0646\u062f \u0645\u062d\u062a\u0648\u0649 \u0627\u0641\u062a\u0631\u0627\u0636\u064a \u0644\u0623\u063a\u0631\u0627\u0636 \u0627\u0644\u0627\u062e\u062a\u0628\u0627\u0631)\n'
    '\n'
    '\u0662) \u0645\u062f\u0629 \u0627\u0644\u0625\u064a\u062c\u0627\u0631\n'
    '\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0628\u062f\u0621: \u0661 \u0631\u0645\u0636\u0627\u0646 \u0661\u0664\u0664\u0667 \u0647\u0640\n'
    '\u0627\u0644\u0645\u062f\u0629: \u0662\u0664 \u0634\u0647\u0631\u064b\u0627\n'
    '\n'
    '\u0663) \u0627\u0644\u0625\u064a\u062c\u0627\u0631\n'
    '\u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0627\u0644\u0634\u0647\u0631\u064a: \u0661\u0662\u0660\u0660 \u062f\u0631\u0647\u0645 \u0625\u0645\u0627\u0631\u0627\u062a\u064a (AED)\u060c \u064a\u064f\u062f\u0641\u0639 \u0642\u0628\u0644 \u0627\u0644\u064a\u0648\u0645 \u0627\u0644\u0623\u0648\u0644 \u0645\u0646 \u0643\u0644 \u0634\u0647\u0631.\n'
    '\n'
    '\u0664) \u0627\u0644\u062a\u0623\u0645\u064a\u0646\n'
    '\u0645\u0628\u0644\u063a \u0627\u0644\u062a\u0623\u0645\u064a\u0646: \u0662\u0664\u0660\u0660 \u062f\u0631\u0647\u0645.\n'
    '\n'
    '\u0665) \u0625\u0634\u0639\u0627\u0631 \u0627\u0644\u0625\u0646\u0647\u0627\u0621\n'
    '\u0645\u062f\u0629 \u0627\u0644\u0625\u0634\u0639\u0627\u0631 \u0627\u0644\u0645\u0633\u0628\u0642: \u0634\u0647\u0631\u0627\u0646. \u0639\u0644\u0649 \u0645\u0646 \u064a\u0631\u063a\u0628 \u0641\u064a \u0627\u0644\u0625\u0646\u0647\u0627\u0621 \u0625\u062e\u0637\u0627\u0631 \u0627\u0644\u0637\u0631\u0641 \u0627\u0644\u0622\u062e\u0631 \u0643\u062a\u0627\u0628\u064a\u064b\u0627 \u0642\u0628\u0644 \u0634\u0647\u0631\u064a\u0646.\n'
    '\n'
    '\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u062a\u0648\u0642\u064a\u0639: \u0662\u0660 \u0634\u0639\u0628\u0627\u0646 \u0661\u0664\u0664\u0667 \u0647\u0640\n'
    '\n'
    '————————————————\n'
    '\n'
    '\u0645\u0644\u062d\u0642 (\u0641\u064a \u0646\u0647\u0627\u064a\u0629 \u0627\u0644\u0639\u0642\u062f)\n'
    '\u0631\u0633\u0648\u0645 \u0625\u0636\u0627\u0641\u064a\u0629: \u0631\u0633\u0648\u0645 \u062a\u0646\u0638\u064a\u0641 \u0639\u0646\u062f \u0625\u062e\u0644\u0627\u0621 \u0627\u0644\u0639\u0642\u0627\u0631 \u0663\u0660\u0660 \u062f\u0631\u0647\u0645\u060c \u062a\u064f\u062d\u0635\u064e\u0651\u0644 \u0645\u0631\u0629 \u0648\u0627\u062d\u062f\u0629.\n'
)
BILL_TR = "Fatura\nSon ödeme tarihi: 28.12.2026\nTutar: 1.250 TL\n"


def contract(lang):
    return (FIX / lang / "contract.txt").read_text(encoding="utf-8")


def prompt(question, passages, today=TODAY):
    """The prompt part the chat builds (RULE, CALENDAR, DATE FACTS, local weekdays)."""
    return weekday_calendar.prompt_part(today, question, passages)


def note(question, passages, answer, lang, today=TODAY, history=""):
    return date_check.check(answer, prompt(question, passages, today), question,
                            f"{passages}\n{question}\n{history}", today, lang)


# ---- Arabic: the Topol case -----------------------------------------------------------------------------------------

AR_Q = ("\u0625\u0630\u0627 \u0623\u0631\u0633\u0644\u062a \u0625\u0634\u0639\u0627\u0631 \u0627\u0644\u0625\u0646\u0647\u0627\u0621 "
        "\u0627\u0644\u064a\u0648\u0645\u060c \u0645\u062a\u0649 \u062a\u0646\u062a\u0647\u064a \u0645\u062f\u0629 "
        "\u0627\u0644\u0625\u0634\u0639\u0627\u0631\u061f")
# "According to the contract the notice period is two months from today, so it ends on <date>."
AR_A = ("\u0648\u0641\u0642\u064b\u0627 \u0644\u0644\u0639\u0642\u062f\u060c \u0645\u062f\u0629 \u0627\u0644\u0625\u0634\u0639\u0627\u0631 "
        "\u0627\u0644\u0645\u0633\u0628\u0642 \u0634\u0647\u0631\u0627\u0646 \u0645\u0646 \u0627\u0644\u064a\u0648\u0645\u060c "
        "\u0641\u062a\u0646\u062a\u0647\u064a \u0645\u062f\u0629 \u0627\u0644\u0625\u0634\u0639\u0627\u0631 \u0641\u064a {}.")
AR_FEB = "\u0641\u0628\u0631\u0627\u064a\u0631"
AR_DIGITS = str.maketrans("0123456789", "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669")


def test_the_date_facts_of_the_arabic_kit_say_13_february():
    p = prompt(AR_Q, AR_CONTRACT)
    assert "notice period of the documents" in p and "Saturday, 13 February 2027" in p
    assert date_check.expected(p, AR_Q) == (date(2027, 2, 13), "notice")


def test_arabic_20_february_in_arabic_indic_digits_gets_the_correction():
    answer = AR_A.format(f"20 {AR_FEB} 2027".translate(AR_DIGITS))
    out = note(AR_Q, AR_CONTRACT, answer, "ar")
    assert out.startswith("\n\n**\u062a\u0635\u062d\u064a\u062d:**")
    assert f"13 {AR_FEB} 2027" in out and "\u0627\u0644\u0633\u0628\u062a" in out  # Saturday
    assert f"20 {AR_FEB}" not in out


def test_arabic_11_february_of_beta2_gets_the_correction_too():
    assert note(AR_Q, AR_CONTRACT, AR_A.format(f"11 {AR_FEB} 2027"), "ar")


def test_arabic_right_date_in_any_digits_gets_none():
    for written in (f"13 {AR_FEB} 2027", f"13 {AR_FEB} 2027".translate(AR_DIGITS), "13/02/2027", "2027-02-13"):
        assert note(AR_Q, AR_CONTRACT, AR_A.format(written), "ar") == "", written


def test_arabic_hijri_form_of_the_right_day_gets_none():
    # the answer names the result in the Islamic calendar only, a day apart by sighting: not corrected
    hy, hm, hd, _ = date_facts._islamic(date(2027, 2, 13))
    hijri = f"{hd + 1} {date_facts.ISLAMIC_MONTHS[hm - 1]} {hy}"
    assert note(AR_Q, AR_CONTRACT, AR_A.format(hijri), "ar") == ""


# ---- Turkish, German, Chinese -----------------------------------------------------------------------------------------

TR_Q = "Sözleşmeyi bugün feshedersem bildirim süresi ne zaman biter?"


def test_turkish_wrong_date_gets_the_correction():
    answer = ("Sözleşmeye göre önceden bildirim süresi 2 ay; bugün feshederseniz süre "
              "20 Şubat 2027 tarihinde biter.")
    out = note(TR_Q, contract("tr") + "\n" + BILL_TR, answer, "tr")
    assert out == ("\n\n**Düzeltme:** Belgelerinizdeki tarihlere göre bildirim süresi 13 Şubat 2027 "
                   "Cumartesi tarihinde sona erer.")


def test_turkish_right_date_in_figures_gets_none():
    answer = "Bildirim süresi 2 ay; süre 13.02.2027 tarihinde biter."
    assert note(TR_Q, contract("tr"), answer, "tr") == ""


DE_CONTRACT = ("Mietvertrag\nMietbeginn: 01.03.2025\nMietdauer: 24 Monate\n"
               "Kündigungsfrist: 3 Monate.\nUnterschrieben am 15.02.2025\n")
DE_Q = "Wenn ich heute kündige, wann endet die Kündigungsfrist?"


def test_german_wrong_date_gets_the_correction():
    answer = "Die Kündigungsfrist beträgt 3 Monate. Wenn Sie heute kündigen, endet sie am 20.03.2027."
    out = note(DE_Q, DE_CONTRACT, answer, "de")
    assert out == ("\n\n**Korrektur:** Nach den Daten in Ihren Dokumenten endet die Kündigungsfrist am "
                   "Samstag, 13. März 2027.")


def test_german_right_date_written_out_gets_none():
    answer = "Die Kündigungsfrist beträgt 3 Monate; sie endet am Samstag, 13. März 2027."
    assert note(DE_Q, DE_CONTRACT, answer, "de") == ""


ZH_Q = "如果今天解约，通知期什么时候结束？"


def test_chinese_wrong_date_gets_the_correction():
    answer = ("根据合同，提前通知期为2个月。如果今天"
              "解约，通知期将于2027年2月20日结束。")
    out = note(ZH_Q, contract("zh"), answer, "zh")
    assert out == "\n\n**更正：**根据您文件中的日期，通知期于2027年2月13日（星期六）结束。"


def test_chinese_right_date_gets_none():
    answer = "通知期将于2027年2月13日结束。"
    assert note(ZH_Q, contract("zh"), answer, "zh") == ""


# ---- Persian: a Solar Hijri result ------------------------------------------------------------------------------------

FA_CONTRACT = ("\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0627\u062c\u0627\u0631\u0647\n"
               "\u0645\u062f\u062a \u067e\u06cc\u0634‌\u0622\u06af\u0647\u06cc \u0641\u0633\u062e: \u062f\u0648 \u0645\u0627\u0647\n"
               "\u062a\u0627\u0631\u06cc\u062e \u0627\u0645\u0636\u0627: \u06f1 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u06f1\u06f4\u06f0\u06f4\n")
FA_Q = ("\u0627\u06af\u0631 \u0627\u0645\u0631\u0648\u0632 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0631\u0627 \u0641\u0633\u062e "
        "\u06a9\u0646\u0645\u060c \u0645\u0647\u0644\u062a \u067e\u06cc\u0634‌\u0622\u06af\u0647\u06cc \u06a9\u06cc "
        "\u062a\u0645\u0627\u0645 \u0645\u06cc‌\u0634\u0648\u062f\u061f")
FA_DIGITS = str.maketrans("0123456789", "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9")
BAHMAN = "\u0628\u0647\u0645\u0646"
# "By the contract the notice period is two months; it ends on <date>."
FA_A = ("\u0637\u0628\u0642 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0645\u062f\u062a \u067e\u06cc\u0634‌\u0622\u06af\u0647\u06cc "
        "\u062f\u0648 \u0645\u0627\u0647 \u0627\u0633\u062a\u061b \u0627\u06cc\u0646 \u0645\u0647\u0644\u062a \u062f\u0631 {} "
        "\u062a\u0645\u0627\u0645 \u0645\u06cc‌\u0634\u0648\u062f.")


def test_persian_date_facts_count_two_solar_months():
    # 22 Azar 1405 + 2 months = 22 Bahman 1405 = 11 February 2027
    assert date_check.expected(prompt(FA_Q, FA_CONTRACT), FA_Q) == (date(2027, 2, 11), "notice")


def test_persian_wrong_solar_date_gets_the_correction_in_the_solar_calendar():
    out = note(FA_Q, FA_CONTRACT, FA_A.format(f"29 {BAHMAN} 1405".translate(FA_DIGITS)), "fa")
    assert out.startswith("\n\n**\u0627\u0635\u0644\u0627\u062d:**")
    assert f"22 {BAHMAN} 1405".translate(FA_DIGITS) in out and "2027".translate(FA_DIGITS) in out


def test_persian_right_solar_date_gets_none():
    assert note(FA_Q, FA_CONTRACT, FA_A.format(f"22 {BAHMAN} 1405".translate(FA_DIGITS)), "fa") == ""


# ---- no false corrections ---------------------------------------------------------------------------------------------

def test_several_dates_of_the_documents_are_never_corrected():
    # today, the start date of the contract and the due date of the bill: no result date at all
    answer = ("Bugün 13.12.2026. Sözleşme 01.03.2025 tarihinde başladı; fatura 28.12.2026 "
              "tarihine kadar ödenmeli. Bildirim süresi 2 aydır.")
    assert note(TR_Q, contract("tr") + "\n01.03.2025\n" + BILL_TR, answer, "tr") == ""


def test_two_possible_result_dates_get_none():
    answer = ("Bildirim süresi 2 ay; süre 20 Şubat 2027 veya 27 Şubat 2027 tarihinde biter.")
    assert note(TR_Q, contract("tr"), answer, "tr") == ""


def test_an_unrelated_future_date_beside_another_future_date_gets_none():
    # a date outside the sentence about the period, and not the only date after today: left alone
    answer = ("Fatura 28.12.2026 tarihine kadar ödenmeli. Ayrıca 05.01.2027 tarihinde bir randevunuz var.")
    assert note(TR_Q, contract("tr") + "\n" + BILL_TR, answer, "tr") == ""


def test_a_date_in_the_earlier_chat_is_never_corrected():
    answer = "Bildirim süresi 2 ay; süre 20 Şubat 2027 tarihinde biter."
    assert note(TR_Q, contract("tr"), answer, "tr", history="Randevu: 20.02.2027") == ""


def test_a_question_without_notice_or_period_gets_none():
    q = "Faturanın tutarı ne kadar?"
    assert note(q, contract("tr") + "\n" + BILL_TR, "Fatura tutarı 1.250 TL, son gün 20.02.2027.", "tr") == ""


def test_a_period_in_days_has_two_ways_of_counting_and_gets_none():
    letter = "Widerspruchsfrist: Sie können innerhalb von 30 Tagen widersprechen.\n"
    q = "Wenn ich den Brief heute bekommen habe, bis wann läuft die Frist von 30 Tagen?"
    p = prompt(q, letter)
    assert "+ 30 days" in p and date_check.expected(p, q) is None
    assert note(q, letter, "Die Frist von 30 Tagen endet am 20.01.2027.", "de") == ""


def test_a_period_the_question_names_is_checked_too():
    q = "Welches Datum ist heute in 2 Monaten?"
    assert date_check.expected(prompt(q, ""), q) == (date(2027, 2, 13), "period")
    out = note(q, "", "In 2 Monaten ist es der 14.02.2027.", "de")
    assert out == "\n\n**Korrektur:** Nach dem Kalender gezählt endet diese Frist am Samstag, 13. Februar 2027."


def test_no_date_facts_no_check():
    assert date_check.check("Die Frist endet am 20.03.2027.", "no facts", DE_Q, "", TODAY, "de") == ""


# ---- the line in every language, and taken out again ------------------------------------------------------------------

@pytest.mark.parametrize("lang", sorted(date_check.TEXTS))
def test_the_line_in_every_language_names_the_date_and_is_stripped(lang):
    out = date_check.line(lang, date(2027, 2, 13))
    assert out.startswith("\n\n**") and "{" not in out
    assert ("2027" in out) or ("2027".translate(FA_DIGITS) in out)
    answer = "Some answer text 20.02.2027."
    assert date_check.strip(answer + out) == answer
    assert replaced_notice.strip(answer + out) == answer
    assert date_check.strip(answer + date_check.line(lang, date(2027, 2, 13), "period")) == answer


def test_an_answer_without_the_line_is_left_as_it_is():
    answer = "**Correction:** the user's own words stay.\n\nMore text."
    assert date_check.strip(answer) == answer


# ---- weekdays that do not fit their dates (kit everyday-v1, MSI, qwen3.8:27b) ------------------------------------------

def wd(answer, lang, today=TODAY):
    return date_check.check(answer, "", "", "", today, lang)


def test_english_yearless_date_with_a_wrong_weekday():
    # en Q11: 21 January 2027 is a Thursday
    assert wd("January 21 falls on a Tuesday.", "en") == "\n\n**Correction:** January 21 is a Thursday."


def test_english_right_weekday_gets_none():
    assert wd("The letter is dated Tuesday, 12 January 2027.", "en") == ""
    assert wd("Pay by Thursday, January 21.", "en") == ""


def test_german_weekday_in_brackets_behind_the_date():
    # de Q10: 25.12.2026 is a Friday
    assert wd("Die Frist endet am 25.12.2026 (Montag).", "de") == "\n\n**Korrektur:** Der 25.12.2026 ist ein Freitag."
    assert wd("Die Frist endet am Freitag, den 25.12.2026.", "de") == ""


def test_two_wrong_weekdays_in_one_line():
    out = wd("Montag, 25.12.2026 und Sonntag, 13.02.2027.", "de")
    assert out == "\n\n**Korrektur:** Der 25.12.2026 ist ein Freitag. Der 13.02.2027 ist ein Samstag."


def test_persian_solar_date_with_a_wrong_weekday():
    # 22 Bahman 1405 = Thursday 11 February 2027
    date_fa = f"22 {BAHMAN} 1405".translate(FA_DIGITS)
    out = wd(f"\u0633\u0647‌\u0634\u0646\u0628\u0647 {date_fa} \u0645\u0647\u0644\u062a \u062a\u0645\u0627\u0645 \u0645\u06cc‌\u0634\u0648\u062f.", "fa")
    assert out.startswith("\n\n**\u0627\u0635\u0644\u0627\u062d:**") and date_fa in out
    assert "\u067e\u0646\u062c\u0634\u0646\u0628\u0647" in out  # Thursday
    assert wd(f"\u067e\u0646\u062c\u0634\u0646\u0628\u0647 {date_fa} \u0645\u0647\u0644\u062a \u062a\u0645\u0627\u0645 \u0645\u06cc‌\u0634\u0648\u062f.", "fa") == ""


def test_arabic_wrong_weekday_in_arabic_indic_digits():
    written = f"13 {AR_FEB} 2027".translate(AR_DIGITS)
    out = wd(f"\u062a\u0646\u062a\u0647\u064a \u0627\u0644\u0645\u062f\u0629 \u064a\u0648\u0645 \u0627\u0644\u0627\u062b\u0646\u064a\u0646\u060c {written}.", "ar")
    assert out.startswith("\n\n**\u062a\u0635\u062d\u064a\u062d:**") and written in out
    assert "\u0627\u0644\u0633\u0628\u062a" in out  # Saturday
    assert wd(f"\u062a\u0646\u062a\u0647\u064a \u0627\u0644\u0645\u062f\u0629 \u064a\u0648\u0645 \u0627\u0644\u0633\u0628\u062a\u060c {written}.", "ar") == ""


def test_chinese_wrong_weekday():
    assert wd("通知期将于2027年2月13日（星期五）结束。", "zh") == \
        "\n\n**更正：**2027年2月13日是星期六。"
    assert wd("2027年2月13日（星期六）", "zh") == ""


def test_japanese_wrong_short_weekday():
    assert wd("予告期間は2027年2月13日（金）に終了します。", "ja") == \
        "\n\n**訂正：**2027年2月13日は土曜日です。"
    assert wd("2027年2月13日（土）", "ja") == ""


# MSI everyday kit (13 Dec 2026): a subject between the date and its weekday ("で、その日は", "で、これは"), the weekday
# in bold, the date as an era year (令和9年 = 2027); the correction quotes the date as written. 12 Jan 2027 is a
# Tuesday, 21 Jan 2027 a Thursday.
@pytest.mark.parametrize("lang,answer,written,right", [
    ("ja", "次の血液検査は **2027年1月12日** で、その日は **木曜日** です。", "2027年1月12日", "火曜日"),
    ("ja", "結衣の社会科見学は2027年1月21日で、これは**土曜日**です。", "2027年1月21日", "木曜日"),
    ("ja", "結衣の社会科見学は令和9年1月21日で、これは**土曜日**です。", "令和9年1月21日", "木曜日"),
    ("ja", "社会科見学は2027年1月21日、この日は土曜日です。", "2027年1月21日", "木曜日"),
    ("ja", "社会科見学は2027年1月21日で、土曜日です。", "2027年1月21日", "木曜日"),
    ("ja", "2027年1月12日は木曜日です。", "2027年1月12日", "火曜日"),
    ("ja", "2027年1月12日（木曜日）です。", "2027年1月12日", "火曜日"),
    ("zh", "下次验血是**2027年1月12日**，这天是**星期四**。", "2027年1月12日", "星期二"),
    ("zh", "社会实践是2027年1月21日，那天是星期六。", "2027年1月21日", "星期四"),
    ("zh", "社会实践是2027年1月21日，即星期六。", "2027年1月21日", "星期四"),
    ("zh", "社会实践是2027年1月21日，这是星期六。", "2027年1月21日", "星期四"),
    ("zh", "社会实践是2027年1月21日，当天为周六。", "2027年1月21日", "星期四"),
])
def test_cjk_weekday_after_a_subject_or_an_era_date(lang, answer, written, right):
    head = "**訂正：**" if lang == "ja" else "**更正：**"
    tail = f"は{right}です。" if lang == "ja" else f"是{right}。"
    line = wd(answer, lang)
    assert line == f"\n\n{head}{written}{tail}"
    assert date_check.strip(answer + line) == answer


@pytest.mark.parametrize("lang,answer", [
    ("ja", "次の血液検査は **2027年1月12日** で、その日は **火曜日** です。"),
    ("ja", "結衣の社会科見学は令和9年1月21日で、これは**木曜日**です。"),
    ("ja", "社会科見学は2027年1月21日、この日は木曜日です。"),
    ("zh", "下次验血是**2027年1月12日**，这天是**星期二**。"),
    ("zh", "社会实践是2027年1月21日，那天是星期四。"),
    ("zh", "社会实践是2027年1月21日，即周四。"),
])
def test_cjk_right_weekday_after_a_subject_gets_none(lang, answer):
    assert wd(answer, lang) == ""


# Arabic weekday without the article behind "\u064a\u0648\u0645" (12 Jan 2027 is a Tuesday); "\u0627\u062b\u0646\u064a\u0646" alone is the number two
@pytest.mark.parametrize("answer", [
    "\u0627\u0644\u0645\u0648\u0639\u062f \u0641\u064a 12 \u064a\u0646\u0627\u064a\u0631 2027\u060c \u0648\u0647\u0648 \u064a\u0648\u0645 \u0627\u062b\u0646\u064a\u0646.",
    "\u0627\u0644\u0645\u0648\u0639\u062f \u064a\u0648\u0645 \u062e\u0645\u064a\u0633\u060c 12 \u064a\u0646\u0627\u064a\u0631 2027.",
])
def test_arabic_weekday_without_the_article(answer):
    line = wd(answer, "ar")
    assert line.startswith("\n\n**\u062a\u0635\u062d\u064a\u062d:** 12 \u064a\u0646\u0627\u064a\u0631 2027 ")
    assert line.endswith("\u064a\u0648\u0645 \u0627\u0644\u062b\u0644\u0627\u062b\u0627\u0621.")
    assert date_check.strip(answer + line) == answer


@pytest.mark.parametrize("answer", [
    "\u0627\u0644\u0645\u0648\u0639\u062f \u0641\u064a 12 \u064a\u0646\u0627\u064a\u0631 2027\u060c \u0648\u0647\u0648 \u064a\u0648\u0645 \u062b\u0644\u0627\u062b\u0627\u0621.",
    "\u0623\u0631\u0633\u0644 \u0641\u064a 12 \u064a\u0646\u0627\u064a\u0631 2027\u060c \u0627\u062b\u0646\u064a\u0646 \u0645\u0646 \u0627\u0644\u0645\u0633\u062a\u0646\u062f\u0627\u062a.",
    "12 \u064a\u0646\u0627\u064a\u0631 2027 \u0627\u062b\u0646\u064a\u0646 \u0645\u0646 \u0627\u0644\u0645\u0633\u062a\u0646\u062f\u0627\u062a.",
    "\u0627\u062b\u0646\u064a\u0646 12 \u064a\u0646\u0627\u064a\u0631 2027.",
])
def test_arabic_article_less_right_weekday_or_the_number_two_gets_none(answer):
    assert wd(answer, "ar") == ""


# Topol (13 Dec 2026): the weekday before the date, bold, with "\u060c \u0648\u0630\u0644\u0643 \u064a\u0648\u0645" between; 21 Jan 2027 is a Thursday
AR_TRIP = ("\u062a\u064f\u0642\u0627\u0645 \u0631\u062d\u0644\u0629 \u0633\u0644\u0645\u0649 \u0627\u0644\u0645\u062f\u0631\u0633\u064a\u0629 "
           "\u064a\u0648\u0645 **{day}**\u060c \u0648\u0630\u0644\u0643 \u064a\u0648\u0645 **21 \u064a\u0646\u0627\u064a\u0631 2027**.")


def test_arabic_weekday_before_the_date_with_that_is_on_the_day():
    answer = AR_TRIP.format(day="\u0627\u0644\u0623\u062d\u062f")
    line = wd(answer, "ar")
    assert line.startswith("\n\n**\u062a\u0635\u062d\u064a\u062d:** 21 \u064a\u0646\u0627\u064a\u0631 2027 ")
    assert line.endswith("\u064a\u0648\u0645 \u0627\u0644\u062e\u0645\u064a\u0633.")
    assert date_check.strip(answer + line) == answer
    assert wd(AR_TRIP.format(day="\u0627\u0644\u062e\u0645\u064a\u0633"), "ar") == ""


def test_turkish_weekday_behind_the_date():
    assert wd("Süre 13 Şubat 2027 Cuma günü biter.", "tr") == \
        "\n\n**Düzeltme:** 13 Şubat 2027 bir Cumartesi günüdür."
    assert wd("Süre 13 Şubat 2027 Cumartesi günü biter.", "tr") == ""


def test_a_weekday_not_beside_the_date_is_left_alone():
    assert wd("Rufen Sie am Montag an. Der Termin ist am 25.12.2026.", "de") == ""
    assert wd("Montags ist das Büro zu; Frist 25.12.2026.", "de") == ""


def test_a_yearless_date_whose_weekday_fits_another_near_year_is_left_alone():
    # 10 June 2026 (a Wednesday) and 10 June 2027 (a Thursday) are both about half a year from today: no year is clear
    assert wd("June 10 is a Wednesday.", "en") == ""
    assert wd("June 10 is a Thursday.", "en") == ""
    assert wd("June 10 is a Monday.", "en") == "\n\n**Correction:** June 10 is a Thursday."


def test_weekday_and_result_date_lines_come_together_and_are_stripped():
    answer = ("Die K\u00fcndigungsfrist betr\u00e4gt 3 Monate. Wenn Sie heute k\u00fcndigen, endet sie am Montag, "
              "20.03.2027.")
    out = date_check.check(answer, prompt(DE_Q, DE_CONTRACT), DE_Q, DE_CONTRACT, TODAY, "de")
    assert out.startswith("\n\n**Korrektur:** Nach den Daten") and out.endswith("Der 20.03.2027 ist ein Samstag.")
    assert date_check.strip(answer + out) == answer
    assert replaced_notice.strip(answer + out) == answer


# ---- MSI 2.8.1-beta.4 (13 Dec 2026): a bold date, "which is a", and a date that does not exist -----------------------

LILY = ("Lily's school trip is on a Monday. According to the letter from Oakfield Primary School (08_school_letter.txt), "
        "the trip to the Northern Discovery Museum is scheduled for **21 January 2027**, which is a Monday.")


def test_msi_beta4_bold_date_which_is_a_monday_gets_the_correction():
    # 21 January 2027 is a Thursday
    assert wd(LILY, "en") == "\n\n**Correction:** 21 January 2027 is a Thursday."


@pytest.mark.parametrize("answer", [
    "The trip is on **21 January 2027** (Monday).",
    "The trip is on __21 January 2027__, which is a Monday.",
    "The trip is on **Monday**, 21 January 2027.",
    "The trip is on **Monday, 21 January 2027**.",
    "The trip is on *21 January 2027*, a **Monday**.",
    "The trip is on 21 January 2027, which falls on a Monday.",
    "The trip is on 21 January 2027, that is a Monday.",
    "The trip is on January 21, 2027, which will be a Monday.",
])
def test_english_bold_and_relative_clause_variants(answer):
    out = wd(answer, "en")
    assert out.startswith("\n\n**Correction:** ") and out.endswith(" is a Thursday.") and "*" not in out[18:], out


def test_english_bold_variants_quote_the_date_without_the_stars():
    assert wd("The trip is on **21 January 2027**, which is a Monday.", "en") == \
        "\n\n**Correction:** 21 January 2027 is a Thursday."
    assert wd("The trip is on **Monday**, **21 January 2027**.", "en") == \
        "\n\n**Correction:** 21 January 2027 is a Thursday."


def test_a_right_weekday_beside_a_bold_date_gets_none():
    assert wd("The trip is on **21 January 2027**, which is a Thursday.", "en") == ""
    assert wd("The trip is on **Thursday, 21 January 2027**.", "en") == ""
    assert wd("Die Fahrt ist am **21.01.2027**, also ein **Donnerstag**.", "de") == ""


@pytest.mark.parametrize("lang,answer,right", [
    ("de", "Der Ausflug ist am 21.01.2027, also ein Montag.", "Donnerstag"),
    ("de", "Der Ausflug ist am **21. Januar 2027**, welcher ein Montag ist.", "Donnerstag"),
    ("de", "Der Ausflug ist am 21.01.2027, der ein Montag ist.", "Donnerstag"),
    ("de", "Der Ausflug ist am 21.01.2027, ein Montag.", "Donnerstag"),
    ("fr", "La sortie a lieu le **21 janvier 2027**, qui est un lundi.", "jeudi"),
    ("fr", "La sortie a lieu le 21 janvier 2027, soit un lundi.", "jeudi"),
    ("es", "La excursión es el 21 de enero de 2027, que es lunes.", "jueves"),
    ("es", "La excursión es el **21 de enero de 2027**, que cae en lunes.", "jueves"),
    ("it", "La gita è il 21 gennaio 2027, che è un lunedì.", "giovedì"),
    ("it", "La gita è il **21 gennaio 2027**, cioè un lunedì.", "giovedì"),
])
def test_relative_clause_forms_in_five_languages(lang, answer, right):
    out = wd(answer, lang)
    assert out.startswith("\n\n**") and right.lower() in out.lower(), out


def test_msi_beta4_date_that_does_not_exist_gets_one_line():
    answer = ("Please send the signed form by **31 June 2027**. The school also asks for the payment by **31 June 2027**.")
    assert wd(answer, "en") == "\n\n**Correction:** 31 June 2027 does not exist; June has 30 days."
    assert date_check.strip(answer + wd(answer, "en")) == answer
    assert replaced_notice.strip(answer + wd(answer, "en")) == answer


def test_a_date_that_does_not_exist_without_a_year():
    assert wd("Pay by 31 June.", "en") == "\n\n**Correction:** 31 June does not exist; June has 30 days."
    assert wd("Pay by June 31st.", "en") == "\n\n**Correction:** June 31st does not exist; June has 30 days."
    assert wd("Pay by 30 June or 31 July.", "en") == ""


def test_29_february_only_in_a_year_that_is_no_leap_year():
    assert wd("The deadline is 29 February 2028.", "en") == ""
    assert wd("The deadline is 29 February 2027.", "en") == \
        "\n\n**Correction:** 29 February 2027 does not exist; February has 28 days."
    # without a year: 2025, 2026 and 2027 are no leap years
    assert wd("The deadline is 29 February.", "en") == \
        "\n\n**Correction:** 29 February does not exist; February has 28 days."
    assert wd("The deadline is 29 February.", "en", today=date(2027, 12, 1)) == ""  # 2028 is near


def test_dates_that_do_not_exist_in_other_languages_and_one_line_for_several():
    assert wd("Frist: 31. Juni 2027 und 30. Februar 2027.", "de") == \
        "\n\n**Korrektur:** Den 31. Juni 2027 gibt es nicht; der Juni hat 30 Tage. Den 30. Februar 2027 gibt es " \
        "nicht; der Februar hat 28 Tage."
    assert wd("Plazo: 31 de abril de 2027.", "es") == \
        "\n\n**Corrección:** el 31 de abril de 2027 no existe; abril tiene 30 días."
    assert wd("截止日期：2027年6月31日。", "zh") == "\n\n**更正：**2027年6月31日不存在，6月只有30天。"
    out = wd("31 Haziran 2027", "tr")
    assert out == "\n\n**Düzeltme:** 31 Haziran 2027 diye bir tarih yoktur; Haziran 30 gün çeker."


@pytest.mark.parametrize("lang", ["en", "de", "fr", "es", "it", "tr", "ar", "fa", "zh", "ja"])
def test_the_missing_date_line_in_every_language_is_stripped(lang):
    answer = "Deadline: 2027年6月31日." if lang in ("zh", "ja") else "Deadline: 31 June 2027."
    out = date_check.missing_line(answer, TODAY, lang)
    assert out.startswith("\n\n**") and ("31" in out)
    assert date_check.strip(answer + out) == answer
    assert replaced_notice.strip(answer + out) == answer


def test_weekday_and_missing_date_lines_together_are_stripped():
    answer = "The trip is on **21 January 2027**, which is a Monday; pay by 31 June 2027."
    out = wd(answer, "en")
    assert out == ("\n\n**Correction:** 21 January 2027 is a Thursday.\n\n**Correction:** 31 June 2027 does not exist; "
                   "June has 30 days.")
    assert date_check.strip(answer + out) == answer
    assert replaced_notice.strip(answer + out) == answer


def test_snake_case_words_are_no_emphasis():
    assert date_check._unmarked("file_name **x** __y__") == "file_name   x     y  "


# MSI, 2.8.1-beta.4, English Q15: the weekday in the next sentence points back to the date (12 Jan 2027 is a Tuesday)
@pytest.mark.parametrize("lang,answer,line", [
    ("en", "Your follow-up blood test is scheduled for 12 January 2027. According to the calendar, this date falls "
           "on a Sunday.", "\n\n**Correction:** 12 January 2027 is a Tuesday."),
    ("en", "The test is on **12 January 2027**. That day is a **Sunday**.",
     "\n\n**Correction:** 12 January 2027 is a Tuesday."),
    ("de", "Der Termin ist am 12.01.2027. Dieser Tag ist ein Sonntag.",
     "\n\n**Korrektur:** Der 12.01.2027 ist ein Dienstag."),
    ("fr", "Le rendez-vous est le 12 janvier 2027. Cette date tombe un dimanche.",
     "\n\n**Correction :** le 12 janvier 2027 est un mardi."),
    ("es", "La cita es el 12 de enero de 2027. Ese día es domingo.",
     "\n\n**Corrección:** el 12 de enero de 2027 es martes."),
])
def test_weekday_in_the_next_sentence_that_points_back(lang, answer, line):
    assert wd(answer, lang) == line
    assert date_check.strip(answer + line) == answer


@pytest.mark.parametrize("answer", [
    # the right weekday
    "Your follow-up blood test is scheduled for 12 January 2027. According to the calendar, this date falls on a "
    "Tuesday.",
    # two dates in the sentence before: which one is meant is not clear
    "The test moved from 5 January 2027 to 12 January 2027. This date falls on a Sunday.",
    # a date in the next sentence itself
    "The test is on 12 January 2027. The results follow on 20 January 2027, it is a Sunday.",
    # no back-reference
    "The test is on 12 January 2027. Bring your card on Sunday.",
])
def test_weekday_in_the_next_sentence_left_alone(answer):
    assert wd(answer, "en") == ""


# MSI (13 Dec 2026), Turkish: "tarihinde, haftanın <weekday> günü" behind the date (12 Jan 2027 is a Tuesday)
def test_turkish_weekday_after_tarihinde():
    answer = "Kan tahliliniz 12 Ocak 2027 tarihinde, haftanın Perşembe günü saat 09.20'de yapılacaktır."
    line = wd(answer, "tr")
    assert line == "\n\n**Düzeltme:** 12 Ocak 2027 bir Salı günüdür."
    assert date_check.strip(answer + line) == answer
    assert wd("Randevu 12 Ocak 2027 tarihinde Perşembe günü.", "tr") == line
    assert wd(answer.replace("Perşembe", "Salı"), "tr") == ""
    assert wd("Belge 12 Ocak 2027 tarihinde, Perşembe sabahı gönderildi.", "tr") == ""  # no "günü": left alone
