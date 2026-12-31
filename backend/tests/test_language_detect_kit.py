"""The language of short messages: no wrong language, and rarely none (MSI, 2.8.3, 19 Dec 2026).

"Cambia la fecha de inicio en proyecto.txt al 11 de marzo de 2027." was Dutch by its one word "en" and was answered in
Dutch every time; "Pourquoi les feuilles changent-elles ..." and "Borra la l\u00ednea Leche de compra.txt." had no language.
The questions stand in fixtures/language_detect.json.
"""
import json
import re
from pathlib import Path

import pytest

from app.services.language_detect import _ANY, _WORD_LISTS, _own_text, _tokens, apart, language_of

HERE = Path(__file__).parent
BANK = json.loads((HERE / "fixtures" / "language_detect.json").read_text(encoding="utf-8"))
I18N = HERE.parents[1] / "frontend" / "src" / "i18n"
UI = {"de": "German", "es": "Spanish", "fr": "French", "it": "Italian", "tr": "Turkish"}


def _found(part):
    return [(language, q, language_of(q)) for language, questions in BANK[part].items() for q in questions]


def test_every_question_of_the_everyday_kit():
    assert [f for f in _found("kit") if f[0] != f[2]] == []


def test_short_commands_never_get_a_wrong_language_and_rarely_none():
    found = _found("commands")
    assert len(found) >= 15 * 13 and min(len(v) for v in BANK["commands"].values()) >= 15
    assert [f for f in found if f[2] not in (f[0], None)] == []
    assert len([f for f in found if f[2] is None]) <= 5  # "Rename notes.txt to ideas.txt." stays


@pytest.mark.parametrize("question, language", [
    ("Senden neyden asla s\u00f6z etmemeni istedim?", "Turkish"),  # long chat L09: "senden" is a German word too
    ("Cambia la fecha de inicio en proyecto.txt al 11 de marzo de 2027.", "Spanish"),
    ("Borra la l\u00ednea Leche de compra.txt.", "Spanish"),
    ("Pourquoi les feuilles changent-elles de couleur en automne ?", "French"),
    ("Zmie\u0144 nazw\u0119 notatki.txt na pomysly.txt.", "Polish"),
    ("Is the letter from \u041c\u043e\u0441\u043a\u0432\u0430 genuine?", "English"),  # a quoted name in another script
    ("What does \"La factura vence el viernes\" mean?", "English"),  # quoted text is not the user's language
    ("Was bedeutet \"the bill is due until Friday\"?", None),
    ("ok", None), ("en", None), ("de la", None),
    # languages the lists do not know: no other one is named for their \u00e4 and \u00f6
    ("\u00c4r det ett brev fr\u00e5n banken?", None), ("Mik\u00e4 on laskun er\u00e4p\u00e4iv\u00e4?", None),
    ("N\u00e4r m\u00e5ste jag betala och hur mycket?", None),
])
def test_single_messages(question, language):
    assert language_of(question) == language


def test_ordinary_sentences_with_words_of_several_languages():
    """per, die, la, no, para, come, in, son, me ... in short sentences of the ten languages: never another language. Of the
    shortest ones about a third have none; then the chat's or the app's language counts."""
    bank = json.loads((HERE / "fixtures" / "shared_words.json").read_text(encoding="utf-8"))
    found = [(language, q, language_of(q)) for language, sentences in bank.items() for q in sentences]
    assert len(bank) == 10 and len(found) >= 165
    assert [f for f in found if f[2] not in (f[0], None)] == []
    assert sum(f[2] is None for f in found) <= 60


def test_shared_words_say_nothing_between_two_languages():
    assert apart("de la en", "Spanish", "French") == (0, 0)
    own, its = apart("Cambia la fecha", "Spanish", "Dutch")
    assert own >= 2 and its == 0
    # "adres" is Turkish, Dutch and Polish: in a Turkish message it may not speak for the other two
    assert apart("yeni adres", "Turkish", "Dutch") == (1, 0)
    assert apart("yeni adres", "Turkish", "Polish") == (1, 0)


def _texts(code):
    for key, text in json.loads((I18N / f"{code}.json").read_text(encoding="utf-8")).items():
        if isinstance(text, str) and text != key:
            text = re.sub(r"\{\w+\}", " ", text)
            if len(re.findall(r"[^\W\d_]{2,}", text)) >= 4:
                yield text


@pytest.mark.parametrize("code", list(UI))
def test_the_texts_of_the_app_are_hardly_ever_another_language(code):
    """Short labels are harder than questions: at most 3 of about 1,700 wrong (128 Spanish ones before), 10 % none."""
    found = [(t, language_of(t)) for t in _texts(code)]
    wrong = [f for f in found if f[1] not in (UI[code], None)]
    assert len(found) > 1000 and len(wrong) <= 3, wrong[:20]
    assert sum(f[1] is None for f in found) <= len(found) * 0.1


@pytest.mark.parametrize("code", list(UI))
def test_a_word_stands_in_every_language_that_has_it(code):
    """A common word of the app's texts in this language that only another language's list holds would speak for that
    one. Names and the words of the app itself are left out."""
    count = {}
    for text in _texts(code):
        for word in set(_tokens(_own_text(text))):
            count[word] = count.get(word, 0) + 1
    names = {"by", "word", "com", "ki", "parola", "account", "start"}
    missing = [w for w, n in count.items() if n >= 20 and w in _ANY and w not in _WORD_LISTS[UI[code]] and w not in names]
    assert missing == []
