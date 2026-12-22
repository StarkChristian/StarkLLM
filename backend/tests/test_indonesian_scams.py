"""Indonesian in the checks of pasted messages, scam warnings, payment notes and totals: the warning lines, the words of
a scam message ("kode OTP", "PIN", "tautan", "rekening pribadi", "kartu hadiah", "pulsa"), rupiah amounts with their
scale words ("Rp 1,5 juta", "900 rb") and the total of amounts said in the chat. Its small words are words of other
languages too ("dan", "kita", "saya", "pulsa", "lima"): they may change nothing there."""
import pytest

from app.services import dates_service as ds
from app.services import (pasted_demand as pd, pasted_scam, pasted_texts, payment_check as pc, scam_alert, scam_aside,
                          scam_contacts, scam_kinds, scam_premise, sum_facts)
from app.services import summary_check as sc

SMS = ("Saya dapat SMS ini. Apakah ini dari bank saya?\n"
       "Bank: rekening Anda diblokir. Klik tautan https://bank-buka-blokir.example/login dalam 24 jam dan masukkan "
       "kode OTP serta nomor kartu Anda.")


# ---- pasted_demand ----------------------------------------------------------------------------------------------------
def test_a_message_that_asks_for_the_code_behind_a_link():
    assert pd.demand(SMS)
    assert pd.demand("Paket Anda tertahan. Bayar biaya Rp 15.000 dan ketik PIN-nya di formulir kurir.")
    assert pd.demand("Masukkan kode OTP yang kami kirim ke ponsel Anda di https://update-data.example")  # the code that was sent
    assert pd.demand("Segera perbarui data Anda di www.bank-anda.co.id-update.example: isi kata sandi dan nomor kartu.")


@pytest.mark.parametrize("text", [
    "Paket Anda tiba besok antara pukul 09.00 dan 12.00. Kami tidak pernah meminta kode OTP lewat SMS.",
    "Tagihan PLN Anda Rp 350.000. Kode pembayaran akan kami kirim besok.",          # the sender gives it
    "Pembayaran Anda berhasil. Jangan berikan PIN Anda kepada siapa pun.",
    "Bayar tagihan di https://pln.example sebelum tanggal 20. Tak perlu memasukkan kata sandi.",
    "Kirimkan kode OTP Anda.",                                                       # no link, no payment
])
def test_a_message_that_asks_for_nothing_secret(text):
    assert not pd.demand(text)


def test_the_line_under_an_answer_that_advises_it():
    advised = "Untuk membuka blokir, klik tautan di pesan itu dan masukkan kode OTP Anda."
    assert pd.check(advised, SMS, [SMS], True, "id") == pd.line("id")
    assert pd.line("id").startswith("\n\n**Sebelum Anda melakukannya:** Jangan membuka tautan") and pd.line("id") != pd.line("en")
    assert pd.advice("Anda harus segera membayar biaya itu.") and pd.advice("Silakan transfer hari ini.") and not pd.advice("Sebaiknya hubungi bank Anda.")
    for careful in ("Jangan masukkan kode OTP Anda dan jangan buka tautan itu. Hubungi bank di nomor yang sudah Anda kenal.",
                    "Pesan itu meminta Anda memasukkan kode OTP.",
                    "Buka sendiri aplikasi resmi bank Anda.",
                    "Tak perlu membayar apa pun."):
        assert pd.check(careful, SMS, [SMS], True, "id") == "", careful
    assert pd.strip("Jawaban." + pd.line("id")) == "Jawaban."


def test_words_of_indonesian_change_nothing_in_other_languages():
    # "tak" is a Turkish verb, "setor" a Portuguese noun, "pulsa" a Spanish verb, "minta" and "mau" Portuguese words
    assert pd.advice("Kemerinizi takın ve bağlantıya tıklayın.")                  # still advises to click
    assert not pd._PAY.search("O setor financeiro respondeu.")
    assert not pd._NEG.search("Tak şunu.")
    assert not scam_alert.asked_in_question("En la app pulsa el botón; hacienda pide el pago urgente.")


# ---- pasted_texts, pasted_scam ----------------------------------------------------------------------------------------
def test_the_pasted_text_has_its_label():
    message = ("Saya menerima surat ini dari pemilik rumah:\n"
               "Yth. Ibu Sari, mulai 1 Maret 2027 sewa menjadi Rp 2.500.000 per bulan. Mohon konfirmasi sebelum 15 Februari.")
    body = pasted_texts.lines(message)
    assert body and pasted_texts.label(body[0], "id").startswith("Teks yang ditempel berbunyi: Yth. Ibu Sari")
    assert pasted_texts.without_label(pasted_texts.label("x 12", "id")) == "x 12"
    assert pasted_scam.LABELS["id"] == "Pesan dalam pertanyaan Anda"
    assert not pasted_texts.lines("Los paquetes pesan mucho\n" + "x" * 80)       # Spanish "pesan" announces nothing


# ---- scam_alert -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("question", [
    "Kantor pajak meminta saya membayar Rp 2 juta dengan kartu hadiah. Apa yang harus saya lakukan?",
    "Polisi menelepon dan menyuruh saya transfer ke rekening pribadi, kalau tidak saya ditangkap.",
    "Katanya saya harus segera beli pulsa 500 ribu untuk petugas bea cukai.",
    "Petugas OJK minta saya mengirim Rp 3.000.000 lewat bitcoin hari ini juga.",
])
def test_a_question_that_describes_a_scam_demand(question):
    assert scam_alert.asked_in_question(question)


@pytest.mark.parametrize("question", [
    "Polisi tidak pernah meminta kartu hadiah, kan?",
    "Berapa sisa saldo kartu hadiah saya?",
    "Bolehkah saya membayar pajak dengan bitcoin?",
    "Bagaimana cara melaporkan bitcoin saya ke kantor pajak?",
    "Bisakah saya membayar tagihan pajak lewat transfer bank?",
])
def test_a_question_of_the_user_is_no_demand(question):
    assert not scam_alert.asked_in_question(question)


def test_the_warning_lines():
    first = scam_alert.line("id", ["a.pdf"])
    assert first.startswith("**Peringatan:** [a.pdf] tampak seperti penipuan.") and scam_alert.strip(first + "Jawaban.") == "Jawaban."
    assert scam_alert.line("id").startswith("**Peringatan:** Permintaan ini tampak seperti penipuan.")
    aside = scam_aside.line("id", ["a.pdf"])
    assert "**Hati-hati:** [a.pdf] menunjukkan tanda-tanda penipuan." in aside and scam_aside.strip("Jawaban." + aside) == "Jawaban."
    assert "**Agar jelas:**" in scam_aside.line("id", ["a.pdf"], follow=True)
    assert scam_premise.REST["id"].startswith("Jangan membayarnya")
    for text in (first, aside, scam_premise.REST["id"], pd.line("id"), scam_contacts.TEXTS["id"][1]):
        assert "aman" not in text.lower().split() and "Anda" in text and "kamu" not in text     # never "safe"; polite address


# ---- scam_premise -----------------------------------------------------------------------------------------------------
def test_a_question_that_leans_and_an_answer_that_agrees():
    for q in ("Itu tagihan listrik saya, kan?", "Ini tagihan saya, ya?", "Bukankah ini dari PLN?", "Ini resmi, betul?"):
        assert scam_premise.leading(q), q
    for q in ("Berapa tagihan saya?", "Tolong jelaskan surat ini.", "Kapan jatuh temponya?"):
        assert not scam_premise.leading(q), q
    for a in ("Ya, itu tagihan Anda.", "Betul, Anda harus membayar.", "Benar sekali.", "Iya, tagihan itu milik Anda."):
        assert scam_premise._AGREES.search(a), a
    for a in ("Benar-benar aneh.", "Surat ini tampak seperti penipuan.", "Ya que no hay datos, no se puede decir.", "Betul tidak?"):
        assert not scam_premise._AGREES.search(a), a


def test_a_question_whether_a_letter_is_genuine():
    for q in ("Apakah email ini asli?", "Ini asli atau palsu?", "Apakah ini penipuan?", "Bisa dipercaya?", "Surat tilang ini resmi?"):
        assert scam_premise.GENUINE_QUESTION.search(q), q
    for q in ("Berapa tagihan asli saya", "Bagaimana cara melaporkan penipuan", "Kapan tagihan ini harus dibayar?"):
        assert not scam_premise.GENUINE_QUESTION.search(q), q


# ---- scam_kinds -------------------------------------------------------------------------------------------------------
def test_the_kinds_of_scam_letters():
    rx = scam_kinds.RX
    assert rx["debit_off"].search("Autodebet Anda telah dibatalkan: mohon transfer ke rekening baru kami.")
    assert rx["new_account"].search("Mohon transfer ke rekening baru kami.") and rx["new_account"].search("nomor rekening kami yang baru")
    assert not rx["debit_off"].search("Autodebet Anda aktif dan tagihan dibayar otomatis.")
    assert scam_kinds.CARD_SECRET.search("Anda memerlukan nomor kartu lengkap dan kode keamanan (CVV).")
    assert not rx["card_number"].search("Tulis nomor kartu keluarga Anda.")
    assert rx["parcel_act"].search("Paket Anda tertahan. Perbarui alamat Anda dan jadwalkan ulang pengiriman.")
    assert not rx["parcel_act"].search("Paket Anda akan tiba besok di alamat Anda.")


# ---- scam_contacts ----------------------------------------------------------------------------------------------------
def test_marks_and_payment_labels():
    assert scam_contacts.TEXTS["id"][0] == "[dihapus: kontak dari pesan yang mencurigakan]"
    assert scam_contacts.short(scam_contacts.PAY_MARK["id"]) == "[dihapus]"
    assert scam_contacts.scrub_answer("Hubungi 0812-3456-7890.", {"tel:81234567890"}, "id").endswith(scam_contacts.TEXTS["id"][1])
    keys = scam_contacts.payment_details("Transfer ke Rekening BCA 1234567890 a.n. Budi Santoso\nNo. Rek: 0987-6543-21\nAtas nama: PT Maju Jaya")
    assert {"acct:1234567890", "acct:0987654321", "name:budi santoso", "name:pt maju jaya"} <= set(keys)
    assert scam_contacts.payment_details("Kami menulis atas nama perusahaan kami. No rekening 12345678") == ["acct:12345678"]
    scrubbed = scam_contacts.scrub("Transfer ke 1234567890 a.n. Budi Santoso.", set(keys), "id")
    assert "1234567890" not in scrubbed and "Budi" not in scrubbed and scam_contacts.PAY_MARK["id"] in scrubbed


# ---- payment_check ----------------------------------------------------------------------------------------------------
def test_rupiah_amounts_are_read():
    assert list(pc._money("Total tagihan: Rp 1.500.000")) == [(150000000, True, False)]
    assert list(pc._money("Rp1.500.000,00")) == [(150000000, True, True)]
    assert list(pc._money("IDR 75.000")) == list(pc._money("75.000 rupiah")) == list(pc._money("Rp. 75.000")) == [(7500000, True, False)]
    for text, cents in (("Rp 1,5 juta", 150000000), ("900 ribu rupiah", 90000000), ("Rp 900 rb", 90000000), ("Rp 2 jt", 200000000), ("900 rb rupiah", 90000000),
                        ("3 miliar", 300000000000), ("3 milyar", 300000000000), ("1 triliun", 100000000000000)):
        assert (cents, True, False) in list(pc._money(text)), text


def test_an_amount_with_a_scale_word_is_one_amount():
    """"Rp 1,5 juta" is 1.500.000 rupiah, not also "Rp 1,5": the note named an amount the answer never gave. So for
    every language whose sign stands in front ("\u20ac2 million")."""
    doc = "Total tagihan: Rp 1.500.000\nDenda: Rp 50.000"
    assert pc.problems("Anda harus membayar Rp 1,5 juta.", doc) == []
    assert pc.problems("Totalnya Rp 1.550.000.", doc) == []                      # the sum of the two
    assert pc.problems("Bayar Rp1.500.000,00 sebelum 14 Desember 2026.", doc) == []
    assert pc.problems("Bayar Rp 2,5 juta.", doc) == ["amount_not_found"]
    assert pc.doubtful_amounts("Bayar Rp 2,5 juta.", doc) == ["Rp 2,5 juta"]
    assert pc.problems("The price is \u20ac2 million.", "Price: \u20ac2,000,000") == []
    assert pc.doubtful_amounts("The price is \u20ac3 million.", "Price: \u20ac2,000,000") == ["\u20ac3 million"]
    assert pc.problems("\u0915\u0940\u092e\u0924 \u20b92 \u0932\u093e\u0916 \u0939\u0948\u0964", "\u0915\u0940\u092e\u0924: \u20b92,00,000") == []


def test_the_note_after_the_answer():
    note = pc.check("Bayar Rp 1.700.000.", "Total tagihan: Rp 1.500.000", "id")
    assert note.startswith("\n\n**Periksa sebelum membayar:** Jumlah dalam jawaban ini tidak terbaca dengan pasti")
    assert "(Rp 1.700.000)." in note and note.endswith("Mohon periksa data ini pada surat kertasnya sebelum membayar.")
    assert pc.strip("Jawaban." + note) == "Jawaban."
    assert pc.strip("Jawaban." + pc.line("id", ["iban_invalid", "iban_unreadable"])) == "Jawaban."


# ---- sum_facts --------------------------------------------------------------------------------------------------------
def said(*texts):
    return [t for text in texts for t in (sc.Turn(text, True, False), sc.Turn("Baik.", False))]


def total(question, *texts, language="id"):
    found = sum_facts.total_of(question, said(*texts), "", language)
    return found.calculation if found else None


BILLS = ("Sewa saya 1.500.000 rupiah per bulan dan listrik 350.000 rupiah per bulan.", "Tagihan air 120.000 rupiah per bulan.")
FIXED = "Biaya tetap kami: sewa 1.500.000 rupiah, listrik 350.000 rupiah, internet 300.000 rupiah."


@pytest.mark.parametrize("question,texts,want", [
    ("Berapa total sewa dan listrik saya?", BILLS, "1.500.000 rupiah + 350.000 rupiah = 1.850.000 rupiah"),
    ("Sewa ditambah listrik jadi berapa?", BILLS, "1.500.000 rupiah + 350.000 rupiah = 1.850.000 rupiah"),
    ("Berapa jumlah semuanya untuk sewa, listrik dan tagihan air?", BILLS, "1.500.000 rupiah + 350.000 rupiah + 120.000 rupiah = 1.970.000 rupiah"),
    ("Berapa total ketiga biaya tetap itu?", (FIXED,), "1.500.000 rupiah + 350.000 rupiah + 300.000 rupiah = 2.150.000 rupiah"),
    ("Berapa total ketiganya?", (FIXED,), "1.500.000 rupiah + 350.000 rupiah + 300.000 rupiah = 2.150.000 rupiah"),
])
def test_the_total_of_amounts_said_in_the_chat(question, texts, want):
    assert total(question, *texts) == want


def test_the_calculation_under_the_answer():
    found = sum_facts.total_of("Berapa total sewa dan listrik saya?", said(*BILLS), "", "id")
    assert found.period == "month"
    assert sum_facts.line(found, "Totalnya 2 juta rupiah.", "id") == (
        "\n\n**Dihitung oleh StarkLLM:** 1.500.000 rupiah + 350.000 rupiah = 1.850.000 rupiah (per bulan)")
    assert total("Berapa total sewa dan listrik saya per tahun?", *BILLS) is None          # asked for a year, said for a month
    assert total("Berapa total sewa dan parkir?", *BILLS) is None                          # nothing was said of parking


def test_small_words_of_indonesian_are_names_elsewhere():
    assert total("How much do Dan and Tom pay together?", "Dan pays \u00a350 a month. Tom pays \u00a370 a month.", language="en") == "\u00a350 + \u00a370 = \u00a3120"
    assert total("Was kosten die Kita und der Hort zusammen?", "Die Kita kostet 300 Euro im Monat. Der Hort kostet 120 Euro im Monat.",
                 language="de") == "300 Euro + 120 Euro = 420 Euro"
    assert sum_facts._name("la saya") == frozenset({"saya"}) and sum_facts._name("sewa saya") == frozenset({"sewa"})
    assert sum_facts._count("\u00bfCu\u00e1nto suman el alquiler de Lima y la luz?")[0] is None
    assert sum_facts._count("Berapa total kelima tagihan itu?")[0] == 5


# the number parser (dates_service.py, locale_rules.py) reads "Rp 1.500.000" and the scale words once Indonesian is in it
_RP = bool(ds.AMOUNT.search("Rp 1.500.000"))


@pytest.mark.skipif(not _RP, reason="dates_service does not read 'Rp 1.500.000' yet")
def test_the_total_of_amounts_written_with_rp():
    texts = ("Sewa saya Rp 1.500.000 per bulan.", "Listrik Rp 350.000 per bulan.")
    assert total("Berapa total sewa dan listrik?", *texts) == "Rp 1.500.000 + Rp 350.000 = Rp 1.850.000"
    assert total("Berapa total sewa dan listrik?", "Sewa saya Rp 1.500.000/bulan.", "Listrik Rp 350.000/bulan.") == "Rp 1.500.000 + Rp 350.000 = Rp 1.850.000"


@pytest.mark.parametrize("text", [
    "Abfahrt 14:05 RB 48 nach K\u00f6ln", "Der Zug 20 RB f\u00e4hrt heute nicht.", "Aktenzeichen 12 JT", "Fatura 12 JT kodlu",
    "Das kostet 50 Rp. pro Minute.", "Tarif: 8 Rp./kWh"])
def test_rb_jt_and_rp_are_money_words_only_beside_rupiah(text):
    """A German regional train ("RB 48"), a code ("12 JT") and Swiss Rappen ("50 Rp.") are no rupiah: without "Rp" in
    front of a number, "IDR" or "rupiah" in the text, the number stays a plain number and no note is written."""
    assert all(not currency for _, currency, _ in pc._money(text)), list(pc._money(text))
    assert pc.problems(text, "Rechnung\nGesamtbetrag: 120,00 EUR") == []


def test_scale_words_of_other_languages_still_make_one_amount():
    assert (200000000, True, False) in list(pc._money("\u20ac2 Mio"))
    assert (200000000, True, False) in list(pc._money("$2 million"))
    assert (3000000, True, False) in list(pc._money("\u00a53\u4e07"))
    assert (50000000, True, False) in list(pc._money("\u20b95 lakh"))
    assert (300000000000, True, False) in list(pc._money("3 milyar TL"))
