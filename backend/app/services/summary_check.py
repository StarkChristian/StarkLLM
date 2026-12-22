"""A chat's running summary checked against the messages it was made from (chat_compaction.py), by the program and not by
a model: a summary stands in for what the user said, so one wrong figure in it becomes "what the user said".

checked() goes over the text the model wrote:
1. every account number, date, time, code, amount and number in it must stand in the messages or in the summary before.
   One that does not is marked "(?)" and never replaced: it may be worked out. Only an account number or a code is put
   right, when it is a copy of one of the messages with a wrong figure, and else taken out; and a figure in a line that is
   the user's own sentence word for word;
2. a correction of the user in plain words ("not 850 but 870") is carried into a line that still has the old value for the
   same thing in the same unit, and else stands in a line of its own (summary_corrections.py);
3. a value the user gave that the summary lost comes back with the user's own sentence, unless the user replaced it later;
4. warnings stay: the lines of the WARNINGS section so far, and one line for every scam the app warned about (or the
   answer named) in the folded messages. An account number that stands only in such a message is no fact of the user and moves to the warnings;
5. the user's lasting rules ("never tell her about the cat", "always answer in German") stand in the standing instructions
   until the user takes them back (summary_wishes.py);
6. a date or an amount only an answer gave, with no document behind it, was worked out by the model and is no fact: it is
   marked "(?)" and leaves the facts ("six weeks before 31 May", answered as 30 April, stayed in a summary as a deadline).
   Beside a date from the user or a document for the same thing it goes (summary_dates.py), and an amount from before a
   correction gives way to the one worked out after it (summary_totals.py);
7. "not yet given" for what the user did tell, an advice taken for a decision and a wrong name of a number go (summary_remarks.py);
8. the text is brought to the room a summary has (summary_sections.shorten).
"""
import json
import logging
import re
from datetime import date
from typing import List, NamedTuple, Optional

from app.services import chat_values as cv
from app.services import date_pairs, pasted_texts, relative_days, summary_corrections, summary_dates, summary_people, summary_remarks, summary_tidy
from app.services import summary_totals, summary_wishes
from app.services import summary_sections as sec

logger = logging.getLogger(__name__)

DOCUMENTS = "DOCUMENTS AND FILES"
USER, OTHER = 2, 1          # how much a place counts: what the user said (or the summary so far), any other message
MAX_PER_MESSAGE = 8         # sentences brought back from one message (a pasted letter has many figures)
MAX_BACK = 24               # and from all the messages of one fold
SENTENCE_CHARS = 240
UNSURE = "(?)"
OPEN = "OPEN QUESTIONS"
EXCERPT_CHARS = 80
SLIP_WORDS = 3              # words a sentence needs to be known as the user's own
ASKED_AGAIN = 1            # messages after a pasted text that are still about it
FEW_WORDS = 5              # a sentence with so few words of its own may need the one in front of it

# words that announce a correction, and words that stand between or around an old and a new value. Arabic and Persian escaped
_CORRECTS = re.compile(
    r"\b(?:correction|correct(?:ed|ing)?|actually|sorry|wrong|mistake|instead|changed|no longer"
    r"|korrektur|korrigier\w*|eigentlich|doch|entschuldigung|falsch|stattdessen|ge\u00e4ndert|vertan"
    r"|en fait|d\u00e9sol\u00e9e?|erreur|tromp\u00e9e?|plut\u00f4t|chang\u00e9"
    r"|correcci\u00f3n|en realidad|perd\u00f3n|equivoqu\u00e9|error|cambiado"
    r"|correzione|in realt\u00e0|scusa|sbagliat[oa]|errore|cambiat[oa]"
    r"|d\u00fczeltme|asl\u0131nda|pardon|yanl\u0131\u015f|de\u011fi\u015fti)\b"
    r"|\u66f4\u6b63|\u5176\u5b9e|\u641e\u9519|\u8bf4\u9519|\u6539\u6210|\u6539\u4e3a|\u8a02\u6b63|\u5b9f\u306f|\u9593\u9055|\u5909\u66f4|\u5909\u308f"
    r"|\u062a\u0635\u062d\u064a\u062d|\u0641\u064a \u0627\u0644\u0648\u0627\u0642\u0639|\u0622\u0633\u0641|\u062e\u0637\u0623|\u062a\u063a\u064a\u0631"
    r"|\u0627\u0635\u0644\u0627\u062d|\u062f\u0631 \u0648\u0627\u0642\u0639|\u0628\u0628\u062e\u0634\u06cc\u062f|\u0627\u0634\u062a\u0628\u0627\u0647|\u0639\u0648\u0636",
    re.IGNORECASE)
_NOT_BEFORE = re.compile(  # right in front of the old value: "not 850", "statt 850", "\u0628\u0647 \u062c\u0627\u06cc"
    r"(?:\b(?:not|instead of|rather than|nicht(?: mehr)?|statt|anstatt|pas|au lieu d[eu]|non(?: pi\u00f9)?|no|en vez de|en lugar de|invece di|anzich\u00e9)"
    r"|\u4e0d\u662f|\u800c\u4e0d\u662f|\u4e0d\u518d\u662f|\u0644\u064a\u0633|\u0628\u062f\u0644 \u0645\u0646|\u0628\u062f\u0644\u0627 \u0645\u0646|\u0646\u0647|\u0628\u0647 \u062c\u0627\u06cc)[^\d.;\n]{0,14}$", re.IGNORECASE)
_NOT_AFTER = re.compile(  # right behind it: "850 de\u011fil", "850\u3067\u306f\u306a\u304f"
    r"^[^\d.;\n]{0,10}(?:de\u011fil|yerine|\u3067\u306f\u306a\u304f|\u3058\u3083\u306a\u304f|\u0646\u06cc\u0633\u062a|\u0646\u0628\u0648\u062f|\u0628\u0644(?!\w))"
    r"|^[^\d.;,\u060c\n]{0,14}(?<!\w)\u0646\u0647\s*[,\u060c]", re.IGNORECASE)       # Persian "31 years no, 33 years"
# "please never ...", the user's own order; Persian and Arabic escaped
_NEVER = re.compile(
    r"\b(?:never(?! (?:mind|been|had|seen|heard|knew|was|were|did))|nie(?:mals)?|unter keinen umst\u00e4nden|auf keinen fall|jamais|nunca|jam\u00e1s|non \w+ mai|mai pi\u00f9|asla)\b"
    r"|\u5343\u4e07\u4e0d\u8981|\u7edd\u5bf9\u4e0d\u8981|\u6c38\u8fdc\u4e0d\u8981|\u6c7a\u3057\u3066|\u7d76\u5bfe\u306b"
    r"|\u0647\u06cc\u0686 ?\u200c?\u0648\u0642\u062a|\u0647\u0631\u06af\u0632|\u0644\u0627 [^.\n]{0,40}\u0623\u0628\u062f\u0627", re.IGNORECASE)
_ORDER = re.compile(   # spoken to the assistant: "please", or the sentence (or what follows a colon) starts with the order
    r"\b(?:please|bitte|s'il te pla\u00eet|s'il vous pla\u00eet|stp|por favor|per favore|l\u00fctfen)\b|\u8bf7|\u304f\u3060\u3055\u3044"
    r"|\u0644\u0637\u0641\u0627|\u0645\u0646 \u0641\u0636\u0644\u0643|(?:^|[:\uff1a] ?)(?:(?!(?:ich|wir|er|sie|es)\b)\w+ (?:\w+ ){0,4}niemals|never(?! mind)|(?:erw\u00e4hn|sag|schreib|nenn|verrat|sprich|erz\u00e4hl|gib|mach|verwend|benutz|frag)\w* (?:\w+ ){0,4}nie|ne \w+ jamais|jamais|nunca|non \w+ mai|asla|\u0647\u06cc\u0686 ?\u200c?\u0648\u0642\u062a|\u0647\u0631\u06af\u0632"
    r"|\u5343\u4e07\u4e0d\u8981|\u7edd\u5bf9\u4e0d\u8981|\u6c38\u8fdc\u4e0d\u8981|\u6c7a\u3057\u3066|\u7d76\u5bfe\u306b|\u0644\u0627 )|\bnever mention it\b", re.IGNORECASE)
MAX_WISH_MESSAGE = 400     # a wish stands in a message the user typed, never in a pasted letter
_SENTENCE = re.compile(r"(?<=[^\d\s][.!?])\s+|(?<=\d{4}[.!?])\s+|(?<=\d[!?])\s+|(?<=[\u3002\uff01\uff1f\u061f])\s*|\n+")
_ABBREVIATION = re.compile(r"(?:^|\W)\w{1,3}\.$")
_QUESTION = re.compile(r"[?\uff1f\u061f]\s*$")
_ASKS = re.compile(r"[?\uff1f\u061f]")
_WORD = re.compile(r"[^\W\d_]+")
_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")
_FILLER = set("the and for with that this from have has was are our you your will not but der die das und ist mit von den dem ein "
              "eine ich wir sie ihr nicht les des une est pour avec que qui pas los las una por para con del che per non il la le "
              "el al di da de du im am an zu bir bir ve bu i\u00e7in ile my is it to of in on at we me so now new today neu neue neuer jetzt nouveau nouvelle "
              "maintenant nuevo nueva ahora nuovo nuova adesso yeni simdi".split())


class Said(NamedTuple):
    text: str           # one sentence, or a line of the summary so far
    values: list
    weight: int
    order: int
    scam: bool = False
    section: Optional[str] = None   # of the summary so far
    words: frozenset = frozenset()
    pasted: str = ""    # the label of a sentence that stands in a text the user pasted, with the language of the chat
    before: str = ""    # the sentence in front of it in the same paragraph: "My old flat is on Mill Lane. I pay 790 there"


def _said(text, values, *more) -> Said:
    return Said(text, values, *more)._replace(words=frozenset(_about(text, values)))


def _pieces(text: str) -> List[str]:
    out = []
    for piece in _SENTENCE.split(str(text or "")):
        piece = (piece or "").strip()
        if not piece:
            continue
        if out and _ABBREVIATION.search(out[-1]) and len(out[-1]) < SENTENCE_CHARS:
            out[-1] = f"{out[-1]} {piece}"
        else:
            out.append(piece)
    return out


def _words(text: str) -> set:
    """The words that say what a sentence is about, shortened so that endings do not matter; pairs of characters in
    Chinese and Japanese."""
    out = set()
    for w in _WORD.findall(str(text or "").lower()):
        if _CJK.search(w):
            out |= {w[i:i + 2] for i in range(len(w) - 1)}
        elif len(w) > 2 and w not in _FILLER:
            out.add(w[:4])
    return out


def _about(text: str, values: list) -> set:
    """_words without the values themselves: "850 euros" and "60 euros" are not about the same thing."""
    for v in sorted(values, key=lambda v: -v.start):
        text = text[:v.start] + " " + text[v.end:]
    return _words(text)


def _clip(piece: str, at: int = 0) -> str:
    """At most SENTENCE_CHARS of a long sentence, around the place `at`."""
    piece = " ".join(piece.split())
    if len(piece) <= SENTENCE_CHARS:
        return piece
    start = max(0, min(at - SENTENCE_CHARS // 2, len(piece) - SENTENCE_CHARS))
    return ("\u2026 " if start else "") + piece[start:start + SENTENCE_CHARS].strip() + " \u2026"


# ------------------------------------------------------------------------------------------------ what was said

def app_warnings(row) -> list:
    """The scam warnings the app put above an answer (the red box), from the answer's saved sources."""
    try:
        found = (json.loads(getattr(row, "sources", None) or "{}") or {}).get("warnings") or []
        return [w for w in found if isinstance(w, dict) and w.get("kind") == "scam_signs"]
    except (TypeError, ValueError, AttributeError):
        return []


class Turn(NamedTuple):
    """A message of the fold, or one part of a very long one."""
    text: str
    user: bool               # written by the user (not a tool result, not an answer)
    scam: bool = False       # the app called this pasted message a scam
    warnings: tuple = ()     # the scam warnings above this answer
    asked: str = ""          # the question of this answer
    alone: bool = False      # an answer with no tool result or web page behind it: its figures are the user's, a passage's or its own
    passages: tuple = ()     # the passages of documents the answer was given
    pasted: tuple = ()       # the lines of the message that were pasted (pasted_texts.py)
    day: Optional[date] = None      # when it was written: the "today" the answers speak of


# "it is not a scam", "no sign of fraud": the denial in a sentence. Arabic, Persian, Chinese and Japanese escaped
_DENIES = re.compile(r"\b(?:not?|isn't|without|nicht|kein\w*|ohne|pas|aucun\w*|sans|sin|ning\u00fan\w*|non|nessun\w*|senza|de\u011fil\w*|yok)\b"
                     r"|\u4e0d\u662f|\u6ca1\u6709|\u5e76\u975e|\u306a\u3044|\u3042\u308a\u307e\u305b\u3093|\u0644\u064a\u0633|\u0644\u0627 \u062a\u0648\u062c\u062f|\u0646\u06cc\u0633\u062a|\u0646\u062f\u0627\u0631\u062f", re.IGNORECASE)


# how qwen3 writes "scam" in a Persian or Arabic answer
_SCAM_LOAN_WORD = re.compile("(?<!\\w)(?:\u0627?\u0633\u06a9\u0645|\u0633\u0643\u0627\u0645|\u0627\u0633\u06a9\u0627\u0645)(?!\\w)")


def _called_scam(question: str, answer: str) -> bool:
    """The answer calls the message the user pasted a scam, where the app's own check was not sure (no red box)."""
    from app.services import pasted_scam
    if not pasted_scam.pasted(question):
        return False
    said = [p for p in _pieces(answer) if pasted_scam.SCAM_QUESTION.search(p) or _SCAM_LOAN_WORD.search(p)]
    return bool(said) and not _claimed(answer, said[0]) and not _DENIES.search(said[0])


def _claimed(answer: str, sentence: str) -> bool:
    """The answer says "it is genuine" up to this sentence; a later "ask the office whether it is legitimate" takes nothing back."""
    from app.services import genuine_claim
    said = genuine_claim.CLAIM.search(_DOUBTS.sub(lambda m: " " * len(m[0]), answer))       # "not sure this is genuine" is no claim
    return bool(said) and said.start() < answer.find(sentence) + len(sentence)


# an answer that only doubts a pasted message: "looks suspicious", "seems to be a fake", "cannot be trusted", "I am not sure it is genuine", "do not click the link"
_DOUBTS = re.compile(
    r"\b(?:suspicious|phishing|dubious|fake|bogus|untrustworthy|(?:can(?:no|')t|should not|not) be trusted|not trustworthy|"
    r"gefälscht\w*|unecht\w*|nicht (?:echt|vertrauenswürdig)|faux (?:message|mail|sms)|frauduleu\w*|pas (?:digne de confiance|fiable)|"
    r"fals[oa]s?|no es (?:fiable|de fiar)|fasull\w*|fraudolent\w*|non (?:è )?(?:affidabile|attendibile)|sahte\w*|güvenilir değil|"
    r"not (?:sure|certain)[^.!?]{0,60}(?:genuine|real|legitimate)|verdächtig\w*|unseriös\w*|dubios\w*|"
    r"nicht (?:sicher|klar)[^.!?]{0,60}\becht|suspect\w*|hameçonnage|douteu\w*|pas (?:sûre?|certaine?)[^.!?]{0,60}(?:authentique|vrai)|"
    r"sospechos\w*|dudos\w*|no (?:estoy segur[oa]|es seguro)[^.!?]{0,60}(?:auténtic|real)\w*|sospett\w*|non (?:sono sicur[oa]|è certo)[^.!?]{0,60}(?:autentic|ver)\w*|"
    r"şüpheli\w*|oltalama\w*)|可疑|钓鱼|不确定[^。]{0,20}真|怪しい|不審|フィッシング|本物かどうか|\u0645\u0634\u0628\u0648\u0647|\u0645\u0631\u064a\u0628|\u062a\u0635\u064a\u062f|\u0645\u0634\u06a9\u0648\u06a9|\u0641\u06cc\u0634\u06cc\u0646\u06af|"
    r"伪造|冒充|假(?:冒|的|短信|邮件|消息)|不可信|偽(?:の|物|メール)|なりすまし|信用できな|信頼できな|"
    "\u0645\u0632\u064a\u0641|\u0645\u0632\u0648\u0631|\u063a\u064a\u0631 (?:\u0645\u0648\u062b\u0648\u0642|\u062d\u0642\u064a\u0642\u064a)|\u0644\u0627 \u064a\u0645\u0643\u0646 \u0627\u0644\u0648\u062b\u0648\u0642|\u063a\u06cc\u0631\u200c? ?\u0648\u0627\u0642\u0639\u06cc|\u062c\u0639\u0644\u06cc|\u0646\u0627\u0645\u0639\u062a\u0628\u0631|\u0642\u0627\u0628\u0644 \u0627\u0639\u062a\u0645\u0627\u062f \u0646\u06cc\u0633\u062a|\u0646\u0645\u06cc\u200c?\u062a\u0648\u0627\u0646 [^.!\u061f]{0,20}\u0627\u0639\u062a\u0645\u0627\u062f", re.IGNORECASE)
_HANDS_OFF = re.compile(
    r"\b(?:do not|don't|never) (?:click|open|tap|enter|give|reply|pay|confirm|send)|\b(?:klick|öffne|gib|geben sie|klicken sie|antworte|zahle|bestätige)\w*[^.!?]{0,60}\b(?:nicht|nie|niemals|keine?)\b|"
    r"\bne (?:clique|cliquez|donne|donnez|réponds|répondez|paie|payez|saisis|saisissez)\w*[^.!?]{0,20}(?:pas|jamais)|\bno (?:hagas? clic|pulses?|des|dé|respondas?|pagues?|introduzcas?)\b|"
    r"\bnon (?:cliccare|clicchi|aprire|dare|inserire|rispondere|pagare|paghi|inserisca)\b|\b(?:tıkla|gir|öde|ver|yanıtla|paylaş)(?:ma|me)(?:yın|yin)\b|"
    r"(?:不要|别|切勿)(?:点击|点|打开|输入|提供|回复|付款)|(?:クリック|入力|開か|返信|支払)\w{0,3}ないで|\u0644\u0627 (?:\u062a\u0636\u063a\u0637|\u062a\u0646\u0642\u0631|\u062a\u0641\u062a\u062d|\u062a\u062f\u062e\u0644|\u062a\u0639\u0637|\u062a\u0631\u062f|\u062a\u062f\u0641\u0639)|"
    r"(?:\u06a9\u0644\u06cc\u06a9|\u0628\u0627\u0632|\u0648\u0627\u0631\u062f|\u067e\u0631\u062f\u0627\u062e\u062a) \u0646(?:\u06a9\u0646|\u06a9\u0646\u06cc\u062f|\u06a9\u200c\u0646\u06cc\u062f)", re.IGNORECASE)


_NOTHING = re.compile(r"\b(?:nothing|nichts|rien|nada|niente|nulla|hiçbir)\b", re.IGNORECASE)


# "be careful and give no card number over such links": care, and what it is about, in one sentence
_CAREFUL = re.compile(
    r"\b(?:careful|caution|cautious|no sensitive|vorsicht\w*|keine\w*|prudent\w*|prudence|méfie\w*|aucune?|cuidado|precaución|prudente|ning[uú]n\w*|attenzione|cautela|nessun\w*|dikkat\w*|hiçbir)\b"
    r"|小心|谨慎|警惕|注意|慎重|\u062d\u0630\u0631|\u0627\u062d\u0630\u0631|(?<!\w)\u0644\u0627 |\u0645\u0631\u0627\u0642\u0628(?!\u062a)|\u0627\u062d\u062a\u06cc\u0627\u0637|\u0647\u06cc\u0686", re.IGNORECASE)
_PRIVATE = re.compile(
    r"\b(?:links?|pin|passwor\w*|card (?:number|details)|personal (?:data|details|information)|sensitive|kartennummer|passwort|sensible\w* daten|persönliche\w* daten|"
    r"liens?|mot de passe|numéro de carte|données|enlaces?|contraseña|número de (?:la |su )?tarjeta|datos|password|numero (?:della |di )?carta|dati|"
    r"bağlantı\w*|şifre\w*|kart numara\w*|bilgiler\w*)\b|链接|密码|卡号|リンク|暗証番号|カード番号|\u0631\u0627\u0628\u0637(?![\u0647\u0629])|\u0631\u0642\u0645 \u0627\u0644\u0628\u0637\u0627\u0642\u0629|\u0628\u064a\u0627\u0646\u0627\u062a|\u0644\u06cc\u0646\u06a9|\u0631\u0645\u0632|\u0634\u0645\u0627\u0631\u0647 \u06a9\u0627\u0631\u062a|\u0627\u0637\u0644\u0627\u0639\u0627\u062a", re.IGNORECASE)


_OPEN_OR_PAY = re.compile("click|klick|cliqu|clic|tıkla|点|クリック|pay|zahl|paie|pagu|pagh|pagar|öde|付款|支払|\u062a\u0636\u063a\u0637|\u062a\u0646\u0642\u0631|\u062a\u062f\u0641\u0639|\u06a9\u0644\u06cc\u06a9|\u067e\u0631\u062f\u0627\u062e\u062a", re.IGNORECASE)


def _doubted(question: str, answer: str) -> str:
    """The sentence of the answer that doubts the message the user pasted, or ""."""
    from app.services import pasted_scam
    if not pasted_scam.pasted(question):
        return ""
    for p in _pieces(answer):
        doubt = _DOUBTS.search(p)
        off = _HANDS_OFF.search(p)
        if (off and (_PRIVATE.search(p) or _OPEN_OR_PAY.search(off[0]))) or (_CAREFUL.search(p) and _PRIVATE.search(p)) or (doubt and not _DENIES.search(p[:doubt.start()]) and not _NOTHING.search(p[:doubt.start()])):
            if _claimed(answer, p):
                return ""
            return _clip(p.replace("**", ""), doubt.start() if doubt else 0)
    return ""


def _behind(row) -> tuple:
    """(True when nothing but documents and the chat stood behind this answer, the passages of those documents)"""
    try:
        data = json.loads(getattr(row, "sources", None) or "{}") or {}
        evidence = data.get("evidence") or []
        known = {e.get(k) for e in evidence for k in ("ui", "label")}
        others = [s for k in ("ws", "kb") for s in data.get(k) or [] if s not in known]     # e.g. the summary of a long document
        return not (data.get("web") or data.get("memory") or others), tuple(str(p) for e in evidence for p in e.get("passages") or [])
    except (TypeError, ValueError, AttributeError):
        return False, ()


def turns(rows: list) -> list:
    """The messages (rows of the database, questions and answers) as Turns: what the app warned about stands at the
    answer, so question and answer are read together here, before they are divided over several calls."""
    from app.services.memory_service import is_tool_result
    out, asked, pasted, since = [], "", "", 0
    for i, r in enumerate(rows):
        text = str(r.content or "")
        user = r.role == "user" and not is_tool_result(text)
        warned = tuple(app_warnings(r)) if r.role == "assistant" else ()
        if r.role == "assistant" and not warned and i and _called_scam(str(rows[i - 1].content or "") if rows[i - 1].role == "user" else "", text):
            warned = ({"kind": "scam_signs", "pasted": True},)
            out[-1] = out[-1]._replace(scam=out[-1].user)
        elif r.role == "assistant" and not warned and since <= ASKED_AGAIN and (doubt := _doubted(pasted, text)):
            warned = ({"kind": "scam_signs", "pasted": True, "doubt": doubt, "of": pasted},)    # kept as it was said; the message itself is not judged
        asked = text if user else asked
        if user:    # "Is this real?" in the next message is about the text pasted before it
            pasted, since = (text, 0) if pasted_texts.lines(text) else (pasted, since + 1)
        follows = rows[i + 1] if user and i + 1 < len(rows) else None
        scam = follows is not None and follows.role != "user" and any(w.get("pasted") for w in app_warnings(follows))
        alone, passages = _behind(r) if r.role == "assistant" else (False, ())
        out.append(Turn(text, user, scam, warned, asked, alone, passages, pasted_texts.lines(text) if user else (),
                        relative_days.local_day(getattr(r, "created_at", None))))
    return out


def _sources(old: dict, said_in: list) -> list:
    """Everything the new summary may take a value from: the summary so far, then the messages in their order."""
    from app.services.chat_pipeline.answer_text import answer_language_code
    from app.services.memory_service import addresses_ai
    said = []
    for section, lines in old.items():
        for line in lines:
            found = cv.values(line)
            unsure = [v for v in found if _unsure(line, v)]   # worked out by an answer: never becomes a fact by being copied
            said.append(_said(line, [v for v in found if v not in unsure], USER, 0, section == sec.WARNINGS, section)
                        ._replace(pasted=line if pasted_texts.without_label(line) else ""))
            said += [_said(line, unsure, OTHER, 0)] if unsure else []
    for i, t in enumerate(said_in, 1):
        language = answer_language_code(t.text) if t.pasted else ""
        for line in t.text.splitlines():
            before, bare = "", " ".join(line.split())
            pasted = language if bare and any(bare in p for p in t.pasted) else ""
            for piece in _pieces(line):
                found = cv.values(piece)
                if addresses_ai(piece):
                    before = ""
                    continue
                if found:
                    said.append(_said(piece, found, USER if t.user else OTHER, i, t.scam)._replace(before=before, pasted=pasted))
                before = piece
    return said


def _unsure(line: str, v) -> bool:
    return line[v.end:].lstrip().startswith(UNSURE)


def _worked_out(said_in: list, said: list, told: list) -> list:
    """The dates and amounts that stand only in answers: not in anything the user wrote in the whole chat (told), the
    summary so far, a tool result or a passage the answer was given."""
    given = [v for s in said if s.weight == USER for v in s.values]
    given += [cv.Value("date", ("day", t.day), "", 0, 0, True) for t in said_in if t.day]
    given += [v for t in list(told) + [p for t in said_in for p in t.passages] + [t.text for t in said_in if not t.alone] for v in cv.values(t)]
    own = [v for t in said_in if t.alone for v in cv.values(t.text)] + [v for s in said if s.weight == OTHER and not s.order for v in s.values]
    return [v for v in own if (v.kind == "date" or (v.kind == "num" and v.strong)) and not cv.find(v, given)]


def _mark_worked_out(sections: dict, own: list) -> None:
    """"(?)" behind every value of `own`; a line of the facts with nothing else in it becomes an open question."""
    for section in [s for s in sections if s not in (sec.WARNINGS, sec.STANDING, DOCUMENTS)]:
        out = []
        for line in sections[section]:
            here = [v for v in cv.values(line) if cv.worth_keeping(v)]
            mine = [v for v in here if cv.find(v, own)]
            for v in sorted(mine, key=lambda v: -v.end):
                if not _unsure(line, v):
                    line = f"{line[:v.end]} {UNSURE}{line[v.end:]}"
            if mine and len(mine) == len(here) and section == sec.FACTS:
                sections.setdefault(OPEN, []).append(line)
            else:
                out.append(line)
        sections[section] = out


def _given_up(value, s: Said, said: list) -> bool:
    """The user gave another value for the same thing later: the old one is not brought back."""
    words = s.words
    for later in said:
        if later.weight != USER or later.order <= s.order or later.scam or (later.pasted and not s.pasted):
            continue
        others = [v for v in later.values if v.kind == value.kind]
        if not others or cv.find(value, [v for v in others if not _negated(v, later)]):
            continue
        shared = words & later.words
        half = 0.5 * min(len(words), len(later.words))
        if cv.find(value, others) or (shared and (len(shared) > half or (len(shared) >= half and _CORRECTS.search(later.text)))):
            return True
    return False


def _negated(v, s: Said) -> bool:
    return bool(_NOT_BEFORE.search(s.text[:v.start]) or _NOT_AFTER.search(s.text[v.end:]))


# ------------------------------------------------------------------------------------------------ putting values right

def _copied_wrong(value, said: list, taken: list):
    """The account number or code of the messages that one of the summary is a copy of, with a wrong figure or two; None
    when that is not clear. Only these: nobody works them out. An amount, a date or a number the messages do not have may
    be a sum, a year's rent or the day before a meeting, so it is marked and never replaced (in the recorded chats of
    19 December 2026 nearly every such replacement put a wrong figure in the place of a right one)."""
    alike = []
    for v in (v for s in said if not s.scam for v in s.values if v.kind == value.kind):
        near = cv.likeness(value, v) >= (0.9 if v.kind == "iban" else 0.8) and len(v.key[0]) == len(value.key[0])
        if near and not cv.find(v, taken) and not cv.find(v, alike):
            alike.append(v)
    return alike[0] if len(alike) == 1 else None


def _skeleton(text: str) -> str:
    """A sentence without its figures, capitals, signs and spaces."""
    return re.sub(r"[\W_]+", " ", re.sub(r"\d[\d.,:/\u066b\u066c\u066a-]*", "#", text)).strip().lower().lstrip("# ")


def _slip(value, line: str, said: list):
    """The figure of the user's own sentence when the line is that sentence word for word and only this figure differs:
    a slip in copying, not something worked out. None else."""
    piece = next((p for p in _pieces(line) if value.text in p), "")
    if len(_words(piece)) < SLIP_WORDS:
        return None
    here, found = cv.values(piece), []
    for s in said:
        if s.weight != USER or s.scam or len(s.values) != len(here) or _skeleton(s.text) != _skeleton(piece):
            continue
        other = [(a, b) for a, b in zip(here, s.values) if not cv.same(a, b)]
        if len(other) == 1 and cv.same(other[0][0], value) and other[0][1].kind == value.kind and not cv.find(other[0][1], found):
            found.append(other[0][1])
    return found[0] if len(found) == 1 else None


# "300-word", "600-750": read as a code, but plain numbers
_NUMBERS = re.compile(r"\d+\s?[-\u2013]\s?(?:\d{1,4}|[^\W\d_A-Z]+)")


def _right_line(line: str, said: list, everything: list, taken: list) -> tuple:
    """The line with its wrong values put right or marked; (line, number of changes)."""
    changes = 0
    for v in reversed(cv.values(line)):
        if cv.find(v, everything):
            continue
        if v.kind in ("iban", "code"):
            if _NUMBERS.fullmatch(v.text):
                continue
            good = _copied_wrong(v, said, taken)
            new = good.text if good else UNSURE
        elif good := _slip(v, line, said):
            new = good.text
        elif v.strong and not _unsure(line, v):
            new = f"{v.text} {UNSURE}"
        else:
            continue   # a small number the model counted or wrote as a figure ("two rooms")
        line = line[:v.start] + new + line[v.end:]
        changes += 1
    return line, changes


# ------------------------------------------------------------------------------------------------ what a pasted text says

def _keep_pasted_apart(sections: dict, said: list, said_in: list, told: list) -> None:
    """A line of the facts (or of the wishes) that stands only in a text the user pasted moves to the documents, with its
    label: the figures stay, as what the letter says."""
    from app.services.chat_pipeline.answer_text import answer_language_code
    texts = [(p, answer_language_code(t.text)) for t in said_in for p in t.pasted] + [(s.pasted, "") for s in said if s.pasted and s.section]
    if not texts:
        return
    pasted = [(_words(p), cv.values(p), p, language) for p, language in texts]
    mine = [" ".join(ln.split()) for t in said_in if t.user for ln in t.text.splitlines() if ln.strip() and " ".join(ln.split()) not in t.pasted]
    for t in told:
        body = pasted_texts.lines(t)
        mine += [x for x in (" ".join(ln.split()) for ln in t.splitlines()) if x and x not in body]
    mine += [ln for s in said if s.section and s.section != sec.WARNINGS and not s.pasted for ln in [s.text]]
    mine += [p for t in said_in for p in t.passages]
    own, own_words = [v for ln in mine for v in cv.values(ln)], [_words(ln) for ln in mine]
    for section in (sec.FACTS, sec.STANDING):
        for line in list(sections.get(section, [])):
            values, words = [v for v in cv.values(line) if cv.worth_keeping(v)], _words(line)
            if pasted_texts.without_label(line):
                fits = [(line, "")]
            elif values:
                fits = [] if any(cv.find(v, own) for v in values) else [(p, c) for _, have, p, c in pasted if any(cv.find(v, have) for v in values)]
            else:
                near = max((len(words & w) for w in own_words), default=0)
                fits = [(p, c) for w, _, p, c in pasted if words and len(words & w) >= max(2, 0.7 * len(words)) and len(words & w) > near]
            if fits:
                sections[section].remove(line)
                language = fits[0][1]
                old = next((k for k, v in pasted_texts.LABELS.items() if fits[0][0].startswith(v)), "en")
                moved = line if pasted_texts.without_label(line) else pasted_texts.label(line, language or old)
                if moved not in sections.setdefault(DOCUMENTS, []):
                    sections[DOCUMENTS].append(moved)


# ------------------------------------------------------------------------------------------------ bringing back

def _with_what_it_is_about(s: Said, said: list) -> str:
    """The sentence, with the one in front of it when it says little of its own: "I pay 790 there" without "My old flat is
    on Mill Lane" would be taken for the rent of the new flat (Topol, qwen3:14b, L01)."""
    values = cv.values(s.before)
    if (not s.before or len(s.words) > FEW_WORDS or len(s.before) + len(s.text) >= SENTENCE_CHARS or _QUESTION.search(s.before)
            or any(_given_up(v, _said(s.before, values, USER, s.order), said) for v in values)):
        return s.text
    return f"{s.before} {s.text}"


def _stands(line: str, lines: list, corrected: list) -> bool:
    """The old line about a document is there, perhaps with the corrected value or another way to write its figures. One
    with nothing in it but what an answer worked out is no document and is not missed, nor is a heading without its lines."""
    strong = [v for v in cv.values(line) if cv.worth_keeping(v)]
    if line.endswith((":", "\uff1a")) or strong and all(_unsure(line, v) for v in strong):
        return True
    says = [line] + [line.replace(fix.old.text, fix.new.text) for fix in corrected]
    if any(x in ln for ln in lines for x in says):
        return True
    alike, here = _skeleton(line.replace(UNSURE, "")), cv.values(line)
    return any(_skeleton(ln.replace(UNSURE, "")) == alike and len(now := cv.values(ln)) == len(here) and all(map(cv.same, here, now)) for ln in lines)


def _bring_back(sections: dict, said: list, old: dict, corrected: list = ()) -> int:
    """Lines for the values of the user (and of the summary so far) that are in no line any more."""
    per_message, back, late = {}, 0, []
    have = [v for lines in sections.values() for ln in lines for v in cv.values(ln)]
    for question in (False, True):   # statements first
        for s in said:
            if s.weight != USER or s.scam or bool(_QUESTION.search(s.text)) != question:
                continue
            lost = [v for v in s.values if not cv.find(v, have) and not _negated(v, s) and not relative_days.only_today(s.text, v.start) and not _given_up(v, s, said)
                    and (v.kind in ("iban", "code", "date") or (v.strong and v.kind == "num") if question else cv.worth_keeping(v))]
            if not lost or back >= MAX_BACK or per_message.get(s.order, 0) >= MAX_PER_MESSAGE and s.order:
                continue
            text = s.text if s.section else _with_what_it_is_about(s, said)
            line = text if s.section else _clip(text, len(text) - len(s.text) + lost[0].start)
            if s.pasted and not s.section:
                line = pasted_texts.label(line, s.pasted)
            late.append((s.order, s.section or (DOCUMENTS if s.pasted else sec.FACTS), line))
            have += cv.values(line)
            per_message[s.order] = per_message.get(s.order, 0) + 1
            back += 1
    for _, section, line in sorted(late, key=lambda x: x[0]):
        sections.setdefault(section, []).append(line)
    # a summary that stopped in the middle has no heading for the rest: those sections stay as they were
    for section, lines in old.items():
        # nor does a model that writes "none" where the user's wishes stood make them void
        if lines and (section not in sections or (section == sec.STANDING and not sections[section])):
            sections[section] = list(lines)
    for name in old.get(DOCUMENTS, []):
        bare = pasted_texts.without_label(name)      # the next model copied what a letter says without its label
        sections[DOCUMENTS] = [ln for ln in sections.get(DOCUMENTS, []) if not bare or ln not in bare]
        if not _stands(name, sections.setdefault(DOCUMENTS, []), corrected):
            sections[DOCUMENTS].append(name)
    return back


# ------------------------------------------------------------------------------------------------ warnings

def _without_contacts(text: str) -> str:
    from app.services import document_checks
    return document_checks.LINK.sub("[link]", text)


def warning_lines(said_in: list) -> list:
    """One line for every scam the app warned about in these Turns, in the language of the chat."""
    from app.services import document_checks, scam_alert
    from app.services.chat_pipeline.answer_text import answer_language_code
    out = []
    for t in said_in:
        for w in t.warnings:
            line = scam_alert.line(answer_language_code(t.asked), [w.get("file") or ""] if not w.get("pasted") else [])
            line = w.get("doubt") or " ".join(line.replace("**", "").split())
            if w.get("pasted"):
                # the pasted message itself: its longest part, the question around it is short
                of = w.get("of") or t.asked
                body = max((p.strip() for p in of.split("\n") if p.strip()), key=len, default="")
                quote = _without_contacts(" ".join(body.split()))
                quote = quote[:EXCERPT_CHARS] + ("\u2026" if len(quote) > EXCERPT_CHARS else "")
                accounts = document_checks.ibans(of, checksum=False)
                line += f" \"{quote}\"" + (f" ({', '.join(accounts)})" if accounts else "")
            if line not in out:
                out.append(line)
    return out


def _keep_warnings(sections: dict, old: dict, said_in: list) -> None:
    now = sections.setdefault(sec.WARNINGS, [])
    for line in old.get(sec.WARNINGS, []) + warning_lines(said_in):
        words, figures = _words(line), cv.values(line)
        kept = any(len(words & _words(n)) >= 0.6 * len(words) and all(cv.find(v, cv.values(n)) for v in figures) for n in now)
        if not kept and line not in now:
            now.append(line)


def _move_scam_accounts(sections: dict, said: list) -> None:
    scam = [v for s in said if s.scam for v in s.values if v.kind == "iban"]
    own = [v for s in said if not s.scam and s.weight == USER for v in s.values if v.kind == "iban"]
    for section, lines in list(sections.items()):
        if section == sec.WARNINGS:
            continue
        for line in list(lines):
            accounts = [v for v in cv.values(line) if v.kind == "iban"]
            if accounts and all(cv.find(v, scam) and not cv.find(v, own) for v in accounts):
                lines.remove(line)
                sections.setdefault(sec.WARNINGS, []).append(line)


# ------------------------------------------------------------------------------------------------ all of it

def checked(summary: str, old_summary: str, said_in: list, window: int = None, max_chars: int = 6000,
            told: list = ()) -> str:
    """The summary the model wrote, put right by the messages (turns()) it was made from and the summary before it.
    told: everything the user wrote in this chat."""
    old, sections = sec.read(old_summary), sec.read(summary)
    if not sections:   # a model that wrote no heading: its lines are facts, nothing is thrown away
        sections = {sec.FACTS: [ln.strip().lstrip("-*\u2022 ").strip() for ln in str(summary or "").splitlines() if ln.strip(" -*\u2022")]}
    stale = summary_totals.Stale(list(told), said_in, (old, sections))      # amounts from before a correction: also the summary so far gives them
    fixed = stale.mend(old, unsure=True) + stale.mend(sections)
    said = _sources(old, said_in)
    everything = [v for s in said for v in s.values]
    taken = [v for lines in sections.values() for ln in lines for v in cv.values(ln)]
    # the days something else than an answer gave, for a day written in two calendars
    days = {t.day for t in said_in} | {v.key[1] for s in said if s.weight == USER for v in s.values if v.kind == "date" and v.key[0] == "day"}
    days |= {v.key[1] for t in said_in for p in t.passages for v in cv.values(p) if v.kind == "date" and v.key[0] == "day"}
    answers = [t.text for t in said_in if not t.user]
    corrected = summary_corrections.fixes(said)
    for section, lines in sections.items():
        out = []
        for line in lines:
            line = date_pairs.mend(line, days, answers)
            line, n = _right_line(line, said, everything, taken)
            about = _words(line)
            line = relative_days.fill_in(line, [s.text for s in said if s.weight == USER and len(about & _words(s.text)) >= 2])
            fixed += n
            if line not in out:
                out.append(line)
        sections[section] = out
    fixed += summary_corrections.carry(sections, corrected, add=False)
    own = _worked_out(said_in, said, told)
    _mark_worked_out(sections, own)
    _move_scam_accounts(sections, said)
    _keep_pasted_apart(sections, said, said_in, told)
    back = _bring_back(sections, said, old, corrected)
    fixed += summary_corrections.carry(sections, corrected)     # a line that came back may hold a corrected value too
    fixed += summary_dates.mend(sections, old, own, list(told), next((t.day for t in reversed(said_in) if t.day), None))
    fixed += summary_remarks.mend(sections, list(told) or [t.text for t in said_in if t.user])
    sections.update({section: list(dict.fromkeys(lines)) for section, lines in sections.items()})
    _keep_warnings(sections, old, said_in)
    back += summary_wishes.keep(sections, old, said_in, told)
    back += summary_people.keep(sections, old, said_in, [c.old for c in corrected])
    summary_tidy.tidy(sections, old, said_in, told)
    gone = sec.shorten(sections, sec.room(window), max_chars)
    if fixed or back or gone:
        logger.info(f"Chat summary checked: {fixed} value(s) put right, {back} line(s) brought back, {gone} left out for room")
    return sec.write(sections)
