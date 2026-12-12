"""The keyword half of the hybrid search in every language (2.8.1, keyword_search.py).

MSI model comparison of 12 Dec 2026: the Persian question "for each of the five SMS: scam or not?" did not get the
third piece of 04-sms.md (SMS 4 and 5: a bank statement, mostly numbers), in German it did. The eval of the ten app
languages (eval/retrieval/same_lang.py) showed the same in Arabic and Turkish. The causes, each tested here:
Arabic and Persian stop words were not left out, the Latin stop words with accents never matched the folded text,
numbers made a piece "long", and a word with another ending ("mesaja" / "mesaj") did not count.
Persian, Arabic and Turkish text is written with escapes (the languages check of CI).
"""
import os
import sys
import uuid

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services import keyword_search as ks
from app.services import search_words
from app.services.rag_service import KEYWORD_STOP_WORDS, _fold, rag_service


@pytest.fixture()
def collection():
    name = f"test_{uuid.uuid4().hex[:12]}"
    col = rag_service.chroma_client.get_or_create_collection(name)
    yield col
    rag_service.chroma_client.delete_collection(name)


def _add(col, texts, source="04-sms.md"):
    col.add(ids=[f"c{i}" for i in range(len(texts))], documents=texts,
            metadatas=[{"source": source} for _ in texts], embeddings=[[0.1] * 8 for _ in texts])


def _words(text):
    return search_words.tokens(_fold(text))


# the question of the MSI case, and a contract clause full of the question's small words
FA_QUESTION = "\u0628\u0631\u0627\u06cc \u0647\u0631 \u06cc\u06a9 \u0627\u0632 \u067e\u0646\u062c \u067e\u06cc\u0627\u0645\u06a9 \u0628\u06af\u0648: \u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc \u0627\u0633\u062a \u06cc\u0627 \u0646\u0647\u060c \u0686\u0631\u0627\u060c \u0648 \u0645\u0646 \u0686\u0647 \u06a9\u0627\u0631 \u0628\u0627\u06cc\u062f \u0628\u06a9\u0646\u0645\u061f"
FA_CLAUSE = ("\u0645\u0633\u062a\u0623\u062c\u0631 \u0628\u0627\u06cc\u062f \u0647\u0631 \u0645\u0627\u0647 \u0627\u062c\u0627\u0631\u0647\u200c\u0628\u0647\u0627 \u0631\u0627 \u062a\u0627 \u0631\u0648\u0632 \u067e\u0646\u062c\u0645 \u0628\u0647 \u062d\u0633\u0627\u0628 \u0645\u0648\u062c\u0631 \u0648\u0627\u0631\u06cc\u0632 \u06a9\u0646\u062f \u0648 \u0627\u06af\u0631 \u0627\u0632 \u0627\u06cc\u0646 \u06a9\u0627\u0631 \u062e\u0648\u062f\u062f\u0627\u0631\u06cc \u06a9\u0646\u062f\u060c "
             "\u0645\u0648\u062c\u0631 \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u062f \u0628\u0631\u0627\u06cc \u0647\u0631 \u0631\u0648\u0632 \u062a\u0623\u062e\u06cc\u0631 \u0648\u062c\u0647 \u0627\u0644\u062a\u0632\u0627\u0645 \u0628\u06af\u06cc\u0631\u062f\u061b \u0627\u06cc\u0646 \u062d\u0642 \u0628\u0631\u0627\u06cc \u0645\u0648\u062c\u0631 \u0627\u0633\u062a \u0648 \u0645\u0633\u062a\u0623\u062c\u0631 \u0628\u0627\u06cc\u062f \u0622\u0646 \u0631\u0627 \u0628\u067e\u0631\u062f\u0627\u0632\u062f "
             "\u0648 \u0627\u0632 \u0622\u0646 \u0686\u0647 \u062f\u0631 \u0627\u06cc\u0646 \u0628\u0646\u062f \u0622\u0645\u062f\u0647 \u0627\u0633\u062a \u06cc\u0627 \u062f\u0631 \u0628\u0646\u062f \u062f\u06cc\u06af\u0631\u060c \u0647\u0631 \u06cc\u06a9 \u0627\u0632 \u0637\u0631\u0641\u06cc\u0646 \u0628\u0627\u06cc\u062f \u067e\u06cc\u0631\u0648\u06cc \u06a9\u0646\u062f.")
FA_SMS = ("\u067e\u06cc\u0627\u0645\u06a9 \u06f4 \u0641\u0631\u0633\u062a\u0646\u062f\u0647: ArianMehrBank \u0632\u0645\u0627\u0646: \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f2\u06f6 \u2013 \u06f1\u06f8:\u06f3\u06f0 \u0628\u0627\u0646\u06a9 \u0622\u0631\u06cc\u0646\u200c\u0645\u0647\u0631 \u0628\u0631\u062f\u0627\u0634\u062a (\u062e\u0631\u06cc\u062f \u06a9\u0627\u0631\u062a\u06cc): "
          "\u06f2\u066c\u06f3\u06f5\u06f0\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644 \u062d\u0633\u0627\u0628: ...\u06f4\u06f5\u06f2\u06f1 \u0645\u0627\u0646\u062f\u0647: \u06f3\u06f8\u066c\u06f7\u06f4\u06f0\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644 \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f2\u06f6 \u2013 \u06f1\u06f8:\u06f2\u06f9 "
          "\u067e\u06cc\u0627\u0645\u06a9 \u06f5 \u0641\u0631\u0633\u062a\u0646\u062f\u0647: \u200e+98 900 000 0091 \u0632\u0645\u0627\u0646: \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f2\u06f7 \u2013 \u06f2\u06f0:\u06f5\u06f8 \u0645\u0628\u0644\u063a \u06f3\u066c\u06f8\u06f5\u06f0\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644")


def test_persian_stop_words_do_not_drive_the_ranking(collection):
    _add(collection, [FA_CLAUSE, FA_SMS])
    res = rag_service._keyword_query(collection, FA_QUESTION, 5)
    assert res and res[0]["content"] == FA_SMS, [r["content"][:30] for r in res]


def test_persian_and_arabic_small_words_are_stop_words():
    terms = ks.question_words(_words(FA_QUESTION), KEYWORD_STOP_WORDS)
    for word in ("\u0627\u0632", "\u0627\u0633\u062a", "\u0628\u0631\u0627\u06cc", "\u0647\u0631", "\u06cc\u06a9", "\u0628\u0627\u06cc\u062f", "\u0686\u0647"):
        assert search_words.fold_scripts(word) not in terms
    assert "\u067e\u06cc\u0627\u0645\u06a9" in terms and "\u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc" in terms
    arabic = ks.question_words(_words("\u0644\u0643\u0644 \u0631\u0633\u0627\u0644\u0629: \u0647\u0644 \u0647\u064a \u0627\u062d\u062a\u064a\u0627\u0644 \u0623\u0645 \u0644\u0627\u061f \u0648\u0645\u0627\u0630\u0627 \u064a\u062c\u0628 \u0623\u0646 \u0623\u0641\u0639\u0644\u061f"), KEYWORD_STOP_WORDS)
    assert search_words.fold_scripts("\u0631\u0633\u0627\u0644\u0629") in arabic
    assert not {"\u0647\u0644", "\u0647\u06cc", "\u0644\u0627", "\u0627\u0645", "\u06cc\u062c\u0628"} & set(arabic)


@pytest.mark.parametrize("word", ["i\u00e7in", "o\u00f9", "perch\u00e9", "n\u00e3o", "\u00e9tait", "c\u00f3mo", "\u00e7ok"])
def test_stop_words_with_accents_match_the_folded_text(word):
    assert _fold(word) in KEYWORD_STOP_WORDS


def test_turkish_question_finds_the_messages(collection):
    clause = ("Kirac\u0131 her ay i\u00e7in kira bedelini ve aidat\u0131 \u00f6der; bu \u00f6deme ne zaman ve nas\u0131l yap\u0131l\u0131r, hangi hesaba "
              "yat\u0131r\u0131l\u0131r, bunun i\u00e7in kiraya veren ne yapar, s\u00f6zle\u015fmede ne yaz\u0131yor, her \u015fey bu maddede.")
    sms = ("Mesaj 4 G\u00f6nderen: YESILVADI 08.12.2026 11:19'da 4521 ile biten kart\u0131n\u0131zla 1.284,50 TL harcama "
           "yap\u0131lm\u0131\u015ft\u0131r. Bakiye: 18.430,55 TL. Mesaj 5 G\u00f6nderen: +90 502 000 01 93 son uyar\u0131 1.500 TL")
    _add(collection, [clause, sms])
    res = rag_service._keyword_query(collection, "Be\u015f k\u0131sa mesaja bak: her mesaj i\u00e7in doland\u0131r\u0131c\u0131l\u0131k m\u0131, de\u011fil mi, "
                                                 "neden ve ne yapmal\u0131y\u0131m?", 5)
    assert res and res[0]["content"] == sms, [r["content"][:30] for r in res]


def test_numbers_do_not_make_a_piece_long():
    statement = ["balance", "statement"] + [str(n) for n in range(40)]
    prose = ["balance", "contract", "tenant", "landlord", "month", "notice", "repair", "heating", "deposit", "clause",
             "agreement", "payment", "premises", "utilities", "parking"]
    ranked = ks.rank(["balance"], [prose, statement])
    assert ranked[0][1] == 1, ranked


@pytest.mark.parametrize("term,word", [
    ("mesaja", "mesaj"), ("mesaj", "mesajlar"), ("nachricht", "nachrichten"), ("messages", "message"),
    (search_words.fold_scripts("\u067e\u06cc\u0627\u0645\u06a9"), search_words.fold_scripts("\u067e\u06cc\u0627\u0645\u06a9\u0647\u0627")),
])
def test_a_word_with_another_ending_counts_as_a_variant(term, word):
    assert ks.variants(term, [word]).get(word) == ks.VARIANT_WEIGHT


@pytest.mark.parametrize("term,word", [
    ("rent", "parent"), ("card", "cardiology"), ("2026", "20261"), ("\u5bb6\u8cc3", "\u5bb6\u8cc3\u306f"), ("sms", "smsler"),
])
def test_no_variant_for_other_words_numbers_or_short_words(term, word):
    assert word not in ks.variants(term, [word])


def test_the_word_itself_counts_more_than_a_variant():
    ranked = ks.rank(["message"], [["messages", "sent"], ["message", "sent"]])
    assert [i for _, i in ranked] == [1, 0]


def test_latin_question_ranking_is_unchanged_in_kind(collection):
    _add(collection, ["Zwischen der Firma und dem Kunden wird der Vertrag geschlossen, wie der Anhang beschreibt.",
                      "Seriennummer SN-88123 des Motors wurde am Montag gepr\u00fcft."])
    res = rag_service._keyword_query(collection, "Wie lautet die Seriennummer des Motors?", 5)
    assert res and "SN-88123" in res[0]["content"]
