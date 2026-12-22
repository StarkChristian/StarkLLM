"""Indonesian is one of the app's languages: the notices of an Indonesian answer are Indonesian, a wish for a language and
a standing wish are read in Indonesian, and Indonesian is named in the other languages (as test_hindi_notice_language.py)."""
from app.services import answer_persona, answer_sanitizer, change_claims, current_info, summary_language
from app.services.chat_pipeline.answer_text import APP_LANGUAGES, notice_language
from app.services.language_wish import _NAMES, asked_languages


def test_indonesian_is_an_app_language():
    assert "id" in APP_LANGUAGES and APP_LANGUAGES.index("id") == APP_LANGUAGES.index("ru") + 1
    assert current_info.APP_LANGUAGES == APP_LANGUAGES
    assert answer_persona.LANGUAGES["id"] == "Indonesian" and all(len(names) == 14 for names in _NAMES.values())


def test_notices_of_an_indonesian_answer_are_indonesian():
    assert notice_language("IBAN?", "id-ID") == "id"  # the interface language when the question says nothing
    assert notice_language("ok", "en", wished="Indonesian") == "id"
    assert change_claims.TEXTS["id"][0] == "Catatan:" and "Anda" in current_info.TEXTS["id"]["off"]
    assert "bahasa Indonesia" in summary_language.wish("Indonesian") and answer_sanitizer._MEANT["Indonesian"] == "dokumen Anda"


def test_a_language_wish_in_indonesian():
    assert asked_languages("Tulis jawabannya dalam bahasa Inggris.") == ["English"]
    assert asked_languages("Terjemahkan ini ke bahasa Jerman") == asked_languages("Terjemahkan ke Jerman") == ["German"]
    assert asked_languages("Tolong jawab pakai bahasa Indonesia") == asked_languages("jelaskan dgn bhs indonesia ya") == ["Indonesian"]
    assert asked_languages("Tulis dalam bahasa Prancis dan bahasa Inggris") == ["French", "English"]
    assert asked_languages("Bisakah Anda menulis dalam bahasa Jepang?") == ["Japanese"]
    assert asked_languages("Jelaskan dalam bahasa Italia") == ["Italian"] and asked_languages("Ringkas dalam bahasa Mandarin") == ["Chinese"]
    # no wish: a question about letters, a letter to a country, money to an account, a letter that is in a language
    for message in ("Surat mana yang ditulis dalam bahasa Jerman?", "Tulis surat ke Jerman", "Kirim uang ke rekening Jerman",
                    "Balas surat berbahasa Jerman itu", "Apa isi surat dalam bahasa Inggris ini?", "Jelaskan tentang Italia"):
        assert asked_languages(message) == [], message
    # Indonesian named in the other languages
    assert asked_languages("Write it in Indonesian") == asked_languages("Responda em indonésio") == ["Indonesian"]
    assert asked_languages("Antworte auf Indonesisch") == asked_languages("Напиши по-индонезийски") == ["Indonesian"]
    assert asked_languages("用印尼语回答") == asked_languages("インドネシア語で書いてください") == asked_languages("Endonezce yaz") == ["Indonesian"]
    assert asked_languages("Write a letter about Indonesia.") == []


def test_a_country_is_no_language_in_the_other_languages():
    # "Rusia", "Italia", "Korea", "Indonesia" are countries elsewhere: the Indonesian names carry "bahasa"
    assert answer_persona.standing_language("Responde siempre en español sobre Rusia") == "es"
    assert answer_persona.standing_language("Always answer in English about Indonesia") == "en"
    assert answer_persona.standing_language("Antworte immer auf Deutsch, auch über Korea") == "de"


def test_a_standing_wish_and_a_name_in_indonesian():
    assert answer_persona.standing_language("Selalu jawab dalam bahasa Indonesia") == "id"
    assert answer_persona.standing_language("Mulai sekarang pakai bahasa Indonesia saja ya") == "id"
    assert answer_persona.standing_language("Tolong selalu jawab pakai bahasa Italia") == "it"
    assert answer_persona.standing_language("Always answer in Indonesian") == "id"
    assert answer_persona.standing_language("Jawab dalam bahasa Inggris") is None  # once, not always
    assert answer_persona.standing_language("Tulis surat untuk atasan, selalu dalam bahasa Inggris") is None
    assert answer_persona.asked_call_me("Panggil saya Bu Ani") == "Bu Ani"
    assert answer_persona.asked_call_me("panggil saya dengan nama Rudi") == "Rudi"
    assert answer_persona.asked_call_me("Panggil saya besok") is None
    assert answer_persona.asked_call_me("Call me Hari") == "Hari"  # "hari" (day) is no word that stops a name


def test_the_current_info_notice_of_an_indonesian_question():
    for question in ("Apa berita terkini?", "Bagaimana cuaca besok di Bandung?", "1 dolar berapa rupiah?", "Berapa harga emas Antam?",
                     "Apakah besok hujan?", "Ada berita apa hari ini?", "Siapa yang menang pertandingan timnas kemarin?"):
        assert current_info.detect(question) == "id", question
    for question in ("Tagihan mana yang harus saya bayar sebelum Jumat?", "Apa yang tertulis di surat dari bank?",
                     "Kapan jatuh tempo tagihan listrik PLN saya?", "Berapa total yang harus saya bayar minggu ini?",
                     "Berapa hasil 12 kali 12?", "Siapa presiden pertama Indonesia?"):
        assert current_info.detect(question) is None, question
    assert current_info.TEXTS["id"]["offline"].format(level=current_info.LEVEL_NAMES["id"][0]).count("“Offline”") == 1
