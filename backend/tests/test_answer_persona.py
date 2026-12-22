"""Settings > Answers: the answer language and "call me" (services/answer_persona.py, owner 20 Dec 2026).

"Always answer me in Persian" was a free text and lost against the prompt's later line "the user's message is in
English, write your whole answer in English". Now it is a setting the LANGUAGE rule and the language check use; a name
to be called by is one rule plus one reminder line at the end of the system prompt."""
import asyncio
import os
import sqlite3
from datetime import date
from types import SimpleNamespace as NS

import pytest

os.environ.setdefault("SECRET_KEY", "tests-" + "0" * 58)

from app.services import answer_persona as ap  # noqa: E402
from app.services import language_guard  # noqa: E402


def _user(**kw):
    return NS(**{"profile_context": None, "custom_instructions": None, "answer_language": None, "call_me": None, **kw})


class _Ct:
    """The turn as _fit_prompt reads it: what a test does not set is empty."""
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return ""


def _prompt(user, message="What does my landlord want from me?", ui="en"):
    from app.api import chat
    ct = _Ct(req=NS(message=message, language=ui, workspace_id=1, use_web_search=False, extra_tools=None, opens_pages=False, page=None),
             ws=NS(system_prompt=""), warnings=[], tool_result_turn=False, _chat_lang=None, current_user=user,
             _today=date(2026, 12, 20), scam=False, _tool_question="")
    ct.custom_instructions_section = ap.section(user)
    asyncio.run(chat._fit_prompt(ct))
    return ct


# ---- the prompt
def test_a_fixed_language_replaces_the_line_about_the_message_language():
    ct = _prompt(_user(answer_language="fa"))
    assert "The user's message is in English" not in ct.system_prompt
    assert "The user chose Persian as the language of every answer" in ct.system_prompt
    assert "Quotations from a document stay in the document's own language" in ct.system_prompt
    assert ct._lang == "Persian" and ct._fixed_lang == "Persian"


def test_the_default_is_the_language_of_the_question_as_before():
    ct = _prompt(_user())
    assert "LANGUAGE: The user's message is in English. Write your whole answer in English" in ct.system_prompt
    assert "REMINDER:" not in ct.system_prompt and "USER CUSTOM INSTRUCTIONS" not in ct.system_prompt
    assert ct._fixed_lang is None


def test_the_reminder_line_ends_the_system_prompt():
    ct = _prompt(_user(answer_language="fa", call_me="Hossein Agha"))
    last = ct.system_prompt.strip().splitlines()[-1]
    assert last == 'REMINDER: Write every answer in Persian, as the user chose. Call the user "Hossein Agha" when you greet them or speak to them directly.'
    assert 'the user wants to be called "Hossein Agha"' in ct.system_prompt
    only_name = _prompt(_user(call_me="Hossein Agha")).system_prompt.strip().splitlines()[-1]
    assert only_name == 'REMINDER: Call the user "Hossein Agha" when you greet them or speak to them directly.'


def test_a_language_named_in_the_message_still_comes_first():
    ct = _prompt(_user(answer_language="fa"), message="Write the letter to my landlord in German, please.")
    assert "The user asks for German" in ct.system_prompt and "chose Persian" not in ct.system_prompt
    assert "Write every answer in Persian" not in ct.system_prompt


def test_the_polite_form_stays_with_a_name():
    ct = _prompt(_user(answer_language="de", call_me="Herr Hossein"), message="What does this letter mean?")
    assert "Address the user politely (Sie)" in ct.system_prompt
    assert "Keep the polite form of the language (Sie, vous, usted, Lei, siz)" in ct.system_prompt
    assert "never put this name in its salutation" in ct.system_prompt


def test_the_language_check_uses_the_fixed_language():
    def check(fixed):
        ct = NS(messages=[{"role": "user", "content": "What is due?"}], _tool_question="", req=NS(message="What is due?"),
                _lang="Persian" if fixed else "English", _wished=[], ws=NS(system_prompt=""), _passages="", active_tools=[],
                custom_instructions_section="I get letters in German.", memory_context="", _fixed_lang=fixed)
        return language_guard.for_turn(ct).language
    assert check("Persian") == "Persian"
    assert check(None) is None          # as before: the user's text names another language, so nothing is checked


# ---- free texts of users from before the setting
STANDING = [
    ("Always answer me in Persian.", "fa"), ("From now on please reply in German", "de"),
    ("Antworte mir immer auf Persisch.", "fa"), ("Bitte immer auf Persisch antworten.", "fa"),
    ("Réponds-moi toujours en persan.", "fa"), ("Désormais, réponds en allemand", "de"),
    ("Respóndeme siempre en persa.", "fa"), ("Contesta siempre en español", "es"),
    ("Rispondimi sempre in persiano.", "fa"), ("D'ora in poi rispondi in tedesco", "de"),
    ("Responda sempre em persa.", "fa"), ("A partir de agora, me responda em inglês, por favor.", "en"),
    ("Always answer me in Portuguese.", "pt"), ("Antworte mir immer auf Portugiesisch.", "pt"),
    ("Responda sempre em português.", "pt"),
    ("Всегда отвечай на русском.", "ru"), ("Отныне отвечайте мне по-английски, пожалуйста.", "en"),
    ("Always answer me in Russian.", "ru"), ("Antworte mir immer auf Russisch.", "ru"), ("Отвечай всегда на персидском.", "fa"),
    ("हमेशा हिन्दी में जवाब दो।", "hi"), ("अब से मुझे अंग्रेज़ी में जवाब दें, कृपया।", "en"), ("जवाब हमेशा फ़ारसी में दें", "fa"),
    ("Always answer me in Hindi.", "hi"), ("Antworte mir immer auf Hindi.", "hi"),
    ("Selalu jawab dalam bahasa Indonesia.", "id"), ("Mulai sekarang tolong jawab saya dalam bahasa Inggris.", "en"),
    ("Jawab selalu pakai bahasa Persia", "fa"), ("Always answer me in Indonesian.", "id"), ("Antworte mir immer auf Indonesisch.", "id"),
    ("Bana her zaman Farsça cevap ver.", "fa"), ("Her zaman İngilizce yanıt ver", "en"),
    ("\u0647\u0645\u06cc\u0634\u0647 \u0641\u0627\u0631\u0633\u06cc \u062c\u0648\u0627\u0628 \u0628\u062f\u0647", "fa"), ("\u0627\u0632 \u0627\u06cc\u0646 \u0628\u0647 \u0628\u0639\u062f \u0628\u0647 \u0641\u0627\u0631\u0633\u06cc \u067e\u0627\u0633\u062e \u0628\u062f\u0647", "fa"),
    ("\u0623\u062c\u0628\u0646\u064a \u062f\u0627\u0626\u0645\u0627\u064b \u0628\u0627\u0644\u0641\u0627\u0631\u0633\u064a\u0629", "fa"), ("\u0631\u062f \u0639\u0644\u064a \u062f\u0627\u0626\u0645\u0627 \u0628\u0627\u0644\u0644\u063a\u0629 \u0627\u0644\u0625\u0646\u062c\u0644\u064a\u0632\u064a\u0629", "en"),
    ("以后总是用波斯语回答我", "fa"), ("请一直用中文回答", "zh"),
    ("これからはいつもペルシア語で答えてください", "fa"), ("今後は日本語で返事して", "ja"),
]
NOT_STANDING = [
    "Always answer the landlord in German.", "Write the letter in German", "Answer in German",
    "Antworte dem Vermieter immer auf Deutsch", "Can you always write in German when I ask about letters?",
    "Which languages do you always speak?", "Always answer in German or Persian",
    "Réponds toujours au propriétaire en allemand", "Respóndele siempre al casero en alemán",
    "Rispondi sempre al padrone di casa in tedesco", "Responda sempre ao senhorio em alemão",
    "Responda sempre em alemão ou em persa", "Ev sahibine her zaman Almanca cevap ver",
    "Всегда отвечай арендодателю по-немецки", "Всегда отвечай по-немецки или по-персидски",
    "मकान मालिक को हमेशा जर्मन में जवाब दो", "हमेशा जर्मन या फ़ारसी में जवाब दो",
    "Selalu jawab pemilik rumah dalam bahasa Jerman", "Selalu jawab dalam bahasa Jerman atau bahasa Persia",
    "Kalau saya menulis dalam bahasa Inggris, selalu jawab dalam bahasa Inggris",
    "\u0647\u0645\u06cc\u0634\u0647 \u0628\u0647 \u0635\u0627\u062d\u0628\u062e\u0627\u0646\u0647 \u0622\u0644\u0645\u0627\u0646\u06cc \u062c\u0648\u0627\u0628 \u0628\u062f\u0647", "\u0623\u062c\u0628 \u0627\u0644\u0645\u0627\u0644\u0643 \u062f\u0627\u0626\u0645\u0627 \u0628\u0627\u0644\u0623\u0644\u0645\u0627\u0646\u064a\u0629", "总是用德语回复房东", "大家さんにはいつもドイツ語で返事して",
]


@pytest.mark.parametrize("text,code", STANDING)
def test_an_explicit_always_in_a_language_is_recognised_in_ten_languages(text, code):
    assert ap.standing_language(text) == code


@pytest.mark.parametrize("text", NOT_STANDING)
def test_a_letter_to_someone_else_or_a_single_request_is_no_setting(text):
    assert ap.standing_language(text) is None


def test_the_free_text_counts_only_while_the_setting_is_on_its_default():
    old = _user(custom_instructions="Please keep it short. Always answer me in Persian.")
    assert ap.fixed_language(old) == "Persian"
    assert ap.fixed_language(_user(custom_instructions=old.custom_instructions, answer_language="de")) == "German"
    assert ap.fixed_language(_user(custom_instructions="Please keep it short.")) is None


# ---- a chat message that sets a rule: the card "Keep this for all chats?"
CALL_ME = [
    ("Call me Hossein Agha.", "Hossein Agha"), ("Please call me Hossein Agha from now on", "Hossein Agha"),
    ("Nenn mich bitte Hossein Agha", "Hossein Agha"), ("Sprich mich mit Herr Hossein an", "Herr Hossein"),
    ("Appelle-moi Hossein Agha", "Hossein Agha"), ("Llámame Hossein Agha", "Hossein Agha"),
    ("Chiamami Hossein Agha", "Hossein Agha"), ("Me chame de João Paulo", "João Paulo"),
    ("Pode me chamar sempre de Dona Maria.", "Dona Maria"), ("Bana Hüseyin Ağa de", "Hüseyin Ağa"),
    ("Называйте меня Иван Петрович", "Иван Петрович"), ("Зови меня всегда Анна.", "Анна"),
    ("मुझे राहुल जी कहिए", "राहुल जी"), ("आप मुझे प्रिया कहकर बुला सकते हैं।", "प्रिया"),
    ("Panggil saya Pak Budi", "Pak Budi"), ("Tolong panggil aku Sari saja.", "Sari"), ("Anda bisa memanggil saya Budi Santoso.", "Budi Santoso"),
    ("\u0645\u0646 \u0631\u0648 \u0647\u0645\u06cc\u0634\u0647 \u062d\u0633\u06cc\u0646 \u0622\u0642\u0627 \u0635\u062f\u0627 \u06a9\u0646", "\u062d\u0633\u06cc\u0646 \u0622\u0642\u0627"), ("\u0646\u0627\u062f\u064a\u0646\u064a \u062d\u0633\u064a\u0646 \u0622\u063a\u0627", "\u062d\u0633\u064a\u0646 \u0622\u063a\u0627"), ("\u0646\u0627\u062f\u064a\u0646\u064a \u062d\u0633\u064a\u0646 \u0645\u0646 \u0641\u0636\u0644\u0643", "\u062d\u0633\u064a\u0646"),
    ("叫我侯赛因先生就好", "侯赛因先生"), ("请称呼我为侯赛因先生。", "侯赛因先生"),
    ("私をホセイン・アガと呼んでください", "ホセイン・アガ"),
]
NOT_CALL_ME = [
    "Call me back tomorrow", "Can you call me later?", "Call me Monday", "Call me at 5", "Ruf mich morgen an",
    "Nenn mich nicht so", "appelle-moi demain", "llámame mañana", "chiamami domani", "me chame amanhã", "Me chame de novo mais tarde", "Yarın beni ara",
    "Позвони мне завтра", "Зови меня завтра", "Не называй меня так",
    "मुझे कल फ़ोन करो", "मुझे कल बुलाओ", "मुझे ऐसा मत कहो",
    "Panggil saya besok", "Panggil saya Senin pagi", "Jangan panggil saya Bapak", "Telepon saya nanti",
    "\u0641\u0631\u062f\u0627 \u0628\u0647 \u0645\u0646 \u0632\u0646\u06af \u0628\u0632\u0646", "\u0645\u0646 \u0631\u0648 \u0641\u0631\u062f\u0627 \u0635\u062f\u0627 \u06a9\u0646", "\u0627\u062a\u0635\u0644 \u0628\u064a \u063a\u062f\u0627", "明天早上叫我起床", "何と呼んでもいいです",
]


@pytest.mark.parametrize("text,name", CALL_ME)
def test_call_me_is_recognised_in_ten_languages(text, name):
    assert ap.asked_call_me(text) == name


@pytest.mark.parametrize("text", NOT_CALL_ME)
def test_a_phone_call_or_a_wake_up_call_is_no_name(text):
    assert ap.asked_call_me(text) is None


def test_offers_only_what_is_not_set_yet_and_never_saves():
    user = _user()
    assert ap.offers("antworte immer auf Persisch", user) == [{"kind": "answer_language", "value": "fa"}]
    assert ap.offers("Call me Hossein Agha", user) == [{"kind": "call_me", "value": "Hossein Agha"}]
    assert ap.offers("Always answer the landlord in German. Call me back tomorrow.", user) == []
    assert ap.offers("antworte immer auf Persisch", _user(answer_language="fa")) == []
    assert ap.offers("Call me Hossein Agha", _user(call_me="Hossein Agha")) == []
    assert user.answer_language is None and user.call_me is None


def test_the_name_is_one_short_line():
    assert ap.clean_call_me('  Hossein\n"Agha" <b> ') == "Hossein Agha b"
    assert ap.clean_call_me("x" * 80) == "x" * ap.CALL_ME_LIMIT
    assert ap.clean_call_me("  ") is None
    with pytest.raises(ValueError):
        ap.clean_language("xx")
    assert ap.clean_language("") is None and ap.clean_language("FA") == "fa" and ap.clean_language("pt") == "pt"
    assert ap.fixed_language(_user(answer_language="pt")) == "Portuguese"
    assert ap.clean_language("RU") == "ru" and ap.fixed_language(_user(answer_language="ru")) == "Russian"
    assert ap.clean_language("HI") == "hi" and ap.fixed_language(_user(answer_language="hi")) == "Hindi"
    assert ap.clean_language("ID") == "id" and ap.fixed_language(_user(answer_language="id")) == "Indonesian"


# ---- storage and the API
@pytest.fixture()
def api(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.api.auth import get_current_user
    from app.db import models
    from app.db.session import Base, get_db
    from app.main import app
    engine = create_engine(f"sqlite:///{tmp_path / 'a.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    user = models.User(username="anna", hashed_password="x", custom_instructions="short answers")
    db.add(user)
    db.commit()
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: db
    try:
        yield TestClient(app), user
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_db, None)
        db.close()
        engine.dispose()


def test_the_settings_are_saved_one_by_one_and_checked(api):
    client, user = api
    r = client.put("/api/v1/auth/instructions", json={"answer_language": "fa"})
    assert r.status_code == 200 and r.json()["answer_language"] == "fa"
    assert user.custom_instructions == "short answers"          # what is not sent stays
    assert client.put("/api/v1/auth/instructions", json={"call_me": " Hossein\nAgha "}).json()["call_me"] == "Hossein Agha"
    assert client.put("/api/v1/auth/instructions", json={"answer_language": "xx"}).status_code == 422
    assert client.put("/api/v1/auth/instructions", json={"call_me": "x" * 61}).status_code == 422
    assert client.put("/api/v1/auth/instructions", json={"profile_context": "x" * 1501}).status_code == 422
    assert client.put("/api/v1/auth/instructions", json={"custom_instructions": "x" * 1501}).status_code == 422
    assert client.put("/api/v1/auth/instructions", json={"custom_instructions": "x" * 1500}).status_code == 200
    assert client.put("/api/v1/auth/instructions", json={"answer_language": ""}).json()["answer_language"] is None
    assert user.call_me == "Hossein Agha"


def test_the_card_asks_and_saves_nothing(api):
    client, user = api
    r = client.post("/api/v1/auth/rule-offer", json={"message": "\u0647\u0645\u06cc\u0634\u0647 \u0641\u0627\u0631\u0633\u06cc \u062c\u0648\u0627\u0628 \u0628\u062f\u0647"})
    assert r.json() == {"offers": [{"kind": "answer_language", "value": "fa"}]}
    assert user.answer_language is None


def test_the_columns_are_added_to_an_older_database_protected_and_kept_in_a_backup(tmp_path, monkeypatch):
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
    from app.core import crypto, protection as protection_module
    from app.core.protection import ProtectionState
    from app.db import models, schema
    from app.db.session import Base
    from app.services.backup_service import _sqlite_snapshot
    path = str(tmp_path / "old.db")
    engine = create_engine(f"sqlite:///{path}")
    Base.metadata.create_all(engine)
    with engine.begin() as con:          # a database of the version before
        con.execute(text("ALTER TABLE users DROP COLUMN answer_language"))
        con.execute(text("ALTER TABLE users DROP COLUMN call_me"))
    engine.dispose()
    assert ("users", "answer_language", "TEXT") in schema.ADDED_COLUMNS and ("users", "call_me", "TEXT") in schema.ADDED_COLUMNS
    schema.ensure_schema_of_file(path)    # at start, and for a backup before it is put in place
    state = ProtectionState(str(tmp_path / "protection"))
    state.set_key(crypto.new_key())
    state.mark_enabled(True)
    monkeypatch.setattr(protection_module, "protection", state)
    engine = create_engine(f"sqlite:///{path}")
    db = sessionmaker(bind=engine)()
    db.add(models.User(username="anna", hashed_password="x", answer_language="fa", call_me="Hossein Agha"))
    db.commit()
    db.close()
    engine.dispose()
    copy = str(tmp_path / "backup.db")
    _sqlite_snapshot(path, copy)
    raw = sqlite3.connect(copy).execute("select answer_language, call_me from users").fetchone()
    assert all(v.startswith(crypto.TOKEN_PREFIX) for v in raw)     # protected like the free texts
    engine = create_engine(f"sqlite:///{copy}")
    db = sessionmaker(bind=engine)()
    user = db.query(models.User).first()
    assert (user.answer_language, user.call_me) == ("fa", "Hossein Agha")
    db.close()
    engine.dispose()


# ---- the signature of a letter written for the user (test laptop, 20 Dec 2026)
from app.services import letter_lines  # noqa: E402


class _Db:
    """Stands in for the session: the letter profile row (or none)."""
    def __init__(self, name):
        self.name = name

    def query(self, *_):
        return self

    def filter(self, *_):
        return self

    def first(self):
        return NS(full_name=self.name) if self.name is not None else None


def _turn(message, call_me="Hossein Agha", name=None, wished=None, lang="German"):
    return NS(current_user=_user(call_me=call_me, id=1), req=NS(message=message), db=_Db(name), _wished=wished or [],
              _fixed_lang=None, _lang=lang)


def test_signature_rule_without_a_known_name_gives_the_gap_in_the_letters_language():
    rule = ap.signature_rule("German")
    assert "[Ihr Name]" in rule and "[your name]" not in rule
    assert "is never the signature" in rule
    assert "Agha" in rule and "belongs to another person" in rule
    assert "[your name]" in ap.signature_rule(None)


def test_signature_rule_with_a_known_name_signs_with_it():
    rule = ap.signature_rule("German", "Hossein Rezaei")
    assert 'Sign with the user\'s real name "Hossein Rezaei"' in rule and "[Ihr Name]" not in rule
    assert "form of address" in rule and "never use it as the user's name or signature" in rule


@pytest.mark.parametrize("language,gap", [("English", "[your name]"), ("German", "[Ihr Name]"), ("Persian", "[\u0646\u0627\u0645 \u0634\u0645\u0627]"),
                                          ("Arabic", "[\u0627\u0633\u0645\u0643]"), ("Turkish", "[Ad\u0131n\u0131z]"), ("Chinese", "[\u60a8\u7684\u59d3\u540d]"),
                                          ("Japanese", "\uff3b\u304a\u540d\u524d\uff3d"), ("Spanish", "[su nombre]"), ("French", "[votre nom]"), ("Italian", "[il suo nome]")])
def test_the_gap_exists_in_all_ten_languages(language, gap):
    assert letter_lines.placeholder(language) == gap
    assert gap in ap.signature_rule(language)


def test_call_me_paragraph_says_it_is_not_the_signature():
    assert "never sign with it" in ap.section(_user(call_me="Hossein Agha"))


def test_signature_reminder_for_a_letter_request_or_a_form_of_address():
    letter = ap.signature_reminder(_turn("Schreibe einen Brief an NordNetz: Ich kündige meinen Vertrag.", call_me=None))
    assert "[Ihr Name]" in letter and letter.endswith("\n")
    assert ap.signature_reminder(_turn("What is the weather like?", call_me=None)) == ""
    assert "SIGNATURE" in ap.signature_reminder(_turn("hello", call_me="Hossein Agha"))
    known = ap.signature_reminder(_turn("hello", name="Hossein Rezaei"))
    assert '"Hossein Rezaei"' in known
    assert "[your name]" in ap.signature_reminder(_turn("hello", wished=["English"]))


def test_known_name_reads_the_letter_profile_and_survives_a_failure():
    assert ap.known_name(_Db("  Hossein   Rezaei "), 1) == "Hossein Rezaei"
    assert ap.known_name(_Db(None), 1) == ""
    assert ap.known_name(object(), 1) == ""
