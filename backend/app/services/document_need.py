"""Whether a turn of a chat needs the letters: none, a few passages, or the search as before (api/chat.py).

Test laptop, 20 Dec 2026 (next1 build, gemma4:e4b, a German 32-turn budget chat; the workspace also held letters): the
letter search ran on every turn ("Retrieval plan: best | window=32768 k=24"), so each prompt carried 3,500 to 6,000
tokens of letter passages next to 44 to 357 tokens of chat. The small model read the letters and not the chat: "I could not
find the budget in your documents", the budget asked for again at turn 31, 2 of 7 end checks (qwen3:14b: 6 of 7). Now:

- NONE: a turn about the conversation itself searches no letter. Such a turn names no document and the chat before it
  answers it: chat_reference.answers (what we decided, what is left, the total of the amounts the user gave), a question
  about what the user said or told ("Welche Miete habe ich dir genannt?", RECALL below), or a short thanks or greeting.
- FEW: in a longer chat, a question whose words the user's own earlier messages hold together with a figure or a date
  ("Wie viel kostet unser Gas jetzt im Monat?" after "Gas 118 Euro") gets the FEW_PASSAGES best passages only, without
  neighbours: a letter about the same thing is still found, and the chat is not buried under it.
- FULL: everything else, as before. A question that names a letter, a file or the documents, a follow-up of an answer
  from the letters, "this letter" right after an upload, or a payment overview over all letters always gets the search.

When unsure the answer is FULL; the chat keeps its share of the window all the same (context_budget.HISTORY_SHARE), and
the prompt says that the chat is a source too (CHAT_RULE). Rules only, no model call; the ten languages of the app, Arabic
and Persian as escapes (scripts/check-languages.py). Never raises: on any error FULL."""
import logging
import re

from app.services import chat_reference

logger = logging.getLogger(__name__)

NONE, FEW, FULL = "none", "few", "full"
FEW_PASSAGES = 3          # about 750 tokens: the letter about the same thing, not half the window
LONG_CHAT = 6             # earlier messages of the user from which FEW applies
MESSAGES = 200
SMALL_TALK_WORDS = 6

# the system prompt, in every mode: what the user said in this chat is a source too
CHAT_RULE = ("- The earlier messages of this chat are the user's own information and count as a source, just like the "
             "documents: amounts, dates, names and plans the user gave here. When the chat already answers the question, answer "
             "from the chat (you may say that it is from this conversation); never say that it is not in the documents and never "
             "ask for it again. Where the user corrected something, the newest message counts.\n")

# what the user said, told or gave earlier: "what did I tell you", "Welche Miete habe ich dir genannt?"
RECALL = re.compile("|".join((
    r"\bwhat (?:did|have) i (?:just )?(?:say|said|tell|told|mention|mentioned|write|written|give|given)\b",
    r"\b(?:did|have) i (?:already )?(?:say|said|tell|told|mention|mentioned)\b|\bi (?:told|gave) you\b|\bremind me what\b|"
    r"\bdo you (?:still )?remember\b",
    r"\b(?:was|wie ?viel|welche[nrs]?|wann|wo|wie) (?:\w+ )?(?:habe|hatte) ich (?:dir|ihnen|euch)\b|"
    r"\bhabe ich (?:dir|ihnen|euch) (?:\w+ ){0,4}(?:gesagt|genannt|erzählt|geschrieben|gegeben|mitgeteilt)\b|"
    r"\b(?:erinnerst du dich|erinnern sie sich|weißt du noch|wissen sie noch)\b",
    r"\b(?:qu'est-ce que je (?:t'|vous )?ai|que (?:t'|vous )?ai-je) (?:dit|donné|écrit)\b|\bje (?:t'|vous )ai (?:dit|donné|écrit|parlé)\b|"
    r"\b(?:tu te souviens|vous vous souvenez)\b",
    r"\b(?:qué|cuánto|cuál) te (?:dije|he dicho|di|he dado|conté)\b|\bte (?:dije|he dicho|conté|di)\b|\b(?:te acuerdas|recuerdas lo que)\b",
    r"\b(?:cosa|quanto|quale) ti ho (?:detto|dato|scritto)\b|\bti ho (?:detto|dato|scritto)\b|\bti ricordi\b",
    r"(?:sana|size) (?:ne |kaç |hangi )?(?:söyledim|demiştim|yazdım|verdim)|hatırlıyor musun",
    r"我(?:跟你|对你|刚才|之前)?(?:说过|说的|告诉过你|告诉你的|提到过)|你还记得",
    r"(?:私|わたし)が(?:言った|話した|伝えた|書いた)|覚えています?か|覚えてる",
    "\u0642\u0644\u062a \u0644\u0643|\u0645\u0627\u0630\u0627 \u0642\u0644\u062a|\u0647\u0644 \u062a\u062a\u0630\u0643\u0631|\u0623\u062e\u0628\u0631\u062a\u0643",
    "\u0686\u06cc \u06af\u0641\u062a\u0645|\u0686\u0647 \u06af\u0641\u062a\u0645|\u0628\u0647 \u062a\u0648 \u06af\u0641\u062a\u0645|\u0628\u0647\u062a \u06af\u0641\u062a\u0645|"
    "\u06cc\u0627\u062f\u062a \u0647\u0633\u062a|\u06af\u0641\u062a\u0647 \u0628\u0648\u062f\u0645",
)), re.IGNORECASE)

# a short thanks, yes or greeting with no question in it
_SMALL_TALK = re.compile("|".join((
    r"^(?:thanks?|thank you|ok(?:ay)?|great|perfect|fine|good|hello|hi|good (?:morning|evening|night)|bye)\b",
    r"^(?:danke|vielen dank|super|prima|gut|okay|alles klar|perfekt|hallo|guten (?:morgen|tag|abend)|tschüss)\b",
    r"^(?:merci|d'accord|parfait|bien|bonjour|bonsoir|salut)\b",
    r"^(?:gracias|vale|perfecto|bien|hola|buenos días|buenas)\b",
    r"^(?:grazie|va bene|perfetto|bene|ciao|buongiorno|buonasera)\b",
    r"^(?:teşekkür|teşekkürler|sağ ol|tamam|harika|merhaba|günaydın)",
    r"^(?:谢谢|好的|好|你好|明白了|知道了)",
    r"^(?:ありがとう|了解|わかりました|分かりました|こんにちは|おはよう)",
    "^(?:\u0634\u0643\u0631\u0627|\u0634\u0643\u0631\u064b\u0627|\u062d\u0633\u0646\u0627|\u062d\u0633\u0646\u064b\u0627|\u0645\u0631\u062d\u0628\u0627|\u0645\u0645\u062a\u0627\u0632)",
    "^(?:\u0645\u0645\u0646\u0648\u0646|\u0645\u0631\u0633\u06cc|\u0645\u062a\u0634\u06a9\u0631\u0645|\u0628\u0627\u0634\u0647|\u0633\u0644\u0627\u0645|\u0639\u0627\u0644\u06cc)",
)), re.IGNORECASE)
# letter words the two lists above do not have
_MORE_DOCUMENTS = re.compile(r"\b(?:brief|briefe|briefen|briefs|unterlagen?|mahnung|kündigung|notice|lease|receipt|scan|"
                             r"courriers?|papiers|lettere|carte)\b|\u0646\u0627\u0645\u0647", re.IGNORECASE)
_ASKS = re.compile(r"[?\uff1f\u061f]")


def small_talk(message: str) -> bool:
    """A short thanks, yes or greeting with no question in it."""
    text = (message or "").strip().lower()
    return bool(text) and not _ASKS.search(text) and len(text.split()) <= SMALL_TALK_WORDS and bool(_SMALL_TALK.search(text))


def names_documents(message: str) -> bool:
    """A letter, bill, contract, file or the documents named, in any of the ten languages."""
    from app.services import source_quality
    from app.services.chat_pipeline import intent
    return intent.names_documents(message) or source_quality.names_documents(message) or bool(_MORE_DOCUMENTS.search(message or ""))


def route(message: str, rows: list, *, names_documents: bool, chat_answers: bool) -> str:
    """NONE, FEW or FULL for a question and the chat before it (rows: messages with .role and .content, oldest first)."""
    if names_documents or not rows:
        return FULL
    if chat_answers or RECALL.search(message or "") or small_talk(message):
        return NONE
    from app.services import earlier_messages
    if sum(1 for r in rows if r.role == "user") >= LONG_CHAT and earlier_messages.holds_values(rows, message):
        return FEW
    return FULL


def _earlier(ct) -> list:
    """The messages of this chat before the question, oldest first; [] without a chat."""
    from app.db import models
    if not getattr(ct, "chat_obj", None) or not getattr(ct, "question_id", None):
        return []
    rows = (ct.db.query(models.Message).filter(models.Message.chat_id == ct.chat_obj.id, models.Message.id < ct.question_id)
            .order_by(models.Message.id.desc()).limit(MESSAGES).all())
    return rows[::-1]


def decide(ct) -> str:
    """What this turn needs of the letters. FULL for a tool result, a page, an answer to a letter question, "this letter"."""
    try:
        req = ct.req
        if (getattr(ct, "tool_result_turn", False) or not req.chat_id or getattr(req, "use_web_search", False)
                or ct.is_rag_intent or ct.matched_filepaths or getattr(ct, "fresh_names", None)):
            return FULL
        need = route(req.message, _earlier(ct), names_documents=names_documents(req.message), chat_answers=chat_reference.answers(ct))
        if need != FULL:
            logger.info(f"Retrieval: {need} (the question is about this chat)")
        return need
    except Exception as e:
        logger.warning(f"document need not checked: {e}")
        return FULL
