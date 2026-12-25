"""Language-dependent questions outside the document search, checked in the ten languages of the app (2.8.1 audit):
whole-document and date questions, follow-ups, file names in questions, the language of short questions and the
letters a payment question names. Persian, Arabic, Chinese and Japanese text is written in escapes
(scripts/check-languages.py).
"""
import pytest

from app.services.date_question import DATE_QUESTION
from app.services.follow_up import is_follow_up
from app.services.language_detect import language_of
from app.services.named_files import named
from app.services.payments_overview import named_letters
from app.services.whole_question import ENDING, is_whole_document_question



WHOLE = {
    "en": "Summarise the book", "de": "Worum geht es in dem Buch?", "fr": "De quoi parle ce livre ?",
    "es": "¿De qué trata el libro?", "it": "Di cosa parla il libro?", "tr": "Kitap ne hakkında?",
    "fa": "\u0627\u06cc\u0646 \u06a9\u062a\u0627\u0628 \u0631\u0627 \u062e\u0644\u0627\u0635\u0647 \u06a9\u0646", "ar": "\u0644\u062e\u0635 \u0647\u0630\u0627 \u0627\u0644\u0643\u062a\u0627\u0628", "zh": "\u603b\u7ed3\u4e00\u4e0b\u8fd9\u672c\u4e66", "ja": "\u3053\u306e\u672c\u3092\u8981\u7d04\u3057\u3066\u304f\u3060\u3055\u3044",
}


@pytest.mark.parametrize("lang", sorted(WHOLE))
def test_a_whole_document_question_in_every_language(lang):
    assert is_whole_document_question(WHOLE[lang])


def test_ordinary_questions_are_no_whole_document_questions():
    for q in ["Wann muss ich zahlen?", "\u0642\u0628\u0636 \u0628\u0631\u0642 \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f", "\u8bf7\u95ee\u7535\u8d39\u662f\u591a\u5c11\uff1f", "\u96fb\u6c17\u4ee3\u306f\u3044\u304f\u3089\u3067\u3059\u304b\uff1f", "\u0645\u0627 \u0647\u0648 \u0627\u0644\u0645\u0628\u0644\u063a\u061f"]:
        assert not is_whole_document_question(q), q


def test_the_end_of_the_story_in_other_scripts():
    for q in ["\u8fd9\u672c\u4e66\u7684\u7ed3\u5c40\u662f\u4ec0\u4e48\uff1f", "\u3053\u306e\u7269\u8a9e\u306e\u7d50\u672b\u306f\uff1f", "\u0643\u064a\u0641 \u062a\u0646\u062a\u0647\u064a \u0627\u0644\u0642\u0635\u0629\u061f", "\u067e\u0627\u06cc\u0627\u0646 \u062f\u0627\u0633\u062a\u0627\u0646 \u0686\u06cc\u0633\u062a\u061f"]:
        assert ENDING.search(q), q


@pytest.mark.parametrize("question", [
    "\u6211\u4e0b\u5468\u6709\u4ec0\u4e48\u9884\u7ea6\uff1f", "\u6765\u9031\u306e\u4e88\u7d04\u306f\uff1f", "\u06a9\u06cc \u0628\u0627\u06cc\u062f \u0642\u0628\u0636 \u0631\u0627 \u0628\u067e\u0631\u062f\u0627\u0632\u0645\u061f", "\u0645\u062a\u0649 \u064a\u062c\u0628 \u0623\u0646 \u0623\u062f\u0641\u0639\u061f", "Wann muss ich zahlen?",
])
def test_a_date_question_in_every_script(question):
    assert DATE_QUESTION.search(question)


@pytest.mark.parametrize("question, follow", [
    ("\u90a3\u8981\u591a\u5c11\u94b1\uff1f", True), ("\u5b83\u4ec0\u4e48\u65f6\u5019\u5230\u671f\uff1f", True), ("\u305d\u308c\u3067\u3001\u3044\u304f\u3089\u9ad8\u304f\u306a\u308a\u307e\u3059\u304b\uff1f", True),
    ("\u0648\u0643\u0645 \u0633\u064a\u0643\u0644\u0641 \u0630\u0644\u0643\u061f", True), ("\u0648 \u0686\u0642\u062f\u0631 \u06af\u0631\u0627\u0646\u200c\u062a\u0631 \u0645\u06cc\u200c\u0634\u0648\u062f\u061f", True),
    ("\u5bb6\u5ead\u8d22\u4ea7\u4fdd\u9669\u6700\u665a\u4ec0\u4e48\u65f6\u5019\u53ef\u4ee5\u89e3\u9664\uff1f", False), ("\u0628\u06cc\u0645\u0647 \u062e\u0627\u0646\u0647 \u0631\u0627 \u062a\u0627 \u06a9\u06cc \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u0645 \u0641\u0633\u062e \u06a9\u0646\u0645\u061f", False),
    ("\u0648\u062b\u064a\u0642\u0629 \u0627\u0644\u062a\u0623\u0645\u064a\u0646 \u0645\u062a\u0649 \u062a\u0646\u062a\u0647\u064a\u061f", False),
])
def test_follow_ups_in_arabic_persian_chinese_and_japanese(question, follow):
    assert is_follow_up(question) is follow


@pytest.mark.parametrize("question, filename, hit", [
    ("\u0628\u0641\u0627\u062a\u0648\u0631\u0629 \u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0621 \u0645\u0627\u0630\u0627 \u0623\u0641\u0639\u0644", "\u0641\u0627\u062a\u0648\u0631\u0629 \u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0621.pdf", True),  # a prefix joined to the name
    ("\u0648\u0628\u0641\u0627\u062a\u0648\u0631\u0629 \u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0621", "\u0641\u0627\u062a\u0648\u0631\u0629 \u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0621.pdf", True),
    ("\u0645\u0633\u0641\u0627\u062a\u0648\u0631\u0629 \u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0621", "\u0641\u0627\u062a\u0648\u0631\u0629 \u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0621.pdf", False),  # inside another word
    ("\u0645\u0628\u0644\u063a \u0642\u0628\u0636 \u0628\u0631\u0642\u0650 \u0645\u0646", "\u0642\u0628\u0636 \u0628\u0631\u0642.pdf", True),
    ("\u0645\u0628\u0644\u063a \u0642\u0628\u0636 \u06f0\u06f6 \u0686\u06cc\u0633\u062a", "06-\u0642\u0628\u0636.pdf", True),  # the number behind the words
    ("Was steht im Zahnarzt 06?", "06-zahnarzt.pdf", True),
    ("İPTAL mektubunda ne yazıyor?", "iptal-mektubu.pdf", True),  # Turkish endings
    ("Elektrik faturasını ne zaman ödemeliyim?", "elektrik-fatura.pdf", True),
    ("Elektrikler nerede?", "elektrik-fatura.pdf", False),
    ("Que dit la facture d’électricité ?", "facture-electricite.pdf", True),  # little words between
    ("¿Qué dice el contrato de alquiler?", "contrato-alquiler.pdf", True),
    ("¿Qué dice el contrato alquiler?", "contrato-de-alquiler.pdf", True),
    ("What does the letter say?", "letter.pdf", False),
])
def test_file_names_in_questions(question, filename, hit):
    assert bool(named(question, [filename])) is hit


@pytest.mark.parametrize("question, language", [
    ("Quanto costa la bolletta?", "Italian"), ("Résume ce document", "French"), ("Resume este documento", "Spanish"),
    ("Summarize this document", "English"), ("Que dit ce contrat ?", "French"),
])
def test_the_language_of_short_questions(question, language):
    assert language_of(question) == language


LETTERS = [
    {"filename": "gas.pdf", "sender": "\u0634\u0631\u06a9\u062a \u06af\u0627\u0632 \u062a\u0647\u0631\u0627\u0646"}, {"filename": "bargh.pdf", "sender": "\u0634\u0631\u06a9\u062a \u062a\u0648\u0632\u06cc\u0639 \u0628\u0631\u0642"},
    {"filename": "elec.pdf", "sender": "\u0634\u0631\u0643\u0629 \u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0621 \u0627\u0644\u0646\u0645\u0648\u0630\u062c\u064a\u0629"}, {"filename": "water.pdf", "sender": "\u0634\u0631\u0643\u0629 \u0627\u0644\u0645\u064a\u0627\u0647"},
    {"filename": "zh.pdf", "sender": "\u793a\u4f8b\u7535\u529b\u6709\u9650\u516c\u53f8"}, {"filename": "ja.pdf", "sender": "\u4f8b\u91ce\u96fb\u529b\u682a\u5f0f\u4f1a\u793e"},
    {"filename": "\u8d26\u5355.pdf", "sender": None}, {"filename": "Stadtwerke.pdf", "sender": "Stadtwerke Rheinstadt"},
]


@pytest.mark.parametrize("question, files", [
    ("\u0642\u0628\u0636 \u0634\u0631\u06a9\u062a \u06af\u0627\u0632 \u0631\u0627 \u06a9\u06cc \u0628\u0627\u06cc\u062f \u0628\u067e\u0631\u062f\u0627\u0632\u0645\u061f", ["gas.pdf"]),
    ("\u0686\u0647 \u0642\u0628\u0648\u0636\u06cc \u0628\u0627\u06cc\u062f \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u0645\u061f", []),  # "company", "bill" and "pay" name no letter
    ("\u0645\u062a\u0649 \u064a\u062c\u0628 \u0623\u0646 \u0623\u062f\u0641\u0639 \u0641\u0627\u062a\u0648\u0631\u0629 \u0634\u0631\u0643\u0629 \u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0621\u061f", ["elec.pdf"]),
    ("\u0645\u0627\u0630\u0627 \u064a\u062c\u0628 \u0623\u0646 \u0623\u062f\u0641\u0639 \u0647\u0630\u0627 \u0627\u0644\u0634\u0647\u0631\u061f", []),
    ("\u793a\u4f8b\u7535\u529b\u7684\u8d26\u5355\u4ec0\u4e48\u65f6\u5019\u8981\u4ed8\uff1f", ["zh.pdf"]),
    ("\u6211\u8fd9\u4e2a\u6708\u8981\u4ed8\u54ea\u4e9b\u8d26\u5355\uff1f", []),
    ("\u4f8b\u91ce\u96fb\u529b\u306e\u8acb\u6c42\u306f\u3044\u3064\u6255\u3046\uff1f", ["ja.pdf"]),
    ("\u4eca\u6708\u306f\u4f55\u3092\u6255\u3046\u5fc5\u8981\u304c\u3042\u308a\u307e\u3059\u304b\uff1f", []),
    ("Was muss ich an die Stadtwerke zahlen?", ["Stadtwerke.pdf"]),
    ("¿Qué tengo que pagar antes de fin de año?", []),
])
def test_the_letters_a_payment_question_names(question, files):
    assert named_letters(question, LETTERS) == files


def test_a_whole_document_question_finds_its_book_by_a_chinese_name():
    from app.services import summaries
    docs = [{"name": "红楼梦.pdf", "path": "a"}, {"name": "西游记.pdf", "path": "b"}]
    assert summaries.pick(docs, "总结一下红楼梦") == [docs[0]]
    assert summaries.pick(docs, "Summarise Hong Lou Meng") == []
