"""Questions that need current information (services/current_info.py, services/web_relevance.py, api/chat.py).

2.8, owner: "What is the important news today?" was answered by qwen3 with "today's important news in the world is about
me". Topol (dolphin3, Persian, Connected, web search on): the search found nothing, junk pages became source chips, and
the answer invented the news; at the Confidential level a question about today's dollar rate came back as an echo.
Persian and Arabic in escapes (docs/RULES.md, R2).
"""
import contextlib
import json
import re
import urllib.parse
import uuid

import pytest

from app.services import current_info, web_relevance
from app.services.current_info import detect, has_other_part, notice, notice_language
from chat_code import patch_chat

# (language of the notice, question): one about today's news, the weather, a price or rate, a score, what happened
YES = [
    ("en", "What is the important news today?"),
    ("en", "What's the weather in Berlin?"),
    ("en", "Will it rain tomorrow?"),
    ("en", "What is the dollar exchange rate today?"),
    ("en", "What's the price of gold?"),
    ("en", "Who won the match last night?"),
    ("en", "What happened in the world today?"),
    ("en", "Any breaking news?"),
    ("de", "Was sind die wichtigsten Nachrichten heute?"),
    ("de", "Wie wird das Wetter morgen?"),
    ("de", "Wie ist der Dollarkurs heute?"),
    ("de", "Was ist heute in der Welt passiert?"),
    ("de", "Wer hat gestern das Spiel gewonnen?"),
    ("fr", "Quelles sont les nouvelles du jour ?"),
    ("fr", "Quel temps fait-il à Paris ?"),
    ("fr", "Quel est le cours du dollar aujourd'hui ?"),
    ("fr", "Qu'est-ce qui s'est passé dans le monde aujourd'hui ?"),
    ("es", "¿Cuáles son las noticias de hoy?"),
    ("es", "¿Qué tiempo hace en Madrid?"),
    ("es", "¿Cuál es el precio del dólar hoy?"),
    ("es", "¿Qué ha pasado hoy en el mundo?"),
    ("it", "Quali sono le notizie di oggi?"),
    ("it", "Che tempo fa a Roma?"),
    ("it", "Qual è il prezzo dell'oro oggi?"),
    ("it", "Cosa è successo oggi nel mondo?"),
    ("pt", "Quais são as notícias de hoje?"),
    ("pt", "Como está o tempo em Lisboa?"),
    ("pt", "Qual é a cotação do dólar hoje?"),
    ("pt", "O que aconteceu hoje no mundo?"),
    ("ru", "Какие сегодня новости?"),
    ("ru", "Какая погода в Москве?"),
    ("ru", "Какой сегодня курс доллара?"),
    ("ru", "Кто выиграл матч вчера?"),
    ("hi", "आज की ताज़ा ख़बरें क्या हैं?"),
    ("hi", "दिल्ली में मौसम कैसा है?"),
    ("hi", "आज डॉलर का भाव क्या है?"),
    ("hi", "आज दुनिया में क्या हुआ?"),
    ("id", "Apa berita terkini hari ini?"),
    ("id", "Bagaimana cuaca di Jakarta?"),
    ("id", "Berapa kurs dolar hari ini?"),
    ("id", "Berapa harga emas hari ini?"),
    ("id", "IHSG hari ini bagaimana?"),
    ("id", "Berapa skor pertandingan Persib tadi malam?"),
    ("id", "Siapa yang menang di Liga 1 kemarin?"),
    ("id", "Hasil bulu tangkis Indonesia Open hari ini"),
    ("id", "Apa yang terjadi di dunia hari ini?"),
    ("tr", "Bugünün önemli haberleri neler?"),
    ("tr", "İstanbul'da hava durumu nasıl?"),
    ("tr", "Dolar kuru bugün ne kadar?"),
    ("tr", "Bugün dünyada neler oldu?"),
    ("zh", "今天有什么重要新闻？"),
    ("zh", "北京今天天气怎么样？"),
    ("zh", "今天美元汇率是多少？"),
    ("zh", "今天世界上发生了什么？"),
    ("ja", "今日の主なニュースは何ですか？"),
    ("ja", "明日の天気はどうですか？"),
    ("ja", "今日のドル円のレートは？"),
    ("ja", "今日、世界で何が起きましたか？"),
    ("fa", "\u0627\u062e\u0628\u0627\u0631 \u0645\u0647\u0645 \u0627\u0645\u0631\u0648\u0632 \u0686\u06cc\u0633\u062a\u061f"),
    ("fa", "\u0647\u0648\u0627\u06cc \u0627\u0645\u0631\u0648\u0632 \u062a\u0647\u0631\u0627\u0646 \u0686\u0637\u0648\u0631\u0647\u061f"),
    ("fa", "\u0642\u06cc\u0645\u062a \u062f\u0644\u0627\u0631 \u0627\u0645\u0631\u0648\u0632 \u0686\u0646\u062f\u0647\u061f"),
    ("fa", "\u0627\u0645\u0631\u0648\u0632 \u062f\u0631 \u062f\u0646\u06cc\u0627 \u0686\u0647 \u062e\u0628\u0631 \u0627\u0633\u062a\u061f"),
    ("fa", "\u067e\u0627\u06cc\u062a\u062e\u062a \u0698\u0627\u067e\u0646 \u06a9\u062c\u0627\u0633\u062a \u0648 \u0627\u0645\u0631\u0648\u0632 \u0686\u0647 \u062e\u0628\u0631 \u0645\u0647\u0645\u06cc \u062f\u0631 \u062f\u0646\u06cc\u0627 \u0647\u0633\u062a\u061f \u0627\u0632 \u0648\u0628 \u062c\u0633\u062a\u062c\u0648 \u06a9\u0646."),
    ("ar", "\u0645\u0627 \u0647\u064a \u0623\u0647\u0645 \u0627\u0644\u0623\u062e\u0628\u0627\u0631 \u0627\u0644\u064a\u0648\u0645\u061f"),
    ("ar", "\u0643\u064a\u0641 \u0627\u0644\u0637\u0642\u0633 \u0627\u0644\u064a\u0648\u0645 \u0641\u064a \u0627\u0644\u0642\u0627\u0647\u0631\u0629\u061f"),
    ("ar", "\u0643\u0645 \u0633\u0639\u0631 \u0627\u0644\u062f\u0648\u0644\u0627\u0631 \u0627\u0644\u064a\u0648\u0645\u061f"),
    ("ar", "\u0645\u0627\u0630\u0627 \u062d\u062f\u062b \u0641\u064a \u0627\u0644\u0639\u0627\u0644\u0645 \u0627\u0644\u064a\u0648\u0645\u061f"),
]

# questions about the user's own documents and messages, and questions that only look alike
NO = [
    "What's new in this letter?", "Show me the newest invoice.", "What does the latest invoice say?",
    "What exchange rate does the invoice use today?", "Any news from my lawyer in the latest email?",
    "What is an exchange rate?", "What day is today?", "What do I have to pay today?", "Which letters arrived today?",
    "What is due this week?", "What happens if I pay today?", "Who won the World Cup in 2014?",
    "What's the capital of Japan?", "Write a story about a ship.",
    "Welche Nachrichten habe ich heute bekommen?", "Fasse die neueste Nachricht von meinem Vermieter zusammen.",
    "Was steht in den Nachrichten von Anna?", "Was passiert, wenn ich heute nicht zahle?", "Was ist heute fällig?",
    "Was ist neu in diesem Brief?", "Welche Rechnung ist die neueste?",
    "Quoi de neuf dans cette lettre ?", "Quelles sont les nouvelles factures aujourd'hui ?",
    "¿Qué dice la última factura?", "¿Qué pasa si no pago hoy?", "¿Qué noticias hay en el último correo?",
    "Quali novità ci sono nella lettera?", "Cosa succede se non pago oggi?", "Cosa dice l'ultima fattura?",
    "O que diz a última fatura?", "O que acontece se eu não pagar hoje?", "Que mensagens recebi hoje?",
    "Что написано в последнем счете?", "Что будет, если я не заплачу сегодня?", "Какие сообщения я получил сегодня?",
    "आख़िरी बिल में क्या लिखा है?", "अगर मैं आज भुगतान न करूँ तो क्या होगा?", "इस पत्र में नया क्या है?",
    "Apa isi tagihan terakhir?", "Apa yang terjadi jika saya tidak membayar hari ini?", "Apa yang baru di surat ini?",
    "Pesan apa yang saya terima hari ini?", "Apa kabar hari ini?", "Apa hasil rapat kemarin di berita acara?",
    "Ich besuche heute einen Kurs", "Ele liga para mim hoje", "Cari amici, che cosa fate oggi?",
    "Son faturada ne yazıyor?", "Bu son derece önemli mi?", "Bugün gelen mektupta ne haber var?",
    "这封信里有什么新内容？", "最新的发票说了什么？", "今天收到的邮件里有什么新闻？",
    "この手紙の最新情報は？", "最新の請求書には何と書いてありますか？",
    "\u062f\u0631 \u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u0686\u0647 \u0686\u06cc\u0632 \u062c\u062f\u06cc\u062f\u06cc \u0647\u0633\u062a\u061f", "\u0622\u062e\u0631\u06cc\u0646 \u0641\u0627\u06a9\u062a\u0648\u0631 \u0686\u0647 \u0645\u06cc\u200c\u06af\u0648\u06cc\u062f\u061f", "\u067e\u06cc\u0627\u0645\u06a9\u200c\u0647\u0627\u06cc \u0627\u0645\u0631\u0648\u0632 \u0645\u0646 \u0686\u06cc\u0633\u062a\u061f", "\u067e\u0627\u06cc\u062a\u062e\u062a \u0698\u0627\u067e\u0646 \u06a9\u062c\u0627\u0633\u062a\u061f",
    "\u0686\u0647 \u062e\u0628\u0631\u061f", "\u067e\u0631\u0648\u0627\u0632 \u0647\u0648\u0627\u067e\u06cc\u0645\u0627\u06cc \u0645\u0646 \u0627\u0645\u0631\u0648\u0632 \u0633\u0627\u0639\u062a \u0686\u0646\u062f \u0627\u0633\u062a\u061f",
    "\u0645\u0627 \u0627\u0644\u062c\u062f\u064a\u062f \u0641\u064a \u0647\u0630\u0647 \u0627\u0644\u0631\u0633\u0627\u0644\u0629\u061f", "\u0645\u0627\u0630\u0627 \u062a\u0642\u0648\u0644 \u0622\u062e\u0631 \u0641\u0627\u062a\u0648\u0631\u0629\u061f", "\u0645\u0627 \u0647\u064a \u0639\u0627\u0635\u0645\u0629 \u0627\u0644\u064a\u0627\u0628\u0627\u0646\u061f",
    "What are the latest news in report.pdf?", "",
]


@pytest.mark.parametrize("code,text", YES)
def test_a_question_about_current_information_is_found_in_its_language(code, text):
    found = detect(text)
    assert found, text
    assert notice_language(text, None, found) == code


@pytest.mark.parametrize("text", NO)
def test_a_question_about_documents_or_messages_is_not_one(text):
    assert detect(text) is None


def test_all_ten_languages_have_rules():
    assert set(current_info.APP_LANGUAGES) <= set(current_info.RULES)
    assert all(current_info.RULES[c] for c in current_info.APP_LANGUAGES)


@pytest.mark.parametrize("text,other", [
    ("\u067e\u0627\u06cc\u062a\u062e\u062a \u0698\u0627\u067e\u0646 \u06a9\u062c\u0627\u0633\u062a \u0648 \u0627\u0645\u0631\u0648\u0632 \u0686\u0647 \u062e\u0628\u0631 \u0645\u0647\u0645\u06cc \u062f\u0631 \u062f\u0646\u06cc\u0627 \u0647\u0633\u062a\u061f \u0627\u0632 \u0648\u0628 \u062c\u0633\u062a\u062c\u0648 \u06a9\u0646.", True),
    ("What is the capital of Japan, and what is the important news today?", True),
    ("Was ist die Hauptstadt von Japan und was gibt es heute Neues in der Welt?", True),
    ("What is the important news today?", False),
    ("What's the news and the weather today?", False),
    ("What's the news today? Search the web.", False),
    ("\u0627\u062e\u0628\u0627\u0631 \u0645\u0647\u0645 \u0627\u0645\u0631\u0648\u0632 \u0686\u06cc\u0633\u062a\u061f \u0627\u0632 \u0648\u0628 \u062c\u0633\u062a\u062c\u0648 \u06a9\u0646.", False),
    ("Hi, what is the important news today?", False),
])
def test_another_part_of_the_question(text, other):
    assert has_other_part(text) is other


LATIN = re.compile("[A-Za-z]")


@pytest.mark.parametrize("code", current_info.APP_LANGUAGES)
def test_the_notices_exist_in_every_language(code):
    for kind in ("off", "empty"):
        assert notice(kind, code) == current_info.TEXTS[code][kind]
    offline, confidential = current_info.LEVEL_NAMES[code]
    assert offline in notice("offline", code, "offline") and confidential in notice("offline", code, "confidential")
    assert notice("off", code) != notice("offline", code, "offline")
    assert notice("empty", code, part=True).startswith(current_info.TEXTS[code]["part"])
    if code in ("fa", "ar"):
        for kind in ("off", "offline", "empty", "part"):
            assert not LATIN.search(notice(kind, code, "confidential") if kind != "part" else current_info.TEXTS[code]["part"])


def test_persian_notices_join_their_words_with_a_zero_width_non_joiner():
    text = " ".join(current_info.TEXTS["fa"].values())
    assert "\u0645\u06cc\u200c\u06a9\u0646\u0645" in text  # "I do": mi + ZWNJ + konam
    assert not re.search("\u0645\u06cc [\u0622-\u06cc]", text)  # never "mi" with a space
    assert "\u0631\u0627\u06cc\u0627\u0646\u0647\u0654" not in text and "\u0631\u0627\u06cc\u0627\u0646\u0647\u200c\u06cc" not in text
    assert "\u064a" not in text and "\u0643" not in text  # Persian yeh and kaf only


def test_unknown_language_gets_english():
    assert notice("off", "ko") == current_info.TEXTS["en"]["off"]
    assert notice_language("오늘의 주요 뉴스는 무엇입니까?", "ko", None) == "en"


def test_portuguese_gets_its_own_notice():
    assert notice("off", "pt") == current_info.TEXTS["pt"]["off"] != current_info.TEXTS["en"]["off"]
    assert "Confidencial" in notice("offline", "pt", "confidential")
    assert detect("Quais são as notícias de hoje?") == "pt"


def test_russian_gets_its_own_notice():
    assert notice("off", "ru") == current_info.TEXTS["ru"]["off"] != current_info.TEXTS["en"]["off"]
    assert "«Конфиденциально»" in notice("offline", "ru", "confidential") and "поиск в интернете" in notice("off", "ru")
    assert detect("Какие сегодня новости?") == "ru"


def test_hindi_gets_its_own_notice():
    assert notice("off", "hi") == current_info.TEXTS["hi"]["off"] != current_info.TEXTS["en"]["off"]
    assert "“गोपनीय”" in notice("offline", "hi", "confidential") and "वेब खोज" in notice("off", "hi")
    assert detect("आज की ताज़ा ख़बरें क्या हैं?") == "hi"


def test_indonesian_gets_its_own_notice():
    assert notice("off", "id") == current_info.TEXTS["id"]["off"] != current_info.TEXTS["en"]["off"]
    assert "“Rahasia”" in notice("offline", "id", "confidential") and "pencarian web" in notice("off", "id-ID")
    assert detect("Apa berita terkini hari ini?") == "id"
    # "dan" joins two parts only before a question word: "Dan" is also a name
    assert current_info.has_other_part("Apa ibu kota Jepang dan apa berita hari ini?")
    assert not current_info.has_other_part("Apa berita hari ini?") and not current_info.has_other_part("Tolong cari di internet berita hari ini")
    assert current_info._SPLIT.split("Ask Dan about lunch") == ["Ask Dan about lunch"]


def test_the_notice_language_is_the_one_rule_of_the_chat():
    from app.api import chat
    assert current_info.APP_LANGUAGES == chat.APP_LANGUAGES or set(current_info.APP_LANGUAGES) == set(chat.APP_LANGUAGES)
    for _, text in YES:
        assert notice_language(text, "it") == chat.notice_language(text, "it")
    assert notice_language("Breaking news?", "de", "en") == "de"  # the interface before the rule's language
    assert notice_language("Breaking news?", None, "en") == "en"
    assert notice_language("What is the news today?", "de", "en", wished="French") == "fr"


# ------------------------------------------------------------------------------------------------------------------
# web results that have nothing to do with the question

JUNK = [{"title": "Hugging Face", "body": "The AI community building the future.", "href": "https://huggingface.co/"},
        {"title": "Google Groups", "body": "Discussion groups", "href": "https://groups.google.com/g/x"},
        {"title": "android.googlesource.com", "body": "Git repositories on android", "href": "https://android.googlesource.com/"}]
NEWS = [{"title": "Top news today: summit in Geneva", "body": "The most important news of the day from around the world.",
         "href": "https://news.example/today"}]


def test_junk_results_are_left_out():
    assert web_relevance.relevant(YES[50][1], JUNK) == []
    assert web_relevance.relevant("What is the important news today?", JUNK + NEWS) == NEWS


def test_related_results_stay_in_other_scripts():
    fa = [{"title": "\u0627\u062e\u0628\u0627\u0631 \u0645\u0647\u0645 \u0627\u0645\u0631\u0648\u0632",
           "body": "\u062e\u0628\u0631\u0647\u0627\u06cc \u062f\u0646\u06cc\u0627", "href": "https://example.ir/news"}]
    assert web_relevance.relevant("\u0627\u062e\u0628\u0627\u0631 \u0645\u0647\u0645 \u0627\u0645\u0631\u0648\u0632 \u0686\u06cc\u0633\u062a\u061f", fa) == fa
    zh = [{"title": "今日要闻", "body": "今天的重要新闻", "href": "https://example.cn"}]
    assert web_relevance.relevant("今天有什么重要新闻？", zh) == zh


def test_a_question_without_words_of_meaning_keeps_its_results():
    assert web_relevance.relevant("what is it?", JUNK) == JUNK


# ------------------------------------------------------------------------------------------------------------------
# the chat: no model call and no network call without web search; web search with sources when it is on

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
    name = f"current_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
    db.add(u)
    db.commit()
    ws = models.Workspace(name="W", user_id=u.id)
    db.add(ws)
    db.commit()
    ws_id = ws.id
    db.close()
    seen = {"model": 0, "prompt": "", "searched": [], "net": [], "web": []}

    def model(model_name, messages, stream=False, options=None, *a, **k):
        seen["model"] += 1
        seen["prompt"] = messages[0]["content"]
        text = "Tokyo is the capital of Japan."
        return iter([text]) if stream else {"message": {"content": text}}

    class FakeDDGS:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def text(self, query, **kw):
            seen["searched"].append(query)
            if isinstance(seen["web"], Exception):
                raise seen["web"]
            return list(seen["web"])

    real_external = netguard.external

    @contextlib.contextmanager
    def external(feature, host, **kw):
        seen["net"].append((feature, host))
        with real_external(feature, host, **kw) as rec:
            yield rec

    def wiki(query, lang, get=None):
        seen["net"].append(("web_search", f"{lang}.wikipedia.org"))
        if isinstance(seen["web"], Exception):
            raise seen["web"]
        return []

    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    patch_chat(monkeypatch, "DDGS", FakeDDGS)
    patch_chat(monkeypatch, "wikipedia_search", wiki)
    monkeypatch.setattr(netguard, "external", external)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def ask(message, stream=True, **extra):
        r = client.post("/api/v1/chat/", headers=headers,
                        json={"workspace_id": ws_id, "message": message, "stream": stream, **extra})
        assert r.status_code == 200, r.text
        chat = client.get(f"/api/v1/chat/session/{r.headers['X-Chat-ID']}", headers=headers).json()
        return r, chat["messages"][-1]
    yield ask, seen, netguard
    netguard.reset_for_tests()


def test_web_search_off_gives_the_notice_without_the_model(env):
    ask, seen, _ = env
    r, saved = ask("What is the important news today?")
    assert r.text == current_info.TEXTS["en"]["off"]
    assert saved["role"] == "assistant" and saved["content"] == r.text
    assert seen["model"] == 0 and seen["searched"] == [] and seen["net"] == []
    assert r.headers["X-Sources-Mode"] == "none" and urllib.parse.unquote(r.headers["X-Web-Sources"]) == ""
    assert r.headers["X-Answer-Kind"] == "rule", "written by rule: the app shows no speed line under it"


def test_a_model_answer_keeps_the_models_speed(env, monkeypatch):
    from app.api import chat as chat_module
    from app.services import llm_service as llm_module

    def model(model_name, messages, stream=False, options=None, *a, **k):
        def pieces():
            yield "Tokyo is "
            yield "the capital of Japan."
            llm_module._stream_stats.value = {"tokens": 9, "seconds": 0.3}
        return pieces() if stream else {"message": {"content": "Tokyo is the capital of Japan."}}

    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    ask, seen, _ = env
    r, saved = ask("What's new in this letter?")
    assert "X-Answer-Kind" not in r.headers
    assert saved["sources"]["speed"] == {"tokens": 9, "seconds": 0.3}


def test_the_notice_is_in_the_language_of_the_question_not_the_interface(env):
    ask, seen, _ = env
    r, _ = ask("Was sind die wichtigsten Nachrichten heute?", language="ar")
    assert r.text == current_info.TEXTS["de"]["off"]
    r, _ = ask("\u0627\u062e\u0628\u0627\u0631 \u0645\u0647\u0645 \u0627\u0645\u0631\u0648\u0632 \u0686\u06cc\u0633\u062a\u061f", language="ar")
    assert r.text == current_info.TEXTS["fa"]["off"]
    assert seen["model"] == 0


def test_without_streaming_too(env):
    ask, seen, _ = env
    r, saved = ask("Wie wird das Wetter morgen?", stream=False)
    assert r.json()["response"] == current_info.TEXTS["de"]["off"] == saved["content"]
    assert seen["model"] == 0 and seen["net"] == []


@pytest.mark.parametrize("level", ["offline", "confidential"])
def test_offline_and_confidential_say_that_web_search_is_off_at_this_level(env, level):
    ask, seen, netguard = env
    netguard.set_level(level)
    r, _ = ask("What's the price of gold?", use_web_search=True)
    assert r.text == notice("offline", "en", level)
    assert current_info.LEVEL_NAMES["en"][level == "confidential"] in r.text
    assert seen["model"] == 0 and seen["searched"] == [] and seen["net"] == []


def test_todays_dollar_rate_at_the_confidential_level_is_no_echo(env):
    """Topol: "today's dollar rate" at the Confidential level came back as the question itself."""
    ask, seen, netguard = env
    netguard.set_level("confidential")
    question = "\u0642\u06cc\u0645\u062a \u062f\u0644\u0627\u0631 \u0627\u0645\u0631\u0648\u0632 \u0686\u0646\u062f\u0647\u061f"
    r, saved = ask(question, use_web_search=True, language="fa")
    assert r.text == notice("offline", "fa", "confidential")
    assert question not in r.text and saved["content"] == r.text
    assert seen["model"] == 0 and seen["searched"] == [] and seen["net"] == []


def test_web_search_on_answers_from_the_web_with_its_sources(env):
    ask, seen, _ = env
    seen["web"] = NEWS
    r, _ = ask("What is the important news today?", use_web_search=True)
    assert seen["searched"] and seen["model"] == 1
    assert "CURRENT INFORMATION" in seen["prompt"] and "news.example/today" in seen["prompt"]
    assert "never claim that you yourself are in the news" in seen["prompt"]
    web = json.loads(urllib.parse.unquote(r.headers["X-Web-Sources-Json"]))
    assert [w["url"] for w in web] == ["https://news.example/today"]


def test_an_answer_that_copies_the_web_note_is_caught(env, monkeypatch):
    """rc2 N1 (Topol): with real web results the answer came back as the internal instruction itself."""
    from app.api import chat as chat_module
    ask, seen, _ = env
    seen["web"] = NEWS
    copied = current_info.WEB_NOTE.strip() + "\n\nThe news site reports that the council met today."

    def model(model_name, messages, stream=False, options=None, *a, **k):
        seen["model"] += 1
        return iter([copied]) if stream else {"message": {"content": copied}}

    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    r, saved = ask("What is the important news today?", use_web_search=True)
    assert "checked by StarkLLM" not in r.text and "Do not mention or quote this check" not in r.text
    assert "checked by StarkLLM" not in saved["content"]


@pytest.mark.parametrize("found", [[], RuntimeError("No results found"), JUNK], ids=["nothing", "errors", "junk"])
def test_web_search_without_usable_results_gives_the_notice(env, found):
    ask, seen, _ = env
    seen["web"] = found
    r, saved = ask("What is the important news today?", use_web_search=True)
    assert seen["searched"] and seen["model"] == 0
    assert r.text == current_info.TEXTS["en"]["empty"] == saved["content"]
    assert json.loads(urllib.parse.unquote(r.headers["X-Web-Sources-Json"])) == []


def test_a_mixed_question_answers_the_other_part_and_says_what_is_missing(env):
    """Topol: "Where is the capital of Japan, and what important news is there in the world today? Search the web." with
    junk results: the capital is answered, the news part gets the notice, no source chip."""
    ask, seen, _ = env
    seen["web"] = JUNK
    question = ("\u067e\u0627\u06cc\u062a\u062e\u062a \u0698\u0627\u067e\u0646 \u06a9\u062c\u0627\u0633\u062a \u0648 "
                "\u0627\u0645\u0631\u0648\u0632 \u0686\u0647 \u062e\u0628\u0631 \u0645\u0647\u0645\u06cc \u062f\u0631 "
                "\u062f\u0646\u06cc\u0627 \u0647\u0633\u062a\u061f \u0627\u0632 \u0648\u0628 \u062c\u0633\u062a\u062c\u0648 "
                "\u06a9\u0646.")
    r, _ = ask(question, use_web_search=True, language="fa")
    assert seen["model"] == 2  # the fake model answers Persian in English: asked once more (language_guard)
    assert "NO LIVE INFORMATION" in seen["prompt"] and "huggingface" not in seen["prompt"]
    assert r.text.startswith(notice("empty", "fa", part=True))
    assert r.text.endswith("Tokyo is the capital of Japan.")
    assert json.loads(urllib.parse.unquote(r.headers["X-Web-Sources-Json"])) == []


def test_a_mixed_question_without_web_search_gets_the_notice_in_front(env):
    ask, seen, _ = env
    r, _ = ask("What is the capital of Japan, and what is the important news today?")
    assert seen["model"] == 1 and seen["net"] == []
    assert "NO LIVE INFORMATION" in seen["prompt"]
    assert r.text.startswith(notice("off", "en", part=True))


def test_a_question_about_a_letter_goes_to_the_model_as_before(env):
    ask, seen, _ = env
    r, _ = ask("What's new in this letter?")
    assert seen["model"] == 1
    assert "NO LIVE INFORMATION" not in seen["prompt"] and "CURRENT INFORMATION (checked" not in seen["prompt"]
    assert not r.text.startswith(current_info.TEXTS["en"]["part"])


def test_a_mixed_question_at_confidential_gets_one_notice_not_two(env):
    """With #444: the web-off line is left out when the notice about current information already names the level."""
    from app.services import web_off_notice
    ask, seen, netguard = env
    netguard.set_level("confidential")
    r, _ = ask("What is the capital of Japan, and what is the important news today?", use_web_search=True)
    assert seen["model"] == 1 and seen["searched"] == [] and seen["net"] == []
    assert r.text.startswith(notice("offline", "en", "confidential", part=True))
    assert web_off_notice.TEXTS["en"][1] not in r.text


# results in another language than the question: kept unless clearly no source (most results for a Persian or Arabic
# question about the dollar rate are in English)
DOLLAR_FA = "\u0642\u06cc\u0645\u062a \u062f\u0644\u0627\u0631 \u0627\u0645\u0631\u0648\u0632 \u0686\u0646\u062f\u0647\u061f"
DOLLAR_EN = [{"title": "US Dollar to Iranian Rial exchange rate today",
              "body": "USD to IRR: the open market rate of the dollar in Tehran today, updated every hour.",
              "href": "https://rates.example.com/usd-irr"}]


def test_a_persian_question_keeps_related_english_results():
    assert web_relevance.relevant(DOLLAR_FA, DOLLAR_EN) == DOLLAR_EN
    ar = "\u0643\u0645 \u0633\u0639\u0631 \u0627\u0644\u062f\u0648\u0644\u0627\u0631 \u0627\u0644\u064a\u0648\u0645\u061f"
    assert web_relevance.relevant(ar, DOLLAR_EN) == DOLLAR_EN


def test_the_topol_junk_is_still_dropped_in_another_language():
    assert web_relevance.relevant(DOLLAR_FA, JUNK) == []
    assert web_relevance.relevant(YES[50][1], JUNK + DOLLAR_EN) == DOLLAR_EN


def test_a_title_without_text_in_another_language_is_no_source():
    assert web_relevance.relevant(DOLLAR_FA, [{"title": "Dollar", "body": "", "href": "https://example.com/"}]) == []


def test_numbers_and_latin_names_count_as_shared_words():
    words = web_relevance.terms("\u0646\u0631\u062e USD \u062f\u0631 \u0633\u0627\u0644 \u06f2\u06f0\u06f2\u06f6 \u0686\u06cc\u0633\u062a\u061f")
    assert {"usd", "2026"} <= words
    fa_result = {"title": "\u0646\u0631\u062e USD", "body": "\u0633\u0627\u0644 \u06f2\u06f0\u06f2\u06f6 \u062f\u0631 \u0628\u0627\u0632\u0627\u0631", "href": "https://example.ir/"}
    assert web_relevance.shared(words, fa_result) >= 2
    assert web_relevance.relevant("What was the DAX in 2026 for Siemens?",
                                  [{"title": "Siemens 2026", "body": "Annual figures", "href": "https://example.de"}])


def test_a_persian_dollar_question_with_english_results_is_answered_from_the_web(env):
    ask, seen, _ = env
    seen["web"] = DOLLAR_EN
    r, _ = ask(DOLLAR_FA, use_web_search=True, language="fa")
    assert seen["model"] == 2  # the fake model answers Persian in English: asked once more (language_guard)
    assert "CURRENT INFORMATION" in seen["prompt"]
    web = json.loads(urllib.parse.unquote(r.headers["X-Web-Sources-Json"]))
    assert [w["url"] for w in web] == ["https://rates.example.com/usd-irr"]
