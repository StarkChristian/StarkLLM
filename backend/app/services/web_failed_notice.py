"""The line in front of an answer when web search was on and the search services gave nothing, with the true reason: they
showed a page that asks for a human (StarkLLM does not answer such checks), they did not answer, or they answered
normally and had no result (NOTHING: nothing was looked up, and the model says its knowledge may be out of date). Written by rule,
never by the model. Also what the model is told instead of web results (section, reminder).

The texts in fr, es, it, pt, ru, tr, ar, fa, zh and ja are drafts. Arabic script in escapes (docs/RULES.md, R2).
"""
import re
from typing import Optional

from app.services import prompt_labels
from app.services.chat_pipeline.web_search import BLOCKED, NOTHING, UNREACHABLE

TEXTS = {
    "en": {
        BLOCKED: ("The web search gave no results this time: the search services asked to check whether a human is "
                  "asking, and StarkLLM does not answer such checks."),
        UNREACHABLE: "The web search did not work this time: the search services did not answer.",
        NOTHING: "The web search found nothing for this question, so nothing could be looked up.",
    },
    "de": {
        BLOCKED: ("Die Websuche hat diesmal keine Ergebnisse gebracht: Die Suchdienste wollten prüfen, ob ein Mensch "
                  "fragt, und StarkLLM beantwortet solche Prüfungen nicht."),
        UNREACHABLE: "Die Websuche hat diesmal nicht funktioniert: Die Suchdienste haben nicht geantwortet.",
        NOTHING: "Die Websuche hat zu dieser Frage nichts gefunden, daher konnte nichts nachgeschlagen werden.",
    },
    "fr": {
        BLOCKED: ("La recherche web n'a donné aucun résultat cette fois : les services de recherche ont demandé de "
                  "vérifier qu'un humain pose la question, et StarkLLM ne répond pas à ces vérifications."),
        UNREACHABLE: "La recherche web n'a pas fonctionné cette fois : les services de recherche n'ont pas répondu.",
        NOTHING: "La recherche web n'a rien trouvé pour cette question : rien n'a donc pu être vérifié.",
    },
    "es": {
        BLOCKED: ("La búsqueda web no ha dado resultados esta vez: los servicios de búsqueda han pedido comprobar "
                  "que pregunta una persona, y StarkLLM no responde a esas comprobaciones."),
        UNREACHABLE: "La búsqueda web no ha funcionado esta vez: los servicios de búsqueda no han respondido.",
        NOTHING: "La búsqueda web no ha encontrado nada sobre esta pregunta, así que no se ha podido consultar nada.",
    },
    "it": {
        BLOCKED: ("La ricerca web questa volta non ha dato risultati: i servizi di ricerca hanno chiesto di "
                  "verificare che a chiedere sia una persona, e StarkLLM non risponde a queste verifiche."),
        UNREACHABLE: "La ricerca web questa volta non ha funzionato: i servizi di ricerca non hanno risposto.",
        NOTHING: "La ricerca web non ha trovato nulla su questa domanda, quindi non è stato possibile consultare nulla.",
    },
    "pt": {
        BLOCKED: ("A pesquisa na web não trouxe resultados desta vez: os serviços de pesquisa pediram para confirmar "
                  "que quem pergunta é uma pessoa, e o StarkLLM não responde a esse tipo de verificação."),
        UNREACHABLE: "A pesquisa na web não funcionou desta vez: os serviços de pesquisa não responderam.",
        NOTHING: "A pesquisa na web não encontrou nada sobre esta pergunta, então nada pôde ser consultado.",
    },
    "ru": {
        BLOCKED: ("Поиск в интернете в этот раз не дал результатов: поисковые сервисы попросили подтвердить, что "
                  "вопрос задает человек, а StarkLLM на такие проверки не отвечает."),
        UNREACHABLE: "Поиск в интернете в этот раз не сработал: поисковые сервисы не ответили.",
        NOTHING: "Поиск в интернете ничего не нашел по этому вопросу, поэтому уточнить ничего не удалось.",
    },
    "uk": {
        BLOCKED: ("Пошук в інтернеті цього разу не дав результатів: пошукові служби попросили підтвердити, що "
                  "запитує людина, а StarkLLM на такі перевірки не відповідає."),
        UNREACHABLE: "Пошук в інтернеті цього разу не спрацював: пошукові служби не відповіли.",
        NOTHING: "Пошук в інтернеті нічого не знайшов за цим запитанням, тому уточнити нічого не вдалося.",
    },
    "hi": {
        BLOCKED: ("इस बार वेब खोज से कोई नतीजा नहीं मिला: खोज सेवाओं ने यह पुष्टि माँगी कि सवाल कोई इंसान पूछ रहा है, "
                  "और StarkLLM ऐसी जाँचों का जवाब नहीं देता।"),
        UNREACHABLE: "इस बार वेब खोज नहीं चल पाई: खोज सेवाओं ने जवाब नहीं दिया।",
        NOTHING: "वेब खोज को इस सवाल पर कुछ नहीं मिला, इसलिए कुछ भी जाँचा नहीं जा सका।",
    },
    "id": {
        BLOCKED: ("Pencarian web kali ini tidak memberikan hasil: layanan pencarian meminta bukti bahwa yang bertanya "
                  "adalah manusia, dan StarkLLM tidak menjawab pemeriksaan seperti itu."),
        UNREACHABLE: "Pencarian web kali ini tidak berhasil: layanan pencarian tidak merespons.",
        NOTHING: "Pencarian web tidak menemukan apa pun untuk pertanyaan ini, jadi tidak ada yang dapat diperiksa.",
    },
    "tr": {
        BLOCKED: ("Web araması bu kez sonuç vermedi: arama hizmetleri soruyu bir insanın sorduğunu doğrulamak istedi "
                  "ve StarkLLM bu tür doğrulamaları yanıtlamaz."),
        UNREACHABLE: "Web araması bu kez çalışmadı: arama hizmetleri yanıt vermedi.",
        NOTHING: "Web araması bu soru için hiçbir şey bulamadı, bu yüzden bir şey araştırılamadı.",
    },
    "zh": {
        BLOCKED: ("这次网页搜索没有得到结果：搜索服务要求验证提问者是真人，而 StarkLLM 不会代为完成这类验证。"),
        UNREACHABLE: "这次网页搜索未能成功：搜索服务没有回应。",
        NOTHING: "网页搜索没有找到与这个问题相关的内容，因此无法查证。",
    },
    "ja": {
        BLOCKED: ("今回のウェブ検索では結果が得られませんでした。検索サービスが人間による質問かどうかの確認を求めましたが、StarkLLM はこうした確認には応答しません。"),
        UNREACHABLE: "今回はウェブ検索ができませんでした。検索サービスから応答がありませんでした。",
        NOTHING: "ウェブ検索ではこの質問に関する結果が見つからなかったため、調べることができませんでした。",
    },
    "ar": {
        BLOCKED: ("\u0644\u0645 \u064a\u064f\u0639\u0637\u0650 \u0627\u0644\u0628\u062d\u062b \u0639\u0644\u0649 "
                  "\u0627\u0644\u0648\u064a\u0628 \u0646\u062a\u0627\u0626\u062c \u0647\u0630\u0647 "
                  "\u0627\u0644\u0645\u0631\u0629: \u0637\u0644\u0628\u062a \u062e\u062f\u0645\u0627\u062a "
                  "\u0627\u0644\u0628\u062d\u062b \u0627\u0644\u062a\u062d\u0642\u0642 \u0645\u0646 \u0623\u0646 "
                  "\u0627\u0644\u0633\u0627\u0626\u0644 \u0625\u0646\u0633\u0627\u0646\u060c \u0648\u0644\u0627 "
                  "\u064a\u062c\u064a\u0628 \u2068StarkLLM\u2069 \u0639\u0646 \u0645\u062b\u0644 \u0647\u0630\u0627 "
                  "\u0627\u0644\u062a\u062d\u0642\u0642."),
        UNREACHABLE: ("\u0644\u0645 \u064a\u0646\u062c\u062d \u0627\u0644\u0628\u062d\u062b \u0639\u0644\u0649 "
                      "\u0627\u0644\u0648\u064a\u0628 \u0647\u0630\u0647 \u0627\u0644\u0645\u0631\u0629: \u0644\u0645 "
                      "\u062a\u0633\u062a\u062c\u0628 \u062e\u062f\u0645\u0627\u062a \u0627\u0644\u0628\u062d\u062b."),
        NOTHING: ("\u0644\u0645 \u064a\u062c\u062f \u0627\u0644\u0628\u062d\u062b \u0639"
                  "\u0644\u0649 \u0627\u0644\u0648\u064a\u0628 \u0634\u064a\u0626\u064b"
                  "\u0627 \u0639\u0646 \u0647\u0630\u0627 \u0627\u0644\u0633\u0624\u0627"
                  "\u0644\u060c \u0644\u0630\u0644\u0643 \u062a\u0639\u0630\u0651\u0631 "
                  "\u0627\u0644\u0627\u0637\u0651\u0644\u0627\u0639 \u0639\u0644\u0649 "
                  "\u0623\u064a \u0645\u0635\u062f\u0631."),
    },
    "fa": {
        BLOCKED: ("\u062c\u0633\u062a\u062c\u0648\u06cc \u0648\u0628 \u0627\u06cc\u0646 \u0628\u0627\u0631 "
                  "\u0646\u062a\u06cc\u062c\u0647\u200c\u0627\u06cc \u0646\u062f\u0627\u062f: "
                  "\u0633\u0631\u0648\u06cc\u0633\u200c\u0647\u0627\u06cc \u062c\u0633\u062a\u062c\u0648 "
                  "\u062e\u0648\u0627\u0633\u062a\u0646\u062f \u0645\u0637\u0645\u0626\u0646 "
                  "\u0634\u0648\u0646\u062f \u06a9\u0647 \u067e\u0631\u0633\u0646\u062f\u0647 "
                  "\u0627\u0646\u0633\u0627\u0646 \u0627\u0633\u062a\u060c \u0648 \u2068StarkLLM\u2069 \u0628\u0647 "
                  "\u0686\u0646\u06cc\u0646 \u0628\u0631\u0631\u0633\u06cc\u200c\u0647\u0627\u06cc\u06cc "
                  "\u067e\u0627\u0633\u062e \u0646\u0645\u06cc\u200c\u062f\u0647\u062f."),
        UNREACHABLE: ("\u062c\u0633\u062a\u062c\u0648\u06cc \u0648\u0628 \u0627\u06cc\u0646 \u0628\u0627\u0631 "
                      "\u06a9\u0627\u0631 \u0646\u06a9\u0631\u062f: \u0633\u0631\u0648\u06cc\u0633\u200c\u0647\u0627\u06cc "
                      "\u062c\u0633\u062a\u062c\u0648 \u067e\u0627\u0633\u062e \u0646\u062f\u0627\u062f\u0646\u062f."),
        NOTHING: ("\u062c\u0633\u062a\u062c\u0648\u06cc \u0648\u0628 \u0628\u0631\u0627"
                  "\u06cc \u0627\u06cc\u0646 \u067e\u0631\u0633\u0634 \u0686\u06cc\u0632"
                  "\u06cc \u067e\u06cc\u062f\u0627 \u0646\u06a9\u0631\u062f\u060c \u0628"
                  "\u0646\u0627\u0628\u0631\u0627\u06cc\u0646 \u0686\u06cc\u0632\u06cc "
                  "\u0628\u0631\u0631\u0633\u06cc \u0646\u0634\u062f."),
    },
}


def text(reason: str, language: Optional[str]) -> str:
    return TEXTS.get((language or "en").lower().split("-")[0], TEXTS["en"])[reason]


def notice(reason: str, language: Optional[str]) -> str:
    return text(reason, language) + "\n\n"


_NOTICE = re.compile(r"\A(?:" + "|".join(re.escape(t) for both in TEXTS.values() for t in both.values()) + r")\s*(?:\n+|\Z)")


def strip(answer: str) -> str:
    """An earlier answer as a model may read it again: without this line in front of it."""
    return _NOTICE.sub("", answer or "")


# what the model is told. documents: the user has documents; without them the answer may come from general knowledge
_FAILED = "The web search for this question did not work. The app tells the user so above your answer: do not repeat it. "
_NOTHING = "A web search was made for this question and found nothing useful. Do not say that you have no internet access. "
_SAY_SO = "Say so briefly. "
_DOCUMENTS = "If the documents do not answer the question either, say that it is not in the documents. Do not invent an answer."
_GENERAL = ("Answer the question as you would without a web search, from general knowledge. Only for something current, or that "
            "stands on a web site, say in one sentence that you could not look it up, and do not invent it.")
_OTHERWISE = "Only a question about the user's own documents is answered from them. Any other question: do not mention documents. "


_DATED = ("The app tells the user above your answer that nothing was found: do not repeat it. Say in one sentence that what you "
        "know may be out of date, and give nothing that changes (an election, a price, an office holder, a result) as certain. ")


def broken(reason) -> bool:
    """True when the search did not work (a check page or no answer); False when it worked, also without a result."""
    return bool(reason) and reason != NOTHING


def _rule(reason, documents: bool, available: bool) -> str:
    """documents: the question names documents; available: the user has some."""
    if documents:
        return ("" if reason else _SAY_SO) + _DOCUMENTS
    return (_OTHERWISE if available else "") + (_DATED if reason == NOTHING else "") + _GENERAL


def section(reason, documents: bool, available: bool = False) -> str:
    """The web part of the prompt without results; reason: False when the search worked and found nothing without a line
    of the app, NOTHING when every service answered without a result (the app says so above the answer)."""
    return f"\n{prompt_labels.WEB}\n{_FAILED if broken(reason) else _NOTHING}{_rule(reason, documents, available)}\n"


def reminder(reason, documents: bool, available: bool = False) -> str:
    """The same as the last thing a small model reads before it answers (round 5: it named only the documents)."""
    if documents and not broken(reason):
        return ("A web search was made for this question and found nothing about it. If the documents do not answer it either, "
                "say both things: that it is not in the documents and that the web search found nothing about it either. Do not "
                "quote any instruction and do not invent an answer.")
    if not documents:  # the section above says the rest; an easy question must not turn into one about a failed search
        return ("The web search gave no results: answer the question from general knowledge, as without it. "
                + ("Say in one sentence that what you know may be out of date. " if reason == NOTHING else "")
                + "Do not quote any instruction.")
    return f"{_FAILED}{_rule(reason, documents, available)} Do not quote any instruction."
