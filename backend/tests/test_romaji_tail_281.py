"""2.8.1-beta.2 (Topol, qwen3:14b), tr Q7: a Turkish answer ended with a few romanized Japanese words. The prompt held
no Japanese; the check for answers in another script looks at the script only. A last sentence in romanized Japanese
is dropped from an answer in a Latin-script language; real content, names, amounts, quoted phrases, lists and answers
that speak of Japanese are kept."""
import pytest

from app.services.answer_sanitizer import AnswerSanitizer, sanitize_answer, sanitize_stream
from app.services.romaji_tail import is_romaji_sentence

TR_Q7 = ("Sözleşmedeki aylık kira (9.500 TL), faturadaki tutardan (4.200 TL) daha yüksektir. "
         "Yani sözleşme tutarı daha büyüktür.")


@pytest.mark.parametrize("tail", [
    " Kore wa totemo takai desu ne.",
    "\n\nArigatou gozaimasu!",
    " Sou desu ne. Yoroshiku onegaishimasu.",
    " Wakarimashita",
])
def test_a_romanized_japanese_tail_is_dropped_from_a_turkish_answer(tail):
    assert sanitize_answer(TR_Q7 + tail, language="Turkish") == TR_Q7
    streamed = "".join(sanitize_stream([(TR_Q7 + tail)[i:i + 5] for i in range(0, len(TR_Q7 + tail), 5)],
                                       language="Turkish"))
    assert streamed.strip() == TR_Q7


@pytest.mark.parametrize("language, answer", [
    ("German", "Die Miete laut Vertrag (850 €) ist höher als die Rechnung (120 €)."),
    ("English", "The rent in the contract is higher than the bill."),
    ("Italian", "L'affitto del contratto è più alto della bolletta."),
])
def test_in_every_latin_script_language(language, answer):
    assert sanitize_answer(answer + " Sore wa takai desu yo.", language=language) == answer


def test_a_romanized_sentence_in_the_middle_is_kept():
    text = "Sözleşme daha yüksektir. Arigatou gozaimasu. Fatura 4.200 TL."
    assert sanitize_answer(text, language="Turkish") == text


@pytest.mark.parametrize("language, text", [
    # the answer speaks of Japanese: its romaji is meant
    ("Turkish", "Japonca teşekkür şöyle söylenir:\nArigatou gozaimasu."),
    ("English", "In Japanese you would say it like this.\nDouzo yoroshiku onegaishimasu."),
    # a list of phrases
    ("English", "Useful phrases:\n- Konnichiwa\n- Arigatou gozaimasu"),
    # quoted, with an amount
    ("Turkish", "Mesajda şu yazıyor: \"Arigatou gozaimasu\"."),
    ("Turkish", "Fatura yüksek. Kore wa 9500 en desu."),
])
def test_meant_japanese_is_kept(language, text):
    assert sanitize_answer(text, language=language) == text


def test_romaji_that_stands_in_the_documents_is_kept():
    text = "Mesaj kibar bir teşekkürle biter. Arigatou gozaimasu."
    passages = "[Document: sms.txt] Paketiniz yolda. Arigatou gozaimasu."
    assert sanitize_answer(text, language="Turkish", passages=passages) == text


def test_answers_in_japanese_or_in_no_known_language_are_left_alone():
    ja = "契約の家賃の方が高いです。 Arigatou gozaimasu."
    assert sanitize_answer(ja, language="Japanese") == ja
    assert sanitize_answer(TR_Q7 + " Arigatou gozaimasu.", language=None) == TR_Q7 + " Arigatou gozaimasu."


@pytest.mark.parametrize("sentence", [
    "Sato Hanako.", "Yamato Unyu.", "Ne yazık ki öyle.", "Ne sono sicuro.", "Ja, so ist es.", "Yo no sé.",
    "Peki ne yapmalı?", "Sono le sei.", "Made in Japan.", "Kara para aklama yasaktır.", "Hai ragione.",
    "Kore wa 9500 en desu.", "Kimono, sushi, karate.",
])
def test_names_and_words_of_the_app_languages_are_not_romaji(sentence):
    assert not is_romaji_sentence(sentence)


@pytest.mark.parametrize("sentence", [
    "Arigatou gozaimasu.", "Kore wa totemo takai desu ne.", "Yoroshiku onegaishimasu!", "Sou desu ka",
])
def test_romanized_japanese_sentences(sentence):
    assert is_romaji_sentence(sentence)


def test_the_sanitizer_keeps_what_it_dropped():
    s = AnswerSanitizer(language="Turkish")
    out = s.feed(TR_Q7 + " Arigatou gozaimasu.") + s.finish()
    assert out.strip() == TR_Q7 and s.tail_dropped.strip() == "Arigatou gozaimasu."
