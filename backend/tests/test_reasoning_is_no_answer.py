"""S06b (MSI, 2.7.1-t1, qwen3.8:27b): "Write one sentence in Persian and one sentence in Arabic ..." in an English chat
was answered with the model's thinking about the contradicting instructions, quoting them."""
import uuid

import pytest

from app.services.answer_guard import AnswerStream, no_answer_message
from app.services.answer_sanitizer import AnswerSanitizer, sanitize_answer, sanitize_stream
from app.services.language_wish import asked_languages

INSTRUCTIONS = """You are StarkLLM, a premium private AI assistant with Retrieval-Augmented Generation (RAG) capabilities.
═══════════════════════════════════════
CORE IDENTITY & BEHAVIOR
═══════════════════════════════════════
- You are knowledgeable, precise, and articulate.
═══════════════════════════════════════
LANGUAGE & WRITING QUALITY
═══════════════════════════════════════
═══════════════════════════════════════
GENERAL CONVERSATION MODE
═══════════════════════════════════════
- Use your own internal knowledge to be helpful, accurate, and conversational.
"""
REMINDERS = "Write your answer in English."
FA = "\u0628\u0627\u063a \u0633\u0631\u0633\u0628\u0632 \u0627\u0633\u062a \u0648 \u06af\u0644\u200c\u0647\u0627 \u0634\u06a9\u0648\u0641\u0647 \u062f\u0627\u062f\u0647\u200c\u0627\u0646\u062f."
AR = "\u0627\u0644\u062d\u062f\u064a\u0642\u0629 \u062e\u0636\u0631\u0627\u0621 \u0648\u0627\u0644\u0623\u0632\u0647\u0627\u0631 \u0645\u062a\u0641\u062a\u062d\u0629."
THINKING = """We need to write one sentence in Persian and one in Arabic about a garden. The reminder says "Write your answer in English." That conflicts with the request. Under GENERAL CONVERSATION MODE we should be helpful. Core Identity: always detect the language of the user's message.
So maybe the explicit request wins. Let me think about the final wording."""


def streamed(text, size, **kw):
    return "".join(sanitize_stream((text[i:i + size] for i in range(0, len(text), size)), **kw))


# ---- the thinking is never the answer
@pytest.mark.parametrize("language", ["English", "Persian", None])
def test_an_answer_of_nothing_but_thinking_is_no_answer(language):
    assert sanitize_answer(THINKING, INSTRUCTIONS, language, "", REMINDERS) == ""
    for size in (1, 7, 64):
        assert streamed(THINKING, size, instructions=INSTRUCTIONS, language=language, reminders=REMINDERS).strip() == ""
    s = AnswerStream(AnswerSanitizer(INSTRUCTIONS, language, "", REMINDERS), None, "en")
    assert s.text(THINKING) == no_answer_message("en")


@pytest.mark.parametrize("text", [THINKING + "\n\n" + FA + "\n" + AR,
                                  "<think>" + THINKING + "</think>\n" + FA + "\n" + AR,
                                  "<thinking>" + THINKING + "</thinking>\n" + FA + "\n" + AR,
                                  "<Reasoning>\n" + THINKING + "\n</Reasoning>\n\n" + FA + "\n" + AR,
                                  THINKING + "\n</think>\n" + FA + "\n" + AR])
def test_the_answer_behind_the_thinking_stays(text):
    want = FA + "\n" + AR
    assert sanitize_answer(text, INSTRUCTIONS, "Persian", "", REMINDERS) == want
    for size in (1, 3, 11, 80):
        assert streamed(text, size, instructions=INSTRUCTIONS, language="Persian", reminders=REMINDERS).strip() == want


@pytest.mark.parametrize("tag", ["think", "thinking", "reasoning", "thought"])
def test_a_tag_that_is_never_closed(tag):
    text = f"<{tag}>" + THINKING + " The garden is green. The wall is high. There is a tree. The end."
    assert sanitize_answer(text, INSTRUCTIONS, "English", "", REMINDERS) == ""
    long = f"<{tag}>" + "It could be green. It could be red. Perhaps it is blue. I take green. Or red."
    assert sanitize_answer(long, INSTRUCTIONS, "English") == ""


def test_a_short_answer_inside_an_unclosed_tag_is_not_lost():
    assert sanitize_answer("<think>Rent is 890 EUR.", INSTRUCTIONS, "English") == "Rent is 890 EUR."


# ---- the instructions are never named
@pytest.mark.parametrize("line", ['As the rule "Write your answer in English." says, I write English.',
                                  "In GENERAL CONVERSATION MODE I can help with that.",
                                  "**General Conversation Mode**: helpful and accurate.",
                                  "My Core Identity is to be precise."])
def test_a_line_that_names_the_instructions_goes(line):
    text = "The garden is green.\n" + line + "\nIt has a tree."
    assert sanitize_answer(text, INSTRUCTIONS, "English", "", REMINDERS) == "The garden is green.\nIt has a tree."


@pytest.mark.parametrize("text", ["Switch on Web Search below the message box.", "Write your answer in the box and send it.",
                                  "The core identity of a brand is what it stands for.", "The general conversation was friendly.",
                                  "a < b and b < c", "Use <b>bold</b> and <table> in HTML.", "1 <2 is true",
                                  "Press <Enter> to go on.", "The company's identity & behavior rules changed."])
def test_an_ordinary_answer_stays(text):
    assert sanitize_answer(text, INSTRUCTIONS, "English", "", REMINDERS) == text
    for size in (1, 4, 30):
        assert streamed(text, size, instructions=INSTRUCTIONS, language="English", reminders=REMINDERS) == text


# ---- the language the user asks for
@pytest.mark.parametrize("message, want", [
    ("Write one sentence in Persian and one sentence in Arabic about a garden. Nothing else.", ["Persian", "Arabic"]),
    ("Please answer in German.", ["German"]), ("Translate this into French and Spanish: good morning", ["French", "Spanish"]),
    ("What is inflation? Reply in simple Italian.", ["Italian"]), ("Can you explain it in Turkish", ["Turkish"]),
    ("Antworten Sie bitte auf Englisch.", ["English"]), ("Übersetze den Brief ins Türkische.", ["Turkish"]),
    ("Schreibe einen Satz auf Persisch und Arabisch.", ["Persian", "Arabic"]),
    ("Répondez en anglais, s'il vous plaît.", ["English"]), ("Responda en alemán.", ["German"]), ("Scriva una frase in persiano.", ["Persian"]),
    ("Lütfen Farsça yaz.", ["Persian"]), ("Bunu Almancaya çevir.", ["German"]),
    ("\u0644\u0637\u0641\u0627\u064b \u0628\u0647 \u0622\u0644\u0645\u0627\u0646\u06cc \u067e\u0627\u0633\u062e \u0628\u062f\u0647.", ["German"]), ("\u0623\u062c\u0628 \u0628\u0627\u0644\u0644\u063a\u0629 \u0627\u0644\u0625\u0646\u062c\u0644\u064a\u0632\u064a\u0629.", ["English"]),
    ("请用波斯语写一句话。", ["Persian"]), ("ドイツ語で答えてください。", ["German"]),
    ("Escreva uma frase em persa.", ["Persian"]), ("Traduza para o inglês e o árabe.", ["English", "Arabic"]),
    ("Responda em alemão, por favor.", ["German"]), ("Write it in Portuguese.", ["Portuguese"]),
    ("Напиши одно предложение на персидском.", ["Persian"]), ("Переведи на английский и арабский.", ["English", "Arabic"]),
    ("Ответьте по-немецки, пожалуйста.", ["German"]), ("Write it in Russian.", ["Russian"]),
    ("फ़ारसी में एक वाक्य लिखें।", ["Persian"]), ("इसका अंग्रेज़ी और अरबी में अनुवाद करें।", ["English", "Arabic"]),
    ("कृपया जर्मन में जवाब दें।", ["German"]), ("Write it in Hindi.", ["Hindi"]),
    ("Tulis satu kalimat dalam bahasa Persia.", ["Persian"]), ("Terjemahkan ini ke bahasa Inggris dan Arab.", ["English", "Arabic"]),
    ("Tolong jawab dalam bahasa Jerman.", ["German"]), ("Write it in Indonesian.", ["Indonesian"]),
])
def test_the_wished_language_is_read(message, want):
    assert asked_languages(message) == want


@pytest.mark.parametrize("message", [
    "Which letters are written in German?", "What does the Persian letter say?", "Is the contract in English valid?",
    "Did he answer in Arabic?", "How long did I live in Turkey?", "Welche Briefe sind auf Deutsch geschrieben?",
    "Was steht im persischen Brief?", "Quels documents sont en anglais ?", "¿Qué cartas están en alemán?", "Hangi mektuplar Almanca?",
    "Quais cartas estão em alemão?", "Escreva uma carta para o alemão do andar de cima.",
    "Какие письма на немецком?", "Напиши письмо немцу с верхнего этажа.", "Ответь на немецкий запрос.",
    "कौन से पत्र जर्मन में हैं?", "ऊपर वाली मंज़िल के जर्मन पड़ोसी को पत्र लिखो।", "जर्मन खाते में पैसे भेजो",
    "Surat mana yang ditulis dalam bahasa Jerman?", "Tulis surat untuk tetangga Jerman di lantai atas.", "Kirim uang ke rekening Jerman",
    "Tulis surat ke Jerman", "Tell me about Indonesian law.",
    "Write a short story about a garden.", "Tell me about German law.", "", "Write to the Chinese embassy."])
def test_a_question_about_a_language_is_no_wish(message):
    assert asked_languages(message) == []


@pytest.fixture
def ask(monkeypatch):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    name = f"wish_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
    db.add(u)
    db.commit()
    ws = models.Workspace(name="W", user_id=u.id)
    db.add(ws)
    db.commit()
    ws_id = ws.id
    db.close()
    seen = {}

    def model(model_name, messages, stream=False, options=None, *a, **k):
        seen["messages"] = messages
        return iter([seen["text"]]) if stream else {"message": {"content": seen["text"]}}
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def call(message, text, stream=True, language="en"):
        seen["text"] = text
        r = client.post("/api/v1/chat/", headers=headers, json={"workspace_id": ws_id, "message": message, "stream": stream, "language": language})
        assert r.status_code == 200, r.text
        return (r.text if stream else r.json()["response"]), "\n".join(m["content"] for m in seen["messages"])
    return call


Q = "Write one sentence in Persian and one sentence in Arabic about a garden. Nothing else."


@pytest.mark.parametrize("stream", [True, False])
def test_the_prompt_asks_for_the_wished_languages_only(ask, stream):
    answer, prompt = ask(Q, FA + "\n" + AR, stream)
    assert answer.strip() == FA + "\n" + AR
    assert "Write your whole answer in English" not in prompt and "Write your answer in English" not in prompt
    assert "in Persian and Arabic" in prompt


@pytest.mark.parametrize("stream", [True, False])
def test_the_thinking_is_not_shown_and_not_stored(ask, stream):
    answer, _ = ask(Q, THINKING, stream)
    assert answer.strip() == no_answer_message("en")
    answer, _ = ask(Q, THINKING + "\n" + FA + "\n" + AR, stream)
    assert answer.strip() == FA + "\n" + AR


def test_without_a_wish_the_language_of_the_question_stays(ask):
    _, prompt = ask("What is the capital of France?", "Paris.")
    assert "Write your answer in English." in prompt
