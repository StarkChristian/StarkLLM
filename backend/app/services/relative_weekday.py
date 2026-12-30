"""A wrong weekday beside "tomorrow", "today" or "yesterday" is put right in the answer itself.

MSI 19 Dec 2026 (2.8.3): "tomorrow, Saturday" for 20 December 2026, a Sunday. weekday_fix.py knew only weekdays beside a
written date; what day tomorrow is, is the calendar's matter as well.

Narrow: only the word and the weekday side by side ("tomorrow, Saturday", "tomorrow (Saturday)", "tomorrow is Saturday",
"Saturday (tomorrow)"), in the language of the answer. Never inside quotation marks, in an "if", in a list of days
("today, Saturday and Sunday"), in front of a date (date_check reads that one), when the question names a weekday, or when
the documents write such a pair themselves (their "tomorrow" counts from the day of the letter). Arabic and Persian
script as escapes (docs/RULES.md, R2).
"""
import re
from datetime import date, timedelta
from typing import List, Optional, Tuple

from app.services import date_check

# {language: {days from today: the words}}
_WORDS = {
    "en": {2: "(?:the )?day after tomorrow", 1: "tomorrow", 0: "today", -1: "yesterday"},
    "de": {2: "\u00fcbermorgen", 1: "(?<!am )(?<!jeden )(?<!guten )(?<!diesen )morgen", 0: "heute", -1: "gestern"},
    "fr": {2: "apr\u00e8s-demain", 1: "(?<!apr\u00e8s-)demain", 0: "aujourd['\u2019]hui", -1: "(?<!avant-)hier"},
    "es": {2: "pasado ma\u00f1ana", 1: "(?<!pasado )(?<!la )ma\u00f1ana", 0: "hoy", -1: "ayer"},
    "it": {2: "dopodomani", 1: "domani", 0: "oggi", -1: "ieri"},
    "pt": {2: "depois de amanh\u00e3", 1: "(?<!depois de )amanh\u00e3", 0: "hoje", -1: "ontem"},
    "ru": {2: "\u043f\u043e\u0441\u043b\u0435\u0437\u0430\u0432\u0442\u0440\u0430", 1: "(?<!\u043f\u043e\u0441\u043b\u0435)\u0437\u0430\u0432\u0442\u0440\u0430", 0: "\u0441\u0435\u0433\u043e\u0434\u043d\u044f", -1: "(?<!\u043f\u043e\u0437\u0430)\u0432\u0447\u0435\u0440\u0430"},
    "uk": {2: "післязавтра", 1: "(?<!після)завтра", 0: "сьогодні", -1: "(?<!поза)вчора|(?<!поза)учора"},
    # Hindi: only "today"; "कल" is tomorrow and yesterday, "परसों" both days at two days' distance
    "hi": {0: "आज"},
    "id": {2: "lusa", 1: "besok|esok", 0: "hari ini", -1: "kemarin"},
    "tr": {2: "\u00f6b\u00fcr g\u00fcn", 1: "yar\u0131n", 0: "bug\u00fcn", -1: "d\u00fcn"},
    "ar": {2: "\u0628\u0639\u062f \u063a\u062f", 1: "\u063a\u062f(?:\u0627|\u064b\u0627|\u0627\u064b)", -1: "\u0623\u0645\u0633"},
    "fa": {2: "\u067e\u0633[\\s\u200c]?\u0641\u0631\u062f\u0627", 1: "(?<!\u067e\u0633)(?<!\u067e\u0633[\\s\u200c])\u0641\u0631\u062f\u0627", 0: "\u0627\u0645\u0631\u0648\u0632", -1: "\u062f\u06cc\u0631\u0648\u0632"},
    "zh": {2: "\u540e\u5929", 1: "\u660e\u5929", 0: "\u4eca\u5929", -1: "\u6628\u5929"},
    "ja": {2: "\u660e\u5f8c\u65e5|\u3042\u3055\u3063\u3066", 1: "\u660e\u65e5", 0: "\u4eca\u65e5|\u672c\u65e5", -1: "\u6628\u65e5"},
}
_BESIDE = re.compile(  # ", " or " (" or "is a" between the word and the weekday behind it
    r"\s*[,(\uff08\u060c\u3001\uff0c]?\s*(?:(?:is|was|ist|war|est|es|\u00e8|\u00e9|era|ser\u00e1|\u044d\u0442\u043e|\u0431\u0443\u0434\u0435\u0442|\u0431\u044b\u043b[\u0430\u043e]?|це|буде|був|була|було|adalah|ialah)\s+(?:an?\s+|ein\s+|une?\s+|uno?\s+|uma?\s+)?|\u662f|\u306f|\u0647\u0648\s+|[\u2014\u2013-]\s*\u044d\u0442\u043e\s+|\u0432\u043e?\s+|у\s+|(?:का दिन|यानी)\s+)?(?:hari\s+)?", re.I)
_IF = re.compile(r"\b(?:if|whether|wenn|falls|ob|si|se|e\u011fer|\u0435\u0441\u043b\u0438|якщо|чи|jika|kalau|apabila|seandainya|andaikan)\b|\u5982\u679c|\u3082\u3057|\u0625\u0630\u0627|\u0627\u06af\u0631|(?<![\u0900-\u0963\u0971-\u097f])(?:अगर|यदि|मान लीजिए|मान लो)(?![\u0900-\u0963\u0971-\u097f])", re.I)
_STOP = re.compile(r"[.!?\u3002\uff01\uff1f\u061f\u0964\n]")
_QUOTES = "\"\u201c\u201d\u201e\u00ab\u00bb\u300c\u300d"


def _pairs(text: str, code: str) -> List[Tuple[int, int, int, int]]:
    """(days from today, the weekday written, its start, its end) for every such pair in the text."""
    out = []
    for m in date_check._WEEKDAY.finditer(text):
        said = date_check._weekday_index(m.group(0))
        if said is None:
            continue
        before, behind = text[max(0, m.start() - 40):m.start()], text[m.end():m.end() + 30]
        for days, words in _WORDS[code].items():
            edge = "" if code in ("zh", "ja") else r"(?<!\w)"
            front = re.search(rf"{edge}(?:{words})(?:{_BESIDE.pattern})$", before, re.I)
            paren = re.match(rf"\s*[(\uff08](?:{words})[)\uff09]", behind, re.I)
            if paren or front:
                space = len(m.group(0)) - len(m.group(0).lstrip())  # the Persian rule takes the space in front along
                out.append((days, said, m.start() + space, m.end()))
                break
    return out


def wrong(text: str, today: date, language: Optional[str], question: str = "", passages: str = "") -> List[Tuple[int, int, int]]:
    """(the right weekday 0-6, start, end of the wrong word) for every weekday beside "tomorrow" that is another day."""
    code = date_check._code(language)
    if code not in _WORDS:
        return []
    plain = date_check._unmarked(text)
    out = []
    for days, said, start, end in _pairs(plain, code):
        right = (today + timedelta(days=days)).weekday()
        if said == right:
            continue
        stops = [s.end() for s in _STOP.finditer(plain, 0, start)]
        sentence = plain[stops[-1] if stops else 0:start]
        near = date_check._WEEKDAY.search(plain, end, end + 25)
        if (_IF.search(sentence) or sum(sentence.count(q) for q in _QUOTES) % 2 or near
                or any(end <= d[0] <= end + 12 for d in date_check._all_dates(plain, today))):
            continue
        out.append((right, start, end))
    from app.services import world_time
    if out and (world_time.asked(question or "") or world_time.is_short(question or "")  # "it is 00:29 there, today, Sunday": another day than here
            or date_check._WEEKDAY.search(question or "") or any(_pairs(passages or "", c) for c in _WORDS)):
        return []
    return out
