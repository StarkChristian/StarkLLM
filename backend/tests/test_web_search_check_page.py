"""A search service that shows a page asking for a human (2.8.3, the owner's Mac on 19 December): the search library says
"No results found" for it, and StarkLLM said that the services gave no answer. The page is recognised, nothing is worked
around, the service is left alone for a while and the user reads the true reason. The pages here are small samples."""
import logging
import os
import sys
import uuid

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services import replaced_notice, web_failed_notice  # noqa: E402
from app.services.chat_pipeline import web_search  # noqa: E402
from app.services.chat_pipeline.web_search import BLOCKED, NOTHING, UNREACHABLE  # noqa: E402
from chat_code import patch_chat

DUCK = '<html><body><div class="anomaly-modal__title">Unfortunately, bots use DuckDuckGo too.</div></body></html>'
START = "<html><head><title>Verifying your request...</title></head><body><p>Loading...</p></body></html>"
MOJEEK = "<html><head><title>Captcha</title></head><body>JavaScript is required</body></html>"
EMPTY = "<html><head><title>captcha at Search</title></head><body><p>Nothing matches.</p></body></html>"
CHECKS = {"duckduckgo": (202, DUCK), "startpage": (200, START), "mojeek": (200, MOJEEK)}
QUESTION = "What is the capital of France?"
LANGUAGES = {"en", "de", "es", "fr", "it", "pt", "ru", "hi", "id", "tr", "zh", "ja", "ar", "fa"}


@pytest.fixture(autouse=True)
def no_pause():
    web_search._paused.clear()
    yield
    web_search._paused.clear()


def test_the_page_of_each_service_is_recognised():
    for backend, host in web_search.WEB_SEARCH_ENGINES:
        assert web_search.why_nothing(host, [CHECKS[backend]], Exception("No results found.")) == BLOCKED


def test_an_empty_search_and_a_lost_connection_are_something_else():
    nothing = Exception("No results found.")
    for _, host in web_search.WEB_SEARCH_ENGINES:
        assert web_search.why_nothing(host, [(200, EMPTY)], nothing) == NOTHING  # the word alone is no check
        assert web_search.why_nothing(host, [], nothing) == NOTHING
        assert web_search.why_nothing(host, [], OSError("connection refused")) == UNREACHABLE
        assert web_search.why_nothing(host, [(503, "busy")], nothing) == UNREACHABLE


def test_what_the_user_is_told_about_all_services_together():
    assert web_search.overall([BLOCKED, UNREACHABLE, BLOCKED]) == BLOCKED
    assert web_search.overall([UNREACHABLE]) == UNREACHABLE
    assert web_search.overall([BLOCKED, NOTHING]) is False  # one service really searched
    assert web_search.overall([NOTHING, NOTHING, NOTHING]) == NOTHING  # all answered, none had a result


def test_the_pages_are_seen_through_the_real_library(monkeypatch):
    """Without a connection: the library's client answers with the sample pages."""
    ddgs = pytest.importorskip("ddgs")
    from ddgs.http_client import HttpClient
    shown = {}

    class Answer:
        def __init__(self, status, text):
            self.status_code, self.text, self.content = status, text, text.encode()

    monkeypatch.setattr(HttpClient, "request", lambda self, *a, **k: Answer(*shown["page"]))
    for backend, host in web_search.WEB_SEARCH_ENGINES:
        shown["page"] = CHECKS[backend]
        with ddgs.DDGS() as library:
            pages = web_search.watch(library, backend)
            with pytest.raises(Exception) as error:
                library.text("x", max_results=5, backend=backend, region="de-de")
        assert pages and web_search.why_nothing(host, pages, error.value) == BLOCKED, backend


def test_the_library_still_has_what_watch_uses():
    """watch() reads a private method of ddgs. Without it the search works on, but every check page is "no_results" again,
    and nobody would notice: so this test never skips. When it fails after an update of ddgs, adapt watch()."""
    from ddgs import DDGS
    assert callable(getattr(DDGS, "_get_engines", None)), "ddgs has no _get_engines any more: adapt web_search.watch()"
    with DDGS() as library:
        for backend, _ in web_search.WEB_SEARCH_ENGINES:
            engines = library._get_engines("text", backend)
            assert [e.name for e in engines] == [backend]
            assert callable(engines[0].http_client.request)
            assert library._get_engines("text", backend)[0] is engines[0], "text() would use another engine than watch()"


def test_a_service_that_asks_for_a_human_is_left_alone_for_a_quarter_of_an_hour(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(web_search.time, "monotonic", lambda: now[0])
    assert not web_search.is_paused("mojeek.com")
    web_search.note_failure("mojeek.com", "de-de", [(200, MOJEEK)], Exception("No results found."))
    web_search.note_failure("startpage.com", "de-de", [(200, EMPTY)], Exception("No results found."))
    web_search.note_failure("duckduckgo.com", "de-de", [(429, "")], Exception("No results found."))
    assert web_search.is_paused("mojeek.com") and web_search.is_paused("duckduckgo.com")
    assert not web_search.is_paused("startpage.com")
    now[0] += 15 * 60 + 1
    assert not web_search.is_paused("mojeek.com")


def test_the_log_names_status_and_reason_and_never_the_question(caplog):
    with caplog.at_level(logging.WARNING, logger="app.api.chat"):
        web_search.note_failure("mojeek.com", "de-de", [(200, MOJEEK)], Exception("No results found."))
        web_search.note_failure("mojeek.com", "de-de", [], OSError("GET https://www.mojeek.com/search?q=my+secret"))
    assert "blocked_by_check, HTTP 200" in caplog.text and "unreachable, OSError" in caplog.text
    assert "secret" not in caplog.text


def test_the_notice_has_ten_languages_and_is_taken_out_of_earlier_answers():
    assert set(web_failed_notice.TEXTS) == LANGUAGES
    for code in LANGUAGES:
        for reason in (BLOCKED, UNREACHABLE, NOTHING):
            assert replaced_notice.strip(web_failed_notice.notice(reason, code) + "Answer.") == "Answer."
    assert web_failed_notice.text(BLOCKED, "xx") == web_failed_notice.text(BLOCKED, "en")
    assert web_failed_notice.text(NOTHING, "pt-BR").startswith("A pesquisa na web não encontrou nada")
    assert web_failed_notice.text(NOTHING, "ru-RU").startswith("Поиск в интернете ничего не нашел")
    assert web_failed_notice.text(NOTHING, "hi-IN").startswith("वेब खोज को इस सवाल पर कुछ नहीं मिला")


@pytest.fixture
def env(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.core import netguard
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    monkeypatch.setattr(netguard, "DATA_DIR", str(tmp_path))
    monkeypatch.delenv("STARKLLM_OFFLINE", raising=False)
    netguard.reset_for_tests()
    name = f"check_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        user = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(user)
        db.commit()
        ws = models.Workspace(name="Check page", user_id=user.id)
        db.add(ws)
        db.commit()
        ws_id = ws.id
    finally:
        db.close()
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    state = {"asked": [], "prompts": [], "pages": CHECKS, "workspace": ws_id}

    class Library:
        """The search library with the sample page of the service."""
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def text(self, query, backend, region, **k):
            state["asked"].append((backend, region))
            raise RuntimeError("No results found.")

    patch_chat(monkeypatch, "DDGS", Library)
    monkeypatch.setattr(web_search, "watch", lambda library, backend: [state["pages"][backend]])
    patch_chat(monkeypatch, "wikipedia_search", lambda *a, **k: [])

    def model(model_name, messages, stream=False, options=None, *a, **k):
        state["prompts"].append("\n".join(m["content"] for m in messages))
        return iter(["Paris."]) if stream else {"message": {"content": "Paris."}}

    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def ask(message, web=True, stream=False, **more):
        r = client.post("/api/v1/chat/", headers=headers, json={"workspace_id": ws_id, "message": message, "stream": stream,
                                                                "model": "m", "use_web_search": web, **more})
        assert r.status_code == 200, r.text
        return r.text if stream else r.json()["response"]
    yield ask, state
    netguard.reset_for_tests()


@pytest.mark.parametrize("stream", [False, True])
def test_the_answer_says_that_the_services_asked_for_a_human(env, stream):
    ask, state = env
    assert ask(QUESTION, stream=stream) == web_failed_notice.notice(BLOCKED, "en") + "Paris."
    assert [b for b, _ in state["asked"]] == ["duckduckgo", "startpage", "mojeek"], "each once, not for every region"
    ask(QUESTION, stream=stream)
    assert len(state["asked"]) == 3, "no service is asked again after such a page"


def test_current_information_names_the_reason_too(env):
    ask, state = env
    assert ask("Wie wird das Wetter morgen?") == web_failed_notice.text(BLOCKED, "de")
    assert state["prompts"] == []


def test_a_search_that_found_nothing_is_not_called_a_failure(env):
    ask, state = env
    state["pages"] = {b: (200, EMPTY) for b in CHECKS}
    # the line says what happened, in honest words: nothing was found, so nothing was looked up (not "blocked")
    assert ask(QUESTION) == web_failed_notice.notice(NOTHING, "en") + "Paris."
    assert "blocked" not in web_failed_notice.text(NOTHING, "en") and "did not work" not in web_failed_notice.text(NOTHING, "en")
    prompt = state["prompts"][-1]
    assert "found nothing useful" in prompt and "did not work" not in prompt
    assert "may be out of date" in prompt and "do not repeat it" in prompt  # the model says so once, the app says the rest


def test_the_model_is_told_to_say_that_its_knowledge_may_be_dated_only_after_an_empty_search():
    for documents in (False, True):
        assert ("may be out of date" in web_failed_notice.section(NOTHING, documents)) is (not documents)
    assert "may be out of date" in web_failed_notice.reminder(NOTHING, False)
    for reason in (False, BLOCKED, UNREACHABLE):  # every other case reads as before
        assert "may be out of date" not in web_failed_notice.section(reason, False)
        assert "may be out of date" not in web_failed_notice.reminder(reason, False)
    assert not web_failed_notice.broken(False) and not web_failed_notice.broken(NOTHING) and web_failed_notice.broken(BLOCKED)


def test_without_documents_and_results_the_prompt_stays_short(env):
    """The owner's question took 2,700 tokens: the rules for answers from documents, in a chat without any."""
    ask, state = env
    ask(QUESTION, web=False)
    ask(QUESTION)
    plain, web = state["prompts"]
    assert "STRICT DOCUMENT RAG MODE" not in web and "GENERAL CONVERSATION MODE" in web
    assert len(web) < len(plain) + 2500, (len(plain), len(web))


def test_a_question_about_documents_keeps_their_rules(env):
    ask, state = env
    ask("Please summarize the uploaded pdf")
    assert "STRICT DOCUMENT RAG MODE" in state["prompts"][-1]


def test_with_documents_a_failed_search_does_not_speak_of_them_unasked(env):
    """A search without results told a user with documents that "no documents contain it"; the question was not about them."""
    from app.db import models
    from app.db.session import SessionLocal
    ask, state = env
    db = SessionLocal()
    try:
        db.add(models.Document(workspace_id=state["workspace"], filename="electricity.pdf", filepath="electricity.pdf", file_type="pdf"))
        db.commit()
    finally:
        db.close()
    ask("Who founded the Example Museum in Sampletown?")
    ask("What does the uploaded pdf say about the price?")
    general, about_documents = state["prompts"]
    assert "DOCUMENT-AWARE MODE" in general and "STRICT DOCUMENT RAG MODE" not in general
    assert "do not mention documents" in general and "do not answer the question either" not in general
    assert "STRICT DOCUMENT RAG MODE" in about_documents and "do not answer the question either" in about_documents


CAPITAL = "\u067e\u0627\u06cc\u062a\u062e\u062a \u0627\u0633\u062a\u0631\u0627\u0644\u06cc\u0627 \u06a9\u062c\u0627\u0633\u062a\u061f"       # "What is the capital of Australia?" in Persian


def _with_document(workspace):
    from app.db import models
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        db.add(models.Document(workspace_id=workspace, filename="electricity.pdf", filepath="electricity.pdf", file_type="pdf"))
        db.commit()
    finally:
        db.close()


@pytest.mark.parametrize("documents", [False, True])
@pytest.mark.parametrize("pages", ["asks for a human", "found nothing"])
def test_an_easy_question_is_asked_as_without_a_search(env, documents, pages):
    """qwen3:8b knew the capital of Australia without web search and not with an empty one: the prompt then spoke of missing
    information. Everything of the prompt without a search is still there, in the same order; what is added sends the model to
    its own knowledge and names nothing as missing."""
    ask, state = env
    if documents:
        _with_document(state["workspace"])
    if pages == "found nothing":
        state["pages"] = {b: (200, EMPTY) for b in CHECKS}
    ask(CAPITAL, web=False)
    ask(CAPITAL)
    plain, web = (p.splitlines() for p in state["prompts"])
    import difflib
    parts = difflib.SequenceMatcher(None, plain, web, False).get_opcodes()
    gone = [line for tag, i, j, _, _ in parts if tag in ("delete", "replace") for line in plain[i:j] if line.strip()]
    added = "\n".join(line for tag, _, _, i, j in parts if tag in ("insert", "replace") for line in web[i:j])
    assert all(line.strip("()") in added for line in gone), gone                 # only the line behind the question grew
    assert "Answer the question as you would without a web search, from general knowledge." in added
    for words in ("not in the documents", "Say so briefly", "could not find", "do not answer the question", "do not invent an answer"):
        assert words.lower() not in added.lower(), words
    assert added.count("did not work") + added.count("found nothing useful") == 1, "the failed search is named once"
    assert len(added) < 1300, len(added)


def test_a_persian_question_is_asked_worldwide(env):
    ask, state = env
    state["pages"] = {b: (200, EMPTY) for b in CHECKS}
    ask(CAPITAL)
    assert {region for _, region in state["asked"]} == {"wt-wt"}


@pytest.mark.parametrize("question", ["Who made you?", "Which languages do you speak?", "What time is it in Tokyo?",
                                      "Kannst du mit mir auf Persisch schreiben?", "mitooni ba man farsi chat koni?"])
def test_a_question_the_app_answers_itself_is_not_sent_to_a_service(env, question):
    ask, state = env
    answer = ask(question)
    assert state["asked"] == [] and not answer.startswith("**"), answer
    assert "web search for this" not in state["prompts"][-1] and "web search gave" not in state["prompts"][-1], "no word about a search that was not made"


def test_a_short_follow_up_about_the_time_is_not_sent_to_a_service_either(env):
    from app.db import models
    from app.db.session import SessionLocal
    ask, state = env
    ask("What time is it in Tehran?")
    db = SessionLocal()
    try:
        chat = db.query(models.Chat).filter(models.Chat.workspace_id == state["workspace"]).one().id
    finally:
        db.close()
    ask("And in Tokyo?", chat_id=chat)
    assert state["asked"] == []


def test_the_rule_about_copied_text_stands_once(env, monkeypatch):
    from app.api import chat as chat_module
    from app.services import untrusted
    ask, state = env
    result = {"title": "Example Museum", "href": "https://museum.example", "body": "The Example Museum in Sampletown was founded by Ada Example."}
    monkeypatch.setattr(chat_module.DDGS, "text", lambda self, *a, **k: [result])
    ask("Who founded the Example Museum in Sampletown?")
    assert "museum.example" in state["prompts"][-1] and state["prompts"][-1].count(untrusted.UNTRUSTED_RULE) == 1
