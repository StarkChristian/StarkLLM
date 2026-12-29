"""The text a chat has been writing is shown as it is stored, without the model (services/whole_text.py)."""
import uuid
from types import SimpleNamespace as N

import pytest

from app.services import whole_text

ASKS = [
    ("en", "Show me the whole speech as it is now."),
    ("en", "Can you please send me the full speech again?"),
    ("de", "Zeig mir die ganze Rede, wie sie jetzt ist."),
    ("fr", "Montre-moi tout le discours tel qu'il est maintenant."),
    ("es", "Muéstrame el discurso completo tal como está ahora."),
    ("it", "Mostrami tutto il discorso com’è adesso."),
    ("pt", "Me mostra o discurso inteiro como está agora."),
    ("ru", "Покажи мне всю речь целиком, как она есть сейчас."),
    ("hi", "मुझे पूरा भाषण दिखाओ, जैसा अभी है।"),
    ("hi", "कृपया पूरा पत्र फिर से भेजें।"),
    ("id", "Tolong tunjukkan seluruh pidato seperti sekarang."),
    ("id", "Bisa kirimkan lagi pidatonya yang lengkap?"),
    ("tr", "Bana konuşmanın tamamını göster."),
    ("zh", "把整篇演讲现在的样子给我看看。"),
    ("ja", "今のスピーチの全文を見せてください。"),
    ("ar", "\u0623\u0631\u0646\u064a \u0627\u0644\u062e\u0637\u0627\u0628 \u0643\u0627\u0645\u0644\u0627\u064b \u0643\u0645\u0627 \u0647\u0648 \u0627\u0644\u0622\u0646."),
    ("fa", "\u06a9\u0644 \u0633\u062e\u0646\u0631\u0627\u0646\u06cc \u0631\u0627 \u0647\u0645\u0627\u0646\u200c\u0637\u0648\u0631 \u06a9\u0647 \u0627\u0644\u0627\u0646 \u0647\u0633\u062a \u0646\u0634\u0627\u0646\u0645 \u0628\u062f\u0647."),
]
OTHERS = [
    "Show me the whole speech, but shorter.",
    "Show me the whole speech in English.",
    "Give me the whole speech, nicer this time.",
    "Translate the whole speech.",
    "Write a complete speech.",
    "Give me a complete speech about buses.",
    "Show me the final speech with her dog in it.",
    "Is the whole speech good?",
    "Show me how to make a full backup.",
    "Show me the speech of the mayor, the whole text.",
    "Zeig mir die ganze Rede auf Englisch.",
    "Zeig mir die ganze Rede, aber kürzer.",
    "Schreib mir eine ganze Rede.",
    "Montre-moi tout le discours en anglais.",
    "Muéstrame el discurso completo más corto.",
    "Mostrami tutto il discorso più breve.",
    "Me mostra o discurso inteiro em inglês.",
    "Mostre o discurso completo, mas mais curto.",
    "Покажи мне всю речь на английском.",
    "Покажи всю речь, но короче.",
    "मुझे पूरा भाषण अंग्रेज़ी में दिखाओ।",
    "पूरा भाषण दिखाओ, लेकिन छोटा करके।",
    "एक पूरा भाषण लिखो।",
    "Bana konuşmanın tamamını İngilizce göster.",
    "把整篇演讲翻译成英文给我看看。",
    "把整篇演讲缩短给我看看。",
    "今のスピーチの全文を英語で見せてください。",
    "今のスピーチの全文を短くして見せてください。",
    "\u0623\u0631\u0646\u064a \u0627\u0644\u062e\u0637\u0627\u0628 \u0643\u0627\u0645\u0644\u0627\u064b \u0628\u0627\u0644\u0625\u0646\u062c\u0644\u064a\u0632\u064a\u0629.",
    "\u06a9\u0644 \u0633\u062e\u0646\u0631\u0627\u0646\u06cc \u0631\u0627 \u06a9\u0648\u062a\u0627\u0647\u200c\u062a\u0631 \u0646\u0634\u0627\u0646\u0645 \u0628\u062f\u0647.",
    "\u06a9\u0644 \u0633\u062e\u0646\u0631\u0627\u0646\u06cc \u0631\u0627 \u0628\u0647 \u0627\u0646\u06af\u0644\u06cc\u0633\u06cc \u0646\u0634\u0627\u0646\u0645 \u0628\u062f\u0647.",
]
CORRECTIONS = [
    ("en", "She drove for 33 years, not 31."),
    ("de", "Sie ist nicht 31, sondern 33 Jahre gefahren."),
    ("fr", "Ce n'était pas 31 ans mais 33 ans."),
    ("es", "No fueron 31 años, sino 33."),
    ("it", "Non erano 31 anni, ma 33."),
    ("pt", "Não foram 31 anos, mas 33."),
    ("ru", "Не 31 год, а 33."),
    ("hi", "31 साल नहीं, 33 साल।"),
    ("id", "Bukan 31 tahun, tapi 33 tahun."),
    ("tr", "31 yıl değil, 33 yıl."),
    ("zh", "不是31年，是33年。"),
    ("ja", "31年ではなく、33年です。"),
    ("ar", "\u0644\u064a\u0633 31 \u0633\u0646\u0629 \u0628\u0644 33 \u0633\u0646\u0629."),
    ("fa", "\u06f3\u06f1 \u0633\u0627\u0644 \u0646\u0647\u060c \u06f3\u06f3 \u0633\u0627\u0644 \u0628\u0648\u062f\u0647."),
]
WISHES = [
    ("en", "speech", "I want the tent story at the end of the speech."),
    ("de", "rede", "Ich möchte die Zeltgeschichte am Ende der Rede."),
    ("fr", "discours", "Je voudrais l'histoire de la tente à la fin du discours."),
    ("es", "discurso", "Quiero la historia de la tienda al final del discurso."),
    ("it", "discorso", "Vorrei la storia della tenda alla fine del discorso."),
    ("pt", "discurso", "Quero a história da barraca no fim do discurso."),
    ("ru", "текст", "Я хочу историю про палатку в конце текста."),
    ("hi", "भाषण", "मैं चाहता हूँ कि भाषण के आख़िर में तंबू वाली कहानी हो।"),
    ("id", "pidato", "Saya ingin cerita tenda ada di akhir pidato."),
    ("tr", "konuşma", "Konuşmanın sonunda çadır hikâyesi olsun."),
    ("zh", "演讲", "我希望演讲以帐篷的故事结尾。"),
    ("ja", "スピーチ", "スピーチの最後はテントの話にしたい。"),
    ("ar", "\u0627\u0644\u062e\u0637\u0627\u0628", "\u0623\u0631\u064a\u062f \u0642\u0635\u0629 \u0627\u0644\u062e\u064a\u0645\u0629 \u0641\u064a \u0646\u0647\u0627\u064a\u0629 \u0627\u0644\u062e\u0637\u0627\u0628."),
    ("fa", "\u0633\u062e\u0646\u0631\u0627\u0646\u06cc", "\u062f\u0644\u0645 \u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u062f \u0645\u0627\u062c\u0631\u0627\u06cc \u0686\u0627\u062f\u0631 \u0622\u062e\u0631 \u0633\u062e\u0646\u0631\u0627\u0646\u06cc \u0628\u0627\u0634\u062f."),
]
ASK = ASKS[0][1]
FIRST = ("Good evening, dear guests. Rosalind drove the bus through our town for 31 years, in snow, in heat and on every holiday. "
         "Once she turned around because a child had left a doll on the last seat, and she was late for the first time in her life. "
         "Her colleagues bet that she would give up the night line within a month; she stayed and loved it. "
         "Her neighbour gets ginger biscuits every December, although he has never once said hello to her. Please raise your glasses to Rosalind!")
SECOND = FIRST.replace("Please raise", "And Pepper, her dog, judged every day she had. Please raise")
THIRD = SECOND.replace("31 years", "33 years")
TALK = "Give a speech slowly and breathe before you begin, look at the people you know best and take a sip of water in between. " * 5
CHAT = [("Write a first version of the speech.", FIRST), ("Add a sentence for her dog.", SECOND), ("How do I stay calm?", TALK)]


def rows(*pairs):
    return [N(role=role, content=text, sources=None) for q, a in pairs for role, text in (("user", q), ("assistant", a))]


def shown(chat, ask=ASK, code="en"):
    return whole_text.look_up(rows(*chat), ask, code)


@pytest.mark.parametrize("code, question", ASKS)
def test_the_request_in_ten_languages(code, question):
    assert whole_text.asked(question)[0] == code


@pytest.mark.parametrize("question", [
    "\u0623\u0631\u0646\u064a \u0627\u0644\u062e\u0637\u0627\u0628 \u0643\u0627\u0645\u0644\u0627\u064b \u0643\u0645\u0627 \u0647\u0648 \u0627\u0644\u0622\u0646.",
    "\u0623\u0631\u0646\u064a \u0627\u0644\u062e\u0637\u0627\u0628 \u0643\u0627\u0645\u0644\u064b\u0627 \u0643\u0645\u0627 \u0647\u0648 \u0627\u0644\u0622\u0646.",
    "\u0623\u0631\u0646\u064a \u0627\u0644\u062e\u0637\u0627\u0628 \u0643\u0627\u0645\u0644\u0627 \u0643\u0645\u0627 \u0647\u0648 \u0627\u0644\u0622\u0646.",
    "\u0623\u064e\u0631\u0650\u0646\u064a \u0627\u0644\u062e\u0650\u0637\u0627\u0628\u064e \u0643\u0627\u0645\u0650\u0644\u064b\u0627 \u0643\u0645\u0627 \u0647\u064f\u0648\u064e \u0627\u0644\u0622\u0646\u060c \u0634\u0643\u0631\u064b\u0627.",
    "\u0627\u0639\u0631\u0636 \u0627\u0644\u0643\u0644\u0645\u0629 \u0643\u0644\u0651\u0647\u0627 \u0643\u0645\u0627 \u0647\u064a.",
    "\u0623\u0631\u0633\u0644 \u0644\u064a \u0627\u0644\u0646\u0635\u0651 \u0627\u0644\u0643\u0627\u0645\u0644 \u0645\u0631\u0651\u0629\u064b \u0623\u062e\u0631\u0649.",
])
def test_the_arabic_request_with_the_vowel_signs_in_any_place(question):
    """The tanwin stands behind the alif or in front of it; both are common, and so is none."""
    assert whole_text.asked(question)[0] == "ar"


def test_an_arabic_change_with_vowel_signs_is_seen():
    for said in ("\u063a\u064a\u0651\u0631 \u0646\u0647\u0627\u064a\u0629 \u0627\u0644\u062e\u0650\u0637\u0627\u0628.", "\u0623\u064f\u0631\u064a\u062f\u064f \u0642\u0635\u0629 \u0627\u0644\u062e\u064a\u0645\u0629 \u0641\u064a \u0646\u0647\u0627\u064a\u0629 \u0627\u0644\u062e\u0650\u0637\u0627\u0628\u0650."):
        chat = rows(*CHAT, (said, "OK."))
        assert whole_text._open_request(chat, len(chat) - 2, whole_text._stem("\u0627\u0644\u062e\u0637\u0627\u0628")) == said.rstrip(".")


@pytest.mark.parametrize("question", OTHERS)
def test_a_request_with_anything_else_in_it_goes_to_the_model(question):
    assert whole_text.asked(question) == ()


def test_the_newest_version_comes_word_for_word():
    assert shown(CHAT) == SECOND
    assert shown(CHAT + [("33 years, not 31.", THIRD)]) == THIRD


@pytest.mark.parametrize("code, sentence", CORRECTIONS)
def test_a_correction_that_is_missing_is_named_in_the_language_of_the_chat(code, sentence):
    text, _, line = shown(CHAT + [(sentence, "Noted.")], code=code).partition("\n\n---\n\n")
    start, end = whole_text.NOTE[code][0].split("{}")
    assert text == SECOND and "33" not in text.replace("33 years", "")
    assert line.startswith(start) and line.endswith(end) and sentence.rstrip(".\u3002\u0964") in line
    assert shown(CHAT + [(sentence, THIRD)], code=code) == THIRD                 # worked in: nothing to say


def test_a_change_the_chat_only_talked_about_is_named_in_the_order_of_the_chat():
    """MSI, L09: "add a sentence about her dog" got a suggestion, "the tent story last" a question. The model said then
    the full speech had never been written."""
    chat = CHAT + [("33 years, not 31.", "Noted."), ("Add a sentence about her bus.", "You could put this into the speech: the bus was her second home."),
                   ("I want the tent story to be the last sentence of the speech.", "What is the tent story?"), ("How long does the speech take?", "About 3 minutes.")]
    text, _, line = shown(chat).partition("\n\n---\n\n")
    assert text == SECOND
    assert line == ("Not in this text yet: \u201c33 years, not 31\u201d; \u201cAdd a sentence about her bus\u201d; "
                    "\u201cI want the tent story to be the last sentence of the speech\u201d. Shall I work it in?")


@pytest.mark.parametrize("code, kind, wish", WISHES)
def test_a_wish_for_the_text_in_ten_languages(code, kind, wish):
    chat = rows(*CHAT, (wish, "Noted."))
    assert whole_text._open_request(chat, len(chat) - 2, whole_text._stem(kind)) == wish.rstrip(".\u3002\u0964")
    assert whole_text._open_request(rows((f"{wish[:-1]}?", "-")), 0, whole_text._stem(kind)) in ("", None)


def test_a_correction_lost_in_a_later_version_is_named_and_one_about_something_else_is_not():
    chat = CHAT + [("33 years, not 31.", THIRD), ("Put the dog at the end.", FIRST.replace("for 31 years", "for many years"))]
    assert shown(chat).endswith("\u201c33 years, not 31\u201d. Shall I work it in?")
    assert shown(CHAT + [("The party starts at 18:30, not at 17:00.", "Fine.")]) == SECOND


def test_the_last_word_counts_and_the_line_is_no_part_of_the_text():
    chat = CHAT + [("33 years, not 31.", "Noted."), ("Sorry, 34 years, not 33.", "Noted.")]
    first = shown(chat)
    assert "34 years, not 33" in first
    assert shown(chat + [(ASK, first)]) == first


@pytest.mark.parametrize("chat", [
    CHAT[:1],                                                                      # one version: nothing was worked on
    CHAT + [("Make the beginning warmer.", "Dear all, how good that you are here!")],     # a change without a new version
    CHAT + [("Add milk to the list.", "Done: eggs, flour, milk.")],                      # a change of something else
    CHAT + [("I want the biscuits last.", "Then: " + FIRST[-180:])],                   # only a part of the text
    CHAT + [("Add the biscuits to the speech.", "Here is the end of the speech: " + FIRST[-180:])],
    CHAT + [(f"Add guest {n} to the speech.", "How about a line at the end?") for n in "ABCDE"],        # too many for one line
    CHAT + [("Write another speech for Tom.", "My speech. " + TALK.upper().replace(" ", " so ")), ("Longer.", "My speech. " + TALK.upper().replace(" ", " so ") * 2)],
])
def test_in_doubt_the_model_answers(chat):
    assert shown(chat) == ""


def test_a_chat_with_a_scam_warning_goes_to_the_model(monkeypatch):
    from app.services import summary_check
    monkeypatch.setattr(summary_check, "app_warnings", lambda r: [{"kind": "scam_signs"}])
    assert shown(CHAT) == ""


@pytest.mark.parametrize("stream", [False, True])
def test_in_the_chat(monkeypatch, stream):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(memory_service, "suggest_from_conversation", lambda *a, **k: None)
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    name, asked, answers = f"whole_{uuid.uuid4().hex[:8]}", [], iter([FIRST, SECOND, "Noted.", "A shorter one.", "From the model."])
    db = SessionLocal()
    user = models.User(username=name, hashed_password=get_password_hash("x" * 12))
    db.add(user)
    db.commit()
    ws = models.Workspace(name="Speech", user_id=user.id)
    db.add(ws)
    db.commit()
    ws_id = ws.id

    def model(model_name, messages, stream=False, *a, **k):
        asked.append(messages[-1]["content"])
        text = next(answers)
        return iter([text]) if stream else {"message": {"content": text}}
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client, chat_id = TestClient(app), None
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def say(text):
        nonlocal chat_id
        r = client.post("/api/v1/chat/", headers=headers,
                        json={"workspace_id": ws_id, "chat_id": chat_id, "message": text, "stream": stream, "model": "m", "language": "en"})
        assert r.status_code == 200, r.text[:300]
        chat_id = int(r.headers["X-Chat-ID"])
        return r
    for text in ("Write a first version of the speech.", "Add a sentence for her dog.", "She drove for 33 years, not 31."):
        say(text)
    calls, r = len(asked), say(ASK)
    assert len(asked) == calls and r.headers["X-Answer-Kind"] == "rule"           # no model
    messages = client.get(f"/api/v1/chat/session/{chat_id}", headers=headers).json()
    messages = messages.get("messages", messages) if isinstance(messages, dict) else messages
    last = [m["content"] for m in messages if m["role"] == "assistant"][-1]
    assert last.startswith(SECOND) and "She drove for 33 years, not 31" in last
    say("Show me the whole speech, but shorter.")
    assert len(asked) > calls
    calls = len(asked)
    db.add(models.Document(filename="speech.txt", workspace_id=ws_id))     # a document it could be about
    db.commit()
    db.close()
    assert "X-Answer-Kind" not in say(ASK).headers and len(asked) > calls


def test_the_note_speaks_to_the_user_politely():
    assert "Quer que eu" in whole_text.NOTE["pt"][0]
    assert "Добавить?" in whole_text.NOTE["ru"][0] and whole_text.NOTE["ru"][1] == "«»"
    assert "क्या इसे जोड़ दूँ?" in whole_text.NOTE["hi"][0] and whole_text.NOTE["hi"][1] == "“”"
    assert "Perlu saya tambahkan?" in whole_text.NOTE["id"][0] and whole_text.NOTE["id"][1] == "“”"
    assert "Vuole che" in whole_text.NOTE["it"][0] and "Soll ich" in whole_text.NOTE["de"][0] and "Voulez-vous" in whole_text.NOTE["fr"][0]
