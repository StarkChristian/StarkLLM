"""Quality review of 30 Nov 2026, the findings about amounts: A7 (overdue for months), A8 (refunds), A9 (the asked year),
A10/A11 (the package for the tax advisor), A12 (the cut list), A14 (calendar file in every UI language), A30 (the day a
document was added). All letters, names and firms are invented."""
import io
import os
import re
import time
from datetime import date
from decimal import Decimal

import pytest
from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.api import chat as chat_api
from app.api import dashboard
from app.api.dashboard import CALENDAR_LANG, dates_calendar, dates_of_letters, mark_incoming
from app.main import app
from app.services import bill_identity, tax_pack
from app.services.deadlines_service import LABELS, build_deadlines, deadlines_calendar
from app.services.facts_service import document_facts
from app.services.money_direction import amount_value, date_is_incoming, is_debit, is_incoming
from app.services.payments_overview import (
    asked_period, due_in_period, is_money_due, is_payment_question, letter_rows, overview_block,
)

TODAY = date(2026, 11, 30)
client = TestClient(app)
NOTHING_DONE = {"dates": set(), "letters": set()}


def _items(texts, added="2026-11-03"):
    items = [{"scope": "ws", "id": i + 1, "workspace_id": 1, "filename": name, "file_type": "pdf", "added": added}
             for i, name in enumerate(texts)]
    return items, [{1: t} for t in texts.values()]


def _rows(texts, today=TODAY, decided=None, past_days=14):
    items, pages = _items(texts)
    return letter_rows(items, dates_of_letters(items, pages, {}, today, past_days, decided))


def _pack(texts, year=2026, lang="de"):
    items, pages = _items(texts)
    for i, item in enumerate(items):
        item["added"] = f"2026-11-{i + 1:02d}"
    rows, _ = tax_pack.build_rows(items, pages, [False] * len(items), document_facts, year, [1], False, lang, TODAY.isoformat())
    return {r["filename"]: r for r in rows}


def _sums(rows, part="sums"):
    out = {}
    for t in tax_pack.totals(list(rows.values())):
        for cur, v in t[part].items():
            out[cur] = out.get(cur, Decimal(0)) + v
    return {k: str(v) for k, v in out.items()}


# ---------------------------------------------------------------- A8: a refund is no payment to make

REFUNDS = [
    ("Ihr Guthaben von 123,45 EUR erstatten wir Ihnen bis zum 15.12.2026.", "123,45 EUR"),
    ("Gutschrift: -50,00 EUR, Auszahlung bis 15.12.2026.", "50,00 EUR"),
    ("Wir erstatten Ihnen 80,00 EUR bis zum 15.12.2026.", "80,00 EUR"),
    ("Den Betrag von 80,00 EUR überweisen wir Ihnen bis zum 15.12.2026.", "80,00 EUR"),
    ("We will refund £50.00 to your account by 15 December 2026.", "50.00 GBP"),
    ("Your credit balance of £50.00 will be refunded by 15 December 2026.", "50.00 GBP"),
    ("Le devolveremos 45,00 EUR antes del 15/12/2026.", "45,00 EUR"),
    ("Nous vous rembourserons 45,00 EUR avant le 15/12/2026.", "45,00 EUR"),
    ("Le rimborseremo 45,00 EUR entro il 15/12/2026.", "45,00 EUR"),
    ("450,00 TL 15.12.2026 tarihine kadar hesabınıza iade edilecektir.", "450,00 TRY"),
    ("我们将于2026年12月15日前退还您 300.00 元。", "300.00 CNY"),
    ("2026年12月15日までに 5,000円を返金いたします。", "5,000 JPY"),
    ("\u0633\u064a\u062a\u0645 \u0631\u062f \u0645\u0628\u0644\u063a 500 \u0631\u064a\u0627\u0644 \u0625\u0644\u0649 \u062d\u0633\u0627\u0628\u0643\u0645 \u0642\u0628\u0644 15/12/2026.", "500 SAR"),
    ("\u0645\u0628\u0644\u063a \u06f5\u06f0\u06f0\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644 \u062a\u0627 \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f2\u06f4 \u0628\u0647 \u062d\u0633\u0627\u0628 \u0634\u0645\u0627 \u0628\u0627\u0632\u06af\u0631\u062f\u0627\u0646\u062f\u0647 \u0645\u06cc\u200c\u0634\u0648\u062f.", "500,000 IRR"),
]

# sentences with a word of a refund that are still payments
BILLS = [
    ("Nach Verrechnung mit Ihrem Guthaben zahlen Sie bitte 70,00 EUR bis zum 15.12.2026.", "70,00 EUR"),
    ("Rechnungsbetrag 120,00 EUR abzüglich Gutschrift 20,00 EUR, fällig am 15.12.2026.", "20,00 EUR"),
    ("Die Kaution von 500,00 EUR ist bis zum 15.12.2026 fällig und wird bei Auszug erstattet.", "500,00 EUR"),
    ("Die zu viel gezahlten 200,00 EUR sind bis zum 15.12.2026 zu erstatten.", "200,00 EUR"),
    ("Bitte erstatten Sie uns 200,00 EUR bis zum 15.12.2026.", "200,00 EUR"),
    ("The deposit of £200.00 is due by 15 December 2026 and will be refunded later.", "200.00 GBP"),
    ("Please pay £84.20 by 15 December 2026. This fee is non-refundable.", "84.20 GBP"),
    ("Veuillez nous rembourser 300,00 EUR avant le 15/12/2026.", "300,00 EUR"),
    ("Debe devolver 300,00 EUR antes del 15/12/2026.", "300,00 EUR"),
    ("Der Betrag von 84,20 EUR wird am 15.12.2026 von Ihrem Konto abgebucht.", "84,20 EUR"),
    ("请于2026年12月15日前缴纳 300.00 元，逾期不予退还。", "300.00 CNY"),
    ("\u0644\u0637\u0641\u0627\u064b \u0645\u0628\u0644\u063a \u06f5\u06f0\u06f0\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644 \u0631\u0627 \u062a\u0627 \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f2\u06f4 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f\u061b \u0627\u06cc\u0646 \u0645\u0628\u0644\u063a \u0642\u0627\u0628\u0644 \u0627\u0633\u062a\u0631\u062f\u0627\u062f \u0646\u06cc\u0633\u062a.", "500,000 IRR"),
]


@pytest.mark.parametrize("text, amount", REFUNDS)
def test_money_the_user_gets_is_incoming_in_every_language(text, amount):
    assert is_incoming(text, amount)
    d = {"kind": "deadline", "date": "2026-12-15", "amount": amount, "text": text}
    assert date_is_incoming(d) and not is_money_due(d)


@pytest.mark.parametrize("text, amount", BILLS)
def test_a_payment_with_a_word_of_a_refund_stays_a_payment(text, amount):
    assert not is_incoming(text, amount)
    assert is_money_due({"kind": "deadline", "date": "2026-12-15", "amount": amount, "text": text})


def test_the_direction_can_stand_in_the_sentence_before():
    page = "Stadtwerke\nGuthaben: 123,45 EUR\nDer Betrag kommt bis zum 15.12.2026."
    d = {"kind": "deadline", "date": "2026-12-15", "amount": "123,45 EUR", "text": "Der Betrag kommt bis zum 15.12.2026.", "page": 1}
    assert mark_incoming([d], {1: page})[0]["incoming"]
    # not when the letter asks for money anywhere
    assert "incoming" not in mark_incoming([d], {1: page + "\nBitte zahlen Sie 20,00 EUR."})[0]


REFUND_LETTER = ("Stadtwerke Musterstadt GmbH\nJahresabrechnung\nMusterstadt, 03.11.2026\nKundennummer: 111-1\n\n"
                 "Ihr Guthaben von 123,45 EUR erstatten wir Ihnen bis zum 15.12.2026.\n")
BILL_LETTER = ("Zahnarztpraxis Dr. Weiß\nRechnung Nr. 4711\nMusterstadt, 03.11.2026\n\n"
               "Bitte zahlen Sie 80,00 EUR bis zum 20.12.2026.\n")


def test_the_chat_counts_only_the_bill_and_names_the_refund_apart():
    rows = _rows({"guthaben.pdf": REFUND_LETTER, "zahnarzt.pdf": BILL_LETTER})
    assert [x["row"]["filename"] for x in due_in_period(rows, date(2026, 12, 1), date(2026, 12, 31))] == ["zahnarzt.pdf"]
    block = overview_block(TODAY, rows, "de", message="Was muss ich im Dezember bezahlen?")
    assert "PAYMENTS DUE IN IT: 1" in block
    refund = [l for l in block.split("\n") if l.startswith("- file=guthaben.pdf")]
    assert refund and all("item=incoming_money" in l and "amount_to_receive=123,45 EUR" in l and " amount=" not in l for l in refund)


def test_the_calendar_calls_a_refund_incoming_money():
    items, pages = _items({"guthaben.pdf": REFUND_LETTER})
    dates = dates_of_letters(items, pages, {}, TODAY)
    ics = dates_calendar(TODAY, dates, "20261130T000000Z", "de")
    assert f"SUMMARY:{LABELS['de']['incoming']}: guthaben.pdf" in ics


# ---------------------------------------------------------------- A9: the year of the question

@pytest.mark.parametrize("question, first, last", [
    ("Was musste ich im Oktober 2026 zahlen?", "2026-10-01", "2026-10-31"),
    ("What do I have to pay in December 2027?", "2027-12-01", "2027-12-31"),
    ("What did I have to pay in December 2025?", "2025-12-01", "2025-12-31"),
    ("¿Qué tengo que pagar en diciembre de 2027?", "2027-12-01", "2027-12-31"),
    ("Que dois-je payer en décembre 2027 ?", "2027-12-01", "2027-12-31"),
    ("Cosa devo pagare a gennaio del 2028?", "2028-01-01", "2028-01-31"),
    ("2027 Aralık ayında ne ödemem gerekiyor?", "2027-12-01", "2027-12-31"),
    ("2027年12月に支払うものは何ですか？", "2027-12-01", "2027-12-31"),
    ("我2025年10月要付哪些钱？", "2025-10-01", "2025-10-31"),
    ("\u062f\u0631 \u062f\u06cc \u06f1\u06f4\u06f0\u06f6 \u0686\u0647 \u0628\u0627\u06cc\u062f \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u0645\u061f", "2027-12-22", "2028-01-20"),
    ("\u0645\u0627\u0630\u0627 \u064a\u062c\u0628 \u0623\u0646 \u0623\u062f\u0641\u0639 \u0641\u064a \u062f\u064a\u0633\u0645\u0628\u0631 2027\u061f", "2027-12-01", "2027-12-31"),
    ("Was musste ich im Oktober zahlen?", "2026-10-01", "2026-10-31"),
    ("What did I have to pay in December?", "2025-12-01", "2025-12-31"),
    ("What do I have to pay in March next year?", "2027-03-01", "2027-03-31"),
    ("Was musste ich im Mai letzten Jahres zahlen?", "2025-05-01", "2025-05-31"),
    ("Was muss ich bis Ende 2027 zahlen?", "2026-11-30", "2027-12-31"),
    ("What do I have to pay by the end of 2027?", "2026-11-30", "2027-12-31"),
    ("¿Qué tengo que pagar hasta finales de 2027?", "2026-11-30", "2027-12-31"),
    ("Que dois-je payer avant fin 2027 ?", "2026-11-30", "2027-12-31"),
    ("Cosa devo pagare entro la fine del 2027?", "2026-11-30", "2027-12-31"),
    ("2027 sonuna kadar ne ödemem gerekiyor?", "2026-11-30", "2027-12-31"),
    ("2027年底之前要付什么？", "2026-11-30", "2027-12-31"),
    ("\u062a\u0627 \u067e\u0627\u06cc\u0627\u0646 \u0633\u0627\u0644 \u06f1\u06f4\u06f0\u06f6 \u0686\u0647 \u0628\u0627\u06cc\u062f \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u0645\u061f", "2026-11-30", "2028-03-19"),
    ("What do I have to pay in 2027?", "2027-01-01", "2027-12-31"),
    ("Was muss ich 2026 bis Jahresende zahlen?", "2026-11-30", "2026-12-31"),
])
def test_the_year_of_the_question_counts(question, first, last):
    assert [str(x) for x in asked_period(question, TODAY)[:2]] == [first, last]


@pytest.mark.parametrize("question, first", [
    ("Was muss ich im Dezember bezahlen?", "2026-12-01"), ("What do I have to pay in January?", "2027-01-01"),
    ("Muss ich im Dezember 2000 EUR zahlen?", "2026-12-01"), ("What is due on 15 December?", "2026-12-01")])
def test_a_month_without_a_year_is_read_as_before(question, first):
    assert str(asked_period(question, TODAY)[0]) == first


@pytest.mark.parametrize("question", [
    "What is overdue?", "Which bills are overdue?", "Was ist überfällig?", "Was musste ich im Oktober 2026 zahlen?",
    "¿Qué tuve que pagar en octubre?", "Qu’est-ce que j’ai dû payer en octobre ?", "Cosa ho dovuto pagare a ottobre?"])
def test_questions_about_the_past_and_overdue_bills_are_payment_questions(question):
    assert is_payment_question(question)


# ---------------------------------------------------------------- A7: a bill overdue for months

OVERDUE = ("Stadtwerke Musterstadt GmbH\nRechnung Nr. 4711\nMusterstadt, 03.10.2026\nKundennummer: 111-1\n\nStrom\n"
           "Rechnungsbetrag: 120,00 EUR\nBitte zahlen Sie 120,00 EUR bis zum 20.10.2026.\n")


def _line(rows, message="Was ist überfällig?"):
    return next(l for l in overview_block(TODAY, rows, "de", message=message).split("\n") if l.startswith("- file=strom.pdf"))


def test_a_bill_overdue_for_six_weeks_is_in_the_chat():
    line = _line(_rows({"strom.pdf": OVERDUE}, decided=NOTHING_DONE))
    assert "overdue_days=41" in line and "amount=120,00 EUR" in line and "no_due_date" not in line


def test_a_bill_marked_done_is_not_overdue_and_never_has_no_due_date():
    for decided in ({"dates": {("ws", 1, "2026-10-20", "deadline")}, "letters": set()}, {"dates": set(), "letters": {("ws", 1)}}):
        line = _line(_rows({"strom.pdf": OVERDUE}, decided=decided))
        assert "overdue" not in line and "no_due_date" not in line and "last_date=20.10.2026" in line
        # in the month it was due it is listed, as done
        line = _line(_rows({"strom.pdf": OVERDUE}, decided=decided, past_days=60), "Was musste ich im Oktober 2026 zahlen?")
        assert "marked_done=yes" in line


def test_a_direct_debit_of_last_month_is_not_overdue():
    text = OVERDUE.replace("Bitte zahlen Sie 120,00 EUR bis zum 20.10.2026.", "Der Betrag von 120,00 EUR wird am 20.10.2026 abgebucht.")
    assert is_debit("Der Betrag von 120,00 EUR wird am 20.10.2026 abgebucht.")
    assert "overdue" not in _line(_rows({"strom.pdf": text}, decided=NOTHING_DONE))


def test_the_home_page_stays_as_it_was():
    items, pages = _items({"strom.pdf": OVERDUE})
    assert dates_of_letters(items, pages, {}, TODAY) == [] and "bill" not in items[0]


def test_the_chat_asks_for_overdue_bills_and_for_the_days_of_a_past_month(monkeypatch):
    calls = []

    def fake(*a, **k):
        calls.append(k)
        items, pages = _items({"strom.pdf": OVERDUE})
        return TODAY, items, dates_of_letters(items, pages, {}, TODAY, k.get("past_days", 14), NOTHING_DONE if k.get("with_overdue") else None)

    monkeypatch.setattr(dashboard, "document_dates", fake)
    block, _ = chat_api._dates_section(None, 1, 1, False, "Was ist überfällig?", True, TODAY, "de")
    assert "overdue_days=41" in block and calls[-1]["with_overdue"]
    block, _ = chat_api._dates_section(None, 1, 1, False, "Was musste ich im Oktober 2026 zahlen?", True, TODAY, "de")
    assert "PAYMENTS DUE IN IT: 1" in block
    chat_api._dates_section(None, 1, 1, False, "Wann ist mein Termin?", False, TODAY, "de")
    assert "with_overdue" not in calls[-1]


# ---------------------------------------------------------------- A12: the cut list

SCAM = ("Finanzamt Rheinstadt - Vollstreckungsstelle\nDatum: 08.11.2026\nLETZTE MAHNUNG\nZahlen Sie 412,00 EUR innerhalb von 48 "
        "Stunden auf IBAN LT35 3250 0123 4567 8901 bis zum 12.12.2026, sonst Haftbefehl.\nZahlung nur per Bitcoin oder Gutscheinkarte.")


def _many(n=45):
    out = {f"l{i:02d}.pdf": f"Firma{chr(65 + i % 26)}{i} GmbH\nRechnung Nr. {1000 + i}\nMusterstadt, 03.11.2026\n\nBitte zahlen Sie "
                            f"{20 + i},00 EUR bis zum {1 + i % 28:02d}.{12 if i < 28 else 1:02d}.{2026 if i < 28 else 2027}.\n"
           for i in range(n)}
    return {**out, "scam.pdf": SCAM}


def test_the_scam_warning_is_first_and_never_cut():
    rows = _rows(_many())
    assert [r["filename"] for r in rows if r["scam"]] == ["scam.pdf"]
    lines = [l for l in overview_block(TODAY, rows, "de").split("\n") if l.startswith("- ")]
    assert "scam.pdf" in lines[0] and "LIKELY FRAUD" in lines[0] and len(lines) == 41
    # the ones due last are left out, and the list says how many
    assert "LIST CUT: 6 more lines" in lines[-1] and "6 due later" in lines[-1] and "not complete" in lines[-1]
    assert "l38.pdf" in "".join(lines) and "l39.pdf" not in "".join(lines)


def test_a_short_list_is_not_called_cut_and_the_period_list_is_complete():
    assert "LIST CUT" not in overview_block(TODAY, _rows(_many(10)), "de")
    block = overview_block(TODAY, _rows(_many()), "de", message="Was muss ich im Januar 2027 bezahlen?")
    assert "PAYMENTS DUE IN IT: 17" in block and "numbered list of the asked period above is complete" in block


def test_old_overdue_bills_are_cut_before_what_is_still_ahead():
    texts = {f"alt{i:02d}.pdf": OVERDUE.replace("4711", f"{5000 + i}").replace("Stadtwerke Musterstadt", f"Firma{i}") for i in range(30)}
    texts.update({f"neu{i:02d}.pdf": BILL_LETTER.replace("4711", f"{6000 + i}").replace("Zahnarztpraxis Dr. Weiß", f"Praxis{i} GmbH") for i in range(30)})
    block = overview_block(TODAY, _rows(texts, decided=NOTHING_DONE), "de")
    assert all(f"neu{i:02d}.pdf" in block for i in range(30)) and "20 overdue for a long time" in block


# ---------------------------------------------------------------- A10: the amount by its number

def test_the_main_amount_is_never_a_part_of_another():
    text = ("Dr. med. Beispiel\nRechnung Nr. 99\nMusterstadt, 03.11.2026\n\nZiffer 1: 2,00 EUR\nZiffer 5: 110,00 EUR\n"
            "Bitte zahlen Sie 112,00 EUR bis zum 15.12.2026.\n")
    facts = document_facts({1: text}, "a.pdf")
    assert tax_pack.main_amount(facts)["value"] == "112,00 EUR"
    small = next(a for a in facts["amounts"] if a["value"] == "2,00 EUR")
    assert tax_pack.pay_date(facts, small) is None and tax_pack.pay_date(facts, tax_pack.main_amount(facts)) == "2026-12-15"
    assert _pack({"a.pdf": text})["a.pdf"]["number"] == "112.00"


def test_amounts_are_compared_by_number_and_currency():
    assert amount_value("1.234,56 EUR") == ("1234.56", "EUR") == amount_value("€1,234.56")
    a = {"number": "1234.56", "currency": "EUR", "value": "1.234,56 EUR"}
    assert tax_pack.same_amount(a, "1.234,56 EUR") and tax_pack.same_amount(a, "€1,234.56")
    assert not tax_pack.same_amount(a, "11.234,56 EUR") and not tax_pack.same_amount(a, "1.234,56 CHF") and not tax_pack.same_amount(a, None)


# ---------------------------------------------------------------- A11: the same bill, two bills, refunds

REMINDER = ("Stadtwerke Musterstadt GmbH\nMahnung zur Rechnung Nr. 4711\nMusterstadt, 10.11.2026\nKundennummer: 111-1\n\nStrom\n"
            "Offener Betrag: 120,00 EUR\nBitte zahlen Sie 120,00 EUR bis zum 20.11.2026.\n")


def test_a_bill_and_its_reminder_are_added_up_once_and_both_stay_in_the_package():
    rows = _pack({"r.pdf": OVERDUE, "m.pdf": REMINDER})
    assert all(r["included"] for r in rows.values()) and _sums(rows) == {"EUR": "120.00"}
    assert rows["m.pdf"]["same_bill_as"] == rows["r.pdf"]["key"] and not rows["r.pdf"]["same_bill_as"]
    csv_text = tax_pack.csv_bytes(list(rows.values()), "de").decode("utf-8-sig")
    assert "dieselbe Rechnung wie r.pdf, einmal gezählt" in csv_text
    # the reminder with a fee: what is asked in the end
    fee = REMINDER.replace("120,00", "125,00")
    rows = _pack({"r.pdf": OVERDUE, "m.pdf": fee})
    assert _sums(rows) == {"EUR": "125.00"} and rows["r.pdf"]["same_bill_as"] == rows["m.pdf"]["key"]


def test_the_user_leaves_the_counted_letter_out_then_the_other_one_counts():
    rows = _pack({"r.pdf": OVERDUE, "m.pdf": REMINDER})
    listed = tax_pack.apply_overrides(list(rows.values()), [{"key": rows["r.pdf"]["key"], "included": False}], "de")
    assert _sums({r["filename"]: r for r in listed}) == {"EUR": "120.00"}


def test_a_reminder_of_two_bills_counts_the_two_bills():
    second = OVERDUE.replace("4711", "4712").replace("120,00", "80,00")
    both = REMINDER.replace("Mahnung zur Rechnung Nr. 4711", "Mahnung\nRechnung Nr. 4711\nRechnung Nr. 4712").replace("120,00", "200,00")
    rows = _pack({"r.pdf": OVERDUE, "r2.pdf": second, "m.pdf": both})
    assert rows["m.pdf"]["kind"] == "reminder" and _sums(rows) == {"EUR": "200.00"}


def test_a_reminder_without_a_number_is_only_possibly_the_same_and_stays_counted():
    rows = _pack({"r.pdf": OVERDUE, "m.pdf": REMINDER.replace(" zur Rechnung Nr. 4711", "")})
    assert _sums(rows) == {"EUR": "240.00"}
    assert rows["m.pdf"]["possibly_same"] == [rows["r.pdf"]["key"]] and not rows["m.pdf"]["same_bill_as"]
    assert "möglicherweise dieselbe Rechnung wie r.pdf" in tax_pack.csv_bytes(list(rows.values()), "de").decode("utf-8-sig")


KITA = ("Kita Sonnenschein e.V.\nRechnung Nr. {n}\nMusterstadt, 03.10.2026\nKundennummer: {k}\n\nKind: {c}\nRechnungsbetrag: 180,00 EUR\n"
        "Bitte zahlen Sie 180,00 EUR bis zum 20.10.2026.\n")


@pytest.mark.parametrize("customers", [("2026-771", "2026-772"), ("500-1", "500-1")])
def test_two_bills_with_their_own_numbers_are_never_duplicates(customers):
    texts = {"anna.pdf": KITA.format(n="2026-771", k=customers[0], c="Anna"), "ben.pdf": KITA.format(n="2026-772", k=customers[1], c="Ben")}
    rows = _pack(texts)
    assert all(r["included"] for r in rows.values()) and _sums(rows) == {"EUR": "360.00"}
    assert not any(r["possibly_same"] or r["same_bill_as"] for r in rows.values())
    # and the chat lists both
    due = due_in_period(_rows(texts, today=date(2026, 10, 5)), date(2026, 10, 1), date(2026, 10, 31))
    assert [x["row"]["filename"] for x in due] == ["anna.pdf", "ben.pdf"]


def test_two_letters_without_numbers_are_both_kept_as_possibly_the_same():
    texts = {f"{c}.pdf": KITA.replace("Rechnung Nr. {n}", "Rechnung").replace("Kundennummer: {k}\n", "").format(c=c) for c in ("Anna", "Ben")}
    rows = _pack(texts)
    assert all(r["included"] for r in rows.values())
    assert rows["Ben.pdf"]["possibly_same"] == [rows["Anna.pdf"]["key"]]
    # the same text is still a duplicate
    rows = _pack({"a.pdf": texts["Anna.pdf"], "b.pdf": texts["Anna.pdf"]})
    assert rows["b.pdf"]["excluded_reason"] == "duplicate"


def test_refunds_and_pay_are_summed_apart():
    refund = "Finanzamt Rheinstadt\nSteuerbescheid 2025\nRheinstadt, 03.05.2026\n\nErstattung: 500,00 EUR\nDer Betrag wird erstattet.\n"
    back = ("Finanzamt Rheinstadt\nSteuerbescheid Vorauszahlung\nRheinstadt, 03.06.2026\n\nNachzahlung: 300,00 EUR\n"
            "Bitte zahlen Sie 300,00 EUR bis zum 10.06.2026.\n")
    pay = "Muster GmbH\nPersonalabteilung\nDatum: 31.01.2026\nGehaltsabrechnung Januar 2026\nAuszahlungsbetrag 2.310,45 EUR\n"
    rows = _pack({"e.pdf": refund, "n.pdf": back, "g.pdf": pay})
    assert (rows["e.pdf"]["direction"], rows["n.pdf"]["direction"], rows["g.pdf"]["direction"]) == ("refund", "pay", "income")
    assert _sums(rows) == {"EUR": "300.00"} and _sums(rows, "refunds") == {"EUR": "500.00"} and _sums(rows, "income") == {"EUR": "2310.45"}
    listed = list(rows.values())
    assert "Steuerbescheid (Erstattung)" in tax_pack.csv_bytes(listed, "de").decode("utf-8-sig")
    sheet = load_workbook(io.BytesIO(tax_pack.xlsx_bytes(listed, "de", 2026)))["Summen"]
    table = {r[0]: r[2] for r in sheet.iter_rows(min_row=3, values_only=True)}
    assert table["Steuer"] == 300.0 and table["Steuer: Erstattungen (Geldeingang)"] == 500.0
    doc = DocxDocument(io.BytesIO(tax_pack.summary_docx(listed, "de", 2026, "2026-11-30", {}, False)))
    cells = "\n".join(c.text for t in doc.tables for row in t.rows for c in row.cells)
    assert "300,00 EUR\nErstattungen (Geldeingang): 500,00 EUR" in cells and "800,00" not in cells


def test_the_chat_names_a_bill_and_its_reminder_as_one_bill():
    rows = _rows({"strom.pdf": OVERDUE, "m.pdf": REMINDER}, decided=NOTHING_DONE)
    assert "same_bill_as=m.pdf" in _line(rows) and "possibly" not in _line(rows)
    rows = _rows({"strom.pdf": OVERDUE, "m.pdf": REMINDER.replace(" zur Rechnung Nr. 4711", "")}, decided=NOTHING_DONE)
    assert "possibly_same_bill_as=m.pdf" in _line(rows)


def test_a_number_of_another_sender_is_never_merged():
    def e(key, case, kind, number, bill):
        return {"key": key, "case": case, "kind": kind, "day": "2026-10-03", "due": None, "currency": "EUR", "amount": Decimal(number),
                "numbers": {"bill": {bill}, "all": {bill}}}
    assert bill_identity.relations([e("a", "x", "invoice", "10", "77"), e("b", "y", "invoice", "20", "77")]) == ({}, {})
    groups, possible = bill_identity.relations([e("a", "x", "invoice", "120", "4711"), e("b", "y", "debt_collection", "180", "4711")])
    assert groups == {} and possible == {"a": ["b"], "b": ["a"]}


# ---------------------------------------------------------------- A14: the calendar file in every UI language

def _ui_languages():
    folder = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "src", "i18n")
    if not os.path.isdir(folder):
        pytest.skip("only the backend is here")
    return {"en"} | {f[:-5] for f in os.listdir(folder) if re.fullmatch(r"[a-z]{2}\.json", f)}


def test_every_ui_language_has_every_word_and_passes_the_pattern():
    for lang in _ui_languages():
        assert re.fullmatch(CALENDAR_LANG, lang), lang
        assert set(LABELS[lang]) == set(LABELS["en"]) and {"objection", "change", "incoming"} <= set(LABELS[lang]), lang


@pytest.mark.parametrize("lang", sorted(LABELS))
def test_the_calendar_files_accept_every_language(lang):
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    name = f"cal_{lang}"
    db = SessionLocal()
    try:
        if not db.query(models.User).filter_by(username=name).first():
            db.add(models.User(username=name, hashed_password=get_password_hash("x" * 12)))
            db.commit()
    finally:
        db.close()
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    for path in ("dates.ics", "deadlines.ics"):
        assert client.get(f"/api/v1/dashboard/{path}?lang={lang}", headers=headers).status_code == 200, path
        assert client.get(f"/api/v1/dashboard/{path}?lang=xx", headers=headers).status_code == 422
    d = dict(key="ws:1:2026-12-20:objection", kind="objection", date="2026-12-20", filename="f.pdf", reminders=[])
    unfolded = lambda ics: ics.replace("\r\n ", "")  # a line of more than 75 bytes goes on in the next one (Hindi: three bytes a letter)
    assert f"SUMMARY:{LABELS[lang]['objection']}: f.pdf" in unfolded(deadlines_calendar([d], "20261130T000000Z", lang))
    assert f"SUMMARY:{LABELS[lang]['objection']}: f.pdf" in unfolded(dates_calendar(TODAY, [{**d, "text": ""}], "20261130T000000Z", lang))


# ---------------------------------------------------------------- A30: the day a document was added

@pytest.mark.skipif(not hasattr(time, "tzset"), reason="the zone of the process cannot be set here")
def test_the_day_added_is_the_day_on_this_pc(monkeypatch):
    monkeypatch.setenv("TZ", "Europe/Berlin")
    time.tzset()
    try:
        assert tax_pack.doc_day({}, "2026-12-31T23:30:00") == ("2027-01-01", "added")
        assert tax_pack.doc_day({}, "2026-12-31T22:30:00.123456") == ("2026-12-31", "added")
        assert tax_pack.doc_day({}, "2026-12-31") == ("2026-12-31", "added") and tax_pack.doc_day({}, None) == (None, "added")
        assert tax_pack.doc_day({"date": {"value": "2026-11-03"}}, "2026-12-31T23:30:00") == ("2026-11-03", "letter")
    finally:
        monkeypatch.undo()
        time.tzset()


# ---------------------------------------------------------------- with the dates of #280

TWO = ("Finanzamt Rheinstadt\nSteuerbescheid 2025\nRheinstadt, 03.10.2026\n\nEinkommensteuer-Vorauszahlung: 500,00 EUR, zu zahlen bis zum "
       "20.10.2026.\nKirchensteuer-Vorauszahlung: 45,00 EUR, zu zahlen bis zum 20.10.2026.\n")


def test_a_mark_on_one_of_two_amounts_of_a_day_is_that_amounts_in_the_chat():
    facts = document_facts({1: TWO}, "a.pdf")
    listed = build_deadlines({"documents": [{"scope": "ws", "id": 1, "filename": "a.pdf", "added": "2026-10-04", "status": "new",
                                             "facts": facts}]}, "2026-11-30")
    keys = {d["amount"]: d["keys"] for d in listed}
    assert set(keys) == {"500,00 EUR", "45,00 EUR"}
    for amount, other in (("45,00 EUR", "500,00 EUR"), ("500,00 EUR", "45,00 EUR")):
        for key in keys[amount]:  # the first amount also answers to the key without an amount
            _, _, due, kind = key.split(":", 3)
            rows = _rows({"a.pdf": TWO}, decided={"dates": {("ws", 1, due, kind)}, "letters": set()}, past_days=60)
            done = {d["amount"]: bool(d.get("done")) for d in rows[0]["dates"]}
            assert done == {amount: True, other: False}, key


def test_the_package_calls_a_letter_paid_when_every_amount_of_it_is_marked():
    facts = document_facts({1: TWO}, "a.pdf")
    kind = next(d["kind"] for d in facts["dates"] if d["amount"] == "45,00 EUR")
    bill = {**facts, "type": {"value": "invoice"}}
    assert tax_pack.status_of(bill, {f"{kind}:45.00EUR"}, "2026-11-30") == ""
    assert tax_pack.status_of(bill, {kind}, "2026-11-30") == ""
    assert tax_pack.status_of(bill, {f"{kind}:45.00EUR"}, "2026-10-10") == "open"
    for both in ({kind, f"{kind}:45.00EUR"}, {f"{kind}:500.00EUR", f"{kind}:45.00EUR"}):
        assert tax_pack.status_of(bill, both, "2026-11-30") == "paid"
    one = {"type": {"value": "tax_notice"}, "dates": [{"kind": "payment", "value": "2026-10-20", "amount": "45,00 EUR"}]}
    assert tax_pack.status_of(one, {"payment:45.00EUR"}, "2026-11-30") == "paid"
    assert tax_pack.status_of(one, {"payment"}, "2026-11-30") == "paid"
    assert tax_pack.status_of(one, {"deadline:45.00EUR"}, "2026-11-30") == "done"


def test_the_package_counts_a_date_without_a_year_from_the_day_the_letter_was_added():
    text = "Stadtwerke Rheinstadt\nRechnung Nr. 4711\nBitte zahlen Sie den Betrag von 84,20 EUR bis zum 15.12.\n"
    items, pages = _items({"a.pdf": text}, added="2024-11-20T10:00:00")
    items[0]["day"] = date(2024, 11, 20)
    rows, years = tax_pack.build_rows(items, pages, [False], document_facts, 2024, [1], False, "de", TODAY.isoformat())
    assert years == [2024] and rows[0]["due"] == "2024-12-15" and rows[0]["date"] == "2024-11-20"


def test_an_undated_letter_of_the_knowledge_base_keeps_its_year_when_it_is_indexed_again():
    text = "Stadtwerke Rheinstadt\nRechnung Nr. 4711\nGesamtbetrag 84,20 EUR\n"
    items, pages = _items({"a.pdf": text}, added="2026-11-20T10:00:00")  # indexed again in 2026
    items[0].update(scope="kb", workspace_id=None, day=date(2025, 3, 1))
    rows, years = tax_pack.build_rows(items, pages, [False], document_facts, 2025, [], True, "de", TODAY.isoformat())
    assert years == [2025] and rows[0]["date"] == "2025-03-01"


def test_a_day_that_does_not_exist_is_not_called_day_or_month_first():
    text = "Stadtwerke Rheinstadt\nRechnung Nr. 4711\nRheinstadt, 03.11.2026\n\nBitte zahlen Sie 84,20 EUR bis zum 31.11.2026.\n"
    block = overview_block(TODAY, _rows({"a.pdf": text}), "de")
    line = next(l for l in block.split("\n") if l.startswith("- file=a.pdf"))
    assert 'date=IMPOSSIBLE "31.11.2026"' in line and "30.11.2026 or 01.12.2026" in line
    assert "first" not in line and "AMBIGUOUS" not in line
    # (an English letter: a German one is read day first)
    slash = "Riverbank Utilities\nInvoice no. 4711\nDate: 3 November 2026\n\nPlease pay the amount of 84.20 EUR by 03/12/2026.\n"
    line = next(l for l in overview_block(TODAY, _rows({"a.pdf": slash}), "de").split("\n") if l.startswith("- file=a.pdf"))
    assert "AMBIGUOUS" in line and "day first" in line


def test_amounts_of_the_new_currencies_are_compared_by_their_value():
    assert amount_value("12,50 EUR") == ("12.50", "EUR") and amount_value("KWD 12,500") is None
    assert not tax_pack.same_amount({"number": None, "currency": "KWD"}, "12,500 KWD")
