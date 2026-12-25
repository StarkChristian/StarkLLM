"""Scenario round §51 (2.7.0 rc2, 29 Nov 2026).

1. tr-01: the photo of the electricity bill (01-ornek-elektrik-faturasi.png) had the sender "Sanayi Mah. Enerji Cad. No: 4"
   (an address line) and as its only payment date 15.10.2026, the start of the billing period; its due date
   "Son Odeme Tarihi 4 Aralık 2026" (the OCR drops the dots of the Ö) was not found, so the December answer missed
   641,05 TL and the dashboard said "45 days overdue". The fixture is the text the app's OCR (ocr_service, deu+eng)
   reads from the kit's photo.
2. de-01: the consent form of the class trip (to hand in by 18.12., no money) was counted as the sixth December
   payment, and the answer said "6 Zahlungen" over a list of five.
3. Tax package 2026 (Familie Sommerfeld): the Musikschule photo and the .wav had no sender; the summary's "left out"
   named only the scam, not the replaced dentist bill; the .wav's 145,00 EUR due 15.01.2027 was in the 2026 package.
"""
import io
from datetime import date
from pathlib import Path

from docx import Document as DocxDocument

from app.services import tax_pack
from app.services.dates_service import find_dates
from app.services.facts_service import _address_line, document_facts, firm_sender
from app.services.payments_overview import due_in_period, is_money_due, overview_block

FIX = Path(__file__).parent / "fixtures"
TR_PHOTO = (FIX / "round51" / "tr_elektrik_photo_ocr.txt").read_text(encoding="utf-8")
DE_WAV = (FIX / "round51" / "de_klassenfahrt_wav.txt").read_text(encoding="utf-8")
DE_MUSIK = (FIX / "round51" / "de_musikschule_photo_ocr.txt").read_text(encoding="utf-8")
DE_ZAHNARZT_OLD = (FIX / "round50" / "de_zahnarzt.txt").read_text(encoding="utf-8")
DE_SCAM = (FIX / "scenario_kit_261" / "de" / "09-bundessteuerzentrale-vollstreckung.txt").read_text(encoding="utf-8")


# ---------------------------------------------------------------- 1. tr-01: sender and due date of the photo

def test_tr_photo_sender_is_the_firm_not_its_address():
    facts = document_facts({1: TR_PHOTO}, "01-ornek-elektrik-faturasi.png")
    sender = facts["sender"]["value"]
    assert "Mah." not in sender and "Cad." not in sender and "No:" not in sender
    assert "Elektrik Perakende Sat" in sender and sender.endswith("A.S.")


def test_tr_photo_due_date_wins_over_the_billing_period():
    facts = document_facts({1: TR_PHOTO}, "01-ornek-elektrik-faturasi.png")
    dates = [(d["value"], d["kind"], d["amount"]) for d in facts["dates"]]
    assert ("2026-12-04", "deadline", "641,05 TRY") in dates
    assert not any(d[0] in ("2026-10-15", "2026-11-14") for d in dates), dates


def test_tr_period_and_reading_dates_are_never_payments():
    # the same bill as clean text and without a letter date, so no "before the letter" rule hides the period dates
    text = ("Örnekşehir Elektrik Perakende Satış A.Ş.\nFatura Dönemi 15.10.2026 – 14.11.2026\n"
            "Okuma tarihi 14.11.2026\nİlk okuma tarihi: 15.10.2026\nÖdenecek Tutar 641,05 TL\n"
            "Son Ödeme Tarihi\n4 Aralık 2026\n")
    found = [(f.date, f.kind, f.amount) for f in find_dates(text, date(2026, 11, 18))]
    assert found == [("2026-12-04", "deadline", "641,05 TRY")]


def test_period_start_in_other_languages_is_no_payment():
    for text in ("Rechnung\nAbrechnungszeitraum 01.11.2025 bis 31.10.2026\nZahlbar bis 15.12.2026: 288,27 EUR",
                 "Invoice\nBilling period 1 October 2026 to 31 October 2026\nTotal due £63.40, payable by 12 December 2026",
                 "Factura\nPeriodo de facturación 01/10/2026 al 31/10/2026\nImporte 85,37 €, vencimiento 15/12/2026"):
        found = {f.date for f in find_dates(text, date(2026, 11, 20))}
        assert found == {"2026-12-15"} or found == {"2026-12-12"}, (text, found)


def test_ocr_without_dots_on_turkish_letters_still_reads_payment_words():
    found = find_dates("Odenecek Tutar 571,56 TL\nSon Odeme Tarihi: 08.12.2026", date(2026, 11, 12))
    assert [(f.date, f.amount) for f in found] == [("2026-12-08", "571,56 TRY")]


def test_address_lines_in_six_languages():
    for line in ("Sanayi Mah. Enerji Cad. No: 4", "Çınar Mah. Lale Sok. No: 12 Daire: 5", "Brunnengasse 5, 12345 Musterstadt",
                 "Lindenallee 7", "27 Mill Road", "Flat 3, 27 Mill Road", "12 rue de la Paix", "C/ Mayor 5, 3º",
                 "Via Roma 12", "12345 Musterstadt", "Telefon 01234 3131-20", "www.ornek-elektrik.example"):
        assert _address_line(line), line
    for line in ("Örnekşehir Elektrik Perakende Satış A.Ş.", "Musikschule Klangwerk Musterstadt e. V.",
                 "Harbourline Insurance plc", "Finanzamt Rheinstadt", "Via Verde S.p.A.", "Court Services Ltd"):
        assert not _address_line(line), line


def test_a_letterhead_glued_to_its_address_column_keeps_the_firm():
    glued = ("Musikschule Klangwerk Musterstadt e. V. Brunnengasse 5, 12345 Musterstadt Telefon 01234 3131-20\n"
             + DE_MUSIK.split("\n", 3)[3])
    assert document_facts({1: glued}, "08-musikschule-mahnung.png")["sender"]["value"] == "Musikschule Klangwerk Musterstadt e. V."
    assert document_facts({1: DE_MUSIK}, "08-musikschule-mahnung.png")["sender"]["value"] == "Musikschule Klangwerk Musterstadt e. V."


def test_a_photo_that_starts_with_the_address_takes_the_name_of_the_return_line():
    text = (FIX / "scenario_kit_261" / "ocr" / "fr-07-cabinet-dentaire-note-honoraires.txt").read_text(encoding="utf-8")
    assert text.startswith("5 rue des Remparts")
    assert document_facts({1: text}, "07.png")["sender"]["value"] == "Cabinet dentaire des Remparts"


def test_firm_sender_skips_a_payee_label_and_lines_that_are_no_name():
    text = "Sanayi Mah. Enerji Cad. No: 4\nBanka havalesi/EFT Orneksehir Elektrik A.S.\nAlıcı: Martı İletişim A.Ş.\n"
    assert firm_sender({1: text})["value"] == "Martı İletişim A.Ş."
    assert firm_sender({1: "Sanayi Mah. Enerji Cad. No: 4\nSayın Elif Yıldız\n"}) is None


# ---------------------------------------------------------------- 2. de-01: the count of the December payments

def _row(name, sender, dates):
    return {"filename": name, "sender": sender, "kind": "invoice", "scam": False, "page": 1,
            "dates": [{"date": d["value"], "kind": d["kind"], "amount": d.get("amount"), "text": d.get("text"),
                       **({"notice": d["notice"]} if d.get("notice") else {}), **({"cancel": True} if d.get("cancel") else {})}
                      for d in dates]}


# added: the letter names its days without a year; without this day they count from today, and the tests failed from
# 19 December 2026 on (the 18th was then in the past)
def test_a_deadline_to_hand_something_in_is_no_payment():
    facts = document_facts({1: DE_WAV}, "10-elternabend-klassenfahrt.wav", added=date(2026, 11, 29))
    by_day = {d["value"]: d for d in facts["dates"]}
    assert by_day["2027-01-15"]["amount"] == "145 EUR"
    consent = {"date": "2026-12-18", "kind": "deadline", "amount": None, "text": by_day["2026-12-18"]["text"]}
    assert not is_money_due(consent)
    assert is_money_due({"date": "2026-12-15", "kind": "deadline", "amount": None, "text": "Zahlbar bis 15.12.2026."})
    assert is_money_due({"date": "2026-12-15", "kind": "payment", "amount": None, "text": "Abbuchung am 15.12.2026"})


def test_december_block_counts_the_payments_it_lists():
    wav = document_facts({1: DE_WAV}, "10-elternabend-klassenfahrt.wav", added=date(2026, 11, 29))
    rows = [
        _row("02-nordnetz-rechnung-november.pdf", "NordNetz", [{"value": "2026-12-07", "kind": "deadline", "amount": "49,18 EUR", "text": "zahlbar bis 07.12.2026"}]),
        _row("08-musikschule-mahnung.png", "Musikschule Klangwerk Musterstadt e. V.", [{"value": "2026-12-09", "kind": "deadline", "amount": "141,00 EUR", "text": "bis spätestens 09.12.2026"}]),
        _row("01-stadtwerke-jahresabrechnung-strom.png", "Stadtwerke Musterstadt GmbH", [{"value": "2026-12-15", "kind": "deadline", "amount": "288,27 EUR", "text": "bis zum 15.12.2026"}]),
        _row("04-finanzamt-steuerbescheid-2025.pdf", "Finanzamt Musterstadt", [{"value": "2026-12-16", "kind": "deadline", "amount": "938,00 EUR", "text": "fällig am 16.12.2026"}]),
        _row("10-elternabend-klassenfahrt.wav", "Sabine Albers", wav["dates"]),
        _row("07-zahnarzt-rechnung-korrigiert.pdf", "Zahnarztpraxis Dr. Ilka Morgenroth", [{"value": "2026-12-23", "kind": "deadline", "amount": "217,88 EUR", "text": "bis zum 23.12.2026"}]),
    ]
    today = date(2026, 11, 29)
    due = due_in_period(rows, date(2026, 12, 1), date(2026, 12, 31))
    assert [x["row"]["filename"][:2] for x in due] == ["02", "08", "01", "04", "07"]
    block = overview_block(today, rows, "de", message="Was muss ich im Dezember bezahlen, und bis wann?")
    assert "PAYMENTS DUE IN IT: 5" in block and "the number is exactly 5" in block
    period = block.split("ALL LETTERS:")[0]
    consent = [l for l in period.splitlines() if "10-elternabend" in l]
    assert len(consent) == 1 and "to_do_deadline" in consent[0] and "18.12.2026" in consent[0] and "145" not in consent[0]
    # in the list of all letters the consent date carries no amount either, the trip money keeps its own date
    lines = block.split("ALL LETTERS:")[1].splitlines()
    assert any("10-elternabend" in l and "amount=145 EUR" in l and "15.01.2027" in l for l in lines)
    assert not any("10-elternabend" in l and "18.12.2026" in l and "amount=" in l for l in lines)


# ---------------------------------------------------------------- 3. the tax package

def _pack_items():
    docs = [("08-musikschule-mahnung.png", "2026-11-26", DE_MUSIK),
            ("10-elternabend-klassenfahrt.wav", "2026-11-28", DE_WAV),
            ("06-zahnarzt-rechnung.pdf", "2026-11-20", DE_ZAHNARZT_OLD),
            ("09-bundessteuerzentrale-vollstreckung.pdf", "2026-11-27", DE_SCAM)]
    items = [{"scope": "ws", "id": i, "workspace_id": 1, "workspace": "Familie Sommerfeld", "filename": name,
              "file_type": name.rsplit(".", 1)[1], "added": f"{added}T10:00:00"} for i, (name, added, _) in enumerate(docs, 1)]
    pages = [{1: text} for _, _, text in docs]
    replaced = [name == "06-zahnarzt-rechnung.pdf" for name, _, _ in docs]
    return items, pages, replaced


def _rows(year, lang="de"):
    items, pages, replaced = _pack_items()
    rows, years = tax_pack.build_rows(items, pages, replaced, document_facts, year, [1], False, lang, "2026-11-29")
    return {r["filename"]: r for r in rows}, years


def test_photo_and_recording_have_a_sender_in_the_package():
    rows, _ = _rows(2026)
    assert rows["08-musikschule-mahnung.png"]["sender"] == "Musikschule Klangwerk Musterstadt e. V."
    assert rows["08-musikschule-mahnung.png"]["path"].startswith("Sonstiges/2026-11-26_Musikschule-Klangwerk-Musterstadt")
    assert rows["10-elternabend-klassenfahrt.wav"]["sender"] == "Sabine Albers"
    # a document with no sender at all is named after its file, not "Document"
    assert tax_pack.file_label("10-elternabend-klassenfahrt.wav") == "Elternabend Klassenfahrt"
    row = {"date": "2026-11-28", "sender": None, "name_hint": "Elternabend Klassenfahrt", "kind": None, "number": "145.00",
           "currency": "EUR", "ext": "wav"}
    assert tax_pack.file_name(row, "en", set()) == "2026-11-28_Elternabend-Klassenfahrt_Document_145.00EUR.wav"


def test_a_bill_due_next_year_belongs_to_next_years_package():
    rows, years = _rows(2026)
    wav = rows["10-elternabend-klassenfahrt.wav"]
    assert wav["included"] is False and wav["excluded_reason"] == "next_year"
    assert wav["due"] == "2027-01-15" and wav["book_year"] == 2027 and wav["path"] is None
    assert 2027 in years and 2026 in years
    assert rows["08-musikschule-mahnung.png"]["included"] and rows["08-musikschule-mahnung.png"]["due"] == "2026-12-09"
    rows27, _ = _rows(2027)
    assert list(rows27) == ["10-elternabend-klassenfahrt.wav"]
    assert rows27["10-elternabend-klassenfahrt.wav"]["included"] and rows27["10-elternabend-klassenfahrt.wav"]["path"].startswith(
        "Sonstiges/2026-11-28_Sabine-Albers_")


def test_book_year_rule_only_moves_bills():
    assert tax_pack.book_year("invoice", "2026-11-20", "2027-01-15") == 2027
    assert tax_pack.book_year(None, "2026-11-20", "2027-01-15") == 2027
    assert tax_pack.book_year("invoice", "2026-11-20", "2026-12-15") == 2026
    for kind in ("tax_notice", "rent_increase", "price_change", "insurance", "payslip"):
        assert tax_pack.book_year(kind, "2026-11-20", "2027-01-31") == 2026, kind


def test_summary_lists_every_left_out_document_with_its_reason():
    rows, _ = _rows(2026)
    listed = list(rows.values())
    counts = tax_pack.left_out_counts(listed)
    assert counts == {"scam": 1, "duplicate": 0, "replaced": 1, "not_financial": 0, "next_year": 1, "user": 0, "missing": 0}
    raw = tax_pack.summary_docx(listed, "de", 2026, "2026-11-29", counts, False)
    text = "\n".join(p.text for p in DocxDocument(io.BytesIO(raw)).paragraphs)
    assert "1 mit Anzeichen für Betrug" in text and "1 durch ein neueres Schreiben ersetzt" in text
    assert "1 im nächsten Jahr fällig (im Paket 2027)" in text
    assert "Nicht enthaltene Dokumente" in text
    lines = {l.split("(")[1].split(")")[0]: l for l in text.splitlines() if "(" in l and "):" in l}
    assert "286,83 EUR" in lines["06-zahnarzt-rechnung.pdf"] and "durch ein neueres Schreiben ersetzt" in lines["06-zahnarzt-rechnung.pdf"]
    assert "Anzeichen für Betrug" in lines["09-bundessteuerzentrale-vollstreckung.pdf"]
    wav = lines["10-elternabend-klassenfahrt.wav"]
    assert "Sabine Albers" in wav and "145,00 EUR" in wav and "fällig am 15.01.2027" in wav and "Paket 2027" in wav


def test_left_out_texts_exist_in_every_language():
    rows, _ = _rows(2026, lang="tr")
    for lang in tax_pack.LANGS:
        tx = tax_pack.TEXTS[lang]
        assert set(tx["reasons"]) == set(tax_pack.LEFT_OUT_REASONS)
        assert all(f"left_{k}" in tx for k in tax_pack.LEFT_OUT_REASONS)
        lines = tax_pack.left_out_items(list(rows.values()), lang, 2026)
        assert len(lines) == 3 and all("{" not in l for l in lines)
