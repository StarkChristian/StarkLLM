"""2.8.1: the result date of a notice question, checked in the answer against the DATE FACTS (services/date_check.py).

Kit 2.8.1 on Topol (qwen3:14b, 2.8.1-beta.3, 13 Dec 2026), Arabic Q5: the contract gives two months' notice, the DATE
FACTS said "+ 2 months = Saturday, 13 February 2027", the answer said "two months from today" and then 20 February 2027.
Now a correction line follows such an answer, by rule and in its language. Negative controls: the right date in any
form, today, the start date and the date of another letter, several possible dates, a period in days. The contracts
are the kit's (tests/fixtures/kit281; the Arabic one from the kit Topol used); everything is invented. No network, no
model."""
from datetime import date
from pathlib import Path

import pytest

from app.services import date_check, date_facts, replaced_notice, weekday_calendar

FIX = Path(__file__).parent / "fixtures" / "kit281"
TODAY = date(2026, 12, 13)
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

AR_Q = ("إذا أرسلت إشعار الإنهاء "
        "اليوم، متى تنتهي مدة "
        "الإشعار؟")
# "According to the contract the notice period is two months from today, so it ends on <date>."
AR_A = ("وفقًا للعقد، مدة الإشعار "
        "المسبق شهران من اليوم، "
        "فتنتهي مدة الإشعار في {}.")
AR_FEB = "فبراير"
AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def test_the_date_facts_of_the_arabic_kit_say_13_february():
    p = prompt(AR_Q, contract("ar"))
    assert "notice period of the documents" in p and "Saturday, 13 February 2027" in p
    assert date_check.expected(p, AR_Q) == (date(2027, 2, 13), "notice")


def test_arabic_20_february_in_arabic_indic_digits_gets_the_correction():
    answer = AR_A.format(f"20 {AR_FEB} 2027".translate(AR_DIGITS))
    out = note(AR_Q, contract("ar"), answer, "ar")
    assert out.startswith("\n\n**تصحيح:**")
    assert f"13 {AR_FEB} 2027" in out and "السبت" in out  # Saturday
    assert f"20 {AR_FEB}" not in out


def test_arabic_11_february_of_beta2_gets_the_correction_too():
    assert note(AR_Q, contract("ar"), AR_A.format(f"11 {AR_FEB} 2027"), "ar")


def test_arabic_right_date_in_any_digits_gets_none():
    for written in (f"13 {AR_FEB} 2027", f"13 {AR_FEB} 2027".translate(AR_DIGITS), "13/02/2027", "2027-02-13"):
        assert note(AR_Q, contract("ar"), AR_A.format(written), "ar") == "", written


def test_arabic_hijri_form_of_the_right_day_gets_none():
    # the answer names the result in the Islamic calendar only, a day apart by sighting: not corrected
    hy, hm, hd, _ = date_facts._islamic(date(2027, 2, 13))
    hijri = f"{hd + 1} {date_facts.ISLAMIC_MONTHS[hm - 1]} {hy}"
    assert note(AR_Q, contract("ar"), AR_A.format(hijri), "ar") == ""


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

FA_CONTRACT = ("قرارداد اجاره\n"
               "مدت پیش‌آگهی فسخ: دو ماه\n"
               "تاریخ امضا: ۱ فروردین ۱۴۰۴\n")
FA_Q = ("اگر امروز قرارداد را فسخ "
        "کنم، مهلت پیش‌آگهی کی "
        "تمام می‌شود؟")
FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
BAHMAN = "بهمن"
# "By the contract the notice period is two months; it ends on <date>."
FA_A = ("طبق قرارداد مدت پیش‌آگهی "
        "دو ماه است؛ این مهلت در {} "
        "تمام می‌شود.")


def test_persian_date_facts_count_two_solar_months():
    # 22 Azar 1405 + 2 months = 22 Bahman 1405 = 11 February 2027
    assert date_check.expected(prompt(FA_Q, FA_CONTRACT), FA_Q) == (date(2027, 2, 11), "notice")


def test_persian_wrong_solar_date_gets_the_correction_in_the_solar_calendar():
    out = note(FA_Q, FA_CONTRACT, FA_A.format(f"29 {BAHMAN} 1405".translate(FA_DIGITS)), "fa")
    assert out.startswith("\n\n**اصلاح:**")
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
