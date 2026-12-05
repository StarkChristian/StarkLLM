"""A workspace with letters in several languages: an Arabic or a Japanese question finds the Arabic or Japanese letter.

Found by a test on a Windows PC (2.7.0, nomic-embed-text): with the same letters in German, English, Turkish, Persian,
Arabic and Japanese in one workspace, the answer named the right file for every German, English, Turkish and Persian
question, for 0 of 604 Arabic and for 3 of 626 Japanese ones. Their sources were the English letters. Two causes:

* the query bridge (services/query_bridge.py): most letters are in Latin script, so the question was translated into
  English and only the translation was searched. The letter in the question's own language was never looked for;
* the keyword search split text at spaces: a Japanese clause was one "word" and never met a letter.

The letters here are invented. A real collection; the embedding is a stand-in that, like nomic-embed-text, sees nothing
across scripts (hashed pairs of characters). No network and no model."""
import math
import uuid
import zlib

import pytest

from app.services import query_bridge, search_words, source_quality
from app.services import rag_service as rs
from app.services.rag_service import RAGService, _fold, rag_service

LETTERS = {
    "q001_en.txt": "Birchfield Homes Ltd. Dear tenant, the monthly rent for your flat will rise from £1,150 to £1,225 "
                   "from 1 February 2027. Please pay the new rent by the first day of each month.",
    "q002_en.txt": "Morven Dental Practice. Invoice for your dental treatment on 20 November 2026: the amount due is "
                   "£86.40. Please pay this bill by 15 December 2026.",
    "q003_en.txt": "Northlight Insurance. Renewal of your car insurance: the premium for your car is £612 per year. "
                   "The new contract starts on 1 January 2027.",
    "q004_en.txt": "Harrowgate Library. The books you borrowed are due back on 9 December 2026. After that day the "
                   "library charges 20 pence per book and day.",
    "q005_en.txt": "Tannerby Water. Your water meter will be read on 14 January 2027 between 8 and 12 o'clock. Please "
                   "make sure that the meter in the cellar can be reached.",
    "q006_en.txt": "Elmsworth Council. Your parking permit for Quarry Lane ends on 31 March 2027. You can renew the "
                   "permit at the town hall or by post for a fee of £45.",
    "q001_ar.txt": "\u0634\u0631\u0643\u0629 \u0628\u064a\u0631\u062a\u0634\u0641\u064a\u0644\u062f \u0644\u0644\u0625\u0633\u0643\u0627\u0646. \u0639\u0632\u064a\u0632\u064a \u0627\u0644\u0645\u0633\u062a\u0623\u062c\u0631\u060c \u0633\u064a\u0631\u062a\u0641\u0639 \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0627\u0644\u0634\u0647\u0631\u064a \u0644\u0634\u0642\u062a\u0643 \u0645\u0646 1,150 \u062c\u0646\u064a\u0647\u064b\u0627 \u0625\u0644\u0649 1,225 \u062c\u0646\u064a\u0647\u064b\u0627 "
                   "\u0627\u0639\u062a\u0628\u0627\u0631\u064b\u0627 \u0645\u0646 1 \u0641\u0628\u0631\u0627\u064a\u0631 2027. \u064a\u0631\u062c\u0649 \u062f\u0641\u0639 \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0627\u0644\u062c\u062f\u064a\u062f \u0641\u064a \u0627\u0644\u064a\u0648\u0645 \u0627\u0644\u0623\u0648\u0644 \u0645\u0646 \u0643\u0644 \u0634\u0647\u0631.",
    "q002_ar.txt": "\u0639\u064a\u0627\u062f\u0629 \u0645\u0648\u0631\u0641\u0646 \u0644\u0637\u0628 \u0627\u0644\u0623\u0633\u0646\u0627\u0646. \u0641\u0627\u062a\u0648\u0631\u0629 \u0639\u0644\u0627\u062c \u0627\u0644\u0623\u0633\u0646\u0627\u0646 \u0628\u062a\u0627\u0631\u064a\u062e 20 \u0646\u0648\u0641\u0645\u0628\u0631 2026: \u0627\u0644\u0645\u0628\u0644\u063a \u0627\u0644\u0645\u0633\u062a\u062d\u0642 86.40 \u062c\u0646\u064a\u0647\u064b\u0627. "
                   "\u064a\u0631\u062c\u0649 \u062f\u0641\u0639 \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629 \u0642\u0628\u0644 15 \u062f\u064a\u0633\u0645\u0628\u0631 2026.",
    "q003_ar.txt": "\u0634\u0631\u0643\u0629 \u0646\u0648\u0631\u062b\u0644\u0627\u064a\u062a \u0644\u0644\u062a\u0623\u0645\u064a\u0646. \u062a\u062c\u062f\u064a\u062f \u062a\u0623\u0645\u064a\u0646 \u0627\u0644\u0633\u064a\u0627\u0631\u0629: \u0642\u0633\u0637 \u0627\u0644\u062a\u0623\u0645\u064a\u0646 \u0627\u0644\u0633\u0646\u0648\u064a \u0644\u0633\u064a\u0627\u0631\u062a\u0643 \u0647\u0648 612 \u062c\u0646\u064a\u0647\u064b\u0627\u060c \u0648\u064a\u0628\u062f\u0623 \u0627\u0644\u0639\u0642\u062f "
                   "\u0627\u0644\u062c\u062f\u064a\u062f \u0641\u064a 1 \u064a\u0646\u0627\u064a\u0631 2027.",
    "q001_ja.txt": "バーチフィールド住宅株式会社。ご入居者様へ。お部屋の家賃は2027年2月1日から月額1,150ポンドから1,225ポンドに上がります。"
                   "新しい家賃は毎月1日までにお支払いください。",
    "q002_ja.txt": "モーヴェン歯科医院。2026年11月20日の歯科治療の請求書です。ご請求金額は86.40ポンドです。"
                   "2026年12月15日までにお支払いください。",
    "q003_ja.txt": "ノースライト保険株式会社。自動車保険の更新のお知らせ。お車の年間保険料は612ポンドです。"
                   "新しい契約は2027年1月1日に始まります。",
}
# question -> (the file with the answer, the question in English as the chat model would translate it)
OWN_LANGUAGE = {
    "\u0643\u0645 \u0633\u064a\u0635\u0628\u062d \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0627\u0644\u062c\u062f\u064a\u062f\u060c \u0648\u0645\u0646 \u0645\u062a\u0649\u061f": ("q001_ar.txt", "How much will the new rent be, and from when?"),
    "\u0643\u0645 \u0645\u0628\u0644\u063a \u0641\u0627\u062a\u0648\u0631\u0629 \u0637\u0628\u064a\u0628 \u0627\u0644\u0623\u0633\u0646\u0627\u0646\u060c \u0648\u0645\u0627 \u0622\u062e\u0631 \u0645\u0648\u0639\u062f \u0644\u0644\u062f\u0641\u0639\u061f": ("q002_ar.txt", "How much is the dentist's bill, and what is the last day to pay?"),
    "\u0643\u0645 \u0642\u0633\u0637 \u062a\u0623\u0645\u064a\u0646 \u0633\u064a\u0627\u0631\u062a\u064a \u0641\u064a \u0627\u0644\u0633\u0646\u0629\u061f": ("q003_ar.txt", "How much is the premium of my car insurance per year?"),
    "新しい家賃はいくらになりますか？いつからですか？": ("q001_ja.txt", "How much will the new rent be? From when?"),
    "歯医者の請求書はいくらですか？支払い期限はいつですか？": ("q002_ja.txt", "How much is the dentist's bill? When is it due?"),
    "私の車の保険料は年間いくらですか？": ("q003_ja.txt", "How much is my car insurance premium per year?"),
}
# no letter in the question's language has the answer: these still need the bridge to the English letter
ONLY_ENGLISH = {
    "\u0645\u062a\u0649 \u064a\u062c\u0628 \u0623\u0646 \u0623\u0639\u064a\u062f \u0643\u062a\u0628 \u0627\u0644\u0645\u0643\u062a\u0628\u0629\u061f": ("q004_en.txt", "When do I have to return the library books?"),
    "図書館の本はいつまでに返せばいいですか？": ("q004_en.txt", "By when do I have to return the library books?"),
}
TRANSLATIONS = {q: english for q, (_, english) in {**OWN_LANGUAGE, **ONLY_ENGLISH}.items()}
DIMENSIONS = 128


def embed(text):
    """Hashed pairs of characters, length 1: near for texts of one language about one thing, blind across scripts."""
    vec = [0.0] * DIMENSIONS
    letters = "".join(c for c in _fold(text) if c.isalnum())
    for i in range(len(letters) - 1):
        vec[zlib.crc32(letters[i:i + 2].encode()) % DIMENSIONS] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


@pytest.fixture
def workspace(monkeypatch):
    user_id, ws_id = 910000 + uuid.uuid4().int % 89999, 11
    collection = rag_service.get_or_create_collection(ws_id, user_id)
    names = list(LETTERS)
    collection.add(ids=[f"{n}_p0_c0" for n in names], documents=[LETTERS[n] for n in names],
                   metadatas=[{"source": f"/data/{n}", "file_name": n} for n in names],
                   embeddings=[embed(LETTERS[n]) for n in names])
    chats = []

    def generate_chat(model, messages, stream=False, options=None):
        question = messages[0]["content"].rsplit("Question: ", 1)[-1]
        chats.append(question)
        return {"message": {"content": TRANSLATIONS[question]}}

    query_bridge.reset()
    monkeypatch.setattr(RAGService, "_profiles", {})
    monkeypatch.setattr(RAGService, "_own_language", {}, raising=False)
    monkeypatch.setattr(rs.llm_service, "generate_embeddings", lambda model, text, timeout=None: embed(text))
    monkeypatch.setattr(rs.llm_service, "generate_chat", generate_chat)
    monkeypatch.setattr(rs.ml_reranker, "ready", lambda: False)
    monkeypatch.setattr(rs.ml_reranker, "score", lambda q, p: None)
    monkeypatch.setattr(rag_service, "ranker", None)
    yield ws_id, user_id, chats
    query_bridge.reset()
    rag_service.chroma_client.delete_collection(collection.name)


def ask(workspace, question):
    ws_id, user_id, _ = workspace
    ws, _ = rag_service.query_merged(ws_id, user_id, question, use_kb=False, n_results=5, use_query_rewriting=False,
                                     use_context_compression=False, translate_model="qwen2.5:7b")
    return [r["metadata"]["file_name"] for r in ws]


def test_the_workspace_counts_as_english(workspace):
    # the situation of the finding: most letters are in Latin script, so the bridge would translate into English
    ws_id, user_id, _ = workspace
    profile = rag_service._documents_profile(rag_service.get_or_create_collection(ws_id, user_id))
    assert profile == {"script": "Latin", "language": "English"}


@pytest.mark.parametrize("question", list(OWN_LANGUAGE))
def test_a_question_finds_the_letter_in_its_own_language(workspace, question):
    files = ask(workspace, question)
    assert files[0] == OWN_LANGUAGE[question][0]   # before: the English letter, the own one not among the five
    assert workspace[2] == []                      # searched as written: no translation, no call to the chat model


@pytest.mark.parametrize("question", list(ONLY_ENGLISH))
def test_a_question_about_an_english_letter_is_still_translated(workspace, question):
    files = ask(workspace, question)
    assert files[0] == ONLY_ENGLISH[question][0]
    assert workspace[2] == [question]


@pytest.mark.parametrize("question,name", [("How much is the new rent, and from when?", "q001_en.txt"),
                                           ("How much is the dentist's bill?", "q002_en.txt"),
                                           ("When are the library books due back?", "q004_en.txt")])
def test_english_questions_find_the_english_letters_as_before(workspace, question, name):
    assert ask(workspace, question)[0] == name
    assert workspace[2] == []


def test_the_keyword_search_alone_finds_japanese_and_arabic_letters(workspace):
    ws_id, user_id, _ = workspace
    collection = rag_service.get_or_create_collection(ws_id, user_id)
    for question, (name, _) in OWN_LANGUAGE.items():
        found = rag_service._keyword_query(collection, question, 5)
        assert found and found[0]["metadata"]["file_name"] == name, question


# ---- the words

def test_latin_text_gives_the_words_it_gave_before():
    import re
    for text in ["Wie hoch ist die Nachzahlung der Stadtwerke (187,42 Euro)?", "kuendigung_2026-11.pdf zaehler",
                 "çok güzel bir gün, İstanbul'da", "Когда мне нужно оплатить счёт?", ""]:
        assert search_words.tokens(_fold(text)) == re.findall(r"\b\w+\b", _fold(text))


def test_japanese_text_is_cut_into_pairs_without_the_particles():
    words = search_words.tokens(_fold("新しい家賃は2027年2月1日からです。"))
    assert {"新し", "家賃", "2027", "2"} <= set(words)
    assert not {"です", "から", "しい"} & set(words)    # hiragana alone: endings and particles
    assert search_words.strong_pairs(_fold("私の車の保険料はいくらですか？")) == ["保険", "険料"]
    assert search_words.strong_pairs(_fold("How much is my car insurance?")) == []


def test_arabic_and_persian_letters_are_folded():
    # the article in one word with the noun, with and without "wa-"
    assert search_words.tokens(_fold("\u0627\u0644\u0625\u064a\u062c\u0627\u0631")) == search_words.tokens(_fold("\u0625\u064a\u062c\u0627\u0631")) \
        == search_words.tokens(_fold("\u0648\u0627\u0644\u0625\u064a\u062c\u0627\u0631"))
    # kaf and yeh of the Arabic and of the Persian keyboard; Persian and Arabic digits
    assert search_words.tokens(_fold("\u0643\u062a\u0627\u0628\u064a \u0661\u0662\u0663")) == search_words.tokens(_fold("\u06a9\u062a\u0627\u0628\u06cc \u06f1\u06f2\u06f3")) \
        == [search_words.tokens(_fold("\u06a9\u062a\u0627\u0628\u06cc"))[0], "123"]


def test_the_own_language_needs_more_than_one_common_word():
    passages = [_fold(text) for text in LETTERS.values()]
    for question in OWN_LANGUAGE:
        assert search_words.own_language_match(_fold(question), passages), question
    for question in ONLY_ENGLISH:
        assert not search_words.own_language_match(_fold(question), passages), question
    # one shared word of several ("new") is not enough; a Latin question never counts
    assert not search_words.own_language_match(_fold("\u0623\u064a\u0646 \u064a\u0642\u0639 \u0627\u0644\u0645\u0637\u0639\u0645 \u0627\u0644\u062c\u062f\u064a\u062f\u061f"), passages)
    assert not search_words.own_language_match(_fold("新しい図書館はどこにありますか？"), passages)
    assert not search_words.own_language_match(_fold("How much is the new rent?"), passages)
    assert not search_words.own_language_match(_fold("新しい家賃はいくらですか？"), [])


def test_a_japanese_question_shares_words_with_a_japanese_letter():
    # "no good source" counted words of 5+ letters between spaces: none in Japanese, so a right letter looked weak
    passages = [{"content": LETTERS["q003_ja.txt"], "_vector_sim": 0.40}]
    quality = source_quality.assess(passages, "私の車の保険料は年間いくらですか？", embedding_model="nomic-embed-text")
    assert quality["shared_words"] is True and quality["weak"] is False
    other = [{"content": LETTERS["q001_ja.txt"], "_vector_sim": 0.40}]
    assert source_quality.assess(other, "私の車の保険料は年間いくらですか？", embedding_model="nomic-embed-text")["weak"] is True
