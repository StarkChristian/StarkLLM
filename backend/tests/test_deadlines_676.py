"""#676, tablet round of 16 Dec 2026: the overdue list held the booking dates of a bank statement (01.11, 03.11, 05.11,
10.11 of 03_bank_statement_2026-11.txt) and the day a contract was signed (16.02.2026), and "Welche Fristen stehen
diese Woche an?" on 16 Dec listed items 23 to 46 days away while the ones due on 16 and 22 Dec were missed.

The letters are the everyday kit's (eval-scenarios/everyday-v1.1, all ten languages): the employment contract, the
payslip, the bank statement, the tax notice and the traffic fine, in fixtures/deadlines_676/kit.json (escaped, so the
Arabic and Persian letters stay out of the code, scripts/check-languages.py)."""
import json
import os
from datetime import date

import pytest

from app.api import chat as chat_api
from app.api import dashboard
from app.api.dashboard import dates_of_letters
from app.services import date_list
from app.services.dates_service import find_dates
from app.services.deadlines_service import build_deadlines
from app.services.facts_service import document_facts
from app.services.payments_overview import asked_period

TODAY = date(2026, 12, 16)  # a Wednesday, the day of the tablet round
ADDED = "2026-12-16"
LANGS = ("en", "de", "es", "fr", "it", "tr", "zh", "ja", "ar", "fa")
KIT = json.load(open(os.path.join(os.path.dirname(__file__), "fixtures", "deadlines_676", "kit.json"), encoding="utf-8"))
NOTHING_DONE = {"dates": set(), "letters": set()}


def _inbox(lang):
    docs = [{"scope": "ws", "id": i + 1, "workspace_id": 1, "filename": name, "file_type": "txt", "added": ADDED,
             "status": "new", "facts": document_facts({1: text}, filename=name, added=ADDED)}
            for i, (name, text) in enumerate(sorted(KIT[lang].items()))]
    return {"documents": docs}


@pytest.fixture(scope="module")
def deadlines():
    return {lang: build_deadlines(_inbox(lang), TODAY.isoformat()) for lang in LANGS}


@pytest.mark.parametrize("lang", LANGS)
def test_the_rows_of_a_bank_statement_are_no_deadlines(lang, deadlines):
    assert [d["date"] for d in deadlines[lang] if d["filename"].startswith("03_bank_statement")] == []


def test_the_chinese_statement_rows_were_the_overdue_items_of_the_tablet():
    text = KIT["zh"]["03_bank_statement_2026-11.txt"]
    assert "2026-11-01" in text and "2026-11-10" in text
    assert [f.date for f in find_dates(text, reference=TODAY)] == []
    # a plan of future instalments is a table of real due dates and stays
    plan = "\n".join(f"2027-0{m}-15  分期付款 第{m}期  1,000.00" for m in (1, 2, 3))
    assert [f.date for f in find_dates("请按以下计划付款：\n" + plan, reference=TODAY)] == ["2027-01-15", "2027-02-15", "2027-03-15"]


@pytest.mark.parametrize("lang", LANGS)
def test_the_day_a_contract_was_signed_is_no_deadline(lang, deadlines):
    signed = [d for d in deadlines[lang] if d["filename"].startswith("01_") and d["date"].startswith("2026-02")]
    assert signed == []


def test_a_day_to_sign_by_stays_a_deadline():
    found = find_dates("Bitte senden Sie den Vertrag unterschrieben bis zum 18.12.2026 zurück.", reference=TODAY)
    assert [(f.date, f.kind) for f in found] == [("2026-12-18", "deadline")]
    found = find_dates("Please return the signed consent form by 18 December 2026.", reference=TODAY)
    assert [f.date for f in found] == ["2026-12-18"]


def test_a_booking_or_value_date_is_no_deadline():
    for text in ("Buchungstag: 02.12.2026 Lastschrift 39,99 EUR", "Value date: 2 December 2026, direct debit £32.99",
                 "Valuta 02/12/2026 addebito SDD 49,90 EUR"):
        assert find_dates(text, reference=TODAY) == [], text


@pytest.mark.parametrize("lang", LANGS)
def test_the_pay_date_of_a_payslip_is_no_overdue_item(lang, deadlines):
    assert [d["date"] for d in deadlines[lang] if d["filename"].startswith("02_") and d["days"] < 0] == []


TAX_DUE = {"en": "2027-01-31", "de": "2026-12-28", "es": "2027-01-05", "fr": "2027-01-31", "it": "2027-01-31",
           "tr": "2027-01-29", "zh": "2027-01-31", "ja": "2027-01-29", "ar": "2027-01-31", "fa": "2027-01-31"}


@pytest.mark.parametrize("lang", LANGS)
def test_real_due_dates_stay(lang, deadlines):
    assert TAX_DUE[lang] in [d["date"] for d in deadlines[lang] if d["filename"].startswith("07_")]


def test_the_fine_due_today_is_due_today(deadlines):
    today = [d for d in deadlines["zh"] if d["date"] == "2026-12-16"]
    assert today and today[0]["state"] == "today" and today[0]["filename"].startswith("11_")


# ---------------------------------------------------------------- the rest of the kit's wrong items

FINE_DUE = {"en": ("2026-12-29", "Within 28 days of the date of this notice"),  # 1 Dec + 28 days
            "es": ("2026-12-21", "20 d\u00edas naturales"),  # from the day after the notification of 1 Dec
            "ar": ("2026-12-31", "30")}  # 30 days from the date of this notice, 1 Dec


@pytest.mark.parametrize("lang", sorted(FINE_DUE))
def test_a_fine_with_a_period_from_its_date_has_its_due_date(lang, deadlines):
    day, words = FINE_DUE[lang]
    fines = [d for d in deadlines[lang] if d["filename"].startswith("11_")]
    assert [d["date"] for d in fines] == [day] and words in fines[0]["text"]


@pytest.mark.parametrize("lang", LANGS)
def test_every_traffic_fine_has_a_day_to_act(lang, deadlines):
    assert any(d["filename"].startswith("11_") for d in deadlines[lang])


@pytest.mark.parametrize("lang", LANGS)
def test_a_tax_notice_counted_from_its_date_keeps_its_objection_day_once(lang, deadlines):
    tax = [(d["date"], d["kind"]) for d in deadlines[lang] if d["filename"].startswith("07_")]
    assert len(tax) == len(set(tax))


def test_the_terms_of_a_contract_are_no_deadlines(deadlines):
    for lang in LANGS:  # "Minimum term: 24 months (until 31 July 2027)", "Se il contratto cessa prima del 31 luglio 2027"
        assert [d["date"] for d in deadlines[lang] if d["filename"].startswith("04_")] == [], lang
    # zh: "\u5176\u4e2d\u8bd5\u7528\u671f\u516d\u4e2a\u6708\uff0c\u81ea2026\u5e743\u67081\u65e5\u8d77\u81f32026\u5e748\u670831\u65e5\u6b62", the contract until 2029; fa: the leave year
    for lang in LANGS:
        assert [d["date"] for d in deadlines[lang] if d["filename"].startswith("01_")] == [], lang


def test_a_day_to_give_notice_of_a_contract_stays():
    found = find_dates("Minimum term: 24 months. To end the contract at the end of the minimum term, cancel by 30 June 2027.",
                       reference=TODAY)
    assert [f.date for f in found] == ["2027-06-30"]
    found = find_dates("\u53d7\u4ed8\u671f\u9593\uff1a2026\u5e7412\u67081\u65e5\u304b\u30892026\u5e7412\u670818\u65e5\u307e\u3067\u306b\u304a\u7533\u3057\u8fbc\u307f\u304f\u3060\u3055\u3044\u3002",
                       reference=TODAY)  # "...\u304b\u3089 ... \u307e\u3067\u306b": a day to apply by
    assert "2026-12-18" in [f.date for f in found]


def test_a_sick_note_range_and_a_mail_header_are_no_deadlines(deadlines):
    ja = [d for d in deadlines["ja"] if d["filename"][:2] in ("06", "12")]
    assert [d["date"] for d in ja if d["date"] < "2026-12-16"] == []
    assert find_dates("From: billing@example.com\nTo: anna@example.com\nDate: 6 December 2026\nSubject: Payment failed\n\n"
                      "Please pay the amount of \u00a312.00.", reference=TODAY) == []


def test_the_reduced_fine_of_the_italian_letter_is_five_days_from_notification(deadlines):
    # "Pagamento ridotto del 30% entro 5 giorni dalla notifica ... cio\u00e8 entro il 6 dicembre 2026", notified 1 Dec:
    # the date is written in the letter and right; it has passed, so it is overdue
    it = {d["date"]: d for d in deadlines["it"] if d["filename"].startswith("11_")}
    assert set(it) == {"2026-12-06", "2027-01-30"} and it["2026-12-06"]["state"] == "overdue"
    assert "6 dicembre 2026" in KIT["it"]["11_traffic_fine.txt"] and "Data di notifica: 1 dicembre 2026" in KIT["it"]["11_traffic_fine.txt"]


def test_a_scanned_payslip_with_ocr_errors_is_a_record(deadlines):
    assert "P\u00e9ri0de" in KIT["fr"]["14_payslip_2026-10_scan.txt"]
    assert [d["date"] for d in deadlines["fr"] if d["filename"].startswith("14_")] == []


def test_going_somewhere_is_no_by_in_chinese_and_japanese(deadlines):
    # zh 08: "五年级将于2027年1月21日前往绍兴…" is the day of the trip ("前往" = go to), not "by 21 January"
    assert "2027年1月21日前往" in KIT["zh"]["08_school_letter.txt"]
    assert [d for d in deadlines["zh"] if d["filename"].startswith("08_") and d["date"] == "2027-01-21"] == []
    assert find_dates("五年级将于2027年1月21日前往科技馆开展研学活动。", reference=TODAY) == []
    assert [f.date for f in find_dates("请于2027年1月21日前缴纳费用。", reference=TODAY)] == ["2027-01-21"]
    assert find_dates("前回のお知らせ（2027年1月10日）をご確認ください。", reference=TODAY) == []
    assert find_dates("前年の2027年1月10日の記録です。", reference=TODAY) == []


def test_the_day_a_policy_renews_is_no_deadline_but_the_day_to_cancel_is(deadlines):
    tr = {d["date"] for d in deadlines["tr"] if d["filename"].startswith("05_")}
    assert "2027-01-01" not in tr and "2027-01-31" in tr  # "İptal talebinizin en geç 31 Ocak 2027 tarihine kadar"
    assert "2027-01-01" not in {d["date"] for d in deadlines["en"] if d["filename"].startswith("05_")}
    assert find_dates("Your contract renews automatically on 1 March 2027.", reference=TODAY) == []
    assert [f.date for f in find_dates("To stop the renewal, cancel by 1 March 2027.", reference=TODAY)] == ["2027-03-01"]


def test_what_the_renewal_and_term_rules_leave_alone():
    # a renewal that charges money is a payment, "renew by" is a task, a cancelled contract keeps its last day
    assert [(f.date, f.kind) for f in find_dates("Your subscription renews on 1 December 2027 for EUR 9.99.",
                                                 reference=TODAY)] == [("2027-12-01", "payment")]
    assert [f.date for f in find_dates("Certificate expires on 1 March 2027, renew by then.", reference=TODAY)] == ["2027-03-01"]
    assert [f.date for f in find_dates("Wir best\u00e4tigen Ihre K\u00fcndigung. Ihr Vertrag endet zum 5. Januar 2027.",
                                       reference=TODAY)] == ["2027-01-05"]
    assert [f.date for f in find_dates("Abbuchungsdatum: 15.01.2027", reference=TODAY)] == ["2027-01-15"]


@pytest.mark.parametrize("lang", ("en", "es"))
def test_a_price_rise_every_year_is_no_deadline_or_payment(lang, deadlines):
    # "On 1 April each year your monthly price will rise by a fixed amount", "El 1 de abril de cada año su cuota mensual aumentará"
    assert [d["date"] for d in deadlines[lang] if d["filename"].startswith("15_") and d["date"] == "2027-04-01"] == []


WINDOWS = {  # a window to act in: its end is the day to act by
    "de": ("Sie können vom 4. Januar 2027 bis 15. Januar 2027 Einspruch einlegen.", "2027-01-15"),
    "de_apply": ("Die Anmeldung zum Kurs ist vom 4. Januar bis 22. Januar 2027 möglich.", "2027-01-22"),
    "fa": ("\u0644\u0637\u0641\u0627\u064b \u0645\u0628\u0644\u063a \u0631\u0627 \u0627\u0632 \u06f1 \u062f\u06cc \u06f1\u06f4\u06f0\u06f5 "
           "\u062a\u0627 \u06f1\u06f5 \u062f\u06cc \u06f1\u06f4\u06f0\u06f5 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f.", "2027-01-05"),
    "ar": ("\u064a\u0631\u062c\u0649 \u062a\u0642\u062f\u064a\u0645 \u0627\u0644\u0627\u0639\u062a\u0631\u0627\u0636 \u0645\u0646 5 \u064a\u0646\u0627\u064a\u0631 2027 "
           "\u0625\u0644\u0649 20 \u064a\u0646\u0627\u064a\u0631 2027.", "2027-01-20"),
}


@pytest.mark.parametrize("case", sorted(WINDOWS))
def test_a_window_to_act_in_keeps_its_end_as_the_deadline(case):
    text, end = WINDOWS[case]
    assert [f.date for f in find_dates(text, reference=TODAY)] == [end]


def test_a_period_that_is_no_window_to_act_keeps_no_end():
    assert find_dates("Abrechnungszeitraum vom 1. November 2026 bis 30. November 2026. Bitte zahlen Sie den Betrag.",
                      reference=TODAY) == []
    leave = "\u0625\u062c\u0627\u0632\u0629 \u0645\u0631\u0636\u064a\u0629 \u0645\u0646 5 \u064a\u0646\u0627\u064a\u0631 2027 \u0625\u0644\u0649 20 \u064a\u0646\u0627\u064a\u0631 2027."
    assert find_dates(leave, reference=TODAY) == []


# ---------------------------------------------------------------- "this week"

THIS_WEEK = {
    "de": "Welche Fristen stehen diese Woche an?", "en": "What deadlines are coming up this week?",
    "fr": "Quelles échéances ai-je cette semaine ?", "es": "¿Qué plazos vencen esta semana?",
    "it": "Quali scadenze ho questa settimana?", "tr": "Bu hafta hangi son tarihler var?",
    "zh": "这周有哪些截止日期？", "ja": "今週の期限は何ですか？",
    "ar": "\u0645\u0627 \u0627\u0644\u0645\u0648\u0627\u0639\u064a\u062f \u0627\u0644\u0646\u0647\u0627\u0626\u064a\u0629 \u0647\u0630\u0627 \u0627\u0644\u0623\u0633\u0628\u0648\u0639\u061f",
    "fa": "\u0627\u06cc\u0646 \u0647\u0641\u062a\u0647 \u0686\u0647 \u0645\u0647\u0644\u062a\u200c\u0647\u0627\u06cc\u06cc \u062f\u0627\u0631\u0645\u061f",
}
NEXT_WEEK = {
    "de": "Was ist nächste Woche fällig?", "en": "What is due next week?", "fr": "Que dois-je payer la semaine prochaine ?",
    "es": "¿Qué tengo que pagar la próxima semana?", "it": "Cosa devo pagare la prossima settimana?",
    "tr": "Gelecek hafta ne ödemem gerekiyor?", "zh": "下周要付什么？",
    "ja": "来週の支払いは？",
    "ar": "\u0645\u0627\u0630\u0627 \u064a\u062c\u0628 \u0623\u0646 \u0623\u062f\u0641\u0639 \u0627\u0644\u0623\u0633\u0628\u0648\u0639 \u0627\u0644\u0642\u0627\u062f\u0645\u061f",
    "fa": "\u0647\u0641\u062a\u0647 \u0622\u06cc\u0646\u062f\u0647 \u0686\u0647 \u067e\u0631\u062f\u0627\u062e\u062a\u06cc \u062f\u0627\u0631\u0645\u061f",
}


@pytest.mark.parametrize("lang", LANGS)
def test_this_week_is_today_and_the_six_days_after(lang):
    assert asked_period(THIS_WEEK[lang], TODAY) == (date(2026, 12, 16), date(2026, 12, 22), "week")


@pytest.mark.parametrize("lang", LANGS)
def test_next_week_is_the_calendar_week_after(lang):
    week = (date(2026, 12, 19), date(2026, 12, 25)) if lang in ("ar", "fa") else (date(2026, 12, 21), date(2026, 12, 27))
    assert asked_period(NEXT_WEEK[lang], TODAY) == (*week, "week")


def test_a_question_about_the_past_week_and_about_no_week():
    assert asked_period("Was musste ich diese Woche zahlen?", TODAY) == (date(2026, 12, 14), date(2026, 12, 16), "week")
    assert asked_period("Was muss ich bezahlen?", TODAY) is None
    assert asked_period("Was muss ich im Januar zahlen?", TODAY)[2] == "month"


def _dated(day, name):
    return {"date": day, "kind": "deadline", "filename": name, "text": f"Bitte zahlen Sie bis zum {day}."}


def test_the_dates_list_of_a_week_question_holds_only_that_week():
    dates = [_dated("2026-11-01", "old.pdf"), _dated("2026-12-16", "fine.pdf"), _dated("2026-12-22", "school.pdf"),
             _dated("2027-01-08", "energy.pdf"), _dated("2027-01-31", "tax.pdf")]
    block = date_list.for_period(TODAY, dates, THIS_WEEK["de"], 40)
    assert "ASKED PERIOD: 2026-12-16 (Wed) to 2026-12-22 (Tue)" in block
    assert "fine.pdf" in block and "school.pdf" in block and "(Wed, today)" in block
    assert "old.pdf" not in block and "energy.pdf" not in block and "tax.pdf" not in block
    nothing = date_list.for_period(TODAY, dates[3:], NEXT_WEEK["de"], 40)
    assert "No letter has a date in this period" in nothing and "energy.pdf" in nothing
    assert date_list.for_period(TODAY, dates, "Wann ist mein Termin?", 40) == date_list.dates_block(TODAY, dates)


def test_the_week_question_of_the_tablet_gets_the_week_of_the_letters(monkeypatch):
    names = [f"{lang}_{name}" for lang in ("zh", "tr") for name in KIT[lang]]
    items = [{"scope": "ws", "id": i + 1, "workspace_id": 1, "filename": n, "file_type": "txt", "added": ADDED}
             for i, n in enumerate(names)]
    pages = [{1: KIT[n[:2]][n[3:]]} for n in names]

    def fake(*a, **k):
        return TODAY, items, dates_of_letters(items, pages, {}, TODAY, k.get("past_days", 14),
                                              NOTHING_DONE if k.get("with_overdue") else None)

    monkeypatch.setattr(dashboard, "document_dates", fake)
    block, _ = chat_api._dates_section(None, 1, 1, False, THIS_WEEK["de"], True, TODAY, "de")
    period = block.split("ALL LETTERS:")[0]
    assert "ASKED PERIOD: 16.12.2026 to 22.12.2026" in period
    assert "zh_11_traffic_fine.txt" in period  # due on 16 Dec, today
    assert "03_bank_statement" not in period and "08.01.2027" not in period
    # the statement is still one of the letters, with no date to act on
    assert "zh_03_bank_statement_2026-11.txt | sender=" in block and "no_due_date=yes" in block
