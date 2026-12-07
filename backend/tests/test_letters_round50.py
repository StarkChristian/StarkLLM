"""Scenario round 50 (2.7.0 rc1), reply letters and the tax package: a rent increase is a rent increase (not a
cancellation) in five languages, its reply names the old and the new rent and can refuse consent, the recipient is the
landlord's address without the slogan and with the post code and town, the Word file of a letter is the letter alone,
an internet bill with a rented router is no housing cost, a replaced bill stays out of the package and photo letters
get their sender and date. The letters are the texts of the test kit (tests/fixtures/round50)."""
import io
from pathlib import Path

import pytest
from docx import Document

from app.api.dashboard import replaced_documents
from app.services import reply_letters as rl
from app.services import tax_pack
from app.services.docx_export import chat_to_docx
from app.services.facts_service import amount_change, document_facts
from app.services.dates_service import letter_date

FIX = Path(__file__).parent / "fixtures" / "round50"
TODAY = "2026-11-29"
PROFILE = {"full_name": "Markus Sommerfeld", "street": "Lindenallee 7", "postal_code": "12345", "city": "Musterstadt",
           "country": ""}
RENT = {  # file, language, old, new, increase
    "de": ("de_mieterhoehung.txt", "820,00 EUR", "738,00 EUR", "82,00 EUR"),
    "en": ("en_rent_increase.txt", "1,225.00 GBP", "1,150.00 GBP", "75.00 GBP"),
    "es": ("es_actualizacion_renta.txt", "654,08 EUR", "640,00 EUR", "14,08 EUR"),
    "fr": ("fr_revision_loyer.txt", "795,94 EUR", "780,00 EUR", "15,94 EUR"),
    "tr": ("tr_kira_artis.txt", "24.312,70 TRY", "18.500,00 TRY", "5.812,70 TRY"),
}


def _pages(name):
    text = (FIX / name).read_text(encoding="utf-8")
    return {i + 1: t for i, t in enumerate(text.split("\f")) if t.strip()}


def _facts(name):
    pages = _pages(name)
    return pages, document_facts(pages, name)


# --- the kind and the amounts of a rent increase --------------------------------------------------------------------

@pytest.mark.parametrize("lang", sorted(RENT))
def test_a_rent_increase_is_a_rent_increase_with_its_old_and_new_rent(lang):
    name, new, old, increase = RENT[lang]
    _, facts = _facts(name)
    # the Kranich letter was a "Kündigung" (it names the tenant's right to give notice), the others a "contract"
    assert facts["type"]["value"] == "rent_increase"
    change = amount_change(facts)
    assert (change["old"]["value"], change["new"]["value"], change["increase"]["value"]) == (old, new, increase)


def test_no_change_is_read_from_an_ordinary_bill():
    _, facts = _facts("de_internet_rechnung.txt")   # net + VAT = total is no change of prices
    assert facts["type"]["value"] == "invoice"
    assert amount_change(facts) is None


# --- the reply to the Kranich letter -----------------------------------------------------------------------------

def _draft(kind, name="de_mieterhoehung.txt", **kw):
    pages, facts = _facts(name)
    return rl.draft(kind, facts, pages, PROFILE, TODAY, **kw)


def test_the_objection_names_the_old_and_the_new_rent_not_the_first_amount():
    d = _draft("objection")
    assert "(Erhöhung von 738,00 EUR auf 820,00 EUR)" in d["text"]
    assert "über 738,00 EUR" not in d["text"]
    assert d["amount"]["value"] == "820,00 EUR"
    assert d["change"] == {"old": "738,00 EUR", "new": "820,00 EUR", "increase": "82,00 EUR"}


def test_refusing_consent_to_the_rent_increase():
    d = _draft("refuse_consent")
    assert d["subject"] == "Verweigerung der Zustimmung zur Mieterhöhung – Ihr Schreiben vom 24.11.2026"
    assert ("zu Ihrem Schreiben vom 24.11.2026 (Erhöhung von 738,00 EUR auf 820,00 EUR): Der verlangten Mieterhöhung "
            "stimme ich nicht zu.") in d["text"]
    assert d["letter_kind"] == "rent_increase"
    assert "Bitte erteilen Sie Ihre Zustimmung schriftlich bis zum 31.01.2027." in [x["text"] for x in d["deadlines"]]


@pytest.mark.parametrize("lang", sorted(RENT))
def test_refusing_consent_in_every_language(lang):
    name, new, old, _ = RENT[lang]
    d = _draft("refuse_consent", name)
    assert d["language"] == lang
    assert old in d["text"] and new in d["text"]
    assert "{" not in d["text"] and "}" not in d["text"]
    assert d["ai_note"] == rl.AI_NOTE[lang]


def test_refusing_consent_without_the_amounts_names_no_amount():
    pages, facts = _facts("de_mieterhoehung.txt")
    facts = {**facts, "amounts": [a for a in facts["amounts"] if a["value"] != "82,00 EUR"]}
    body = rl.template_body("refuse_consent", "de", facts)
    assert "EUR" not in body   # never the first amount found (the old rent)


def test_the_recipient_is_the_landlords_full_name_and_address_without_the_slogan():
    d = _draft("refuse_consent")
    assert d["recipient"]["lines"] == ["Kranich & Söhne Hausverwaltung GmbH", "Schillerstraße 21", "12345 Musterstadt"]
    assert "seit 1987" not in d["text"]
    lines = d["text"].splitlines()
    at = lines.index("Kranich & Söhne Hausverwaltung GmbH")
    assert lines[at + 1:at + 3] == ["Schillerstraße 21", "12345 Musterstadt"]


@pytest.mark.parametrize("name, lines", [
    ("en_rent_increase.txt", ["112 High Street", "Sampleton ZZ1 2HP"]),          # no phone number
    ("es_actualizacion_renta.txt", ["Calle Alcalá Vieja, 51", "99003 Villaejemplo"]),
    ("fr_revision_loyer.txt", ["17 rue du Beffroi", "99000 Villexemple"]),
    ("tr_kira_artis.txt", ["Çınar Mah. Atatürk Cad. No: 77/B", "99000 Merkez / Örnekşehir"]),
    ("de_internet_rechnung.txt", ["Hafenring 3", "12347 Musterstadt"]),
])
def test_the_address_ends_with_the_post_code_and_holds_no_phone_number(name, lines):
    pages, facts = _facts(name)
    assert rl.sender_address(pages, facts["sender"]) == lines


def test_slogans_and_contact_lines_are_no_address():
    pages = {1: "Muster Bau\nMeisterbetrieb seit 1987\nTelefon 01234 5678\nGartenstraße 4\n54321 Beispielstadt\n\nHerrn"}
    sender = {"value": "Muster Bau", "text": "Muster Bau", "page": 1}
    assert rl.sender_address(pages, sender) == ["Gartenstraße 4", "54321 Beispielstadt"]


# --- the Word file of a letter -------------------------------------------------------------------------------------

def test_the_word_file_of_a_letter_is_the_letter_alone_in_its_language():
    d = _draft("refuse_consent")
    raw = chat_to_docx(d["subject"], [{"role": "user", "content": d["text"]}],
                       labels={"exported": "Exported from StarkLLM", "user": "Reply letter (draft)",
                               "ai_note": d["ai_note"]}, date_text="29/11/2026", letter=True, lang="de")
    doc = Document(io.BytesIO(raw))
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "Exported from StarkLLM" not in text and "Reply letter (draft)" not in text and "29/11/2026" not in text
    assert doc.paragraphs[0].text.startswith("Markus Sommerfeld")
    assert "Kranich & Söhne Hausverwaltung GmbH\nSchillerstraße 21\n12345 Musterstadt" in text
    assert "Mit KI-Unterstützung erstellt (StarkLLM)" in doc.sections[0].footer.paragraphs[0].text
    assert 'w:val="de"' in doc.styles["Normal"].element.xml


def test_a_chat_export_keeps_its_title_and_export_line():
    raw = chat_to_docx("Chat", [{"role": "user", "content": "Hallo"}], date_text="29/11/2026")
    text = "\n".join(p.text for p in Document(io.BytesIO(raw)).paragraphs)
    assert "Exported from StarkLLM · 29/11/2026" in text


# --- photo letters: sender and date --------------------------------------------------------------------------------

def test_a_sender_with_e_v_is_a_name_and_not_a_sentence():
    _, facts = _facts("de_photo_mahnung_ocr.txt")
    assert facts["sender"]["value"] == "Musikschule Klangwerk Musterstadt e. V."
    assert facts["date"]["value"] == "2026-11-26"


def test_the_letter_date_in_a_line_ocr_joined_with_the_address():
    _, facts = _facts("de_photo_stromabrechnung_ocr.txt")
    assert facts["date"]["value"] == "2026-11-18"            # "12345 Musterstadt Datum 18.11.2026"
    assert letter_date("Kunde\nMusterweg 1 Due date 15/12/2026\n") is None
    assert letter_date("Kunde\nMusterweg 1 Payment date 15/12/2026\n") is None


# --- the tax package ----------------------------------------------------------------------------------------------

def _rows(names, year=2026, counts=None):
    items, pages = [], []
    for i, name in enumerate(names, 1):
        items.append({"scope": "ws", "id": i, "workspace_id": 1, "workspace": "Familie", "filename": name,
                      "file_type": "pdf", "added": f"2026-11-{27 + (i % 2)}T10:00:00"})
        pages.append(_pages(name))
    rows, years = tax_pack.build_rows(items, pages, replaced_documents(pages), document_facts, year, [1], False, "en",
                                      TODAY, counts=counts)
    return {r["filename"]: r for r in rows}, years


def test_tax_package_rent_increase_internet_bill_and_replaced_bill():
    counts = {}
    rows, years = _rows(["de_mieterhoehung.txt", "de_internet_rechnung.txt", "de_zahnarzt.txt",
                         "de_zahnarzt_korrigiert.txt"], counts=counts)
    kranich = rows["de_mieterhoehung.txt"]
    assert (kranich["kind"], kranich["kind_label"], kranich["category"], kranich["number"]) == \
        ("rent_increase", "Rent increase", "housing", "820.00")
    assert kranich["included"]
    # "Miete WLAN-Router NN Box 7" is the rent of a router, not of a flat
    assert rows["de_internet_rechnung.txt"]["category"] != "housing"
    old, new = rows["de_zahnarzt.txt"], rows["de_zahnarzt_korrigiert.txt"]
    assert (old["included"], old["excluded_reason"]) == (False, "replaced")
    assert new["included"] and new["number"] == "217.88"
    assert years == [2026] and counts == {2026: 4}


def test_the_word_miete_still_means_rent():
    facts = {"sender": {"value": "Hausverwaltung Beispiel"}, "type": None}
    assert tax_pack.category_by_rules(facts, {1: "Ihre Miete für Dezember: 820,00 EUR"})[0] == "housing"
    assert tax_pack.category_by_rules({"sender": None, "type": None},
                                      {1: "Rechnung\nMiete für das Modem 4,19 EUR"})[0] != "housing"


def test_photo_letters_get_their_sender_and_written_date_in_the_package():
    rows, _ = _rows(["de_photo_mahnung_ocr.txt", "de_photo_stromabrechnung_ocr.txt"])
    school, power = rows["de_photo_mahnung_ocr.txt"], rows["de_photo_stromabrechnung_ocr.txt"]
    assert (school["date"], school["date_source"]) == ("2026-11-26", "letter")
    assert school["new_name"].startswith("2026-11-26_Musikschule-Klangwerk-Musterstadt-e.-V_Reminder")
    assert (power["date"], power["date_source"]) == ("2026-11-18", "letter")
