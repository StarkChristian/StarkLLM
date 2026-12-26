"""Indonesian (id, the 14th language of the app) in the notices in front of an answer and in the checks of a question:
the notice is Indonesian ("Anda", the names of the app's pages as the interface writes them), a question in everyday
Indonesian is read like one in the other languages, and the Indonesian words change nothing for another language."""
import re

import pytest

from app.services import (image_notice, image_question, memory_service, model_choice, ollama_restart, picture_model,
                          replaced_notice, search_service, this_document, tool_scope, web_failed_notice, web_off_notice,
                          web_page, whole_text)


def test_the_notices_are_indonesian_and_polite():
    texts = [image_notice.text("id", "foto.jpg"), model_choice.notice("a:1b", "b:2b", "id"), ollama_restart.NOTES["id"],
             picture_model.notice("llava:latest", "qwen2.5vl:7b", "id"), web_off_notice.notice("offline", "id"),
             *web_failed_notice.TEXTS["id"].values(), *replaced_notice.TEXTS["id"], whole_text.NOTE["id"][0]]
    for text in texts:
        assert text and not re.search(r"\b(?:kamu|kau|anda|lo|elu)\b", text), text  # "Anda" with a capital letter only
        assert text not in (image_notice.TEXTS["en"], ollama_restart.NOTES["en"])
    assert image_notice.text("id-ID", "foto.jpg").startswith("Gambar \u2068foto.jpg\u2069 dari pertanyaan Anda sebelumnya")
    assert set(web_failed_notice.TEXTS["id"]) == set(web_failed_notice.TEXTS["en"])
    assert "Pusat Model" in picture_model.TEXTS["id"] and "mode Rahasia" in web_off_notice.TEXTS["id"][1]


def test_every_notice_is_taken_out_of_an_earlier_answer_again():
    assert model_choice.strip(model_choice.notice("a:1b", "b:2b", "id") + "Jawaban.") == "Jawaban."
    assert web_off_notice.strip(web_off_notice.notice("confidential", "id") + "Jawaban.") == "Jawaban."
    line = replaced_notice.notice([("a.pdf", "b.pdf", "")], "id")
    assert line == "a.pdf telah digantikan oleh [b.pdf].\n\n" and replaced_notice.strip(line + "Jawaban.") == "Jawaban."


def test_an_image_answer_addresses_the_user_with_anda():
    assert image_question.polite_rule("Indonesian") == 'Address the user politely ("Anda"), never with the familiar form.'


def test_the_result_of_a_tool_in_the_indonesian_interface_is_no_word_of_the_user():
    assert memory_service._TOOL_RESULT.search("Hasil alat list_directory:\n\n[FILE] a.pdf")
    assert memory_service._TOOL_RESULT.search("Hasil alat:\n\nok") and not memory_service._TOOL_RESULT.search("Hasilnya bagus: ya")


@pytest.mark.parametrize("question", ["Buatkan otomatisasi untuk tagihan saya", "Bagaimana cara mengotomatiskan email?",
                                      "tampilkan alur kerja saya", "otomasi apa saja yang aktif?"])
def test_an_indonesian_question_about_automations(question):
    assert tool_scope.is_automation_question(question)


@pytest.mark.parametrize("question", ["Apakah pembayaran otomatis saya sudah aktif?", "Berapa tagihan listrik saya?",
                                      "Surat ini dari siapa?"])
def test_an_indonesian_question_about_documents_is_no_automation_question(question):
    assert not tool_scope.is_automation_question(question)


def test_the_model_is_told_the_indonesian_word_that_opens_a_page():
    assert web_page._OPEN["id"] == "Buka"


def test_the_web_search_names_no_language_the_service_does_not_know():
    # Brave's search_lang has no Indonesian: the language is left out and the service finds it itself
    assert "id" not in search_service._BRAVE_LANGUAGES


def test_this_letter_in_indonesian_stands_behind_the_noun():
    assert this_document.points_at_one("Tagihan baru itu harus dibayar kapan?")
    assert this_document.points_at_one("isinya apa?") and this_document.points_at_one("Email ini penipuan bukan?")
    assert not this_document.points_at_one("Surat-surat ini isinya apa?") and not this_document.points_at_one("Tagihanku berapa?")
    # the little Indonesian words count only in an Indonesian question
    assert not this_document.points_at_one("What is the total?") and not this_document.points_at_one("Quanto tempo ho?")
    assert not this_document.points_at_one("What is in the file ini?")


def test_the_whole_text_in_indonesian():
    assert whole_text.asked("Tolong tunjukkan seluruh pidato seperti sekarang.") == ("id", "pidato")
    assert whole_text.asked("Bisa kirimkan lagi pidatonya yang lengkap?") == ("id", "pidatonya")
    assert whole_text.asked("Kirim surat ini ke kantor pajak") == () and whole_text.asked("Tampilkan semua surat saya") == ()
    assert any(rx.search("Tambahkan satu kalimat tentang anjingnya") for rx in whole_text._CHANGES)
    assert any(rx.search("Tolong hapus bagian kedua") for rx in whole_text._CHANGES)
    assert not any(rx.search("O discurso está mau.") for rx in whole_text._WISHES)  # "mau" is Portuguese too
