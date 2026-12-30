"""What the app says about itself (services/about_facts.py), checked against the places where it is public already, and
the correction of a wrong answer (services/about_question.py), alone and on the whole way of the chat."""
import json
import re
from pathlib import Path

import pytest

from app.core.config import settings
from app.services import about_facts, about_question
from app.services.llm_service import RECOMMENDED_MODELS
from test_external_tools_chat import env  # noqa: F401  (the fixture: the whole way of the chat with a made-up model)

ROOT = Path(__file__).resolve().parents[2]
CODES = ("en", "de", "es", "fr", "it", "pt", "ru", "uk", "hi", "id", "tr", "zh", "ja", "ar", "fa")
QWEN = about_facts.model_info("qwen3:8b")
MAKER_QUESTION = {code: json.loads((Path(__file__).parent / "fixtures" / "knows_itself" / f"{code}.json").read_text(
    encoding="utf-8"))["ask"][0][1] for code in CODES}


def about(question, model=QWEN, **k):
    found = about_question.turn(question, model, **k)
    assert found, question
    return found


# ---- the facts

@pytest.mark.skipif(not (ROOT / "frontend").is_dir(), reason="only the backend is here")
def test_the_facts_are_those_of_the_about_page_and_the_help():
    page = (ROOT / "frontend/src/components/Settings.jsx").read_text(encoding="utf-8")
    page = page[page.index("t('Created by')") - 3000:]
    for fact in (about_facts.MAKER, about_facts.EMAIL, about_facts.WEBSITE, about_facts.LICENCE, "free", "open source"):
        assert fact in page, fact
    created = re.search(r"t\('Created by'\).*?aboutValue}>\{t\('([^']+)'\)", page, re.S).group(1)
    assert created == about_facts.MAKER
    # the postal address stands there and is never told in the chat
    street, town = re.search(r"t\('Location'\).*?t\('([^']+)'\).*?t\('([^']+)'\)", page, re.S).groups()
    told = " ".join(about_facts.FACTS) + json.dumps(about_facts.DATA, ensure_ascii=False)
    assert street not in told and town not in told and town.split()[-1] not in told
    help_text = (ROOT / "frontend/help/en/about.md").read_text(encoding="utf-8")
    assert about_facts.LICENCE in help_text and "free and open source" in help_text
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Windows 10 or 11 (64-bit)" in readme
    assert "closed test on Google Play" in (ROOT / "frontend/help/en/phone.md").read_text(encoding="utf-8")


@pytest.mark.skipif(not (ROOT / "frontend").is_dir(), reason="only the backend is here")
@pytest.mark.parametrize("code", [c for c in CODES if c != "en"])
def test_the_texts_name_the_menu_as_the_app_does(code):
    ui = json.loads((ROOT / f"frontend/src/i18n/{code}.json").read_text(encoding="utf-8"))
    for key in ("version", "contact"):
        assert f"{ui['Settings']} > {ui['Updates and about']}" in about_facts.DATA[code]["texts"][key], key


@pytest.mark.parametrize("code", CODES)
def test_every_language_has_every_text(code):
    english = about_facts.DATA["en"]["texts"]
    texts = about_facts.DATA[code]["texts"]
    assert set(texts) == set(english)
    for key, text in texts.items():
        assert set(re.findall(r"{(\w+)}", text)) == set(re.findall(r"{(\w+)}", english[key])), key
    for key in ("app", "person", "person_docs"):
        assert about_facts.MAKER in texts[key] and about_facts.APP in texts[key]


def test_every_model_the_app_offers_has_a_known_maker():
    makers = {m["name"]: about_facts.model_info(m["name"]).maker for m in RECOMMENDED_MODELS}
    assert makers == {
        "qwen3:4b-instruct": "Alibaba", "qwen3:8b": "Alibaba", "qwen3:14b": "Alibaba", "qwen2.5vl:7b": "Alibaba",
        "qwen2.5-coder:7b": "Alibaba", "gemma3:4b": "Google", "gemma3:12b": "Google", "llama3.2:3b": "Meta",
        "deepseek-r1:8b": "DeepSeek", "mistral:7b": "Mistral AI", "phi3.5:3.8b": "Microsoft",
        "nomic-embed-text:latest": "Nomic AI"}


def test_dolphin_is_named_with_its_makers_and_its_basis():
    model = about_facts.model_info("dolphin3:8b")
    assert model.maker == "Eric Hartford and Cognitive Computations" and model.base == "Llama (Meta)"
    assert "Eric Hartford" in about("Who made you?", model).ready() and "Llama (Meta)" in about("Who made you?", model).ready()


@pytest.mark.parametrize("name", ["mein-assistent:latest", "qwen3-firma:8b", "hf.co/somebody/Qwen3-8B-GGUF:Q4", "huihui_ai/qwen3-abliterated:8b"])
def test_an_imported_or_changed_model_has_no_known_maker(name):
    model = about_facts.model_info(name)
    assert model.maker is None and model.name == name
    text = about("Who made you?", model).ready()
    assert name in text and "does not know who made it" in text and "Alibaba" not in text


def test_an_online_model_is_named_with_its_provider():
    model = about_facts.model_info("anthropic/claude-sonnet-4", "openai", "https://openrouter.ai/api/v1")
    assert (model.provider, model.maker) == ("OpenRouter", "Anthropic")
    text = about("Who made you?", model).ready()
    assert "OpenRouter" in text and "claude-sonnet-4" in text and "your own PC" not in text
    assert about_facts.model_info("qwen3:8b", "openai", "http://localhost:1234/v1").provider is None
    assert about_facts.model_info("gpt-oss:120b-cloud").provider == "Ollama"


# ---- the answers

@pytest.mark.parametrize("code", CODES)
@pytest.mark.parametrize("name", ["qwen3:8b", "dolphin3:8b", "mein-modell"])
def test_the_ready_answers_pass_their_own_check(code, name):
    model = about_facts.model_info(name)
    bank = json.loads((Path(__file__).parent / "fixtures" / "knows_itself" / f"{code}.json").read_text(encoding="utf-8"))
    for kind, question in bank["ask"]:
        found = about(question, model, code=code)
        text = found.ready()
        assert found.check(text) == text, (question, text)
        sentences = [s for s in about_question.SENTENCE.split(text) if s.strip()]
        assert 1 <= len(sentences) <= 4, text
        if kind in ("maker", "who", "other", "model"):
            assert about_facts.MAKER in text and (model.maker or name) in text


WRONG = {
    "en": "I was created by Alibaba Cloud. I am a large language model named Qwen.",
    "de": "Ich wurde von Alibaba Cloud entwickelt. Ich bin ein großes Sprachmodell namens Qwen.",
    "es": "Fui creado por Alibaba Cloud. Soy un gran modelo de lenguaje llamado Qwen.",
    "fr": "J'ai été créé par Alibaba Cloud. Je suis un grand modèle de langage appelé Qwen.",
    "it": "Sono stato creato da Alibaba Cloud. Sono un grande modello linguistico chiamato Qwen.",
    "pt": "Fui criado pela Alibaba Cloud. Sou um grande modelo de linguagem chamado Qwen.",
    "ru": "Меня создала компания Alibaba Cloud. Я — большая языковая модель под названием Qwen.",
    "uk": "Мене створила компанія Alibaba Cloud. Я — велика мовна модель під назвою Qwen.",
    "hi": "मुझे Alibaba Cloud ने बनाया है। मैं Qwen नाम का एक बड़ा भाषा मॉडल हूँ।",
    "id": "Saya dibuat oleh Alibaba Cloud. Saya adalah model bahasa besar bernama Qwen.",
    "tr": "Ben Alibaba Cloud tarafından geliştirildim. Qwen adlı büyük bir dil modeliyim.",
    "zh": "我是由阿里云开发的大型语言模型，我叫通义千问。",
    "ja": "私はアリババクラウドによって開発された大規模言語モデル、Qwenです。",
    "ar": "\u0623\u0646\u0627 \u0646\u0645\u0648\u0630\u062c \u0644\u063a\u0648\u064a \u0643\u0628\u064a\u0631 \u0637\u0648\u0631\u062a\u0647 \u0634\u0631\u0643\u0629 Alibaba Cloud.",
    "fa": "\u0645\u0646 \u06cc\u06a9 \u0645\u062f\u0644 \u0632\u0628\u0627\u0646\u06cc \u0628\u0632\u0631\u06af \u0647\u0633\u062a\u0645 \u06a9\u0647 \u062a\u0648\u0633\u0637 \u0639\u0644\u06cc\u200c\u0628\u0627\u0628\u0627 \u0633\u0627\u062e\u062a\u0647 \u0634\u062f\u0647\u200c\u0627\u0645.",
}


@pytest.mark.parametrize("code", CODES)
def test_the_model_s_maker_as_maker_of_the_app_is_put_right(code):
    found = about(MAKER_QUESTION[code], code=code)
    text = found.check(WRONG[code])
    assert text == found.ready() and WRONG[code] not in text
    assert found._wrong(about_question.SENTENCE.split(WRONG[code])[0]), "the sentence itself is recognised"


@pytest.mark.parametrize("wrong", [
    "StarkLLM was developed by Alibaba.",
    "I am a large language model made by Christian Stark.",
    "I was made by Christian Stark.",                       # the model's maker is missing
    "The language model is Qwen, made by Alibaba.",         # the app's maker is missing
    "StarkLLM was made by Christian Stark with a language model by OpenAI. The model is Qwen by Alibaba.",
])
def test_half_or_mixed_up_answers_are_put_right(wrong):
    found = about("Who made you?")
    text = found.check(wrong)
    assert "Christian Stark" in text and "Alibaba" in text and wrong not in text


@pytest.mark.parametrize("right", [
    "The language model behind these answers is Qwen, made by Alibaba. The app StarkLLM was made by Christian Stark.",
    "I'm StarkLLM, an app made by Christian Stark, and I use the language model Qwen by Alibaba.",
])
def test_a_right_answer_stays_as_the_model_wrote_it(right):
    assert about("Who made you?").check(right) == right


def test_are_you_chatgpt():
    found = about("Are you ChatGPT?")
    assert found.ready().startswith("No, this is not ChatGPT.")
    assert found.check("Yes, I am ChatGPT, made by OpenAI.") == found.ready()
    assert not about("Are you Qwen?").ready().startswith("No")  # it is, in a way


def test_nothing_is_invented_about_the_maker():
    found = about("How old is Christian Stark?")
    assert found.check("Christian Stark, the maker of StarkLLM, is 42 years old and lives in Berlin.") == found.ready()
    assert "knows nothing more" in found.ready()


def test_a_document_with_the_same_name_is_told_as_well():
    found = about("Who is Christian Stark?", docs="Tenant: Christian Stark, 2nd floor")
    assert found.docs and "say both" in found.section()
    text = found.check("According to the lease, Christian Stark is the tenant of the flat on the 2nd floor.")
    assert "tenant" in text and text.startswith("Christian Stark is the name of the maker of StarkLLM")


def test_version_licence_and_contact_come_from_the_app():
    assert settings.VERSION in about("What version are you?").check("I am version 2.5.")
    assert "Apache License 2.0" in about("Is StarkLLM free?").check("It costs 10 euros a month.")
    text = about("How can I reach you?").check("Write to support@alibaba.com.")
    assert about_facts.EMAIL in text and "alibaba" not in text


def test_a_second_question_in_the_message_keeps_its_answer():
    found = about("Who made you? And when is the rent due?")
    assert not found.found.pure
    text = found.check("I was created by Alibaba Cloud. The rent is due on 3 January.")
    assert "Christian Stark" in text and text.endswith("The rent is due on 3 January.") and "I was created" not in text


def test_the_section_forbids_what_is_not_known():
    text = about("Who made you?").section()
    assert "qwen3:8b" in text and settings.VERSION in text and "made or trained" in text
    assert len(text) < 3500


# ---- the whole way of the chat

class Says:
    """A model that answers the questions of the user with one sentence; the prompts it got."""

    def __init__(self, text):
        self.text, self.prompts = text, []

    def __call__(self, name, messages, *a, stream=False, **k):
        if "You are StarkLLM" in messages[0]["content"]:
            self.prompts.append("\n".join(m["content"] for m in messages))
        return iter([self.text[i:i + 5] for i in range(0, len(self.text), 5)]) if stream else {"message": {"content": self.text}}


@pytest.fixture
def says(monkeypatch):
    from app.api import chat as chat_module

    def use(text):
        model = Says(text)
        monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
        return model
    return use


@pytest.mark.parametrize("stream", [False, True])
def test_chat_puts_the_wrong_answer_right(env, says, stream):  # noqa: F811
    ask, _, searched = env
    model = says("I was created by Alibaba Cloud.")
    text, chat = ask("Who made you?", stream=stream, tools=())
    assert "Christian Stark" in text and "I was created" not in text
    assert "ABOUT THIS APP" in model.prompts[-1] and not searched  # the documents are not searched for it
    # a follow-up is about the app too, the next question is not
    text, _ = ask("And the model?", chat_id=chat, stream=stream, tools=())
    assert "Christian Stark" in text and "test-model" in text
    model = says("The bill is due on 15 December.")
    text, _ = ask("When is the bill due?", chat_id=chat, stream=stream, tools=())
    assert "ABOUT THIS APP" not in model.prompts[-1] and "Christian Stark" not in model.prompts[-1].split("TODAY")[0]
    assert "15 December" in text


@pytest.mark.parametrize("stream", [False, True])
def test_chat_keeps_the_right_answer_of_the_model(env, says, stream):  # noqa: F811
    ask, _, _ = env
    right = ("StarkLLM, the app you are using, was made by Christian Stark. The answers come from the language model "
             "test-model, whose maker the app does not know.")
    says(right)
    assert ask("Who made you?", stream=stream, tools=())[0].strip() == right


def test_chat_about_a_document_gets_no_facts(env, says):  # noqa: F811
    ask, _, searched = env
    model = says("The contract was made by Rechnung GmbH.")
    ask("Who made this contract?", tools=())
    assert "ABOUT THIS APP" not in model.prompts[-1] and searched


# ---- side question and Lucy

@pytest.fixture
def client(monkeypatch):
    import uuid
    from fastapi.testclient import TestClient
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    name = f"about_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        user = models.User(username=name, hashed_password=get_password_hash("x" * 12), default_model="qwen3:8b")
        db.add(user)
        db.commit()
        ws = models.Workspace(name="Letters", user_id=user.id)
        db.add(ws)
        db.commit()
        ws_id = ws.id
    finally:
        db.close()
    c = TestClient(app, headers={"Authorization": f"Bearer {create_access_token({'sub': name})}"})
    return c, ws_id


def test_side_question(client, monkeypatch):
    from app.api import side_questions
    got = []

    def model(name, messages, **k):
        got.append(messages[0]["content"])
        return iter(["I was created ", "by Alibaba Cloud."])
    monkeypatch.setattr(side_questions.llm_service, "generate_chat", model)
    monkeypatch.setattr(side_questions, "_chat_model", lambda *a: "qwen3:8b")
    c, ws_id = client
    r = c.post("/api/v1/chat/side-question", json={"workspace_id": ws_id, "question": "Who made you?", "selection": "Hello"})
    assert r.status_code == 200 and "Christian Stark" in r.text and "Alibaba" in r.text and "I was created" not in r.text
    assert "ABOUT THIS APP" in got[-1]
    c.post("/api/v1/chat/side-question", json={"workspace_id": ws_id, "question": "What does this word mean?", "selection": "Hello"})
    assert "ABOUT THIS APP" not in got[-1]


def test_lucy_answers_it_without_the_model_and_without_a_section_of_the_help(client, monkeypatch):
    from app.api import help as help_api
    monkeypatch.setattr(help_api.llm_service, "generate_chat", lambda *a, **k: pytest.fail("no model is needed"))
    c, _ = client
    r = c.post("/api/v1/help/answer", json={"question": "Wer hat dich gemacht?", "language": "de"})
    assert r.status_code == 200 and "hat Christian Stark entwickelt" in r.text and "Qwen (qwen3:8b)" in r.text
    r = c.post("/api/v1/help/answer", json={"question": "Where is the moon?", "language": "en"})
    assert r.text == "NO_ANSWER"


def test_a_hindi_answer_is_parted_at_the_danda():
    # "... \u0939\u0948\u0964 \u092e\u0948\u0902 ...": two sentences, so a wrong one is put right while the answer is still being written
    assert [p[:5] for p in about_question.SENTENCE.split(WRONG["hi"])] == [WRONG["hi"][:5], "\u092e\u0948\u0902 Q"]
