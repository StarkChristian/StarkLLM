"""Dates and amounts that were read wrong or not at all (quality review of 30 Nov 2026, findings A3-A6, A21, A22). Every
letter and name here is invented."""
import uuid
from datetime import date, datetime
from types import SimpleNamespace
from unittest import mock

import pytest

from app.api.dashboard import dates_of_letters
from app.main import app  # noqa: F401  (creates the tables)
from app.db import models
from app.db.session import SessionLocal
from app.services import dates_service as ds, facts_service
from app.services.dates_service import AMOUNT, amount_parts, find_dates, letter_date, letter_dates, parse_number
from app.services.deadlines_service import (
    add_done, add_reminders, build_deadlines, deadline_key, deadlines_calendar, parse_key, plain_kind,
)
from app.services.facts_service import document_facts, document_facts_cached

REF = date(2026, 11, 1)


def dates(text, reference=REF):
    return [(f.date, f.kind, f.amount) for f in find_dates(text, reference=reference)]


def days(text, reference=REF):
    return [f.date for f in find_dates(text, reference=reference)]


def amounts(text):
    return [amount_parts(a)[1:] for a in AMOUNT.finditer(text)]


def on(day):
    class Today(date):
        @classmethod
        def today(cls):
            return day
    return mock.patch.object(ds, "date", Today)


# ---------------------------------------------------------------- A3: short month names

@pytest.mark.parametrize("text", [
    "Please pay £84.20 by 5 Dec 2026.", "Due date: Dec 5, 2026. Please pay £84.20.", "Please pay £84.20 by Dec 5 2026.",
    "Please pay £84.20 by Dec. 5th, 2026.", "Please pay £84.20 by 5-Dec-2026.", "Please pay £84.20 by 05/Dec/2026.",
    "Please pay £84.20 by 5-Dec-26.", "Please pay £84.20 by 5 Dec '26.", "Please pay £84.20 by 5 December 26.",
    "Bitte zahlen Sie 84,20 EUR bis zum 5. Dez. 2026.", "Bitte zahlen Sie 84,20 EUR bis zum 5.Dez.2026.",
    "Bitte zahlen Sie 84,20 EUR bis zum 5. Dez. 26", "Bitte zahlen Sie 84,20 EUR bis zum 5. Dez 2026.",
    "Veuillez payer 84,20 € avant le 5 déc. 2026.", "Veuillez payer 84,20 € avant le 5 dec. 2026.",
    "Pague 84,20 € antes del 5 dic. 2026.", "Pague 84,20 € antes del 5 de dic. de 2026.",
    "Da pagare 84,20 € entro il 5 dic 2026.", "84,20 TL tutarını 5 Ara 2026 tarihine kadar ödeyiniz.",
])
def test_short_month_names_are_dates_with_their_amount(text):
    got = dates(text)
    assert [d for d, _, _ in got] == ["2026-12-05"]
    assert got[0][2] and got[0][2].startswith("84")


@pytest.mark.parametrize("code", ["en", "de", "fr", "es", "it", "tr"])
def test_every_short_name_of_every_language(code):
    from app.services.locale_rules import SHORT_MONTH_NAMES, strip_accents
    for name, number in SHORT_MONTH_NAMES[code].items():
        for spelling in {name, name.title(), name.upper(), strip_accents(name)}:
            for text in (f"Termin: 7 {spelling} 2027", f"Termin: 7 {spelling}. 2027", f"Termin: 7-{spelling}-2027"):
                assert days(text) == [f"2027-{number:02d}-07"], text


def test_first_day_in_french():
    assert dates("à payer avant le 1er déc. 2026")[0][0] == "2026-12-01"


def test_short_names_without_a_year_need_a_word_like_by():
    assert days("Please pay £84.20 by 5 Dec.") == ["2026-12-05"]
    assert days("Bitte zahlen Sie 84,20 EUR bis zum 5. Dez.") == ["2026-12-05"]
    assert days("Veuillez payer 84,20 € avant le 5 déc.") == ["2026-12-05"]


def test_the_date_of_the_letter_in_short_form():
    assert letter_date("Northgate Water\nDate: 5 Nov 2026\n") == "2026-11-05"
    assert letter_date("Stadtwerke\nDatum: 5. Nov. 2026\n") == "2026-11-05"
    assert letter_date("Madrid, 3 de nov. de 2026\n") == "2026-11-03"
    assert letter_date("Invoice date: Nov 5, 2026\n") == "2026-11-05"


def test_a_period_in_short_form_is_no_deadline():
    text = "Northgate Water\nBill date: 5 Nov 2026\nBilling period 1 Oct 2026 to 31 Oct 2026\nPlease pay £84.20 by 5 Dec 2026.\n"
    assert dates(text) == [("2026-12-05", "deadline", "84.20 GBP")]


@pytest.mark.parametrize("text", [
    "You must decide by 5 decisions of 2026 voters.",          # "dec" in a word
    "Please pay by card. You may 5 times a year ask us.",       # "may" as a verb
    "Frist: 3 Maschinen 2026 geliefert.",                       # "mar"/"mai" in words
    "Pago el mar 5 de cada mes.",                               # Spanish "mar" (martes)
    "Entro 2 set di 2026 pezzi da pagare.",                     # Italian "set"
    "Vade: 3 ara toplam 2026 TL ödeme",                         # Turkish "ara toplam" (subtotal)
    "Ödeme 2 eki 20 sayfa",                                     # Turkish "eki" (its attachment)
    "Pay within 2 sep arate payments by 2026.",
    "Payment due: 12 octets 2026",
    "Zahlung bis 5 Deziliter 2026",
    "Payment of 3 nov elties 2026",
    "Appointment for 15 Dec 26 people",                         # a number of people, no year
    "Frist am 15. Dez. 26 Personen",
])
def test_no_false_dates_from_short_names(text):
    assert days(text) == []


def test_short_names_are_not_read_in_questions():
    # the period of a question is read by the full names: "mar", "set", "ara" are words there
    from app.services.locale_rules import MONTH_PATTERN
    assert not {"mar", "set", "ara", "gen", "dec"} & set(MONTH_PATTERN.split("|"))


# ---------------------------------------------------------------- A4: two amounts with the same due date

TAX = ("Finanzamt Rheinstadt\n\nRheinstadt, 03.11.2026\n\n"
       "Einkommensteuer-Vorauszahlung: 500,00 EUR, zu zahlen bis zum 10.12.2026.\n"
       "Kirchensteuer-Vorauszahlung: 45,00 EUR, zu zahlen bis zum 10.12.2026.\n")


def inbox(pages, doc_id=1, added="2026-11-05", **more):
    return {"documents": [{"scope": "ws", "id": doc_id, "workspace_id": 1, "filename": "steuer.pdf", "file_type": "pdf",
                           "added": added, "status": "new", "title": None, "facts": document_facts(pages, "steuer.pdf", added),
                           **more}]}


def row(key, **more):
    p = parse_key(key)
    return SimpleNamespace(scope=p["scope"], document_id=p["document_id"], due_date=p["due"], kind=p["kind"], actor_id=None, **more)


def test_two_amounts_due_on_one_day_are_both_kept():
    assert dates(TAX) == [("2026-12-10", "deadline", "500,00 EUR"), ("2026-12-10", "deadline", "45,00 EUR")]
    got = build_deadlines(inbox({1: TAX}), "2026-11-30")
    assert [(d["date"], d["amount"]) for d in got] == [("2026-12-10", "500,00 EUR"), ("2026-12-10", "45,00 EUR")]


def test_two_amounts_on_two_pages():
    first, second = TAX.rsplit("Kirchen", 1)
    got = build_deadlines(inbox({1: first, 2: "Kirchen" + second}), "2026-11-30")
    assert [d["amount"] for d in got] == ["500,00 EUR", "45,00 EUR"]


def test_done_belongs_to_one_amount():
    got = build_deadlines(inbox({1: TAX}), "2026-11-30")
    assert len({d["key"] for d in got}) == 2 and all(parse_key(d["key"]) for d in got)
    add_done(got, [row(got[1]["key"])])
    assert [d["done"] for d in got] == [False, True]


def test_an_old_mark_without_an_amount_belongs_to_the_first():
    old = deadline_key("ws", 1, "2026-12-10", "deadline")
    got = add_done(build_deadlines(inbox({1: TAX}), "2026-11-30"), [row(old)])
    assert [(d["amount"], d["done"]) for d in got] == [("500,00 EUR", True), ("45,00 EUR", False)]
    assert old in got[0]["keys"] and old not in got[1]["keys"]
    # and an old reminder
    got = add_reminders(build_deadlines(inbox({1: TAX}), "2026-11-30"), [row(old, days_before=20, acknowledged=0)], "2026-11-30")
    assert [d["reminders"] for d in got] == [[20], []]


def test_one_amount_keeps_its_old_key():
    text = "Stadtwerke\nDatum: 03.11.2026\nBitte zahlen Sie 84,20 EUR bis zum 15.12.2026.\n"
    got = build_deadlines(inbox({1: text}), "2026-11-30")
    assert [d["key"] for d in got] == ["ws:1:2026-12-15:deadline"] and got[0]["keys"] == ["ws:1:2026-12-15:deadline"]


def test_the_calendar_entry_of_the_first_amount_stays_the_same():
    import hashlib
    got = build_deadlines(inbox({1: TAX}), "2026-11-30")
    uids = [line for line in deadlines_calendar(got, "20261130T000000Z", "de").split("\r\n") if line.startswith("UID:")]
    assert len(set(uids)) == 2
    assert uids[0] == "UID:" + hashlib.sha256(b"ws:1:2026-12-10:deadline").hexdigest()[:24] + "@starkllm.local"


def test_keys_with_an_amount():
    key = deadline_key("ws", 1, "2026-12-10", "payment", "45.00EUR")
    assert parse_key(key) == {"scope": "ws", "document_id": 1, "due": "2026-12-10", "kind": "payment:45.00EUR"}
    assert plain_kind("payment:45.00EUR") == "payment" and plain_kind("payment") == "payment"
    for bad in ("ws:1:2026-12-10:change:45.00EUR", "ws:1:2026-12-10:payment:", "ws:1:2026-12-10:payment:a b", "ws:1:2026-12-10:payment:1;x"):
        assert parse_key(bad) is None


def test_the_same_amount_written_twice_is_one_payment():
    text = ("Datum: 03.11.2026\nBitte zahlen Sie 1.084,20 EUR bis zum 15.12.2026.\n\nÜberweisung\n"
            "Betrag 1084,20 EUR, zahlbar bis 15.12.2026\n")
    assert [d["amount"] for d in build_deadlines(inbox({1: text}), "2026-11-30")] == ["1.084,20 EUR"]


@pytest.mark.parametrize("text, expected", [
    # a sum and its parts are one payment
    ("Einkommensteuer 500,00 EUR bis 10.12.2026.\nKirchensteuer 45,00 EUR bis 10.12.2026.\nZusammen 545,00 EUR bis 10.12.2026.\n",
     ["545,00 EUR"]),
    # what happens when nobody pays
    ("Bitte zahlen Sie 100,00 EUR bis zum 10.12.2026.\nWenn Sie bis zum 10.12.2026 nicht zahlen, fallen 40,00 EUR Kosten an.\n",
     ["100,00 EUR"]),
    ("Please pay €100.00 by 10 December 2026.\nIf €100.00 is not paid by then, €40.00 more are due by 10 December 2026.\n", ["100.00 EUR"]),
    # another way to pay the same
    ("1ª rata € 183,75 entro il 10/12/2026.\n2ª rata € 183,74 entro il 16/02/2027.\nUnica soluzione € 367,49 entro il 10/12/2026.\n",
     ["183,75 EUR"]),
    ("Erste Rate 183,75 EUR bis 10.12.2026.\nZweite Rate 183,74 EUR bis 16.02.2027.\nGanzer Betrag 367,49 EUR bis 10.12.2026.\n",
     ["183,75 EUR"]),
    ("Minimum payment £25.00 by 10 December 2026.\nFull balance £640.00 by 10 December 2026.\n", ["25.00 GBP"]),
    # a fee beside it
    ("Offener Betrag 100,00 EUR, zahlbar bis 10.12.2026.\nMahngebühr 10,00 EUR, zahlbar bis 10.12.2026.\n", None),
])
def test_one_payment_stays_one(text, expected):
    got = [a for d, _, a in dates("Datum: 03.11.2026\n\n" + text, reference=None) if d == "2026-12-10"]
    if expected is None:
        assert got[0] == "100,00 EUR"
    else:
        assert got == expected


# ---------------------------------------------------------------- A5: no letter date and no year

BILL = "Stadtwerke Rheinstadt\nRechnung Nr. 4711\nBitte zahlen Sie den Betrag von 84,20 EUR bis zum 15.12.\n"


def home_dates(pages, added, today):
    items = [{"scope": "ws", "id": 1, "workspace_id": 1, "filename": "strom.pdf", "file_type": "pdf", "added": added,
              "day": ds.day_of(added)}]
    return [(d["date"], d["kind"], d["amount"]) for d in dates_of_letters(items, [pages], {}, today, past_days=4000)]


def inbox_dates(pages, added):
    facts = document_facts_cached(pages, "strom.pdf", added)
    return [(d["value"], d["kind"], d["amount"]) for d in facts["dates"]]


@pytest.mark.parametrize("today", [date(2026, 12, 1), date(2026, 12, 15), date(2026, 12, 16), date(2027, 1, 20), date(2027, 12, 20)])
def test_a_deadline_without_a_year_does_not_jump(today):
    with on(today):
        assert inbox_dates({1: BILL}, "2026-12-01T09:00:00") == [("2026-12-15", "deadline", "84,20 EUR")]
        assert home_dates({1: BILL}, "2026-12-01T09:00:00", today) == [("2026-12-15", "deadline", "84,20 EUR")]
    got = build_deadlines(inbox({1: BILL}, added="2026-12-01T09:00:00"), today.isoformat())
    assert [d["key"] for d in got] == ["ws:1:2026-12-15:deadline"]
    assert got[0]["state"] == ("overdue" if today > date(2026, 12, 15) else "today" if today == date(2026, 12, 15) else "upcoming")


def test_a_letter_added_after_its_due_day_is_overdue_and_not_due_in_a_year():
    assert inbox_dates({1: BILL}, "2026-12-20") == [("2026-12-15", "deadline", "84,20 EUR")]
    # a day that lies long before it was added is the next one
    assert inbox_dates({1: BILL}, "2027-03-01") == [("2027-12-15", "deadline", "84,20 EUR")]
    # the new year in between
    assert inbox_dates({1: BILL}, "2027-01-05") == [("2026-12-15", "deadline", "84,20 EUR")]


def test_the_cache_does_not_keep_yesterdays_reading():
    facts_service._CACHE.clear()
    with on(date(2026, 12, 1)), mock.patch("datetime.date", ds.date):
        document_facts_cached({1: BILL}, "strom.pdf")
    assert document_facts_cached({1: BILL}, "strom.pdf", "2028-11-01")["dates"][0]["value"] == "2028-12-15"


def test_29_february():
    assert days("Datum: 01.03.2027\nBitte zahlen Sie 10,00 EUR bis zum 29.02.\n", None) == ["2028-02-29"]
    assert days("Datum: 01.02.2028\nBitte zahlen Sie 10,00 EUR bis zum 29.02.\n", None) == ["2028-02-29"]
    f = find_dates("Datum: 10.01.2027\nBitte zahlen Sie 10,00 EUR bis zum 29.02.\n")[0]
    assert f.impossible and f.readings == {"dmy": "2027-02-28", "mdy": "2027-03-01"}


def test_documents_of_old_versions_get_a_day_once(tmp_path):
    db = SessionLocal()
    try:
        user = models.User(username=f"d_{uuid.uuid4().hex[:8]}", hashed_password="x")
        db.add(user)
        db.commit()
        ws = models.Workspace(name="w", user_id=user.id)
        db.add(ws)
        db.commit()
        path = tmp_path / "alt.pdf"
        path.write_text("x")
        import os
        os.utime(path, (1764500000, 1764500000))
        docs = [models.Document(workspace_id=ws.id, filename="a.pdf", filepath=str(path), file_type="pdf"),
                models.Document(workspace_id=ws.id, filename="b.pdf", filepath=str(tmp_path / "gone.pdf"), file_type="pdf"),
                models.Document(workspace_id=ws.id, filename="c.pdf", filepath="c", file_type="pdf", created_at=datetime(2025, 5, 6))]
        db.add_all(docs)
        db.commit()
        db.query(models.Document).filter(models.Document.id.in_([docs[0].id, docs[1].id])).update(
            {"created_at": None}, synchronize_session=False)
        db.commit()
        assert models.fill_missing_days(db) >= 2
        db.expire_all()
        assert docs[0].created_at == datetime.utcfromtimestamp(1764500000)
        assert docs[1].created_at == datetime(2025, 5, 6), "the day of the next document added after it"
        assert models.fill_missing_days(db) == 0, "once, then stored"
        for d in docs:
            db.delete(d)
        db.delete(ws)
        db.delete(user)
        db.commit()
    finally:
        db.close()


# ---------------------------------------------------------------- A6: home, chat and inbox agree

LETTER = {1: "Stadtwerke Rheinstadt\nDatum: 03.11.2026\nRechnung Nr. 4711\nSehr geehrte Frau Beispiel,\nanbei die Rechnung.\n",
          2: "Bitte zahlen Sie 84,20 EUR bis zum 15.11.\n"}


def test_the_letter_date_handed_in_counts_on_page_two():
    with on(date(2026, 11, 30)):
        assert [f.date for f in find_dates(LETTER[2], written="2026-11-03")] == ["2026-11-15"]
    history = "Ihre Rechnung war am 01.10.2026 zu zahlen. Bitte zahlen Sie 50,00 EUR bis zum 20.12.2026.\n"
    assert [f.date for f in find_dates(history, written="2026-11-03")] == ["2026-12-20"]


@pytest.mark.parametrize("pages", [
    LETTER, {1: BILL}, {1: TAX}, {1: TAX.rsplit("Kirchen", 1)[0], 2: "Kirchen" + TAX.rsplit("Kirchen", 1)[1]},
    {1: LETTER[1], 2: "Ihre Rechnung war am 01.10.2026 zu zahlen. Bitte zahlen Sie 50,00 EUR bis zum 20.12.2026.\n"},
    {1: "Northgate Water\nBill date: 5 Nov 2026\nInvoice no. 77\n", 2: "Please pay £84.20 by 5 Dec.\n", 3: "Total £84.20 by 5-Dec-2026\n"},
    {1: "Northgate Water\nInvoice no. 77\nDate: 05/11/2026\n", 2: "Please pay £84.20 by 04/12/2026. Seen 25/11/2026.\n"},
])
def test_home_chat_and_inbox_read_the_same_letter_the_same_way(pages):
    from app.api import dashboard
    from app.services.payments_overview import letter_rows
    added, today = "2026-11-20T10:00:00", date(2026, 11, 30)
    item = {"scope": "ws", "id": 1, "workspace_id": 1, "filename": "strom.pdf", "file_type": "pdf", "added": added,
            "day": ds.day_of(added)}
    with on(today):
        home = home_dates(pages, added, today)
        items = [dict(item)]
        chat_dates = dates_of_letters(items, [pages], {}, today, past_days=4000)  # what chat.py reads (document_dates)
        chat = [(d["date"], d["kind"], d["amount"]) for r in letter_rows(items, chat_dates) for d in r["dates"]]
        mine = inbox_dates(pages, added)
    assert home and sorted(set(home), key=str) == sorted(set(mine), key=str)
    assert sorted(set(chat), key=str) == sorted(set(mine), key=str)
    deadlines = build_deadlines(inbox(pages, added=added), today.isoformat())
    assert {(d["date"], d["kind"], d["amount"]) for d in deadlines} == {x for x in mine if x[1] != "change"}
    # the next day, after a restart or not, nothing moved
    with on(date(2027, 2, 1)):
        dashboard._DATES_CACHE.clear()
        assert home_dates(pages, added, today) == home


def test_the_cached_reading_of_the_home_page_is_the_same_as_the_direct_one():
    from app.api.dashboard import _dates_cached
    assert letter_dates(LETTER, "2026-11-20", _dates_cached) == letter_dates(LETTER, "2026-11-20")


# ---------------------------------------------------------------- A21: a thousand space or a quantity

@pytest.mark.parametrize("text, expected", [
    ("Pos. 2 150,00 EUR", [("150.00", "EUR")]),
    ("Menge: 2 150,00 EUR", [("150.00", "EUR")]),
    ("Qty 2 150.00 GBP", [("150.00", "GBP")]),
    ("Qté 2 150,00 EUR", [("150.00", "EUR")]),
    ("2 150,00 EUR 300,00 EUR", [("150.00", "EUR"), ("300.00", "EUR")]),       # 2 x 150 = 300
    ("1 Monitor 2 150,00 EUR", []),                                            # not said: not read
    ("Rechnung 12 345,00 EUR", []),
    ("Rechnung Nr. 12 345,00 EUR", []),
    # ordinary lines
    ("1 234,56 €", [("1234.56", "EUR")]),
    ("Total : 1 234,56 €", [("1234.56", "EUR")]),
    ("Gesamtbetrag 2 150,00 EUR", [("2150.00", "EUR")]),
    ("Die Nachzahlung beträgt 2 150,00 EUR.", [("2150.00", "EUR")]),
    ("EUR 2 150,00", [("2150.00", "EUR")]),
    ("vom 03.11.2026 über 12 345,00 EUR", [("12345.00", "EUR")]),
    ("14 Tage nach Erhalt sind 1 234,56 EUR fällig", [("1234.56", "EUR")]),
    ("Le montant de votre facture est de 1 234,56 €.", [("1234.56", "EUR")]),
    ("Pos. 2 150,00 EUR", [("2150.00", "EUR")]),                          # a no-break space groups thousands
    ("Do zapłaty 2 150,00 zł", [("2150.00", "PLN")]),
    ("1 234 567,00 EUR", [("1234567.00", "EUR")]),
    ("15.12.2026 412,00 EUR", [("412.00", "EUR")]),
])
def test_plain_spaces_in_numbers(text, expected):
    assert amounts(text) == expected


# ---------------------------------------------------------------- A22: three decimals, Indian grouping, millions

@pytest.mark.parametrize("text, expected", [
    ("KWD 12.500", [("12.500", "KWD")]), ("12.500 TND", [("12.500", "TND")]), ("0.500 BHD", [("0.500", "BHD")]),
    ("KWD 1,250.500", [("1250.500", "KWD")]), ("1.250,500 TND", [("1250.500", "TND")]), ("1250,500 TND", [("1250.500", "TND")]),
    ("1 250,500 TND", [("1250.500", "TND")]), ("KWD 1250.500", [("1250.500", "KWD")]), ("BHD 5", [("5.000", "BHD")]),
    ("JOD 7.25", [("7.250", "JOD")]), ("OMR 1,250,500", [("1250500.000", "OMR")]),
    ("KWD 12,500", [(None, "KWD")]),                                           # not said: no value
    ("INR 1,23,456.00", [("123456.00", "INR")]), ("₹1,23,456", [("123456.00", "INR")]), ("Rs. 12,34,56,789.50", [("123456789.50", "INR")]),
    ("INR 1,234.50", [("1234.50", "INR")]),
    ("€1.2m", [("1200000.00", "EUR")]), ("$5k", [("5000.00", "USD")]), ("EUR 1.5 million", [("1500000.00", "EUR")]),
    # the other currencies as before
    ("EUR 12.345", [("12345.00", "EUR")]), ("12,345 EUR", [("12345.00", "EUR")]), ("JPY 12,800", [("12800.00", "JPY")]),
    ("SAR 1,250.50", [("1250.50", "SAR")]), ("€5 m", [("5.00", "EUR")]), ("£3.00/m³", [("3.00", "GBP")]),
])
def test_amounts_of_other_countries(text, expected):
    assert amounts(text) == expected


def test_parse_number_without_a_currency_is_unchanged():
    assert parse_number("12.500") == "12500.00" and parse_number("12.500", "EUR") == "12500.00"
    assert parse_number("12.500", "KWD") == "12.500"


def test_a_bill_in_kuwaiti_dinars():
    facts = document_facts({1: "Gulf Water\nInvoice date: 3 Nov 2026\nInvoice no. 12\nTotal due KWD 12.500\nPlease pay KWD 12.500 by 15 Dec 2026.\n"})
    assert [(a["value"], a["number"]) for a in facts["amounts"]][0] == ("12.500 KWD", "12.500")
    assert [(d["value"], d["amount"]) for d in facts["dates"]] == [("2026-12-15", "12.500 KWD")]


def test_an_amount_whose_value_is_not_said_does_not_break_the_facts():
    facts = document_facts({1: "Gulf Water\nInvoice date: 3 Nov 2026\nInvoice no. 12\nPlease pay KWD 12,500 by 15 Dec 2026.\n"})
    assert facts["amounts"][0]["value"] == "12,500 KWD" and facts["amounts"][0]["number"] is None
    assert facts["dates"][0]["amount"] == "12,500 KWD"


# ---------------------------------------------------------------- line breaks and days that do not exist

@pytest.mark.parametrize("text, line", [
    ("zahlbar bis 15.\n12.2026", 1), ("Kopf\n\nzahlbar bis 15.12.\n2026", 2), ("zahlbar bis 15.\nDezember 2026", 1),
    ("zahlbar bis 15. Dezember\n2026", 1), ("payable by 15 Dec\n2026", 1), ("payable by Dec 15,\n2026", 1),
    ("payable by 15/12/\n2026", 1), ("payable by 2026-12-\n15", 1), ("à payer avant le 15 décembre\n2026", 1),
])
def test_a_date_over_a_line_break(text, line):
    found = find_dates(text, reference=REF)
    assert [(f.date, f.line) for f in found] == [("2026-12-15", line)]


@pytest.mark.parametrize("text", ["Frist laut Punkt 15.\n12.50 EUR Porto", "Zahlung 3.\n2026 EUR sind offen"])
def test_no_date_from_two_lines_that_are_none(text):
    assert days(text) == []


@pytest.mark.parametrize("text, literal, readings", [
    ("zahlbar bis 31.6.2026", "31.6.2026", {"dmy": "2026-06-30", "mdy": "2026-07-01"}),
    ("payable by 31 November 2026", "31 November 2026", {"dmy": "2026-11-30", "mdy": "2026-12-01"}),
    ("payable by 2026-02-30", "2026-02-30", {"dmy": "2026-02-28", "mdy": "2026-03-01"}),
    ("payable by 31/11/2026", "31/11/2026", {"dmy": "2026-11-30", "mdy": "2026-12-01"}),
    ("Bitte zahlen Sie bis zum 31.11.", "31.11.", {"dmy": "2026-11-30", "mdy": "2026-12-01"}),
    ("a pagar antes del 31 de noviembre de 2026", "31.11.2026", {"dmy": "2026-11-30", "mdy": "2026-12-01"}),
])
def test_a_day_that_does_not_exist_is_shown_and_not_guessed(text, literal, readings):
    found = find_dates(text, reference=REF)
    assert [(f.impossible, f.ambiguous, f.literal, f.readings) for f in found] == [(True, True, literal, readings)]
    assert len(found[0].literal) <= 20


def test_an_impossible_day_is_a_deadline_only_after_the_user_chose():
    pages = {1: "Stadtwerke\nDatum: 03.11.2026\nRechnung Nr. 4\nBitte zahlen Sie 84,20 EUR bis zum 31.11.2026.\n"}
    box = inbox(pages)
    assert box["documents"][0]["facts"]["dates"][0]["impossible"]
    assert build_deadlines(box, "2026-11-30") == []
    chosen = ds.choose_reading(box["documents"][0]["facts"]["dates"][0], "dmy")
    box["documents"][0]["facts"] = {**box["documents"][0]["facts"], "dates": [chosen]}
    assert [(d["date"], d["amount"]) for d in build_deadlines(box, "2026-11-30")] == [("2026-11-30", "84,20 EUR")]


def test_the_chat_is_told_about_a_day_that_does_not_exist():
    from app.api.chat import _dates_block
    d = find_dates("Bitte zahlen Sie 84,20 EUR bis zum 31.11.2026.", reference=REF)[0]
    block = _dates_block(date(2026, 11, 30), [{**d.__dict__, "filename": "a.pdf"}])
    assert "IMPOSSIBLE date 31.11.2026" in block and "day first" not in block


@pytest.mark.parametrize("text", ["Version 31.2.2026 of the program", "Termin: 32.12.2026", "Frist 15.13.2026", "Tel. 31.6.20265"])
def test_numbers_that_are_no_days_at_all(text):
    assert find_dates(text, reference=REF) == []


def test_done_marks_and_reminders_of_two_amounts_through_the_api(tmp_path):
    from test_deadlines import _drop, _user, client
    ids, headers, _ = _user(tmp_path, [("Steuer.pdf", TAX.replace("2026", "2031"))])

    def listed():
        return client.get("/api/v1/dashboard/deadlines", headers=headers).json()["deadlines"]
    try:
        first, second = listed()
        assert [first["amount"], second["amount"]] == ["500,00 EUR", "45,00 EUR"]
        put = lambda path, body: client.put(f"/api/v1/dashboard/deadlines/{path}", headers=headers, json=body).status_code
        assert put("done", {"key": second["key"], "done": True}) == 200
        assert put("reminders", {"key": second["key"], "days_before": [3]}) == 200
        assert [d["done"] for d in listed()] == [False, True] and [d["reminders"] for d in listed()] == [[], [3]]
        assert put("done", {"key": second["key"], "done": False}) == 200
        # an old client marks with the key without an amount, and the mark can be taken back with the new key
        old = ":".join(first["key"].split(":")[:4])
        assert put("done", {"key": old, "done": True}) == 200
        assert [d["done"] for d in listed()] == [True, False]
        assert put("done", {"key": first["key"], "done": False}) == 200
        assert [d["done"] for d in listed()] == [False, False]
    finally:
        _drop(ids)


def test_an_old_row_is_taken_back_with_the_new_key(tmp_path):
    from test_deadlines import _drop, _user, client
    ids, headers, _ = _user(tmp_path, [("Steuer.pdf", TAX.replace("2026", "2031"))])
    try:
        first, _second = client.get("/api/v1/dashboard/deadlines", headers=headers).json()["deadlines"]
        p = parse_key(first["key"])
        db = SessionLocal()
        owner = db.query(models.Workspace.user_id).join(models.Document, models.Document.workspace_id == models.Workspace.id) \
            .filter(models.Document.id == p["document_id"]).scalar()
        db.add(models.DeadlineDone(user_id=owner, scope="ws", document_id=p["document_id"], due_date=p["due"], kind="deadline"))
        db.commit()
        db.close()
        got = client.get("/api/v1/dashboard/deadlines", headers=headers).json()["deadlines"]
        assert [d["done"] for d in got] == [True, False]
        client.put("/api/v1/dashboard/deadlines/done", headers=headers, json={"key": first["key"], "done": False})
        got = client.get("/api/v1/dashboard/deadlines", headers=headers).json()["deadlines"]
        assert [d["done"] for d in got] == [False, False]
    finally:
        _drop(ids)
