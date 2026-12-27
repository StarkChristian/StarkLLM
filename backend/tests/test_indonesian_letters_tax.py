"""Indonesian (id, the 14th language of the app) in the reply letters and the package for the tax advisor: an Indonesian
letter is a formal Indonesian letter ("Yth.", "Perihal:", "Dengan hormat,", "Hormat saya,") with its date written as
"14 Desember 2026", the body the model writes keeps no invented date or time limit, and the package has Indonesian
headings, file names and numbers (1.234.567,50)."""
import re
from decimal import Decimal

import pytest

from app.services import reply_letters as rl, tax_pack, tax_pack_texts

FACTS = {"type": {"value": "invoice"}, "date": {"value": "2026-12-01"}, "amounts": [{"value": "Rp 1.500.000"}],
         "references": [{"kind": "invoice_number", "value": "2026-118", "page": 1, "text": "Nomor tagihan 2026-118"}],
         "sender": None, "dates": []}


# ---- reply letters -----------------------------------------------------------------------------------------------

def test_a_reply_letter_in_indonesian_is_a_formal_indonesian_letter():
    d = rl.draft("objection", FACTS, {1: ""}, {}, "2026-12-14", language="id")
    text = d["text"]
    assert d["language"] == "id" and d["language_from"] == "choice"
    assert "Dengan hormat," in text and "Hormat saya," in text
    assert "Perihal: Keberatan – surat Anda tertanggal 1 Desember 2026" in text
    assert "Dengan surat ini saya mengajukan keberatan atas tagihan Anda tertanggal 1 Desember 2026 sebesar Rp 1.500.000." in text
    assert "Nomor tagihan: 2026-118" in text and "14 Desember 2026" in text
    assert "[Nama Anda]" in text and "[Alamat penerima]" in text and "Dear Sir" not in text and not re.search(r"[{}]", text)
    assert d["ai_note"] == "Dibuat dengan bantuan AI (StarkLLM)"


def test_the_date_and_the_recipient_of_an_indonesian_letter():
    assert rl.format_date("2026-12-14", "id") == "14 Desember 2026" and rl.format_date("2027-03-01", "id") == "1 Maret 2027"
    assert rl.date_line("2026-12-14", "id", "Jakarta") == "Jakarta, 14 Desember 2026"
    assert rl.LAYOUT["id"]["recipient_prefix"] == "Yth. " and rl.LAYOUT["id"]["subject"] == "Perihal: "
    assert "id" in rl.LANGS and "id" not in rl.DATA_LANGS


def test_every_kind_of_reply_letter_has_an_indonesian_body():
    for kind in rl.KINDS:
        body = rl.template_body(kind, "id", FACTS)
        assert not re.search(r"[{}]", body) and body.rstrip().endswith((".", "]")) and body[0].isupper(), kind
        assert not re.search(r"\b(?:kamu|kau|anda)\b", body), kind  # "Anda", with a capital letter, never "kamu"
        assert rl.subject_line(kind, "id", FACTS).startswith(rl.SUBJECTS[kind]["id"]), kind
    assert rl.template_body("correction", "id", FACTS).startswith(
        "Saya menemukan kesalahan pada tagihan Anda tertanggal 1 Desember 2026 sebesar Rp 1.500.000:")
    assert "jumlah yang terutang sebesar Rp 1.500.000 sekaligus" in rl.template_body("deferral", "id", FACTS)
    mandate = {**FACTS, "references": [{"kind": "mandate_reference", "value": "M-77", "page": 1, "text": ""}]}
    assert "mandat debit langsung SEPA dengan referensi M-77 yang" in rl.template_body("sepa_revoke", "id", mandate)
    assert "[referensi mandat]" in rl.template_body("sepa_revoke", "id", mandate, careful=True)


def test_every_table_of_the_letter_has_indonesian():
    tables = [rl.MONTHS, rl.LAYOUT, rl.PROFILE_PLACEHOLDERS, rl.RECIPIENT_PLACEHOLDER, rl.SEPA_HINT, rl.SEPA_PLACEHOLDERS,
              rl.CHECK_LABEL, rl.CHANGE_PART, rl.AI_NOTE, rl.AMOUNT_WORD, *rl.REFERENCE_WORDS.values(), *rl.SUBJECTS.values(),
              *rl.NOUNS.values(), *rl.CAUTION.values(), *rl.BODIES.values()]
    assert all(table.get("id") for table in tables)
    assert rl.CHECK_LABEL["id"] == "Mohon periksa" and "{old}" in rl.CHANGE_PART["id"] and "{new}" in rl.CHANGE_PART["id"]


def test_the_indonesian_body_of_the_model_keeps_no_invented_date_or_time_limit():
    checked = rl.check_body("Mohon bayar dalam 30 hari. Saya akan membayar paling lambat 15 Januari 2027. "
                            "Terima kasih atas perhatian Anda.", "id", "", [], ["2026-12-01"])
    assert checked == {"text": "Terima kasih atas perhatian Anda.", "removed": 2}
    assert rl.check_body("Saya menulis sehubungan dengan surat Anda tertanggal 1 Desember 2026.", "id", "", [], ["2026-12-01"])["removed"] == 0
    for invented in ("Mohon jawab dalam dua minggu.", "Saya akan melunasinya dalam sebulan.", "Saya minta waktu 14 hari kerja.",
                     "Saya membayar dalam tiga bulan."):
        assert rl.check_body(f"{invented} Terima kasih.", "id", "", [], [])["removed"] == 1, invented
    assert rl.check_body("Dalam kehidupan sehari-hari hal ini memberatkan saya.", "id", "", [], [])["removed"] == 0
    # a period the letter itself names stays
    assert rl.check_body("Saya menjawab dalam 14 hari.", "id", "Jawab dalam 14 hari.", [], [])["removed"] == 0
    assert rl.check_body("Perihal: Keberatan\nSaya mengajukan keberatan.", "id", "", [], [])["text"] == "Saya mengajukan keberatan."


def test_the_indonesian_months():
    assert [rl.month_number(m) for m in rl.MONTHS["id"]] == list(range(1, 13))
    assert rl.month_number("Pebruari") == 2 and rl.month_number("nopember") == 11 and rl.month_number("DESEMBER") == 12
    assert rl.ID_MONTHS["agustus"] == 8 and len(set(rl.ID_MONTHS.values())) == 12
    assert rl.ID_MONTHS_SHORT["agu"] == rl.ID_MONTHS_SHORT["agt"] == rl.ID_MONTHS_SHORT["ags"] == 8 and rl.ID_MONTHS_SHORT["des"] == 12
    assert re.fullmatch(rl.ID_MONTH_PATTERN, "desember") and not re.fullmatch(rl.ID_MONTH_PATTERN, "des")
    # the short forms are words of other languages: no date in a French or Spanish sentence
    assert not rl.DATE_LIKE.search("J'ai reçu 2 des 3 factures.") and rl.month_number("março") == 3


def test_the_letterhead_of_an_indonesian_sender():
    assert rl._address_part("Jl. Jenderal Sudirman Kav. 52") and rl._address_part("Jalan Melati, Kelurahan Menteng")
    assert not rl._address_part("Telepon 021 5550 100") and not rl._address_part("www.contoh.co.id")
    assert not rl._address_part("Layanan Pelanggan 1500 123")
    assert rl._LEGAL_FORM.search(" (Persero) Tbk")


# ---- the package for the tax advisor -------------------------------------------------------------------------------

def test_the_tax_package_in_indonesian():
    assert tax_pack.lang_code("id-ID") == "id" and "id" in tax_pack_texts.LANGS
    assert tax_pack.folder_name("health", "id") == "Kesehatan" and tax_pack.folder_name("tax", "id") == "Pajak"  # Latin letters: own names
    assert tax_pack_texts.file_lang("id") == "id"
    assert tax_pack.counted("id", "made", 1, date="x") == "Dibuat pada x. 1 dokumen."  # no plural
    assert tax_pack.counted("id", "made", 5, date="x") == "Dibuat pada x. 5 dokumen."
    assert tax_pack.counted("id", "left_duplicate", 2) == "2 duplikat"
    assert tax_pack._local_date("2026-03-05", "id") == "05/03/2026" and tax_pack._local_number("12.50", "id") == "12,50"
    assert tax_pack._money(Decimal("1234567.5"), "id") == "1.234.567,50" and tax_pack._money(Decimal("950"), "id") == "950,00"
    assert tax_pack_texts.TEXTS["id"]["title"] == "Dokumen untuk konsultan pajak {year}"
    assert tax_pack_texts.CATEGORY_NAMES["id"]["tax"] == "Pajak" and tax_pack_texts.KIND_NAMES["id"]["payslip"] == "Slip gaji"


def test_the_indonesian_texts_have_every_key_and_placeholder_of_the_english_ones():
    def shape(value):
        if isinstance(value, dict):
            return {k: shape(v) for k, v in value.items()}
        if isinstance(value, list):
            return len(value)
        return sorted(re.findall(r"\{\w*\}", value))
    assert shape(tax_pack_texts.TEXTS["id"]) == shape(tax_pack_texts.TEXTS["en"])
    assert set(tax_pack_texts.KIND_NAMES["id"]) == set(tax_pack_texts.KIND_NAMES["en"])
    assert set(tax_pack_texts.CATEGORY_NAMES["id"]) == set(tax_pack_texts.CATEGORIES)
    assert not re.search(r"\b(?:kamu|kau|anda)\b", str(tax_pack_texts.TEXTS["id"]))


@pytest.mark.parametrize("category, text", [
    ("tax", "SPT Tahunan PPh Orang Pribadi"), ("tax", "Kantor Pelayanan Pajak Pratama Jakarta"), ("tax", "NPWP 12.345.678.9-012.000"),
    ("tax", "Pajak Bumi dan Bangunan (SPPT PBB)"), ("tax", "Samsat: pajak kendaraan bermotor"),
    ("work", "Slip gaji bulan November"), ("work", "BPJS Ketenagakerjaan: iuran"),
    ("insurance", "Polis asuransi jiwa, nomor polis 778"),
    ("health", "BPJS Kesehatan"), ("health", "Rumah Sakit Umum Daerah"), ("health", "Apotek Sehat"),
    ("housing", "Tagihan listrik PLN"), ("housing", "PDAM: tagihan air bulan Mei"), ("housing", "Uang sewa rumah kontrakan"),
])
def test_the_indonesian_words_of_the_categories(category, text):
    assert tax_pack._RULE_RES[category].search(tax_pack._fold(text))


def test_indonesian_receipts_and_totals_and_no_word_of_another_language():
    assert tax_pack.RECEIPT.search(tax_pack._fold("Kuitansi pembayaran")) and tax_pack.RECEIPT.search(tax_pack._fold("Bukti transfer"))
    assert tax_pack.TOTAL_LINE.search(tax_pack._fold("Jumlah tagihan: Rp 350.000")) and tax_pack.TOTAL_LINE.search(tax_pack._fold("Gaji bersih"))
    words = tax_pack_texts.WORDS["id"]
    assert not re.search(words["insurance"], "premi di produzione") and not re.search(words["health"], "klinik am park")
    assert not re.search(words["tax"], "spett. ditta") and not re.search(words["housing"], "air conditioning")
