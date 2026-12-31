"""2.7.0 rc6 (report section 54).

ja-02: a Japanese question got the raw English passage "[Document: 04-harbourline-insurance-renewal.pdf (Page 1)] This
year (2026) ..." as its answer. A raw copy of a passage is never shown; when nothing else is left, a short note in the
question's language names the source.

de folder question: with a "Files" connection on, the model wrote an invented "[FILE] ..." listing and "based on the
result of the tool call" without calling a tool. A fake model that does exactly that shows the whole way: the listing
becomes the real tool call (one list_directory tool, one folder), or a note asks to run the tool; the prompt forbids it.
"""
import json
import uuid

import pytest

from app.services.answer_guard import (AnswerStream, ToolHonestyGuard, listing_call, no_answer_message,
                                       tool_not_run_message)
from app.services.answer_sanitizer import AnswerSanitizer, as_citation, sanitize_answer
from chat_code import patch_chat

SOURCE = "04-harbourline-insurance-renewal.pdf (Page 1)"
PASSAGE = ("This year (2026) Next year (2027) Professional indemnity, limit £250,000 included included Equipment cover "
           "(laptop, tablet, camera), limit £6,000 included included Excess per claim £250 £250 Premium before tax "
           "£342.86 £398.57 Insurance Premium Tax (12%) £41.14 £47.83 Annual premium £384.00 → £446.40 Your premium "
           "goes up by £62.40 (16.25%). The main reasons are higher repair and replacement costs for equipment and a "
           "general rise in professional indemnity claims.")
CONTEXT = f"[Document: {SOURCE}]\n{PASSAGE}"
RAW = f"[Document: {SOURCE}] {PASSAGE}"
JA_Q = "保険の更新で、保険料は今年と比べていくら高くなりますか？"
JA_ANSWER = "保険料の値上がり額は、£62.40 です（[04-harbourline-insurance-renewal.pdf]）。"


def stream(text, size, **kw):
    s = AnswerSanitizer(**kw)
    out = "".join(s.feed(text[i:i + size]) for i in range(0, len(text), size))
    return out + s.finish(), s


# ── 1. raw passages ──────────────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("raw", [RAW, CONTEXT, PASSAGE])
def test_a_raw_passage_is_not_the_answer_of_a_japanese_question(raw):
    assert sanitize_answer(raw, "", "Japanese", CONTEXT) == ""
    for size in (1, 7, 50):
        out, s = stream(raw, size, language="Japanese", passages=CONTEXT)
        assert out.strip() == "" and s.copied


def test_the_japanese_answer_stays_and_a_raw_passage_after_it_goes():
    text = JA_ANSWER + "\n\n" + RAW
    assert sanitize_answer(text, "", "Japanese", CONTEXT) == JA_ANSWER
    out, _ = stream(text, 5, language="Japanese", passages=CONTEXT)
    assert out.strip() == JA_ANSWER


@pytest.mark.parametrize("text", [
    "Your premium goes up by £62.40 (16.25%), from £384.00 to £446.40 [04-harbourline-insurance-renewal.pdf].",
    "According to [Document: 04-harbourline-insurance-renewal.pdf], your premium goes up by £62.40.",
    "The letter says: \"Your premium goes up by £62.40 (16.25%).\" The reason is higher repair costs.",
])
def test_an_english_answer_that_quotes_the_passage_stays(text):
    # a passage label in the text is shown as the plain citation (test_answer_leaks_281.py)
    assert sanitize_answer(text, "", "English", CONTEXT) == as_citation(text)
    out, s = stream(text, 4, language="English", passages=CONTEXT)
    assert out == as_citation(text) and not s.copied


def test_a_label_line_with_the_answer_after_it_keeps_the_answer():
    text = f"[Document: {SOURCE}]\nYour premium goes up by £62.40 next year."
    assert sanitize_answer(text, "", "English", CONTEXT) == "Your premium goes up by £62.40 next year."


@pytest.mark.parametrize("code, words", [
    ("ja", ["回答", SOURCE]), ("en", ["could not write", SOURCE]), ("de", ["Antwort", SOURCE]),
    ("tr", ["yanıt", SOURCE]), ("zh", ["回答", SOURCE]), ("ar", [SOURCE]), ("fa", [SOURCE]), ("pt", ["resposta", SOURCE]),
    ("ru", ["ответ", SOURCE]),
    ("hi", ["जवाब", SOURCE]),
    ("id", ["jawaban", SOURCE]),
])
def test_the_note_is_in_the_question_language_and_names_the_source(code, words):
    note = no_answer_message(code, SOURCE)
    for w in words:
        assert w in note
    assert "[Document:" not in note and "This year" not in note
    assert no_answer_message(code) and SOURCE not in no_answer_message(code)


def test_answer_stream_gives_the_note_when_nothing_is_left():
    s = AnswerStream(AnswerSanitizer("", "Japanese", CONTEXT), None, "ja", SOURCE)
    out = "".join(s.feed(RAW[i:i + 9]) for i in range(0, len(RAW), 9)) + s.finish()
    assert out == no_answer_message("ja", SOURCE) and s.noted
    s = AnswerStream(AnswerSanitizer("", "Japanese", CONTEXT), None, "ja", SOURCE)
    assert s.text("") == no_answer_message("ja", SOURCE)


# ── 2. tool results the model wrote itself ───────────────────────────────────────────────────────────────────────────

LIST_DIR = {"name": "ext__c1ab2cd__list_directory",
            "description": "Get a detailed listing of all files and directories in a specified path.",
            "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
            "roots": ["C:\\StarkLLM-test\\watch"]}
READ_FILE = {"name": "ext__c1ab2cd__read_text_file", "description": "Read a file.",
             "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
             "roots": ["C:\\StarkLLM-test\\watch"]}
CALL = '```tool_call\n{"name": "ext__c1ab2cd__list_directory", "arguments": {"path": "C:\\\\StarkLLM-test\\\\watch"}}\n```'
FAKE = ("Der Ordner C:\\StarkLLM-test\\watch enthält folgende Dateien:\n\n"
        "[FILE] 09-bundessteuerzentrale-vollstreckung.pdf\n[FILE] 11-kafka-die-verwandlung.epub\n"
        "[FILE] 03-stadtwerke-abschlag.pdf\n\n"
        "Diese Auflistung basiert auf dem Ergebnis des Werkzeugaufrufs.")


def guarded(text, size, **kw):
    g = ToolHonestyGuard(**kw)
    return "".join(g.feed(text[i:i + size]) for i in range(0, len(text), size)) + g.finish(), g


def test_the_listing_call_is_made_only_when_it_is_clear():
    assert listing_call([LIST_DIR]) == CALL
    assert listing_call([LIST_DIR, READ_FILE]) == CALL
    assert listing_call([dict(LIST_DIR, roots=[])]) is None
    assert listing_call([dict(LIST_DIR, roots=["C:\\a", "D:\\b"])]) is None
    assert listing_call([READ_FILE]) is None


@pytest.mark.parametrize("size", [1, 6, 40, 1000])
def test_a_made_up_listing_becomes_the_tool_call(size):
    out, g = guarded(FAKE, size, tools=[LIST_DIR], language_code="de", hold=500)
    assert out == CALL and g.tripped == "listing" and g.replaced_by == "tool_call"
    assert "[FILE]" not in out


@pytest.mark.parametrize("size", [1, 6, 1000])
def test_without_a_clear_folder_a_note_asks_to_run_the_tool(size):
    out, g = guarded(FAKE, size, tools=[dict(LIST_DIR, roots=[])], language_code="de", hold=500)
    assert out == tool_not_run_message("de") and "Werkzeug" in out and "[FILE]" not in out


def test_a_listing_after_a_long_start_is_cut_and_the_tool_call_follows():
    start = "Gern helfe ich Ihnen. " * 30 + "\n"
    out, g = guarded(start + FAKE, 5, tools=[LIST_DIR], language_code="de", hold=0)
    assert out.startswith(start.strip()[:40]) and out.endswith(CALL)
    assert "[FILE]" not in out


def test_a_claim_of_a_tool_result_alone_gets_the_note():
    text = "Laut dem Ergebnis des Werkzeugaufrufs liegen im Ordner nur PDF-Dateien."
    out, g = guarded(text, 3, tools=[LIST_DIR], language_code="de", hold=500)
    assert g.tripped == "claim" and out == tool_not_run_message("de")


@pytest.mark.parametrize("text", [
    CALL,
    "Ich sehe im Ordner nach.\n\n" + CALL,
    "Ihre Rechnung über 120,00 EUR ist am 15.12.2026 fällig [Rechnung.txt].",
    "Soll ich die Dateien im Ordner auflisten? Dann rufe ich das Werkzeug list_directory auf.",
    "- [Rechnung.txt] 120,00 EUR\n- [Brief.pdf] 30,00 EUR",
])
def test_real_tool_calls_and_normal_answers_pass_unchanged(text):
    for size in (1, 7, 1000):
        out, g = guarded(text, size, tools=[LIST_DIR], language_code="de", hold=500)
        assert out == text and not g.tripped


def test_lines_of_a_real_result_in_the_chat_may_be_repeated():
    known = "Result of the tool list_directory:\n\n[FILE] a.pdf\n[FILE] notes.txt"
    text = "Im Ordner liegen:\n[FILE] a.pdf\n[FILE] notes.txt\nDas ist das Ergebnis des Werkzeugs."
    out, g = guarded(text, 4, tools=[LIST_DIR], known_results=known, language_code="de", hold=500)
    assert out == text and not g.tripped
    out, g = guarded(text + "\n[FILE] erfunden.pdf", 4, tools=[LIST_DIR], known_results=known, language_code="de", hold=500)
    assert g.tripped == "listing"


# ── the chat endpoint, with fake models ──────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def env(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    name = f"g54_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Robin", user_id=u.id)
        db.add(ws)
        db.commit()
        db.add(models.Document(workspace_id=ws.id, filename="04-harbourline-insurance-renewal.pdf",
                               filepath=str(tmp_path / "04.pdf"), file_type="pdf", status=models.DocStatus.INDEXED))
        db.commit()
        ws_id = ws.id
    finally:
        db.close()
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    patch_chat(monkeypatch, "_with_neighbours", lambda results, *a, **k: results)
    patch_chat(monkeypatch, "_mark_replaced", lambda results, *a, **k: results)
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: (
        [{"id": "c0", "content": PASSAGE,
          "metadata": {"source": "04-harbourline-insurance-renewal.pdf", "page": 0}, "score": 1.0}], []))
    monkeypatch.setattr(rag_service, "bridge_query", lambda *a, **k: None, raising=False)
    reply = {"text": RAW}
    prompts = []

    def model(model_name, messages, *a, stream=False, **k):
        prompts.append(messages[0]["content"])
        text = reply["text"]
        if stream:
            return iter([text[i:i + 7] for i in range(0, len(text), 7)])
        return {"message": {"content": text}}
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def ask(message, stream=False, tools=(), language="en", chat_id=None):
        r = client.post("/api/v1/chat/", headers=headers, json={
            "workspace_id": ws_id, "chat_id": chat_id, "message": message, "stream": stream, "model": "m",
            "language": language, "extra_tools": list(tools)})
        assert r.status_code == 200, r.text
        cid = int(r.headers["X-Chat-ID"]) if r.headers.get("X-Chat-ID") else r.json().get("chat_id")
        msgs = client.get(f"/api/v1/chat/session/{cid}", headers=headers).json()
        msgs = msgs.get("messages", msgs) if isinstance(msgs, dict) else msgs
        return (r.text if stream else r.json()["response"]), [m["content"] for m in msgs if m["role"] == "assistant"]
    return ask, reply, prompts


@pytest.mark.parametrize("stream", [False, True])
def test_ja_02_a_raw_passage_from_the_model_shows_the_japanese_note(env, stream):
    ask, reply, _ = env
    answer, saved = ask(JA_Q, stream=stream)
    assert "This year (2026)" not in answer and "[Document:" not in answer
    assert answer.strip() == no_answer_message("ja", SOURCE)
    assert saved[-1].strip() == answer.strip()


@pytest.mark.parametrize("stream", [False, True])
def test_ja_02_a_japanese_answer_is_unchanged(env, stream):
    ask, reply, _ = env
    reply["text"] = JA_ANSWER
    answer, _ = ask(JA_Q, stream=stream)
    assert answer.strip() == JA_ANSWER


@pytest.mark.parametrize("stream", [False, True])
def test_de_folder_question_a_made_up_listing_becomes_the_tool_call(env, stream):
    ask, reply, prompts = env
    reply["text"] = FAKE
    answer, saved = ask("Welche Dateien liegen im Ordner C:\\StarkLLM-test\\watch?", stream=stream, tools=[LIST_DIR],
                        language="de")
    assert answer.strip() == CALL
    assert saved[-1].strip() == CALL
    # the rule of the prompt
    assert "Never write a tool's result yourself" in prompts[-1]
    assert '"[FILE] ..."' in prompts[-1]


@pytest.mark.parametrize("stream", [False, True])
def test_de_folder_question_without_a_clear_folder_gets_the_note(env, stream):
    ask, reply, _ = env
    reply["text"] = FAKE
    two = [dict(LIST_DIR, roots=["C:\\StarkLLM-test\\watch", "D:\\Projekte"])]
    answer, _ = ask("Welche Dateien liegen im Ordner?", stream=stream, tools=two, language="de")
    assert answer.strip() == tool_not_run_message("de")
    assert "[FILE]" not in answer


def test_the_answer_to_a_real_tool_result_may_list_its_files(env):
    ask, reply, _ = env
    reply["text"] = CALL
    _, _ = ask("Welche Dateien liegen im Ordner?", tools=[LIST_DIR], language="de")
    # (the chat of that question; the result comes as the next message)
    from app.db import models
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        chat_id = db.query(models.Message).filter(models.Message.content == CALL).order_by(models.Message.id.desc()).first().chat_id
    finally:
        db.close()
    reply["text"] = "Im Ordner liegen:\n[FILE] a.pdf\n[FILE] notes.txt"
    answer, _ = ask("Ergebnis des Werkzeugs list_directory:\n\n[FILE] a.pdf\n[FILE] notes.txt", tools=[LIST_DIR],
                    language="de", chat_id=chat_id)
    assert answer == reply["text"]


def test_json_of_the_listing_call_is_what_the_card_reads():
    block = listing_call([LIST_DIR])
    call = json.loads(block[len("```tool_call\n"):-len("\n```")])
    assert call == {"name": "ext__c1ab2cd__list_directory", "arguments": {"path": "C:\\StarkLLM-test\\watch"}}


def test_portuguese_notes():
    from app.services.answer_guard import FAKE_CLAIM
    assert no_answer_message("pt").startswith("Desta vez não consegui")
    assert tool_not_run_message("pt") != tool_not_run_message("en") and "ferramenta" in tool_not_run_message("pt")
    assert FAKE_CLAIM.search("Com base no resultado da ferramenta, a pasta tem três arquivos.")


def test_russian_notes():
    from app.services.answer_guard import FAKE_CLAIM
    assert no_answer_message("ru").startswith("На этот раз не получилось")
    assert tool_not_run_message("ru") != tool_not_run_message("en") and "Инструмент" in tool_not_run_message("ru")
    assert FAKE_CLAIM.search("Судя по результату инструмента, в папке три файла.")


def test_indonesian_notes():
    from app.services.answer_guard import FAKE_CLAIM
    assert no_answer_message("id").startswith("Kali ini saya tidak dapat menulis jawaban")
    assert tool_not_run_message("id") != tool_not_run_message("en") and "Alat belum" in tool_not_run_message("id")
    assert FAKE_CLAIM.search("Berdasarkan hasil alat, ada tiga file di folder itu.") and FAKE_CLAIM.search("Hasil pemanggilan tool:")
    assert not FAKE_CLAIM.search("Hasil alat ukur itu tertulis di surat.") and not FAKE_CLAIM.search("Hasil rapat ada di file ini.")


def test_hindi_notes():
    from app.services.answer_guard import FAKE_CLAIM
    assert no_answer_message("hi").startswith("इस बार ठीक जवाब नहीं लिखा जा सका")
    assert tool_not_run_message("hi") != tool_not_run_message("en") and "टूल" in tool_not_run_message("hi")
    assert FAKE_CLAIM.search("टूल के नतीजे के अनुसार फ़ोल्डर में तीन फ़ाइलें हैं।")
