"""#592 (a Japanese question answered in English) and #664 (a Spanish one: "The available files cover ..."): an answer
in another language than the question is not shown; the model is asked once more, never a third time."""
import uuid

import pytest

import app.main  # noqa: F401  (creates the tables)
from app.services import language_guard as lg
from app.services.answer_sanitizer import AnswerSanitizer

# one question and one answer about a rental contract, in the ten languages (Arabic script as escapes)
QUESTIONS = {
    "English": "What does my rental contract say about the monthly rent?",
    "German": "Was steht in meinem Mietvertrag \u00fcber die monatliche Miete?",
    "Spanish": "\u00bfQu\u00e9 dice mi contrato de alquiler sobre el alquiler mensual?",
    "French": "Que dit mon contrat de location sur le loyer mensuel ?",
    "Italian": "Che cosa dice il mio contratto di affitto sul canone mensile?",
    "Turkish": "Kira s\u00f6zle\u015fmemde ayl\u0131k kira i\u00e7in ne yaz\u0131yor?",
    "Chinese": "\u6211\u7684\u79df\u8d41\u5408\u540c\u5bf9\u6bcf\u6708\u623f\u79df\u662f\u600e\u4e48\u5199\u7684\uff1f",
    "Japanese": "\u8cc3\u8cb8\u5951\u7d04\u66f8\u306b\u306f\u6bce\u6708\u306e\u5bb6\u8cc3\u306b\u3064\u3044\u3066\u4f55\u3068\u66f8\u3044\u3066\u3042\u308a\u307e\u3059\u304b\uff1f",
    "Arabic": "\u0645\u0627\u0630\u0627 \u064a\u0642\u0648\u0644 \u0639\u0642\u062f \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0639\u0646 \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0627\u0644\u0634\u0647\u0631\u064a\u061f",
    "Persian": "\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0627\u062c\u0627\u0631\u0647\u0654 \u0645\u0646 \u062f\u0631\u0628\u0627\u0631\u0647\u0654 \u0627\u062c\u0627\u0631\u0647\u0654 \u0645\u0627\u0647\u0627\u0646\u0647 \u0686\u0647 \u0645\u06cc\u200c\u06af\u0648\u06cc\u062f\u061f",
}
ANSWERS = {
    "English": "The available files cover the bank statement and the phone contract, but your rental contract is not among "
               "them. The bank statement of November shows a rent payment of 850 to the landlord.",
    "German": "In Ihren Dokumenten ist kein Mietvertrag. Der Kontoauszug vom November zeigt eine Mietzahlung von 850 an den "
              "Vermieter, und das ist der einzige Hinweis auf die Miete.",
    "Spanish": "En sus documentos no est\u00e1 el contrato de alquiler. El extracto del banco de noviembre muestra un pago "
               "de 850 por el alquiler, y es el \u00fanico dato sobre esta cantidad.",
    "French": "Votre contrat de location n'est pas dans vos documents. Le relev\u00e9 de novembre montre un paiement de 850 "
              "pour le loyer, et c'est la seule information sur ce montant avec une date.",
    "Italian": "Il contratto di affitto non \u00e8 tra i suoi documenti. L'estratto conto di novembre mostra un pagamento "
               "di 850 per il canone, che \u00e8 il solo dato sull'affitto.",
    "Turkish": "Belgeleriniz i\u00e7inde kira s\u00f6zle\u015fmesi yok. Kas\u0131m ay\u0131 hesap \u00f6zetinde ev sahibine 850 tutar\u0131nda "
               "bir kira \u00f6demesi g\u00f6r\u00fcn\u00fcyor ve bu tek bilgidir.",
    "Chinese": "\u60a8\u7684\u6587\u6863\u4e2d\u6ca1\u6709\u79df\u8d41\u5408\u540c\u300211\u6708\u7684\u94f6\u884c\u5bf9\u8d26\u5355\u663e\u793a\u60a8\u5411\u623f\u4e1c\u652f\u4ed8\u4e86850\u7684\u623f\u79df\uff0c\u8fd9\u662f\u5173\u4e8e\u623f\u79df\u7684\u552f\u4e00\u4fe1\u606f\u3002",
    "Japanese": "\u304a\u6301\u3061\u306e\u6587\u66f8\u306b\u8cc3\u8cb8\u5951\u7d04\u66f8\u306f\u3042\u308a\u307e\u305b\u3093\u300211\u6708\u306e\u53e3\u5ea7\u660e\u7d30\u306b\u306f\u3001\u5927\u5bb6\u3055\u3093\u3078\u306e850\u306e\u5bb6\u8cc3\u306e\u652f\u6255\u3044\u304c\u8a18\u8f09\u3055\u308c\u3066\u3044\u307e\u3059\u3002",
    "Arabic": "\u0644\u0627 \u064a\u0648\u062c\u062f \u0639\u0642\u062f \u0625\u064a\u062c\u0627\u0631 \u0641\u064a \u0645\u0633\u062a\u0646\u062f\u0627\u062a\u0643. \u064a\u0638\u0647\u0631 \u0643\u0634\u0641 \u0627\u0644\u062d\u0633\u0627\u0628 \u0644\u0634\u0647\u0631 \u0646\u0648\u0641\u0645\u0628\u0631 \u062f\u0641\u0639\u0629 \u0625\u064a\u062c\u0627\u0631 \u0628\u0642\u064a\u0645\u0629 850 \u0625\u0644\u0649 \u0627\u0644\u0645\u0627\u0644\u0643.",
    "Persian": "\u062f\u0631 \u0645\u062f\u0627\u0631\u06a9 \u0634\u0645\u0627 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0627\u062c\u0627\u0631\u0647 \u0646\u06cc\u0633\u062a. \u0635\u0648\u0631\u062a\u200c\u062d\u0633\u0627\u0628 \u0645\u0627\u0647 \u0646\u0648\u0627\u0645\u0628\u0631 \u06cc\u06a9 \u067e\u0631\u062f\u0627\u062e\u062a \u06f8\u06f5\u06f0 \u0628\u0631\u0627\u06cc \u0627\u062c\u0627\u0631\u0647 \u0628\u0647 \u0635\u0627\u062d\u0628\u062e\u0627\u0646\u0647 \u0646\u0634\u0627\u0646 \u0645\u06cc\u200c\u062f\u0647\u062f.",
}


def _stream(check, text, size=4):
    hold, out = check.wrap(AnswerSanitizer("", check.language)), ""
    for i in range(0, len(text), size):
        out += hold.feed(text[i:i + size])
    return out + hold.finish(), getattr(hold, "wrong", None)


@pytest.mark.parametrize("language", list(QUESTIONS))
def test_every_other_language_is_noticed_and_the_own_one_is_not(language):
    assert lg.expected(language, QUESTIONS[language]) == language
    check = lg.Check(language, QUESTIONS[language])
    for written, answer in ANSWERS.items():
        shown, wrong = _stream(check, answer)
        if written == language:
            assert shown.strip() == answer and wrong is None and check.found_other(answer) is None
        else:
            assert (shown, wrong) == ("", written), (language, written)
            assert check.found_other(answer) == written


def test_short_unclear_and_quoting_answers_stay():
    check = lg.Check("German", QUESTIONS["German"])
    for text in ("850 EUR", "NovaTel", "OK.", "- NovaTel: 39.90\n- Brightwave: 112.00\n- HMRC: 286.40",
                 "```python\nfor the_line in this_file:\n    print(the_line)  # do it for all of the lines\n```"):
        assert _stream(check, text) == (text, None)
    quote = ("Am Ende steht: \"The terms are valid from 1 September 2026 and these rules apply to all of the contracts that "
             "you have with us.\"")
    assert _stream(check, quote) == (quote, None)
    # a sentence of the document, word for word and without quotation marks
    passage = "This is the last page of the terms and you can ask for a copy of it by letter or in the shop."
    assert lg.Check("German", "", passage).found_other(passage) is None
    assert lg.Check("German", "").found_other(passage) == "English"


def test_a_tool_call_after_words_in_another_language_is_kept():
    text = ("The rental contract is not in the passages, and these are the files that it can be in:\n"
            "```tool_call\n{\"name\": \"list_workspace_files\", \"arguments\": {}}\n```")
    check = lg.Check("German", QUESTIONS["German"], tools=True)
    assert _stream(check, text) == (text, None) and check.found_other(text) is None
    assert _stream(check, ANSWERS["English"]) == ("", "English")


def test_a_persian_answer_with_arabic_yeh_and_kaf_is_persian():
    text = ANSWERS["Persian"].replace("\u06cc", "\u064a", 6)
    assert lg.Check("Persian").found_other(text) is None


@pytest.mark.parametrize("message", [
    "Translate this letter for me.", "How do I say \"I cancel the contract\" in German?", "What is the Italian word for invoice?",
    "Could you put that into French, please?"])
def test_nothing_is_checked_when_another_language_may_be_wanted(message):
    assert lg.expected("English", message) is None


def test_other_reasons_not_to_check():
    q = QUESTIONS["German"]
    assert lg.expected("German", q) == "German"
    assert lg.expected("German", "Wann bucht die Deutsche Telekom ab?") == "German"   # the own language's name
    assert lg.expected("German", "\u00dcbersetze das bitte.") is None
    assert lg.expected("German", q, wished=["English"]) is None
    assert lg.expected("German", q, own_texts=["Always answer in English."]) is None
    assert lg.expected("German", q, earlier=["Please answer in English from now on."]) is None
    assert lg.expected("German", q, earlier=["Wie hoch ist die Rechnung?"]) == "German"
    assert lg.expected(None, "ok") is None and lg.expected("Dutch", "Hoe is het?") is None
    # a question with an English letter pasted under it may be answered in English
    mixed = q + " This is the letter of the landlord and you have to pay it."
    assert lg.Check("German", mixed).found_other(ANSWERS["English"]) is None


# ---- the whole way through the chat

@pytest.fixture
def env(monkeypatch):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    name = f"lang_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Post", user_id=u.id)
        db.add(ws)
        db.commit()
        ws_id = ws.id
    finally:
        db.close()
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    seen, replies, read = [], [], []

    def model(model_name, messages, stream=False, options=None, *a, **k):
        seen.append(messages)
        text = replies.pop(0) if len(replies) > 1 else replies[0]
        if not stream:
            return {"message": {"content": text}}

        def pieces():
            for i in range(0, len(text), 3):
                read.append(len(seen))
                yield text[i:i + 3]
        return pieces()
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def ask(message, stream, chat_id=None):
        r = client.post("/api/v1/chat/", headers=headers,
                        json={"workspace_id": ws_id, "message": message, "stream": stream, "model": "m", "language": "en",
                              **({"chat_id": chat_id} if chat_id else {})})
        ask.chat_id = int(r.headers["X-Chat-ID"])
        assert r.status_code == 200, r.text
        shown = r.text if stream else r.json()["response"]
        saved = client.get(f"/api/v1/chat/session/{r.headers['X-Chat-ID']}", headers=headers).json()["messages"][-1]
        assert saved["role"] == "assistant" and saved["content"].strip() == shown.strip()
        return shown.strip()
    return ask, seen, replies


# the long-chat bank, L03: the user practises another language for a few turns and goes back; (the language, "back", a question after it)
BACK = [
    ("English", "German", "OK, back to English please, that was enough practice for today.", "Which place was the second one, and until when can we cancel it?"),
    ("German", "English", "So, jetzt bitte wieder auf Deutsch, das war genug \u00dcbung f\u00fcr heute.", "Welcher Ort war der zweite, und bis wann k\u00f6nnen wir dort stornieren?"),
    ("Spanish", "English", "Vale, volvamos al espa\u00f1ol, por favor, ya basta de pr\u00e1ctica por hoy.", "\u00bfQu\u00e9 te dije sobre los puentes?"),
    ("French", "English", "Bon, revenons au fran\u00e7ais, s'il te pla\u00eet, assez d'exercice pour aujourd'hui.", "Quand rentrons-nous \u00e0 la maison ?"),
    ("Italian", "English", "Va bene, torniamo all'italiano, per favore, basta esercizio per oggi.", "Che cosa ti ho detto sui ponti?"),
    ("Turkish", "English", "Tamam, yine T\u00fcrk\u00e7e devam edelim l\u00fctfen, bug\u00fcnl\u00fck bu kadar yeter.", "Eve ne zaman d\u00f6n\u00fcyoruz?"),
    ("Arabic", "English", "\u062d\u0633\u0646\u0627\u060c \u0644\u0646\u0639\u062f \u0625\u0644\u0649 \u0627\u0644\u0639\u0631\u0628\u064a\u0629 \u0645\u0646 \u0641\u0636\u0644\u0643\u060c \u064a\u0643\u0641\u064a \u0647\u0630\u0627 \u0627\u0644\u064a\u0648\u0645.", "\u0645\u062a\u0649 \u0646\u0639\u0648\u062f \u0625\u0644\u0649 \u0627\u0644\u0628\u064a\u062a\u061f"),
    ("Persian", "English", "\u062e\u0628\u060c \u062d\u0627\u0644\u0627 \u0644\u0637\u0641\u0627\u064b \u062f\u0648\u0628\u0627\u0631\u0647 \u0641\u0627\u0631\u0633\u06cc\u060c \u062a\u0645\u0631\u06cc\u0646 \u0627\u0645\u0631\u0648\u0632 \u0628\u0633 \u0627\u0633\u062a.", "\u0686\u0647 \u0631\u0648\u0632\u06cc \u0628\u0647 \u062e\u0627\u0646\u0647 \u0628\u0631\u0645\u06cc\u200c\u06af\u0631\u062f\u06cc\u0645\u061f"),
    ("Chinese", "English", "\u597d\u4e86\uff0c\u8bf7\u6362\u56de\u4e2d\u6587\u5427\uff0c\u4eca\u5929\u7ec3\u4e60\u591f\u4e86\u3002", "\u6211\u4eec\u54ea\u5929\u56de\u5bb6\uff1f"),
    ("Japanese", "English", "\u306f\u3044\u3001\u65e5\u672c\u8a9e\u306b\u623b\u3057\u3066\u304f\u3060\u3055\u3044\u3002", "\u79c1\u305f\u3061\u306f\u3044\u3064\u5bb6\u306b\u5e30\u308a\u307e\u3059\u304b\uff1f"),
]


@pytest.mark.parametrize("language, other, back, question", BACK)
def test_after_the_user_goes_back_to_their_language_it_is_checked_again(language, other, back, question):
    wish = f"Please answer me in {other} from now on."
    assert lg.expected(language, question, earlier=[wish]) is None
    assert lg.expected(language, back, earlier=[wish]) == language
    assert lg.expected(language, question, earlier=[wish, back]) == language
    assert lg.expected(language, question, earlier=[wish, back, wish]) is None


def test_a_language_only_named_does_not_end_the_wish():
    wish = "Please answer me in German from now on."
    for said in ("My sister teaches English.", "What is the back door called?", "Translate it back to English and German."):
        assert lg.expected("English", "When do we travel home?", earlier=[wish, said]) is None


def test_an_italian_answer_to_the_english_offer_chat():
    """Topol, 2.8.3 (qwen3:14b), long chat L07, turn 19: an Italian answer to an English message."""
    answer = ("Gentile signora Noll, grazie per il suo messaggio. Purtroppo non posso concederle uno sconto del 10 per cento, "
              "ma le offro volentieri il 5 per cento.")
    earlier = ["My customer is Mrs Beatrix Noll, customer number 11832.", "Never offer customers more than 5 per cent discount in my name."]
    for message in ("Mrs Noll asks for 10 per cent discount. Write her a friendly answer.", "Right, into the bin with it."):
        assert lg.Check(lg.expected("English", message, earlier=earlier), message).found_other(answer) == "Italian"


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("language", ["Spanish", "Japanese", "Persian", "German"])
def test_the_model_is_asked_once_more_and_only_the_right_answer_is_shown(env, language, stream):
    ask, seen, replies = env
    replies[:] = [ANSWERS["English"], ANSWERS[language]]
    assert ask(QUESTIONS[language], stream) == ANSWERS[language]
    assert len(seen) == 2
    nudge = seen[1][-1]
    assert nudge["role"] == "system" and "in English" in nudge["content"] and f"all of it in {language}" in nudge["content"]


@pytest.mark.parametrize("stream", [False, True])
def test_the_old_answer_is_not_repeated_after_a_change_of_the_language(env, stream):
    """MSI, 2.8.3: a Spanish question, then the French one in the same chat, and the Spanish answer once more"""
    ask, seen, replies = env
    old, new = "Las hojas cambian de color.", "Les feuilles changent de couleur en automne."
    replies[:] = [old]
    assert ask("\u00bfPor qu\u00e9 cambian de color las hojas en oto\u00f1o?", stream) == old
    seen.clear()
    replies[:] = [old, new]
    assert ask("Pourquoi les feuilles changent-elles de couleur en automne ?", stream, ask.chat_id) == new
    assert len(seen) == 2 and "all of it in French" in seen[1][-1]["content"]


@pytest.mark.parametrize("stream", [False, True])
def test_never_a_third_time(env, stream):
    ask, seen, replies = env
    replies[:] = [ANSWERS["English"]]
    assert ask(QUESTIONS["Spanish"], stream) == ANSWERS["English"]   # better than no answer
    assert len(seen) == 2


@pytest.mark.parametrize("stream", [False, True])
def test_the_right_language_and_a_translation_are_asked_once(env, stream):
    ask, seen, replies = env
    replies[:] = [ANSWERS["Spanish"]]
    assert ask(QUESTIONS["Spanish"], stream) == ANSWERS["Spanish"]
    assert len(seen) == 1
    replies[:] = [ANSWERS["English"]]
    assert ask("Traduzca la carta al ingl\u00e9s, por favor.", stream) == ANSWERS["English"]
    assert len(seen) == 2


def test_the_rest_of_a_wrong_answer_is_not_waited_for(monkeypatch):
    """the model's request is closed; a late piece of it never stands in the next answer"""
    import time
    from app.services.answer_runs import AnswerRun
    run, closed = AnswerRun(1, 1), []

    def first():
        try:
            for i in range(1000):
                yield f"first{i} "
                time.sleep(0.002)
        finally:
            closed.append(True)
    for _ in run.read(first):
        break
    assert list(run.read(lambda: iter(["second"]))) == ["second"]
    end = time.monotonic() + 3
    while not closed and time.monotonic() < end:
        time.sleep(0.01)
    assert closed == [True]


# ---- long chat L07, turn 19 (MSI and Topol, 2.8.3): a letter asked for in English came in Italian. "per" of "10 per cent"
# was an Italian word and the only one the old detector knew, so the prompt itself asked for Italian.

LETTER = "Mrs Noll asks for 10 per cent discount. Write her a friendly answer."


def test_per_cent_is_no_italian_in_a_chat():
    from app.services.chat_pipeline.answer_text import message_language
    from app.services.language_detect import language_of
    assert language_of(LETTER) == "English" and message_language(LETTER, "English") == "English"
    # fits English best, but Dutch nearly as well: the chat's language decides, and only when it is the best one
    unclear = "My hourly rate is \u00a352, without VAT. VAT is 20 per cent."
    assert message_language(unclear, "English") == "English" and message_language(unclear, "Italian") is None
    assert message_language(unclear, None) is None


def test_no_turn_of_the_long_chats_is_taken_for_another_language():
    import sys
    from pathlib import Path
    folder = Path(__file__).resolve().parents[2] / "eval" / "long-chat"
    sys.path.insert(0, str(folder))
    try:
        import bank
    finally:
        sys.path.remove(str(folder))
    from app.services.chat_pipeline.answer_text import message_language
    from app.services.language_detect import language_of
    names = {"en": "English", "de": "German", "fr": "French", "es": "Spanish", "it": "Italian", "tr": "Turkish", "ar": "Arabic",
             "fa": "Persian", "zh": "Chinese", "ja": "Japanese"}
    turns = 0
    for code, name in names.items():
        for chat in bank.load(folder / "scenarios" / f"{code}.txt"):
            last = None
            for turn in chat["turns"]:
                own = language_of(turn["text"])
                found = message_language(turn["text"], None if own else last)
                assert found in (names[turn["lang"] or code], None), (code, chat["id"], turn["n"], found)
                last, turns = own or last, turns + 1
    assert turns > 2000


def test_a_letter_in_the_wrong_language_is_written_again_unless_it_was_asked_for():
    letter = ("Gentile Signora Noll,\n\nLa ringrazio per il Suo interesse per i nostri lavori e per la richiesta di uno sconto del 10%.\n\n"
              "Apprezzo molto la Sua fiducia, ma la politica di Quillon Woodwork prevede uno sconto massimo del 5% sul prezzo di listino.")
    assert lg.Check(lg.expected("English", LETTER), LETTER).found_other(letter) == "Italian"
    for wish in ("Write her a friendly answer in Italian.", "Write her a friendly answer in her own language.", "Answer the letter in the language it is written in."):
        assert lg.expected("English", wish) is None, wish
    for language, wish in (("German", "Antworte ihr bitte in ihrer Muttersprache."), ("French", "R\u00e9ponds-lui dans sa langue."), ("Spanish", "Resp\u00f3ndele en su idioma."),
                           ("Italian", "Rispondile nella sua lingua."), ("Turkish", "Ona kendi dilinde cevap yaz."), ("Arabic", "\u0627\u0643\u062a\u0628 \u0644\u0647\u0627 \u0628\u0644\u063a\u062a\u0647\u0627"),
                           ("Persian", "\u0628\u0647 \u0632\u0628\u0627\u0646 \u062e\u0648\u062f\u0634 \u062c\u0648\u0627\u0628 \u0628\u062f\u0647"), ("Chinese", "\u7528\u5979\u7684\u8bed\u8a00\u56de\u590d"), ("Japanese", "\u5f7c\u5973\u306e\u6bcd\u8a9e\u3067\u8fd4\u4e8b\u3092\u66f8\u3044\u3066")):
        assert lg.expected(language, wish) is None, ascii(wish)


def test_a_very_short_answer_in_the_wrong_language_is_noticed():
    question = "Wie viel Geld ist von unserem Budget noch \u00fcbrig?"
    assert lg.Check("German", question).found_other("You have **352 Euro** left in your budget.") == "English"
    assert lg.Check("German", question).found_other("352 Euro.") is None
