"""The dates, times, amounts and numbers of a letter the user pasted, for a question whose words do not lead to them.

MSI, 2.8.3, long chats in German and Persian: the check-in time and the last day to cancel stood in a booking the user had
pasted. Nobody had asked about them, so no summary had them, and the answer said they were not mentioned, or named another
hour. earlier_messages.py finds such a line by the words of the question. It cannot when the question is asked in another
language than the letter, or in quite other words. Then the kind of detail that is asked for decides ("until when": dates and
times; "how much": amounts), and the lines of the pasted texts with such a detail are given, word for word. No model call."""
import re

from app.services import chat_values as cv
from app.services import context_budget
from app.services import summary_check as sc

HEAD_CHARS = 90
_WHEN = re.compile(
    r"\b(?:when|until|day|date|deadline|wann|bis wann|tag|datum|frist|quand|jour|date|délai|cuándo|día|fecha|plazo|quando|giorno|data|scadenza|ne zaman|gün|tarih\w*|hangi gün)\b|"
    "什么时候|何时|哪天|日期|截止|最晚|いつ|何日|期限|\u0645\u062a\u0649|\u064a\u0648\u0645|\u062a\u0627\u0631\u064a\u062e|\u0645\u0648\u0639\u062f|(?<!\\w)\u06a9\u06cc(?!\\w)|\u0686\u0647 \u0631\u0648\u0632|\u0686\u0647 \u0632\u0645\u0627\u0646|\u062a\u0627\u0631\u06cc\u062e|\u0645\u0647\u0644\u062a", re.IGNORECASE)
_TIME = re.compile(
    r"\b(?:when|until|time|hour|o'clock|wann|uhr\w*|quand|heures?|cuándo|horas?|quando|ora|orario|ne zaman|saat\w*|kaça|kaçta)\b|"
    "什么时候|何时|几点|时间|最晚|いつ|何時|時間|\u0645\u062a\u0649|\u0627\u0644\u0633\u0627\u0639\u0629|\u0648\u0642\u062a|(?<!\\w)\u06a9\u06cc(?!\\w)|\u0633\u0627\u0639\u062a|\u0686\u0647 \u0632\u0645\u0627\u0646", re.IGNORECASE)
_MONEY = re.compile(
    r"\b(?:how much|cost|costs|price|fee|pay|wie viel|wieviel|kostet|kosten|preis|gebühr|zahle\w*|combien|coûte\w*|prix|frais|paye\w*|cuánto|cuesta|precio|pag\w+|quanto|costa|prezzo|"
    r"ne kadar|fiyat\w*|ücret\w*|öde\w*)\b|多少钱|多少|价格|费用|いくら|料金|値段|\u0643\u0645|\u0633\u0639\u0631|\u062a\u0643\u0644\u0641\u0629|\u0631\u0633\u0648\u0645|\u0623\u062f\u0641\u0639|\u0686\u0642\u062f\u0631|\u0686\u0646\u062f|\u0642\u06cc\u0645\u062a|\u0647\u0632\u06cc\u0646\u0647|\u0628\u067e\u0631\u062f\u0627\u0632\u0645", re.IGNORECASE)
_NUMBER = re.compile(
    r"\b(?:number|code|reference|phone|call|nummer|aktenzeichen|telefon\w*|numéro|référence|téléphone|número|código|referencia|teléfono|numero|codice|riferimento|"
    r"numara\w*|kod\w*)\b|号码|编号|电话|号|番号|電話|コード|\u0631\u0642\u0645|\u0631\u0645\u0632|\u0647\u0627\u062a\u0641|\u0634\u0645\u0627\u0631\u0647|\u06a9\u062f|\u062a\u0644\u0641\u0646", re.IGNORECASE)
_PHONE = re.compile(r"(?<![\w.,])\+?\d[\d ()/-]{6,}\d(?![\w,])")


def _asked_for(question: str):
    """A test for a line: does it say something of the kind the question asks for? None: no such kind is asked for."""
    kinds = {k for k, rx in (("date", _WHEN), ("time", _TIME), ("money", _MONEY), ("code", _NUMBER)) if rx.search(question)}

    def fits(line: str) -> int:
        here = cv.values(line)
        strong = {"date": any(v.kind == "date" for v in here), "time": any(v.kind == "time" for v in here),
                  "money": any(v.kind == "num" and v.strong for v in here),
                  "code": any(v.kind in ("code", "iban") for v in here) or bool(_PHONE.search(cv.normalize_digits(line)))}
        return sum(strong[k] for k in kinds)
    return fits if kinds else None


def heading(pasted: tuple) -> str:
    """The first line of a pasted text: who wrote it. "" when it is already a whole paragraph."""
    first = pasted[0] if pasted else ""
    return first if len(first) <= HEAD_CHARS else ""


def lines(turns: list, question: str, tokens: int) -> list:
    """[(number of the message, the line as it stands there, the line with the heading of its letter)], oldest first."""
    from app.services.memory_service import addresses_ai
    fits = _asked_for(question)
    if not fits:
        return []
    asked, found = sc._words(question), []
    for i, t in enumerate(turns, 1):
        if not t.pasted or t.scam:
            continue
        head = heading(t.pasted)
        for k, p in enumerate(p for ln in t.pasted for p in sc._pieces(ln)):
            n = 0 if addresses_ai(p) or sc._QUESTION.search(p) else fits(p)
            if n:
                found.append((len(asked & (sc._words(p) | sc._words(head))), n, i, -k, p, f"{head} | {p}" if head and head != p else p))
    out, used = [], 0
    for _, _, i, k, p, line in sorted(found, reverse=True):     # what shares a word first, then the newest letter from its top
        size = context_budget.estimate_tokens(line)
        if used + size <= tokens:
            used += size
            out.append((i, -k, p, line))
    return [(i, p, line) for i, _, p, line in sorted(out)]
