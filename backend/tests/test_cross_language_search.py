"""2.7 (scenario test §49): questions in Arabic, Persian, Chinese and Japanese about English letters.

* the answer language: such a question is named by its script (services/language_detect.py), so the answer is not in
  the interface language (ar-03 and ja-01 were answered in English);
* the query bridge (services/query_bridge.py, rag_service.query_merged): the question is also searched in the
  documents' language, translated by the chat model (mocked here);
* "no good source" (services/source_quality.py) for these questions: their question marks, and the words of the
  translation.
No network and no real model."""
import pytest

import app.main  # noqa: F401  (creates the tables)
from app.api.chat import answer_language_code, language_of
from app.services import query_bridge, source_quality
from app.services.language_detect import main_script, script_language
from app.services.rag_service import RAGService, rag_service

INTL = {
    "\u0645\u0627 \u0627\u0644\u0630\u064a \u064a\u062c\u0628 \u0623\u0646 \u0623\u062f\u0641\u0639\u0647 \u0641\u064a \u0634\u0647\u0631 \u062f\u064a\u0633\u0645\u0628\u0631\u060c \u0648\u0645\u0627 \u0647\u0648 \u0622\u062e\u0631 \u0645\u0648\u0639\u062f \u0644\u0643\u0644 \u062f\u0641\u0639\u0629\u061f": "Arabic",
    "\u0647\u0644 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0645\u0646 «National Tax Recovery Unit» \u062d\u0642\u064a\u0642\u064a\u0629\u061f": "Arabic",
    "\u0643\u0645 \u0633\u064a\u0632\u064a\u062f \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0627\u0644\u062c\u062f\u064a\u062f\u060c \u0648\u0645\u0646 \u0645\u062a\u0649\u061f": "Arabic",
    "\u062d\u062f\u0627\u06a9\u062b\u0631 \u062a\u0627 \u0686\u0647 \u062a\u0627\u0631\u06cc\u062e\u06cc \u0645\u06cc‌\u062a\u0648\u0627\u0646\u0645 \u0628\u06cc\u0645\u0647‌\u0627\u0645 \u0631\u0627 \u0644\u063a\u0648 \u06a9\u0646\u0645\u061f": "Persian",
    "\u0646\u0627\u0645\u0647\u0654 \u0645\u0627\u0644\u06cc\u0627\u062a\u06cc \u0631\u0627 \u062e\u0644\u0627\u0635\u0647 \u06a9\u0646.": "Persian",
    "\u0642\u0628\u0636 \u0645\u0648\u0628\u0627\u06cc\u0644 \u0645\u0646 \u0627\u0644\u0627\u0646 \u0686\u0642\u062f\u0631 \u0627\u0633\u062a \u0648 \u0686\u0631\u0627 \u062a\u063a\u06cc\u06cc\u0631 \u06a9\u0631\u062f\u061f": "Persian",
    "我十二月需要付哪些账单？分别在什么日期之前？": "Chinese",
    "“National Tax Recovery Unit”寄来的信是真的吗？": "Chinese",
    "牙医的账单是多少钱？最晚什么时候付？": "Chinese",
    "新しい家賃はいくら上がりますか？いつからですか？": "Japanese",
    "保険の更新で、保険料は今年と比べていくら高くなりますか？": "Japanese",
    "私の車の保険料は年間いくらですか？": "Japanese",
}


@pytest.mark.parametrize("question,lang", INTL.items())
def test_questions_in_other_scripts_get_their_language(question, lang):
    assert language_of(question) == lang


def test_the_answer_language_code_is_the_question_s_not_the_interface_s():
    # ar-03 and ja-01 were answered in English: the interface language was used because no language was found
    assert answer_language_code("\u0643\u0645 \u0633\u064a\u0632\u064a\u062f \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0627\u0644\u062c\u062f\u064a\u062f\u060c \u0648\u0645\u0646 \u0645\u062a\u0649\u061f", "en") == "ar"
    assert answer_language_code("新しい家賃はいくら上がりますか？いつからですか？", "en") == "ja"
    assert answer_language_code("\u0642\u0628\u0636 \u0645\u0648\u0628\u0627\u06cc\u0644 \u0645\u0646 \u0627\u0644\u0627\u0646 \u0686\u0642\u062f\u0631 \u0627\u0633\u062a \u0648 \u0686\u0631\u0627 \u062a\u063a\u06cc\u06cc\u0631 \u06a9\u0631\u062f\u061f", "en") == "fa"
    assert answer_language_code("牙医的账单是多少钱？", "de") == "zh"


def test_more_scripts_and_latin_questions_are_unchanged():
    assert language_of("내 보험료는 얼마입니까?") == "Korean"
    assert language_of("Коли мені потрібно сплатити рахунок і скільки це коштує?") == "Ukrainian"
    assert language_of("Когда мне нужно оплатить счёт, и сколько это стоит?") == "Russian"
    assert language_of("Is the letter from 北京 Trading genuine?") == "English"  # a quoted name is not the language
    assert language_of("Wie viel muss ich ans Finanzamt nachzahlen und bis wann?") == "German"
    assert script_language("What do I have to pay by Friday?") is None
    assert main_script("新しい家賃") == "Japanese" and main_script("牙医的账单") == "Han"


ENGLISH = {"script": "Latin", "language": "English"}


def test_the_bridge_is_only_for_a_question_in_another_script():
    assert query_bridge.target_language("\u0643\u0645 \u0633\u064a\u0632\u064a\u062f \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0627\u0644\u062c\u062f\u064a\u062f\u060c \u0648\u0645\u0646 \u0645\u062a\u0649\u061f", ENGLISH) == "English"
    # an English name inside a Chinese question does not make it an English question
    assert query_bridge.target_language("“National Tax Recovery Unit”寄来的信是真的吗？", ENGLISH) == "English"
    assert query_bridge.target_language("How much more is the new rent?", ENGLISH) is None
    # Latin to Latin (2.8.1): only a question surely in another language than the documents
    assert query_bridge.target_language("Wie hoch ist die neue Miete?", ENGLISH) == "English"
    assert query_bridge.target_language("Alice was tired?", ENGLISH) is None  # the German "was" alone is not enough
    assert query_bridge.target_language("Wie hoch ist the rent?", ENGLISH) is None  # words of the documents' language
    assert query_bridge.target_language("Wie hoch ist die neue Miete?", {"script": "Latin", "language": None}) is None
    assert query_bridge.target_language("牙医的账单是多少钱？", {"script": "Han", "language": "Chinese"}) is None
    assert query_bridge.target_language("牙医的账单是多少钱？", None) is None
    assert query_bridge.target_language("12345", ENGLISH) is None


def test_the_documents_language_comes_from_their_passages():
    german = ["Die Miete erhöht sich ab dem 1. Februar 2027 um 75 Euro. Bitte überweisen Sie den Betrag bis zum 3."] * 3
    english = ["The new rent will be £1,225.00 per month from 1 February 2027. Please pay it by the first."] * 3
    assert query_bridge.documents_profile(german) == {"script": "Latin", "language": "German"}
    assert query_bridge.documents_profile(english) == {"script": "Latin", "language": "English"}
    assert query_bridge.documents_profile(["家賃は月額1,225ポンドになります。"])["script"] == "Japanese"
    assert query_bridge.documents_profile([]) is None


@pytest.fixture
def fresh_bridge():
    query_bridge.reset()
    query_bridge.ENABLED = True
    yield
    query_bridge.reset()
    query_bridge.ENABLED = True


def test_the_translation_is_cleaned_and_cached(fresh_bridge):
    calls = []

    def chat(model, messages, options):
        calls.append((model, messages[0]["content"], options))
        return 'Translation: "How much will the new rent increase, and from when?"\n(Note: literal translation)'

    q = "\u0643\u0645 \u0633\u064a\u0632\u064a\u062f \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0627\u0644\u062c\u062f\u064a\u062f\u060c \u0648\u0645\u0646 \u0645\u062a\u0649\u061f"
    assert query_bridge.translate(q, "English", "qwen2.5:7b", chat) == "How much will the new rent increase, and from when?"
    assert query_bridge.translate(q, "English", "qwen2.5:7b", chat) == "How much will the new rent increase, and from when?"
    assert len(calls) == 1
    model, prompt, options = calls[0]
    assert "into English" in prompt and q in prompt and options["temperature"] == 0


def test_a_failed_or_untranslated_answer_gives_no_bridge(fresh_bridge):
    q = "牙医的账单是多少钱？"
    assert query_bridge.translate(q, "English", "m", lambda *a: "牙医的账单是多少钱？") is None   # repeated
    assert query_bridge.translate(q, "German", "m", lambda *a: "") is None

    def broken(*a):
        raise RuntimeError("model not loaded")

    assert query_bridge.translate(q, "French", "m", broken) is None
    # a failure is not cached: the next question tries again
    assert query_bridge.translate(q, "French", "m", lambda *a: "Combien coûte la facture du dentiste ?") \
        == "Combien coûte la facture du dentiste ?"


def test_only_local_models_translate():
    assert query_bridge.local_model("qwen2.5:7b")
    assert not query_bridge.local_model("gpt-oss:120b-cloud") and not query_bridge.local_model("kimi-k2:1t-cloud")
    assert not query_bridge.local_model("") and not query_bridge.local_model(None)


# ---- the search itself, with a fake collection: the Arabic question finds the e-book, its translation the letter

ALICE = [{"id": f"alice{i}", "content": f"Alice was beginning to get very tired {i}", "_vector_sim": 0.52,
          "metadata": {"source": "/d/11-alice-in-wonderland.epub", "file_name": "11-alice-in-wonderland.epub"}}
         for i in range(6)]
RENT = [{"id": "rent0", "content": "Your rent will rise from £1,150.00 to £1,225.00 per month from 1 February 2027.",
         "_vector_sim": 0.71, "metadata": {"source": "/d/06-castlegate-rent-increase.pdf",
                                           "file_name": "06-castlegate-rent-increase.pdf"}}]


class FakeCollection:
    name = "user_1_workspace_9"

    def count(self):
        return 7

    def get(self, include=None, limit=6, offset=0):
        texts = [c["content"] for c in ALICE + RENT]
        return {"documents": texts[offset:offset + limit]}


@pytest.fixture
def fake_search(monkeypatch, fresh_bridge):
    asked, chats = [], []

    def hybrid(self, collection, q, n, *args, **kwargs):
        asked.append(q)
        if q.startswith("How much"):
            return [dict(c) for c in RENT]
        out = [dict(c) for c in ALICE]
        out[0]["_vector_top"] = True
        return out

    def generate_chat(model, messages, stream=False, options=None):
        chats.append(model)
        return {"message": {"content": "How much will the new rent increase, and from when?"}}

    from app.services import rag_service as rs_mod
    monkeypatch.setattr(RAGService, "_hybrid_query", hybrid)
    monkeypatch.setattr(RAGService, "_profiles", {})
    monkeypatch.setattr(rag_service, "get_or_create_collection", lambda w, u, db=None: FakeCollection())
    monkeypatch.setattr(rs_mod.llm_service, "generate_chat", generate_chat)
    monkeypatch.setattr(rs_mod.ml_reranker, "ready", lambda: False)
    monkeypatch.setattr(rs_mod.ml_reranker, "score", lambda q, p: None)
    monkeypatch.setattr(rag_service, "ranker", None)
    return asked, chats


def test_a_question_in_another_script_is_also_searched_in_the_documents_language(fake_search):
    asked, chats = fake_search
    ws, _ = rag_service.query_merged(9, 1, "\u0643\u0645 \u0633\u064a\u0632\u064a\u062f \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0627\u0644\u062c\u062f\u064a\u062f\u060c \u0648\u0645\u0646 \u0645\u062a\u0649\u061f", use_kb=False, n_results=3,
                                     use_context_compression=False, translate_model="qwen2.5:7b")
    assert chats == ["qwen2.5:7b"]  # the chat model the user chose translates
    # the translation alone is searched: the untranslated question finds the e-book (BRIDGE_ORIGINAL_WEIGHT 0)
    assert asked == ["How much will the new rent increase, and from when?"]
    assert ws[0]["id"] == "rent0"
    assert ws[0]["_bridge_query"] == "How much will the new rent increase, and from when?"


def test_with_a_weight_the_untranslated_question_is_searched_too(fake_search, monkeypatch):
    asked, chats = fake_search
    monkeypatch.setattr(RAGService, "BRIDGE_ORIGINAL_WEIGHT", 0.5)
    ws, _ = rag_service.query_merged(9, 1, "\u0643\u0645 \u0633\u064a\u0632\u064a\u062f \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0627\u0644\u062c\u062f\u064a\u062f\u060c \u0648\u0645\u0646 \u0645\u062a\u0649\u061f", use_kb=False, n_results=3,
                                     use_context_compression=False, translate_model="qwen2.5:7b")
    assert asked == ["\u0643\u0645 \u0633\u064a\u0632\u064a\u062f \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0627\u0644\u062c\u062f\u064a\u062f\u060c \u0648\u0645\u0646 \u0645\u062a\u0649\u061f", "How much will the new rent increase, and from when?"]
    assert ws[0]["id"] == "rent0"
    # the untranslated question's nearest neighbour (the e-book) is not protected from being dropped
    assert not any(r.get("_vector_top") for r in ws if r["id"].startswith("alice"))


def test_the_rerankers_read_the_right_text(fake_search, monkeypatch):
    from app.services import rag_service as rs_mod
    read = []
    monkeypatch.setattr(rs_mod.ml_reranker, "score", lambda q, p: read.append(q) or [0.5] * len(p))
    rag_service.query_merged(9, 1, "\u0643\u0645 \u0633\u064a\u0632\u064a\u062f \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0627\u0644\u062c\u062f\u064a\u062f\u060c \u0648\u0645\u0646 \u0645\u062a\u0649\u061f", use_kb=False, n_results=3,
                             use_context_compression=False, translate_model="qwen2.5:7b")
    # the multilingual reranker understands the question itself (eval: better than with the translation)
    assert read == ["\u0643\u0645 \u0633\u064a\u0632\u064a\u062f \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0627\u0644\u062c\u062f\u064a\u062f\u060c \u0648\u0645\u0646 \u0645\u062a\u0649\u061f"]


def test_a_latin_question_takes_no_bridge_and_no_extra_call(fake_search):
    asked, chats = fake_search
    ws, _ = rag_service.query_merged(9, 1, "Alice was tired?", use_kb=False, n_results=3,
                                     use_context_compression=False, translate_model="qwen2.5:7b")
    assert chats == [] and asked == ["Alice was tired?"]
    assert [r["id"] for r in ws] == ["alice0", "alice1", "alice2"]
    assert not any("_bridge_query" in r for r in ws)


def test_no_bridge_with_a_cloud_model_or_when_switched_off(fake_search):
    asked, chats = fake_search
    rag_service.query_merged(9, 1, "牙医的账单是多少钱？", use_kb=False, n_results=3, translate_model="", use_context_compression=False)
    rag_service.query_merged(9, 1, "牙医的账单是多少钱？", use_kb=False, n_results=3, translate_model="x:120b-cloud",
                             use_context_compression=False)
    query_bridge.ENABLED = False
    rag_service.query_merged(9, 1, "牙医的账单是多少钱？", use_kb=False, n_results=3, translate_model="qwen2.5:7b",
                             use_context_compression=False)
    assert chats == [] and asked == ["牙医的账单是多少钱？"] * 3


def test_fusion_keeps_the_best_similarity_of_a_passage_found_twice():
    a = [{"id": "x", "content": "x", "_vector_sim": 0.3, "_vector_top": True}, {"id": "y", "content": "y"}]
    b = [{"id": "y", "content": "y", "_vector_sim": 0.8, "_vector_top": True}, {"id": "x", "content": "x", "_vector_sim": 0.6}]
    fused = RAGService._fuse_query_lists([(a, 0.5), (b, 1.0)])
    assert [r["id"] for r in fused] == ["y", "x"]
    assert fused[0]["_vector_sim"] == 0.8 and fused[0]["_vector_top"]
    assert fused[1]["_vector_sim"] == 0.6 and not fused[1].get("_vector_top")
    assert RAGService._fuse_query_lists([(a, 1.0)]) is a  # one query: its list as it is


# ---- "no good source"

def test_questions_with_arabic_or_full_width_question_marks_are_questions():
    assert source_quality.about_documents("\u0647\u0644 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0645\u0646 \u0627\u0644\u0628\u0646\u0643 \u062d\u0642\u064a\u0642\u064a\u0629\u061f", False)    # "the letter"
    assert source_quality.about_documents("\u0642\u0628\u0636 \u0645\u0648\u0628\u0627\u06cc\u0644 \u0645\u0646 \u0627\u0644\u0627\u0646 \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f", False)   # Persian "my"
    assert source_quality.about_documents("私の車の保険料は年間いくらですか？", False)  # "my"
    assert source_quality.about_documents("我十二月需要付哪些账单？", False)         # "I", "bills"
    assert not source_quality.about_documents("法国的首都是哪里？", False)           # the capital of France


def test_the_translation_s_words_count_for_the_threshold():
    passages = [{"content": "Rent increase: your monthly rent rises to £1,225.00.", "_vector_sim": 0.40}]
    q = "\u0643\u0645 \u0633\u064a\u0632\u064a\u062f \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0627\u0644\u062c\u062f\u064a\u062f \u0644\u064a\u061f"
    # without the bridge no word is shared and the similarity is low: weak
    assert source_quality.assess(passages, q, embedding_model="nomic-embed-text")["weak"] is True
    bridged = [dict(passages[0], _bridge_query="How much will my monthly rent increase?")]
    quality = source_quality.assess(bridged, q, embedding_model="nomic-embed-text")
    assert quality["shared_words"] is True and quality["weak"] is False


def test_an_unanswered_question_in_another_script_gets_the_notice():
    alice = [{"content": "Alice was beginning to get very tired of sitting by her sister.", "_vector_sim": 0.41,
              "_bridge_query": "How much is my car insurance per year?"}]
    notice = source_quality.no_good_source(alice, "私の車の保険料は年間いくらですか？", strict_document_mode=False)
    assert notice and notice["kind"] == "no_good_source"


def test_the_similarity_threshold_follows_the_embedding_model():
    # qwen3-embedding gives correct passages 0.31-0.37 where nomic-embed-text gives 0.58: one threshold for all
    # models hid correct answers (eval/retrieval/intl.py)
    assert source_quality.vector_threshold("nomic-embed-text:latest") == source_quality.VECTOR_WEAK_NO_WORDS
    assert source_quality.vector_threshold("qwen3-embedding:0.6b") == 0.29
    assert source_quality.vector_threshold("bge-m3") == 0.38
    assert source_quality.vector_threshold("some-new-embedding") is None
    passages = [{"content": "Alice was beginning to get very tired of sitting by her sister.", "_vector_sim": 0.33}]
    q = "Wie hoch ist die Kfz-Prämie?"
    assert source_quality.assess(passages, q, embedding_model="nomic-embed-text")["weak"] is True
    assert source_quality.assess(passages, q, embedding_model="qwen3-embedding:0.6b")["weak"] is False
    assert source_quality.assess(passages, q, embedding_model="some-new-embedding")["weak"] is False  # not measured


def test_a_follow_up_finds_the_question_before_it_when_the_messages_share_one_time():
    # Windows CI (PR #200): messages saved within one clock tick have the same created_at; the order by time alone was
    # then arbitrary and the question before the follow-up was missed. Ties are now broken by id.
    from datetime import datetime
    from app.api import chat as chat_api
    from app.db import models
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        ws = models.Workspace(name="Tie", user_id=1)
        db.add(ws)
        db.commit()
        chat = models.Chat(workspace_id=ws.id, user_id=1, title="Tie")
        db.add(chat)
        db.commit()
        same = datetime(2026, 11, 29, 1, 0, 0)
        for role, text in [("user", "When can I cancel the home insurance at the latest?"),
                           ("assistant", "By 31 December 2026."), ("user", "And how much more will it cost?")]:
            db.add(models.Message(chat_id=chat.id, role=role, content=text, created_at=same))
            db.commit()
        query, _, _ = chat_api._follow_up_context(db, chat.id, ws.id, "And how much more will it cost?")
    finally:
        db.close()
    assert query == "When can I cancel the home insurance at the latest?\nAnd how much more will it cost?"


def test_a_latin_question_is_translated_only_into_another_language(fresh_bridge):
    q = "Beş kısa mesaja bak: her mesaj için dolandırıcılık mı?"
    es = "Mira los cinco mensajes: ¿es una estafa cada mensaje?"
    assert query_bridge.target_language(q, {"script": "Latin", "language": "Spanish"}) == "Spanish"
    assert query_bridge.translate(q, "Spanish", "m", lambda *a: es) == es
    assert query_bridge.translate(q, "Spanish", "m2", lambda *a: q) is None  # repeated
    assert query_bridge.translate("Wie hoch ist die neue Miete?", "English", "m",
                                  lambda *a: "Wie hoch ist die Miete jetzt?") is None  # still German
