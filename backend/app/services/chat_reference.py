"""A question that the chat itself answers is no question about the documents (api/chat.py, source_quality.py).

German 32-turn chat, 20 Dec 2026 (a kitchen plan; the workspace also held letters): 8 of 32 answers began with "In Ihren
Dokumenten keine Informationen ...", then gave the sum of two earlier turns or what had been decided. Two notices of the
app told the model to say so: "NO GOOD SOURCE" (source_quality.no_good_source: any question with "unser", "mein" ... and no
good passage) and "NOT IN THE DOCUMENTS" (letter_checks._terms_missing: every German noun of six letters that no document
holds, such as "Arbeitsplatte"). Both are right for a question about the documents and wrong for one that points back at the
chat. Now
- a question that names the conversation ("we decided", "earlier", "in this chat", "you said") or asks for what is left or for a
  total while the user has given amounts in this chat ("Wie viel bleibt dann?") gets neither notice, unless it names a
  document ("What did we agree in the contract?" stays a document question);
- a word that the chat itself already uses is never reported as missing from the documents.

Ten languages; Arabic and Persian as escapes (scripts/check-languages.py). Never raises: without the chat, the notices stay."""
import logging
import re
from typing import List

logger = logging.getLogger(__name__)
MESSAGES = 200
MAX_TOLD = 60000          # characters

# the conversation named: what we decided, said, "earlier", "above", "this chat"
_BACK = re.compile("|".join((
    r"\b(?:we|i|you)\s+(?:\w+\s+){0,2}(?:decided|agreed|discussed|planned|chose|settled|said|wrote|mentioned|noted)\b",
    r"\b(?:earlier|just now|a moment ago|above|previously|in this (?:chat|conversation)|our (?:chat|conversation|plan|decision))\b",
    r"\b(?:wir|ich|du|ihr)\s+(?:\w+\s+){0,3}(?:entschieden|beschlossen|besprochen|vereinbart|festgelegt|ausgemacht|geplant|gesagt|erwähnt|notiert|gewählt)\b",
    r"\b(?:haben|hatten|hast|habe|hatte)\s+(?:wir|du|ich)\s+(?:\w+\s+){0,3}(?:entschieden|beschlossen|besprochen|vereinbart|festgelegt|ausgemacht|geplant|gesagt|erwähnt|notiert|gewählt)\b",
    r"\b(?:vorhin|weiter oben|zuvor|in diesem (?:chat|gespräch|verlauf)|unser(?:em|e|en)? (?:gespräch|chat|plan|entscheidung))\b",
    r"\b(?:nous|j'ai|on|tu as|vous avez)\s+(?:\w+\s+){0,2}(?:décidé|convenu|discuté|dit|prévu|choisi|fixé)\b",
    r"\b(?:tout à l'heure|plus haut|ci-dessus|précédemment|dans (?:ce|cette) (?:chat|conversation|discussion)|notre (?:conversation|discussion|plan|décision))\b",
    r"\b(?:decidimos|acordamos|hablamos|dijimos|dijiste|te dije|planeamos|elegimos|hemos (?:decidido|acordado|hablado|dicho))\b",
    r"\b(?:antes|arriba|hace un momento|en este (?:chat|conversación)|nuestra (?:conversación|decisión)|nuestro plan)\b",
    r"\b(?:abbiamo|ho|hai)\s+(?:\w+\s+){0,2}(?:deciso|concordato|discusso|detto|pianificato|scelto|stabilito)\b",
    r"\b(?:poco fa|sopra|in questa (?:chat|conversazione)|nostra (?:conversazione|decisione)|nostro piano)\b",
    r"(?:karar verdik|kararlaştırdık|konuştuk|anlaştık|planladık|seçtik|söyledim|söyledin|demiştin)",
    r"(?:az önce|yukarıda|daha önce|bu (?:sohbet|konuşma)|sohbetimiz|konuşmamız)",
    r"我们(?:决定|商量|讨论|约定|确定|计划|选)|刚才|上面|这次(?:聊天|对话)|你(?:说过|刚说)|我(?:说过|刚说)",
    r"(?:決め|決定し|話し合|相談し|約束し|計画し|選ん)(?:た|ました)|さっき|先ほど|上記|このチャット|この会話|言いました|おっしゃ",
    "\u0642\u0631\u0631\u0646\u0627|\u0627\u062a\u0641\u0642\u0646\u0627|\u0646\u0627\u0642\u0634\u0646\u0627|\u062e\u0637\u0637\u0646\u0627|\u0627\u062e\u062a\u0631\u0646\u0627|\u0642\u0644\u062a \u0644\u0643|"
    "\u0642\u0628\u0644 \u0642\u0644\u064a\u0644|\u0623\u0639\u0644\u0627\u0647|\u0641\u064a \u0647\u0630\u0647 (?:\u0627\u0644\u0645\u062d\u0627\u062f\u062b\u0629|\u0627\u0644\u062f\u0631\u062f\u0634\u0629)|\u0645\u062d\u0627\u062f\u062b\u062a\u0646\u0627",
    "\u062a\u0635\u0645\u06cc\u0645 \u06af\u0631\u0641\u062a\u06cc\u0645|\u062a\u0648\u0627\u0641\u0642 \u06a9\u0631\u062f\u06cc\u0645|\u0635\u062d\u0628\u062a \u06a9\u0631\u062f\u06cc\u0645|\u0628\u0631\u0646\u0627\u0645\u0647 \u0631\u06cc\u062e\u062a\u06cc\u0645|\u0627\u0646\u062a\u062e\u0627\u0628 \u06a9\u0631\u062f\u06cc\u0645|"
    "\u0686\u0646\u062f \u0644\u062d\u0638\u0647 \u067e\u06cc\u0634|\u062f\u0631 \u0627\u06cc\u0646 (?:\u06af\u0641\u062a\u06af\u0648|\u0686\u062a)|\u06af\u0641\u062a\u06af\u0648\u06cc \u0645\u0627",
)), re.IGNORECASE)
# a total or what is left of the amounts the user gave: only when the user gave amounts in this chat
_TOTAL = re.compile("|".join((
    r"\b(?:how much (?:is |are )?(?:left|remaining|over)|what(?:'s| is) left|in total|altogether|all together|the sum|remains?)\b",
    r"\b(?:wie ?viel(?:e)? (?:bleibt|bleiben|ist übrig|sind übrig)|übrig|insgesamt|zusammen|in summe|gesamtsumme|die summe|gesamt)\b",
    r"\b(?:combien (?:reste|restent)|il reste|au total|en tout|la somme|ensemble)\b",
    r"\b(?:cuánto (?:queda|quedan|sobra)|en total|la suma|en conjunto|el resto)\b",
    r"\b(?:quanto (?:resta|rimane|avanza)|in totale|la somma|insieme|il resto)\b",
    r"(?:ne kadar (?:kaldı|kalıyor|kalır)|toplam|kalan|geriye)",
    r"还剩|剩下|剩余|总共|一共|合计|总计|加起来",
    r"残り|合計|全部で|合わせて",
    "\u0643\u0645 (?:\u064a\u062a\u0628\u0642\u0649|\u062a\u0628\u0642\u0649|\u0628\u0642\u064a)|\u0627\u0644\u0645\u062a\u0628\u0642\u064a|\u0627\u0644\u0625\u062c\u0645\u0627\u0644\u064a|\u0627\u0644\u0645\u062c\u0645\u0648\u0639|\u0645\u062c\u0645\u0648\u0639",
    "\u0686\u0642\u062f\u0631 (?:\u0645\u06cc[\u200c ]?\u0645\u0627\u0646\u062f|\u0645\u0627\u0646\u062f\u0647|\u0628\u0627\u0642\u06cc)|\u0628\u0627\u0642\u06cc[\u200c ]?\u0645\u0627\u0646\u062f\u0647|\u062f\u0631 \u0645\u062c\u0645\u0648\u0639|\u0631\u0648\u06cc \u0647\u0645 \u0631\u0641\u062a\u0647|\u0645\u062c\u0645\u0648\u0639",
)), re.IGNORECASE)
_WORD = re.compile(r"[^\W\d_]{4,}")


def _earlier(ct) -> List[tuple]:
    """(role, text) of the messages of this chat before the question, newest first; [] when there is no chat."""
    from app.db import models
    if not ct.chat_obj or not getattr(ct, "question_id", None):
        return []
    rows = (ct.db.query(models.Message.role, models.Message.content)
            .filter(models.Message.chat_id == ct.chat_obj.id, models.Message.id < ct.question_id)
            .order_by(models.Message.id.desc()).limit(MESSAGES).all())
    return [(r, t or "") for r, t in rows]


def answers(ct) -> bool:
    """The question points back at this chat, and names no document."""
    try:
        from app.services import source_quality
        message = (ct.req.message or "").lower()
        if source_quality.names_documents(message):
            return False
        if _BACK.search(message):
            return bool(_earlier(ct))
        return bool(_TOTAL.search(message)) and any(re.search(r"\d", t) for r, t in _earlier(ct) if r == "user")
    except Exception as e:
        logger.warning(f"chat reference not checked: {e}")
        return False


def unseen(ct, terms: List[str]) -> List[str]:
    """The terms that the question names and no earlier message of this chat holds: only these can be missing from the
    documents. None at all when the chat itself answers."""
    if not terms:
        return terms
    try:
        if answers(ct):
            return []
        said = " ".join(t for _, t in _earlier(ct)).lower()
        return [t for t in terms if t.lower() not in said]
    except Exception as e:
        logger.warning(f"words of the chat not checked: {e}")
        return terms


def told(ct) -> str:
    """What the user wrote earlier in this chat, newest first, for the sources line: a figure or word of it is no sign that a
    document was used (answer_sources.py). "" without a chat."""
    try:
        return "\n".join(t for r, t in _earlier(ct) if r == "user")[:MAX_TOLD]
    except Exception as e:
        logger.warning(f"what the user told not read: {e}")
        return ""
