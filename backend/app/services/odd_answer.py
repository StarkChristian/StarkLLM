"""An answer that is none: one odd word, or an instruction that slipped out of the model (api/chat.py).

MSI, 20 December 2026, qwen3.8:27b in long Persian chats: "\u0628\u0627\u06cc\u06af\u0627\u0646\u06cc" ("archive") to the question for an amount, and one word
with "(Translate the above into Persian ...)" under it. The model is asked once more, as after an empty answer, with a
short last word that asks for the answer itself. Once in a turn, never after a tool has run ("Done." is an answer then).

Odd is, and nothing else:
- an answer that consists of an instruction about the text above or about the user, with at most three words before it.
  A question about a translation or a prompt may be answered with one;
- an answer of at most three words, without a figure, with no word of it in the chat or the documents, that is no yes or
  no, number, weekday, month, "tomorrow" or period, to a question for an amount, a date, or a text to be written.

While the answer streams, only its first words are held. Arabic and Persian escaped (scripts/check-languages.py)."""
import logging
import re
from typing import Callable, Optional

from app.services import guard_registry

logger = logging.getLogger(__name__)
MOST_WORDS, MOST_CJK = 3, 6
MOST_HELD = 400            # characters of a first line that looks like an instruction

NUDGE = ("Write the answer to the user's last question now, complete and in the language of that question. "
         "Write only the answer: no instruction, no remark about the text above.")

_CJK = re.compile("[\u3040-\u30ff\u4e00-\u9fff]")
_THINK = re.compile(r"^\s*<think>.*?</think>", re.DOTALL)
_OPEN = "([\uff08\u3010"
_LEAK = re.compile(
    r"(?:translate|rewrite|rephrase|respond|reply|answer|write|continue|summari[sz]e|provide|output|ensure|make sure|do not|don't|note that)\b.{0,160}\b(?:above|previous|following|users?|answer|response|assistant)\b"
    r"|translate\b.{0,60}\binto \w+"
    r"|(?:\u00fcbersetz|antworte|schreib|formulier)\w*\b.{0,160}\b(?:obige\w*|oben\w*|vorherige\w*|folgende\w*|nutzers?|benutzers?)\b"
    r"|(?:tradui|r\u00e9pond|\u00e9cri|reformule)\w*\b.{0,160}(?:ci-dessus|pr\u00e9c\u00e9dent|suivant|utilisateur)"
    r"|(?:traduc|traduzca|respond|escrib|reescrib)\w*\b.{0,160}\b(?:anterior|arriba|siguiente|usuario)\b"
    r"|(?:traduci|rispond|scriv|riscriv)\w*\b.{0,160}\b(?:sopra|precedente|seguente|utente)\b"
    r"|(?:yukar\u0131daki|a\u015fa\u011f\u0131daki|\u00f6nceki|kullan\u0131c\u0131)\w*.{0,160}(?:\u00e7evir|yan\u0131tla|cevapla|yaz)\w*"
    r"|(?:\u8bf7|\u5c06|\u628a)?(?:\u7ffb\u8bd1|\u56de\u7b54|\u56de\u590d|\u4e0a\u8ff0|\u4ee5\u4e0a|\u4e0a\u9762).{0,80}(?:\u4e0a\u8ff0|\u4ee5\u4e0a|\u4e0a\u9762|\u7528\u6237|\u7ffb\u8bd1)"
    r"|(?:\u4e0a\u8a18|\u4ee5\u4e0b|\u30e6\u30fc\u30b6\u30fc).{0,80}(?:\u7ffb\u8a33|\u56de\u7b54|\u7b54\u3048)"
    r"|(?:\u062a\u0631\u062c\u0645|\u0623\u062c\u0628|\u0627\u0643\u062a\u0628|\u0623\u0639\u062f \u0635\u064a\u0627\u063a\u0629).{0,160}(?:\u0623\u0639\u0644\u0627\u0647|\u0627\u0644\u0633\u0627\u0628\u0642|\u0627\u0644\u062a\u0627\u0644\u064a|\u0627\u0644\u0645\u0633\u062a\u062e\u062f\u0645)"
    r"|(?:\u0645\u062a\u0646 \u0628\u0627\u0644\u0627|\u0645\u062a\u0646 \u0632\u06cc\u0631|\u0628\u0627\u0644\u0627 \u0631\u0627|\u06a9\u0627\u0631\u0628\u0631).{0,160}(?:\u062a\u0631\u062c\u0645\u0647 \u06a9\u0646|\u067e\u0627\u0633\u062e \u0628\u062f\u0647|\u062c\u0648\u0627\u0628 \u0628\u062f\u0647|\u0628\u0646\u0648\u06cc\u0633)", re.IGNORECASE | re.DOTALL)
# a question that such a sentence may answer
_MAY_LEAK = re.compile(
    r"translat|prompt|instruction|\bmeans?\b|\u00fcbersetz|anweisung|bedeutet|tradu|instru[ck]|istruzion|signifi|\u00e7evir|talimat|anlam|\u7ffb\u8bd1|\u7ffb\u8a33|\u63d0\u793a|\u6307\u793a|\u610f\u601d|\u610f\u5473"
    r"|\u062a\u0631\u062c\u0645|\u062a\u0639\u0644\u064a\u0645\u0627\u062a|\u0645\u0639\u0646\u0649|\u064a\u0639\u0646\u064a|\u0645\u0639\u0646\u06cc|\u062f\u0633\u062a\u0648\u0631|\u06cc\u0639\u0646\u06cc", re.IGNORECASE)
# the question is for an amount or a date ...
_FIGURE = re.compile(
    r"\b(?:how (?:much|many|long|old|far|high)|what (?:date|time|amount|price|sum|total|number)|when|on which (?:day|date)"
    r"|wie ?viele?|wie (?:lange?|hoch|alt|weit|teuer)|wann|welche[rsmn]? (?:datum|betrag|summe|preis|tag|uhrzeit)"
    r"|combien|quand|quel(?:le)? (?:date|montant|somme|prix|heure|jour|total)|cu\u00e1nt[oa]s?|cu\u00e1ndo|qu\u00e9 (?:fecha|importe|precio|hora|d\u00eda)"
    r"|quant[oaie]|quando|(?:quale|che) (?:data|importo|prezzo|somma|ora|giorno)|ka\u00e7|ne kadar|ne zaman|hangi (?:tarih|g\u00fcn)\w*)\b"
    r"|\u591a\u5c11|\u51e0|\u4ec0\u4e48\u65f6\u5019|\u4f55\u65f6|\u54ea(?:\u5929|\u4e00\u5929)|\u3044\u304f\u3089|\u3044\u304f\u3064|\u3044\u3064|\u4f55(?:\u65e5|\u6642|\u4eba|\u5186|\u500b|\u6642\u9593)"
    r"|\u0643\u0645|\u0645\u062a\u0649|\u0623\u064a \u064a\u0648\u0645|\u0623\u064a \u062a\u0627\u0631\u064a\u062e|\u0645\u0627 \u0647\u0648 \u0627\u0644\u0645\u0628\u0644\u063a|\u0686\u0646\u062f|\u0686\u0642\u062f\u0631|\u0686\u0647 ?(?:\u0631\u0648\u0632\u06cc|\u062a\u0627\u0631\u06cc\u062e\u06cc|\u0633\u0627\u0639\u062a\u06cc|\u0632\u0645\u0627\u0646\u06cc|\u0645\u0628\u0644\u063a\u06cc)|\u06a9\u06cc (?:\u0627\u0633\u062a|\u0628\u0648\u062f|\u0645\u06cc)|\u0686\u0647 \u0648\u0642\u062a|\u0645\u0628\u0644\u063a|\u062c\u0645\u0639 \u06a9\u0644", re.IGNORECASE)
# ... or for a text
_TEXT = re.compile(
    r"\b(?:write|draft|compose|summari[sz]e|explain|describe|schreib\w*|verfass\w*|formulier\w*|entwirf|fasse?|erkl\u00e4r\w*|beschreib\w*"
    r"|\u00e9cri\w*|r\u00e9dige\w*|r\u00e9sume\w*|expli\w+|d\u00e9cri\w*|escrib\w*|redact\w*|resum\w*|describ\w*|scriv\w*|redig\w*|riassum\w*|spieg\w*|descriv\w*"
    r"|yaz|yaz\u0131n|yazar|\u00f6zetle\w*|a\u00e7\u0131kla\w*|anlat\w*)\b"
    r"|\u5199|\u603b\u7ed3|\u6982\u62ec|\u89e3\u91ca|\u66f8\u3044\u3066|\u8981\u7d04|\u307e\u3068\u3081\u3066|\u8aac\u660e"
    r"|\u0627\u0643\u062a\u0628|\u0644\u062e\u0635|\u0644\u062e\u0651\u0635|\u0627\u0634\u0631\u062d|\u0635\u0641 |\u0628\u0646\u0648\u06cc\u0633|\u062e\u0644\u0627\u0635\u0647|\u062a\u0648\u0636\u06cc\u062d \u0628\u062f\u0647|\u0634\u0631\u062d \u0628\u062f\u0647", re.IGNORECASE)
# one word is what was asked for
_ONE_WORD = re.compile(
    r"\b(?:one|a|single|which) word|synonym|\btitle\b|\bname\b|\bein(?:em)? wort|titel|\bnamen?\b|un (?:seul )?mot|titre|\bnom\b|una (?:sola )?(?:palabra|parola)|t\u00edtulo|titolo|nombre|\bnome\b"
    r"|tek kelime|bir kelime|ba\u015fl\u0131k|\bisim|\bad\u0131|\u4e00\u4e2a(?:\u8bcd|\u5b57)|\u6807\u9898|\u540d|\u4e00\u8a00|\u30bf\u30a4\u30c8\u30eb|\u0643\u0644\u0645\u0629 \u0648\u0627\u062d\u062f\u0629|\u0639\u0646\u0648\u0627\u0646|\u0627\u0633\u0645|\u06cc\u06a9 \u06a9\u0644\u0645\u0647|\u0646\u0627\u0645|\u0645\u062a\u0631\u0627\u062f\u0641", re.IGNORECASE)
# short answers that are answers
_ANSWER = re.compile(
    r"\b(?:yes|no|none|nothing|never|always|ok(?:ay)?|sure|unknown|free|zero|one|two|three|four|five|six|seven|eight|nine|ten|hundred|thousand|twenty|thirty|soon|now|spring|summer|autumn|winter|noon|midnight"
    r"|ja|nein|nichts|nie|immer|gerne?|unbekannt|kostenlos|null|eins?|zwei|drei|vier|f\u00fcnf|sechs|sieben|acht|neun|zehn|hundert|tausend|bald|jetzt|sofort|fr\u00fchling|sommer|herbst|mittags?|mitternacht"
    r"|oui|non|rien|jamais|toujours|inconnu|gratuit|z\u00e9ro|une?|deux|trois|quatre|cinq|sept|huit|neuf|dix|cent|mille|bient\u00f4t|maintenant|printemps|\u00e9t\u00e9|automne|hiver|midi|minuit"
    r"|s\u00ed|nada|nunca|siempre|gratis|cero|una?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|cien|mil|pronto|ahora|primavera|verano|oto\u00f1o|invierno"
    r"|s\u00ec|niente|mai|sempre|uno|due|tre|quattro|cinque|sei|sette|otto|nove|dieci|cento|presto|subito|estate|autunno|inverno"
    r"|evet|hay\u0131r|hi\u00e7|tamam|bilinmiyor|\u00fccretsiz|s\u0131f\u0131r|bir|iki|\u00fc\u00e7|d\u00f6rt|be\u015f|alt\u0131|yedi|sekiz|dokuz|on|y\u00fcz|bin|\u015fimdi|ilkbahar|yaz|sonbahar|k\u0131\u015f)\b"
    r"|[\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341\u767e\u5343\u96f6]|\u662f|\u5426|\u4e0d|\u6ca1|\u65e0|\u6709|\u514d\u8d39|\u306f\u3044|\u3044\u3044\u3048|\u306a\u3044|\u306a\u3057|\u7121\u6599"
    r"|(?<!\w)(?:\u0646\u0639\u0645|\u0644\u0627|\u0644\u0627 \u0634\u064a\u0621|\u0645\u062c\u0627\u0646|\u0635\u0641\u0631|\u0648\u0627\u062d\u062f|\u0627\u062b\u0646\u0627\u0646|\u062b\u0644\u0627\u062b|\u0623\u0631\u0628\u0639|\u062e\u0645\u0633|\u0633\u062a|\u0633\u0628\u0639|\u062b\u0645\u0627\u0646|\u062a\u0633\u0639|\u0639\u0634\u0631|\u0645\u0626\u0629|\u0623\u0644\u0641|\u0627\u0644\u0622\u0646|\u0642\u0631\u064a\u0628\u0627|\u0628\u0644\u0647|\u0622\u0631\u06cc|\u062e\u06cc\u0631|\u0646\u0647|\u0647\u06cc\u0686|\u0631\u0627\u06cc\u06af\u0627\u0646|\u06cc\u06a9|\u062f\u0648|\u0633\u0647|\u0686\u0647\u0627\u0631|\u067e\u0646\u062c|\u0634\u0634|\u0647\u0641\u062a|\u0647\u0634\u062a|\u0646\u0647|\u062f\u0647|\u0635\u062f|\u0647\u0632\u0627\u0631|\u0627\u06a9\u0646\u0648\u0646|\u0627\u0644\u0627\u0646|\u0628\u0647\u0627\u0631|\u062a\u0627\u0628\u0633\u062a\u0627\u0646|\u067e\u0627\u06cc\u06cc\u0632|\u0632\u0645\u0633\u062a\u0627\u0646|\u0646\u0627\u0645\u0634\u062e\u0635|\u0645\u0639\u0644\u0648\u0645)(?!\w)", re.IGNORECASE)
# number words above ten, relative days and periods, "done"
_ANSWER_TOO = re.compile(
    r"\b(?:eleven|twelve|[a-z]{3,6}teen|(?:twen|thir|for|fif|six|seven|eigh|nine)ty(?:[- ][a-z]{3,5})?|half|dozen|(?:next|this"
    r"|last) (?:week|month|year)|(?:every|each|per) (?:day|week|month|year)|(?:bi)?weekly|daily|monthly|yearly|annually|done"
    r"|immediately|right away|later|yesterday|tonight|today|tomorrow|elf|zw\u00f6lf|\w{3,6}zehn|(?:\w+und)?(?:zwan|vier|f\u00fcnf|sech"
    r"|sieb|acht|neun)zig|(?:\w+und)?drei\u00dfig|h\u00e4lfte|dutzend|(?:n\u00e4chste|diese|letzte|jede)[rsmn]? (?:woche|monat|jahr"
    r"|tag)|t\u00e4glich|w\u00f6chentlich|monatlich|j\u00e4hrlich|geschenkt|umsonst|heute|morgen|\u00fcbermorgen|gestern|sp\u00e4ter"
    r"|erledigt|umgehend|onze|douze|treize|quatorze|quinze|seize|vingt|trente|quarante|cinquante|soixante|moiti\u00e9|douzaine"
    r"|(?:la )?semaine prochaine|(?:le )?mois prochain|chaque \w+|par (?:jour|mois|an)|mensuel\w*|annuel\w*|aujourd'hui|demain|hier"
    r"|gratuitement|imm\u00e9diatement|once|doce|trece|catorce|quince|dieci\w+|veint\w+|treinta|cuarenta|cincuenta|sesenta|setenta"
    r"|ochenta|noventa|mitad|docena|(?:semana|mes|a\u00f1o) (?:que viene|pr\u00f3xim[oa])|cada \w+|mensual\w*|anual\w*|hoy|ma\u00f1ana"
    r"|ayer|inmediatamente|undici|dodici|tredici|quattordici|quindici|sedici|dicia\w+|diciotto|vent\w*|trent\w*|quarant\w*|cinquant\w*"
    r"|sessant\w*|settant\w*|ottant\w*|novant\w*|met\u00e0|dozzina|(?:settimana|mese|anno) prossim[oa]|ogni \w+|mensile|annuale"
    r"|gratuito|oggi|domani|ieri|immediatamente|yirmi|otuz|k\u0131rk|elli|altm\u0131\u015f|yetmi\u015f|seksen|doksan|yar\u0131s\u0131"
    r"|d\u00fczine|(?:gelecek|\u00f6n\u00fcm\u00fczdeki|haftaya|her) (?:hafta|ay|y\u0131l|g\u00fcn)|haftaya|ayl\u0131k"
    r"|y\u0131ll\u0131k|bug\u00fcn|yar\u0131n|d\u00fcn|hemen|bedava)\b"
    r"|\u4e24|\u534a|\u4eca|\u660e|\u6628|\u540e|\u4e0b\u5468|\u4e0b\u4e2a?\u6708|\u6bcf|\u9a6c\u4e0a|\u7acb\u5373|\u6765\u9031"
    r"|\u6765\u6708|\u6bce|\u3059\u3050|\u7121\u511f|\u534a\u5206"
    r"|(?<!\w)(?:\u0639\u0634\u0631\u0648\u0646|\u0639\u0634\u0631\u064a\u0646|\u062b\u0644\u0627\u062b\u0648\u0646"
    r"|\u062b\u0644\u0627\u062b\u064a\u0646|\u0623\u0631\u0628\u0639\u0648\u0646|\u062e\u0645\u0633\u0648\u0646"
    r"|\u0633\u062a\u0648\u0646|\u0633\u0628\u0639\u0648\u0646|\u062b\u0645\u0627\u0646\u0648\u0646|\u062a\u0633\u0639\u0648\u0646"
    r"|\u0627\u062b\u0646\u0627 \u0639\u0634\u0631|\u0623\u062d\u062f \u0639\u0634\u0631|\w+ \u0639\u0634\u0631|\u0646\u0635\u0641"
    r"|\u0627\u0644\u064a\u0648\u0645|\u063a\u062f\u0627|\u063a\u062f\u064b\u0627|\u0623\u0645\u0633"
    r"|\u0627\u0644\u0623\u0633\u0628\u0648\u0639 \u0627\u0644\u0642\u0627\u062f\u0645"
    r"|\u0627\u0644\u0634\u0647\u0631 \u0627\u0644\u0642\u0627\u062f\u0645|\u0634\u0647\u0631\u064a\u0627"
    r"|\u0633\u0646\u0648\u064a\u0627|\u0645\u062c\u0627\u0646\u064a|\u06cc\u0627\u0632\u062f\u0647"
    r"|\u062f\u0648\u0627\u0632\u062f\u0647|\u0633\u06cc\u0632\u062f\u0647|\u0686\u0647\u0627\u0631\u062f\u0647"
    r"|\u067e\u0627\u0646\u0632\u062f\u0647|\u0634\u0627\u0646\u0632\u062f\u0647|\u0647\u0641\u062f\u0647|\u0647\u062c\u062f\u0647"
    r"|\u0646\u0648\u0632\u062f\u0647|\u0628\u06cc\u0633\u062a|\u0633\u06cc|\u0686\u0647\u0644|\u067e\u0646\u062c\u0627\u0647"
    r"|\u0634\u0635\u062a|\u0647\u0641\u062a\u0627\u062f|\u0647\u0634\u062a\u0627\u062f|\u0646\u0648\u062f|\u0646\u0635\u0641"
    r"|\u0646\u06cc\u0645|\u0627\u0645\u0631\u0648\u0632|\u0627\u0645\u0634\u0628|\u0641\u0631\u062f\u0627"
    r"|\u067e\u0633\s?\u200c?\u0641\u0631\u062f\u0627|\u062f\u06cc\u0631\u0648\u0632|\u0647\u0641\u062a\u0647|\u0645\u0627\u0647"
    r"|\u0633\u0627\u0644|\u0645\u0627\u0647\u0627\u0646\u0647|\u0633\u0627\u0644\u0627\u0646\u0647|\u0641\u0648\u0631\u06cc"
    r"|\u0647\u0641\u062a\u0647\u0654?\u06cc? \w+|\u0645\u0627\u0647 \w+|\u0633\u0627\u0644 \w+)(?!\w)", re.IGNORECASE)


def _months() -> set:
    from app.services import date_check, date_facts
    date_check._month_words()
    return {*date_check._MONTH_WORDS, *date_facts.PERSIAN_MONTHS}


def _count(text: str) -> int:
    """Words; two characters of Chinese or Japanese count as one."""
    return len(re.findall(r"[^\W\d_]+(?:['\u2019\u200c-][^\W\d_]+)*", _CJK.sub(" ", text))) + (len(_CJK.findall(text)) + 1) // 2


def _is_leak(text: str, question: str) -> bool:
    """At most three words, then nothing but an instruction (in brackets, or as one line)."""
    if _MAY_LEAK.search(question):
        return False
    first, _, rest = text.partition("\n")
    for part in (text, rest.strip()) if _count(first) <= MOST_WORDS else (text,):
        inner = part.strip("*_ \n").lstrip(_OPEN).strip()
        if part and "\n" not in inner and _LEAK.match(inner) and (part[0] in _OPEN or len(inner) <= 200 and part != text):
            return True
    return False


def is_odd(answer: str, question: str, prompt: str = "") -> bool:
    """prompt: everything the model read."""
    from app.services import date_check
    text, question = _THINK.sub("", answer or "").strip(), question or ""
    if not text:
        return False           # llm_service asks again by itself
    if _is_leak(text, question):
        return True
    words = re.findall(r"[^\W\d_]{2,}", text)
    if not words or _count(text) > MOST_WORDS or any(c.isdecimal() for c in text) or not (_FIGURE.search(question) or _TEXT.search(question)):
        return False
    if _ONE_WORD.search(question) or _ANSWER.search(text) or _ANSWER_TOO.search(text) or any(m[0] for m in date_check._WEEKDAY.finditer(text)) or any(w.casefold() in _months() for w in words):
        return False
    known = prompt.casefold()
    return not any(w.casefold() in known for w in words)


def _open(text: str, question: str) -> bool:
    """The text may still turn out to be odd: it is held."""
    text = text.lstrip()
    if not text or len(text) > MOST_HELD:
        return not text
    if text[0] in "`<{":
        return False           # a tool call, code
    if _count(text) <= MOST_WORDS:
        return True
    first, _, rest = text.partition("\n")
    part = rest.strip() if _count(first) <= MOST_WORDS else text
    return not _MAY_LEAK.search(question) and (not part or part[0] in _OPEN and _closing(part))


def _closing(part: str) -> bool:
    """Nothing stands behind the closing bracket so far."""
    end = max(part.rfind(c) for c in ")]\uff09\u3011")
    return end < 0 or not part[end + 1:].strip(" .*\n")


def _prompt(messages: list) -> str:
    return "\n".join(str(m.get("content") or "") for m in messages)


class _Turn:
    """Whether this turn may ask once more."""

    def __init__(self, ct):
        self.question, self.model, self.ct = ct.req.message or "", ct.model_name, ct
        self.may = not ct.tool_result_turn

    def again(self, text: str, messages: list) -> Optional[list]:
        if not self.may or not is_odd(text, self.question, _prompt(messages)) or not guard_registry.fired(self.ct, "odd_answer"):
            return None
        self.may = False
        logger.warning(f"{self.model}: the answer was one odd word or an instruction; asked once more")
        return messages + [{"role": "system", "content": NUDGE}]


def _without_thoughts(chunks):
    """The second answer without its thoughts: one block of them is on the screen already."""
    held = ""
    chunks = iter(chunks)
    for chunk in chunks:
        held += chunk or ""
        start = held.lstrip()
        if "<think>".startswith(start) or start.startswith("<think>") and "</think>" not in start:
            continue
        yield _THINK.sub("", held)
        yield from chunks
        return
    if held and not held.lstrip().startswith("<think"):
        yield held


def streamed(ask: Callable, ct) -> Callable:
    """ask(messages) gives the pieces of an answer; the same, with an odd answer asked again once."""
    turn = _Turn(ct)

    def run(messages):
        held, thinking, thought = "", False, False
        chunks = iter(ask(messages))
        for chunk in chunks if turn.may else ():
            held += chunk or ""
            if held.lstrip().startswith("<think>"):      # thoughts are shown while they come
                end = held.find("</think>")
                yield held if end < 0 else held[:end + 8]
                thought = True
                thinking, held = end < 0, "" if end < 0 else held[end + 8:]
                if thinking:
                    for chunk in chunks:
                        yield chunk
                        if "</think>" in (chunk or ""):
                            break
                continue
            if "<think>".startswith(held.strip()):
                continue
            if not _open(held, turn.question):
                break
        else:
            messages = turn.again(held, messages) if held else None
            if messages:
                yield from _without_thoughts(ask(messages)) if thought else ask(messages)
                return
        if held:
            yield held
        yield from chunks
    return run


def whole(ask: Callable, ct) -> Callable:
    """The same for an answer that comes in one piece."""
    turn = _Turn(ct)

    def run(messages):
        response = ask(messages)
        again = turn.again(((response or {}).get("message") or {}).get("content") or "", messages)
        return ask(again) if again else response
    return run
