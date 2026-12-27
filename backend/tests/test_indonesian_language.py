"""A question or an answer in Indonesian is known as Indonesian (language_detect, language_guard), in the formal and
the everyday register and with chat spellings; short texts of other languages do not become Indonesian. Malay shares
most of the words and is not told apart."""
import pytest

from app.services import language_guard, ocr_languages
from app.services.language_detect import language_of
from app.services.locale_rules import LANGUAGES, language_name

INDONESIAN = [
    "Anda tidak perlu membayar apa pun bulan ini. Tagihan listrik sebesar Rp 350.000 sudah dibayar pada 3 Januari.",
    "Surat ini berasal dari kantor pajak. Jumlah yang harus dibayar adalah Rp 386.400, paling lambat 31 Agustus 2027.",
    "Menurut surat tersebut, denda tilang harus dibayar sebelum tanggal 29 Desember 2026.",
]


@pytest.mark.parametrize("text", INDONESIAN)
def test_an_indonesian_answer_is_indonesian(text):
    assert language_of(text) == "Indonesian"
    assert language_guard.other_language(text, "Indonesian") is None
    assert language_guard.right_language(text, "Indonesian")
    assert language_guard.other_language(text, "English", whole=True) == "Indonesian"  # an English question, answered in Indonesian


@pytest.mark.parametrize("question", [
    "Berapa yang harus saya bayar dan kapan jatuh temponya?", "Apakah surat ini asli?", "Tolong ringkas dokumen ini.",
    "Mohon jelaskan isi surat dari kantor pajak.",                                   # formal
    "Gimana cara bayar tagihan listrik?", "Aku udah bayar belum ya?", "Saya nggak ngerti surat ini, bisa bantu?",  # everyday
    "yg mana tagihan yg blm dibayar?", "tdk usah, sdh sy bayar kok",                   # chat spellings
    "Siapa yang menulis surat ini?", "Kapan tenggat pembayaran pajak saya?", "Buat lebih singkat.",
])
def test_questions_in_indonesian(question):
    assert language_of(question) == "Indonesian"


@pytest.mark.parametrize("text, language", [
    ("Wie viel muss ich zahlen und bis wann?", "German"), ("How much do I have to pay and by when?", "English"),
    ("¿Cuánto tengo que pagar?", "Spanish"), ("Quanto devo pagar?", "Portuguese"), ("Bu fatura ne zaman ödenecek?", "Turkish"),
    ("Dan is het goed.", "Dutch"),                    # "dan" is Dutch for "then"
    ("Data total per person", None), ("ok", None), ("Pasta di mare", None), ("Hai ragione", None), ("Tak, dziękuję", "Polish"),
    ("Para ti", None), ("Sana ne?", None), ("Open the folder", "English"), ("Ya está", None),
])
def test_short_texts_of_other_languages_are_not_indonesian(text, language):
    assert language_of(text) == language


def test_the_guard_checks_indonesian_like_the_other_latin_languages():
    assert "Indonesian" in language_guard.LATIN and "Indonesian" in language_guard.LANGUAGES
    assert language_guard.expected("Indonesian", "Berapa yang harus saya bayar?") == "Indonesian"
    english = "The fine is 500,000 rupiah and you have to pay it within 15 days of the notice."
    assert language_guard.other_language(english, "Indonesian", whole=True) == "English"
    german = "Die Rechnung ist am 20. Dezember fällig und beträgt 262.935 Rupiah."
    assert language_guard.other_language(german, "Indonesian", whole=True) == "German"


def test_indonesian_is_a_language_of_letters_and_of_reading():
    assert "id" in LANGUAGES and language_name("id") == "Indonesian"
    assert ocr_languages.OF_APP["id"] == "ind" and "ind" in ocr_languages.BUNDLED and ocr_languages.CATALOG["ind"] == "Indonesian"
