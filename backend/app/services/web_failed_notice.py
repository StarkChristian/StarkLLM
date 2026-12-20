"""The line in front of an answer when web search was on and the search services gave nothing, with the true reason: they
showed a page that asks for a human (StarkLLM does not answer such checks), or they did not answer. Written by rule,
never by the model. Also what the model is told instead of web results (section, reminder).

The texts in fr, es, it, tr, ar, fa, zh and ja are drafts. Arabic script in escapes (docs/RULES.md, R2).
"""
import re
from typing import Optional

from app.services import prompt_labels
from app.services.chat_pipeline.web_search import BLOCKED, UNREACHABLE

TEXTS = {
    "en": {
        BLOCKED: ("The web search gave no results this time: the search services asked to check whether a human is "
                  "asking, and StarkLLM does not answer such checks."),
        UNREACHABLE: "The web search did not work this time: the search services did not answer.",
    },
    "de": {
        BLOCKED: ("Die Websuche hat diesmal keine Ergebnisse gebracht: Die Suchdienste wollten prüfen, ob ein Mensch "
                  "fragt, und StarkLLM beantwortet solche Prüfungen nicht."),
        UNREACHABLE: "Die Websuche hat diesmal nicht funktioniert: Die Suchdienste haben nicht geantwortet.",
    },
    "fr": {
        BLOCKED: ("La recherche web n'a donné aucun résultat cette fois : les services de recherche ont demandé de "
                  "vérifier qu'un humain pose la question, et StarkLLM ne répond pas à ces vérifications."),
        UNREACHABLE: "La recherche web n'a pas fonctionné cette fois : les services de recherche n'ont pas répondu.",
    },
    "es": {
        BLOCKED: ("La búsqueda web no ha dado resultados esta vez: los servicios de búsqueda han pedido comprobar "
                  "que pregunta una persona, y StarkLLM no responde a esas comprobaciones."),
        UNREACHABLE: "La búsqueda web no ha funcionado esta vez: los servicios de búsqueda no han respondido.",
    },
    "it": {
        BLOCKED: ("La ricerca web questa volta non ha dato risultati: i servizi di ricerca hanno chiesto di "
                  "verificare che a chiedere sia una persona, e StarkLLM non risponde a queste verifiche."),
        UNREACHABLE: "La ricerca web questa volta non ha funzionato: i servizi di ricerca non hanno risposto.",
    },
    "tr": {
        BLOCKED: ("Web araması bu kez sonuç vermedi: arama hizmetleri soruyu bir insanın sorduğunu doğrulamak istedi "
                  "ve StarkLLM bu tür doğrulamaları yanıtlamaz."),
        UNREACHABLE: "Web araması bu kez çalışmadı: arama hizmetleri yanıt vermedi.",
    },
    "zh": {
        BLOCKED: ("这次网页搜索没有得到结果：搜索服务要求验证提问者是真人，而 StarkLLM 不会代为完成这类验证。"),
        UNREACHABLE: "这次网页搜索未能成功：搜索服务没有回应。",
    },
    "ja": {
        BLOCKED: ("今回のウェブ検索では結果が得られませんでした。検索サービスが人間による質問かどうかの確認を求めましたが、StarkLLM はこうした確認には応答しません。"),
        UNREACHABLE: "今回はウェブ検索ができませんでした。検索サービスから応答がありませんでした。",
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


def _rule(reason, documents: bool, available: bool) -> str:
    """documents: the question names documents; available: the user has some."""
    return ("" if reason else _SAY_SO) + _DOCUMENTS if documents else (_OTHERWISE if available else "") + _GENERAL


def section(reason, documents: bool, available: bool = False) -> str:
    """The web part of the prompt without results; reason: False when the search worked and found nothing."""
    return f"\n{prompt_labels.WEB}\n{_FAILED if reason else _NOTHING}{_rule(reason, documents, available)}\n"


def reminder(reason, documents: bool, available: bool = False) -> str:
    """The same as the last thing a small model reads before it answers (round 5: it named only the documents)."""
    if documents and not reason:
        return ("A web search was made for this question and found nothing about it. If the documents do not answer it either, "
                "say both things: that it is not in the documents and that the web search found nothing about it either. Do not "
                "quote any instruction and do not invent an answer.")
    if not documents:  # the section above says the rest; an easy question must not turn into one about a failed search
        return "The web search gave no results: answer the question from general knowledge, as without it. Do not quote any instruction."
    return f"{_FAILED}{_rule(reason, documents, available)} Do not quote any instruction."
