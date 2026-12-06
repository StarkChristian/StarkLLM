"""A question that quotes a reference number finds the letter with that number in the question's own language.

Found by a test on a Windows PC (2.7.2-t6): the same letters in several languages in one workspace, each with its
reference number (ZK-4103, ZK-4115 ...), one file per language. Asked in Japanese for the due date of letter ZK-41xx the
sources were the Japanese letter (5 of 5). Asked in Arabic they were the English letters (0 of 5), and the answer was
"not found" or a wrong date. The cause: "searched as written" (search_words.own_language_match) needed two of the
question's words in one passage. A short Arabic or Persian question shares none with its letter ("the due date of the
letter" against "to be paid by"); Japanese is compared by pairs of characters and shares several. The one thing the
question and its letter surely share, the reference number, did not count. So the question was translated and only
the translation was searched.

The letters here are invented. A real collection; the embedding is a stand-in that sees nothing across scripts. No
network and no model."""
import math
import uuid
import zlib

import pytest

from app.services import query_bridge, search_words
from app.services import rag_service as rs
from app.services.rag_service import RAGService, _fold, rag_service

DUE = {"4103": ("14 January 2027", "14. Januar 2027", "14 \u064a\u0646\u0627\u064a\u0631 2027", "\u06f1\u06f4 \u0698\u0627\u0646\u0648\u06cc\u0647 \u06f2\u06f0\u06f2\u06f7", "2027年1月14日"),
       "4115": ("3 February 2027", "3. Februar 2027", "3 \u0641\u0628\u0631\u0627\u064a\u0631 2027", "\u06f3 \u0641\u0648\u0631\u06cc\u0647 \u06f2\u06f0\u06f2\u06f7", "2027年2月3日"),
       "4121": ("22 March 2027", "22. März 2027", "22 \u0645\u0627\u0631\u0633 2027", "\u06f2\u06f2 \u0645\u0627\u0631\u0633 \u06f2\u06f0\u06f2\u06f7", "2027年3月22日")}
TEXT = {
    "en": "Kestrel Energy Ltd. Our reference: ZK-{n}. Dear customer, the amount of 240 euros from your last statement "
          "is still open. Please pay it by {d} at the latest. Quote the reference with your payment.",
    "de": "Kestrel Energie GmbH. Unser Zeichen: ZK-{n}. Sehr geehrte Kundin, sehr geehrter Kunde, der Betrag von 240 "
          "Euro aus Ihrer letzten Abrechnung ist noch offen. Bitte zahlen Sie ihn bis spätestens {d}.",
    "ar": "\u0634\u0631\u0643\u0629 \u0643\u064a\u0633\u062a\u0631\u064a\u0644 \u0644\u0644\u0637\u0627\u0642\u0629. \u0627\u0644\u0631\u0642\u0645 \u0627\u0644\u0645\u0631\u062c\u0639\u064a: ZK-{n}. \u0639\u0632\u064a\u0632\u064a \u0627\u0644\u0639\u0645\u064a\u0644\u060c \u0644\u0645 \u064a\u064f\u0633\u062f\u064e\u0651\u062f \u0628\u0639\u062f \u0645\u0628\u0644\u063a 240 \u064a\u0648\u0631\u0648 \u0645\u0646 \u0643\u0634\u0641 \u062d\u0633\u0627\u0628\u0643\u0645 \u0627\u0644\u0623\u062e\u064a\u0631. "
          "\u064a\u0631\u062c\u0649 \u0627\u0644\u0633\u062f\u0627\u062f \u0641\u064a \u0645\u0648\u0639\u062f \u0623\u0642\u0635\u0627\u0647 {d}. \u0646\u0631\u062c\u0648 \u0630\u0643\u0631 \u0627\u0644\u0631\u0642\u0645 \u0627\u0644\u0645\u0631\u062c\u0639\u064a \u0639\u0646\u062f \u0627\u0644\u062f\u0641\u0639.",
    "fa": "\u0634\u0631\u06a9\u062a \u0627\u0646\u0631\u0698\u06cc \u06a9\u0633\u062a\u0631\u0644. \u0634\u0645\u0627\u0631\u0647 \u0645\u0631\u062c\u0639: ZK-{n}. \u0645\u0634\u062a\u0631\u06cc \u06af\u0631\u0627\u0645\u06cc\u060c \u0645\u0628\u0644\u063a \u06f2\u06f4\u06f0 \u06cc\u0648\u0631\u0648 \u0627\u0632 \u0622\u062e\u0631\u06cc\u0646 \u0635\u0648\u0631\u062a\u200c\u062d\u0633\u0627\u0628 \u0634\u0645\u0627 \u0647\u0646\u0648\u0632 \u067e\u0631\u062f\u0627\u062e\u062a \u0646\u0634\u062f\u0647 \u0627\u0633\u062a. "
          "\u0644\u0637\u0641\u0627\u064b \u0622\u0646 \u0631\u0627 \u062d\u062f\u0627\u06a9\u062b\u0631 \u062a\u0627 {d} \u0648\u0627\u0631\u06cc\u0632 \u06a9\u0646\u06cc\u062f.",
    "ja": "ケストレル電力株式会社。お問い合わせ番号：ZK-{n}。お客様へ。前回のご請求額240ユーロがまだ未納です。"
          "{d}までにお支払いください。",
}
LETTERS = {f"q0{n[2:]}_{lang}.txt": TEXT[lang].format(n=n, d=DUE[n][i])
           for n in DUE for i, lang in enumerate(("en", "de", "ar", "fa", "ja"))}
LETTERS.update({
    # a number that only an English letter has, and letters without a number: most of the workspace is Latin
    "q050_en.txt": "Kestrel Energy Ltd. Our reference: ZK-4150. Dear customer, your meter will be exchanged. Please "
                   "be at home on 9 April 2027 between 8 and 12 o'clock.",
    "q051_en.txt": "Harrowgate Library. The books you borrowed are due back on 9 December 2026. After that day the "
                   "library charges 20 pence per book and day.",
    "q052_en.txt": "Elmsworth Council. Your parking permit for Quarry Lane ends on 31 March 2027. You can renew the "
                   "permit at the town hall or by post for a fee of 45 pounds.",
    "q053_de.txt": "Stadtwerke Lindental. Ihr Wasserzähler wird am 14. Januar 2027 zwischen 8 und 12 Uhr abgelesen. "
                   "Bitte sorgen Sie dafür, dass der Zähler im Keller zugänglich ist.",
    "q054_de.txt": "Zahnarztpraxis Morven. Rechnung für Ihre Behandlung am 20. November 2026: Der Betrag von 86,40 "
                   "Euro ist bis zum 15. Dezember 2026 zu zahlen.",
    "q055_en.txt": "Northlight Insurance. Renewal of your car insurance: the premium for your car is 612 pounds per "
                   "year. The new contract starts on 1 January 2027.",
})
# question -> (the file with the answer, the question in English as the chat model would translate it)
OWN_LANGUAGE = {
    "\u0645\u0627 \u0647\u0648 \u062a\u0627\u0631\u064a\u062e \u0627\u0633\u062a\u062d\u0642\u0627\u0642 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 ZK-4103\u061f": ("q003_ar.txt", "What is the due date of letter ZK-4103?"),
    "\u0645\u062a\u0649 \u0645\u0648\u0639\u062f \u0627\u0633\u062a\u062d\u0642\u0627\u0642 \u0627\u0644\u062e\u0637\u0627\u0628 \u0631\u0642\u0645 ZK-4115\u061f": ("q015_ar.txt", "When is letter number ZK-4115 due?"),
    "\u0645\u0627 \u0647\u0648 \u062a\u0627\u0631\u064a\u062e \u0627\u0633\u062a\u062d\u0642\u0627\u0642 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 ZK-\u0664\u0661\u0662\u0661\u061f": ("q021_ar.txt", "What is the due date of letter ZK-4121?"),   # Arabic digits
    "\u0645\u0627 \u0647\u0648 \u062a\u0627\u0631\u064a\u062e \u0627\u0633\u062a\u062d\u0642\u0627\u0642 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 ZK 4103\u061f": ("q003_ar.txt", "What is the due date of letter ZK 4103?"),   # no hyphen
    "\u0633\u0631\u0631\u0633\u06cc\u062f \u0646\u0627\u0645\u0647\u0654 ZK-4103 \u0686\u0647 \u062a\u0627\u0631\u06cc\u062e\u06cc \u0627\u0633\u062a\u061f": ("q003_fa.txt", "What is the due date of letter ZK-4103?"),
    "\u0645\u0647\u0644\u062a \u0646\u0627\u0645\u0647 ZK-\u06f4\u06f1\u06f1\u06f5 \u06a9\u06cc \u062a\u0645\u0627\u0645 \u0645\u06cc\u200c\u0634\u0648\u062f\u061f": ("q015_fa.txt", "When does the deadline of letter ZK-4115 end?"),   # Persian digits
    "\u0645\u0648\u0639\u062f \u0646\u0627\u0645\u0647 \u0634\u0645\u0627\u0631\u0647 ZK-4121 \u0686\u0647 \u0631\u0648\u0632\u06cc \u0627\u0633\u062a\u061f": ("q021_fa.txt", "On which day is letter number ZK-4121 due?"),
    "ZK-4115の手紙の期限はいつですか？": ("q015_ja.txt", "When is the letter ZK-4115 due?"),
}
# only an English letter has this number: these still need the bridge to it
ONLY_ENGLISH = {
    "\u0645\u0627 \u0647\u0648 \u0645\u0648\u0639\u062f \u0627\u0644\u0631\u0633\u0627\u0644\u0629 ZK-4150\u061f": ("q050_en.txt", "What is the date of letter ZK-4150?"),
    "\u0645\u0648\u0639\u062f \u0646\u0627\u0645\u0647 ZK-4150 \u0686\u0647 \u0631\u0648\u0632\u06cc \u0627\u0633\u062a\u061f": ("q050_en.txt", "On which day is the appointment of letter ZK-4150?"),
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
    user_id, ws_id = 920000 + uuid.uuid4().int % 79999, 12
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


def test_the_workspace_counts_as_latin(workspace):
    # the situation of the finding: most letters are in Latin script, so the bridge would translate the question
    ws_id, user_id, _ = workspace
    profile = rag_service._documents_profile(rag_service.get_or_create_collection(ws_id, user_id))
    assert profile["script"] == "Latin"


@pytest.mark.parametrize("question", list(OWN_LANGUAGE))
def test_the_letter_with_the_number_in_the_questions_language_comes_first(workspace, question):
    files = ask(workspace, question)
    assert files[0] == OWN_LANGUAGE[question][0]   # before: the English letter, for Arabic and Persian
    assert workspace[2] == []                      # searched as written: no translation, no call to the chat model


@pytest.mark.parametrize("question", list(ONLY_ENGLISH))
def test_a_number_that_only_an_english_letter_has_is_still_translated(workspace, question):
    files = ask(workspace, question)
    assert files[0] == ONLY_ENGLISH[question][0]
    assert workspace[2] == [question]


def test_an_english_question_finds_the_english_letter_as_before(workspace):
    assert ask(workspace, "What is the due date of letter ZK-4103?")[0] == "q003_en.txt"
    assert workspace[2] == []


# ---- the reference numbers

def test_reference_numbers_of_a_question():
    codes = search_words.reference_codes
    assert codes(_fold("\u0645\u0627 \u0647\u0648 \u062a\u0627\u0631\u064a\u062e \u0627\u0633\u062a\u062d\u0642\u0627\u0642 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 ZK-4103\u061f")) == ["zk-4103"]
    assert codes(_fold("\u0645\u0627 \u0647\u0648 \u062a\u0627\u0631\u064a\u062e \u0627\u0633\u062a\u062d\u0642\u0627\u0642 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 ZK-\u0664\u0661\u0660\u0663\u061f")) == ["zk-4103"]      # Arabic digits
    assert codes(_fold("\u0646\u0627\u0645\u0647\u0654 ZK-\u06f4\u06f1\u06f0\u06f3 \u0648 \u0642\u0628\u0636 \u06f8\u06f8\u06f1\u06f2\u06f0\u06f4")) == ["zk-4103", "881204"]      # Persian digits; six digits alone
    assert codes(_fold("注文番号 H20261 の手紙")) == ["h20261"]
    # no reference numbers: a year, a day, an amount, a word
    assert codes(_fold("\u0643\u0645 \u0633\u064a\u0635\u0628\u062d \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0645\u0646 1 \u0641\u0628\u0631\u0627\u064a\u0631 2027\u061f 1,150 \u0623\u0648 86.40\u061f A4")) == []
    assert codes(_fold("How much is the rent?")) == []


def test_a_number_counts_in_a_passage_of_the_questions_script_only():
    match = search_words.own_language_match
    question = _fold("\u0645\u0627 \u0647\u0648 \u062a\u0627\u0631\u064a\u062e \u0627\u0633\u062a\u062d\u0642\u0627\u0642 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 ZK-4103\u061f")
    arabic, english = _fold(LETTERS["q003_ar.txt"]), _fold(LETTERS["q003_en.txt"])
    assert match(question, [english, arabic])
    assert not match(question, [english])                               # the number in an English letter
    assert not match(question, [_fold(LETTERS["q015_ar.txt"])])         # an Arabic letter with another number
    assert not match(question, [arabic.replace("zk-4103", "zk-41035")])  # a longer number is another number
    # written apart, with Arabic digits, with a mark of the writing direction in between
    for written in ("zk 4103", "zk4103", "zk-\u0664\u0661\u0660\u0663", "zk-\u200e4103", "zk\u20114103"):
        assert match(question, [arabic.replace("zk-4103", written)]), written
    # a Japanese question and the number in a Japanese letter; never a Latin question
    assert match(_fold("ZK-4115の期限は？"), [_fold(LETTERS["q015_ja.txt"])])
    assert not match(_fold("ZK-4115の期限は？"), [_fold(LETTERS["q015_ar.txt"])])
    assert not match(_fold("When is ZK-4103 due?"), [arabic, english])
