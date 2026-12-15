"""Which amount is the larger one, worked out by the program and given to the model (2.8.1).

Topol test of 2.8.1-beta.2 (12 Dec 2026, qwen3:14b, Italian): "Which is higher, the rent or the bill?" The answer named
both amounts right, rent 780 EUR and bill 1,050 EUR, and then wrote "L'affitto (780) e piu alto della fattura (1050)".
Comparing numbers is the program's job, as counting days is (date_facts.py). The numbers are read like the payment
overview reads them (dates_service.AMOUNT, amount_parts): thousands and decimal separators of every country, Persian and
Arabic digits, the Chinese and Japanese ten-thousands. The words that make a question a comparison are those of the ten
languages of the app (Arabic script escaped).

MSI test of 2.8.1-beta.3 (13 Dec 2026, qwen3.8:27b, Q7 "Which is higher: the monthly rent or the bill amount?"): the
English and the Persian answer began with "The monthly rent is higher" and corrected themselves a sentence later.
  * English: the prompt held every amount of the passages, largest first, each with its file only:
    "1,560 EUR [contract.txt] > 1,050 EUR [bill.txt] > 780 EUR [contract.txt] > ...". The largest amount is the
    security deposit, from the contract, so the first thing the model read was "the contract is the largest".
  * Persian: no list at all. The passages the model reads carry the Latin form behind Persian digits
    ("\u06f1\u066c\u06f0\u06f5\u06f0 (1,050) \u06cc\u0648\u0631\u0648", digit_notes.py), so no number stood next to its
    currency and no amount was found.
So the notes are taken out before the amounts are read, every amount carries the label it has in its document
("Security deposit", "Monthly rent"), and when the question names the two things it compares ("the monthly rent or the
bill amount") those two amounts alone are given, as one line: "1,050 EUR [bill.txt: Amount] > 780 EUR [contract.txt:
Monthly rent]". The whole list stays only for a comparison whose two sides are not found in the documents. The model is
told to begin with the result and never to correct a first one.
The blocks are labelled like the DATE FACTS, so a sentence that names them is not shown (answer_sanitizer._WORKED_LABEL).
"""
import os
import re
from decimal import Decimal, InvalidOperation
from typing import Dict, List, NamedTuple, Optional, Tuple

MAX_AMOUNTS = 12

COMPARISON = re.compile(
    # English, German, French, Spanish, Italian, Turkish
    r"\b(?:higher|lower|more than|less than|bigger|larger|smaller|greater|cheaper|dearer|more expensive|compare\w*|exceed\w*|"
    r"höher|niedriger|mehr als|weniger als|größer|kleiner|teurer|billiger|vergleich\w*|übersteig\w*|"
    r"plus (?:élevée?|cher|chère|haut|grand|grande|bas|petit)|moins (?:cher|ch\u00e8re|\u00e9lev\u00e9e?)|supérieur\w*|inférieur\w*|compar\w*|"
    r"más (?:alto|alta|caro|cara|grande|bajo|baja)|mayor|menor|menos que|"
    r"più (?:alto|alta|caro|cara|grande|basso|bassa)|maggiore|minore|meno (?:caro|cara|alto|alta)|confront\w*|paragon\w*|"
    r"daha (?:yüksek|fazla|düşük|az|pahalı|ucuz|büyük|küçük)|karşılaştır\w*)\b|"
    r"\bpiu (?:alto|alta|caro|cara)\b|"
    # Chinese, Japanese
    r"\u66f4\u9ad8|\u66f4\u591a|\u66f4\u5c11|\u66f4\u4f4e|\u66f4\u8d35|\u66f4\u8cb4|\u54ea\u4e2a\u9ad8|\u54ea\u500b\u9ad8|"
    r"\u6bd4\u8f83|\u6bd4\u8f03|\u54ea\u4e2a\u591a|\u54ea\u4e2a\u8d35|\u54ea\u4e00\u4e2a|\u3069\u3061\u3089|\u3069\u3063\u3061|"
    r"\u9ad8\u3044|\u5b89\u3044|\u591a\u3044|\u5c11\u306a\u3044|"
    # Persian: more, less, higher, dearer, compare
    "\u0628\u06cc\u0634\u062a\u0631|\u06a9\u0645\u062a\u0631|\u0628\u0627\u0644\u0627\u062a\u0631|"
    "\u06af\u0631\u0627\u0646[\u200c ]?\u062a\u0631|\u0645\u0642\u0627\u06cc\u0633\u0647|"
    # Arabic: higher, more, less, bigger, smaller, compare, comparison
    "\u0623\u0639\u0644\u0649|\u0623\u0643\u062b\u0631|\u0623\u0642\u0644|\u0623\u0643\u0628\u0631|\u0623\u0635\u063a\u0631|"
    "\u0642\u0627\u0631\u0646|\u0645\u0642\u0627\u0631\u0646\u0629",
    re.IGNORECASE)

# the word between the two things compared: "the rent or the bill", "Miete oder Rechnung", "kira mı, fatura mı",
# Persian and Arabic "or", Chinese "or" and "and", Japanese "and" and "or"
OR = re.compile(
    r"\b(?:or|oder|ou|o|u|oppure|yoksa|veya|ya da)\b|\bm[ıiuü]\b\s*,|"
    "(?<!\\S)(?:\u06cc\u0627|\u0623\u0645|\u0623\u0648)(?!\\S)|"
    "\u8fd8\u662f|\u9084\u662f|\u6216\u8005|\u6216|\u548c|\u4e0e|\u307e\u305f\u306f|\u3068",
    re.IGNORECASE)
# words of a question that name nothing in a document (words of fewer than three letters are never used)
STOP = {"the", "and", "which", "what", "than", "are", "more", "less", "der", "die", "das", "den", "dem", "des", "ist",
        "als", "was", "welche", "welcher", "les", "est", "que", "qui", "plus", "los", "las", "qué", "cual",
        "cuál", "della", "dell", "del", "che", "cosa", "più", "daha", "hangisi", "yoksa",
        "\u0627\u0633\u062a", "\u06a9\u062f\u0627\u0645", "\u0622\u06cc\u0627", "\u0623\u064a\u0647\u0645\u0627"}

_LABEL = re.compile(r"^\[(?:Personal KB Document|Document): ([^\]\n]+?)(?: \([^)\]]*\))?\]\s*$", re.M)
_CJK = "\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
_WORD = re.compile(r"[^\W\d_]+")
_RUN = re.compile(f"[{_CJK}]+|[^{_CJK}]+")
_CLAUSE = re.compile("[,;.!?\u060c\u061b\u3001\u3002\uff0c\uff1b]")
_COLON = re.compile("[:\uff1a]")
_MARKER = re.compile(r"^\s*(?:\[[^\]\n]{1,6}\]|\d{1,2}[.)]|[-*\u2022])\s*")

RULE = ("- AMOUNTS: which amount is larger is worked out by StarkLLM in the list below; never compare numbers yourself.\n"
        "  Begin the answer with the result in one plain sentence (which one is larger, both amounts with their files).\n"
        "  Never write a first result and then correct it, and never name this list.\n")
ORDER_NOTE = ("  The AMOUNT ORDER holds every amount of the passages, deposits, fees and one-off charges too: find the two\n"
              "  amounts the question names by their labels and compare only those two.\n")


class Amount(NamedTuple):
    value: Decimal
    written: str
    code: str
    file: str
    label: str  # what the document calls it: "Monthly rent", "Security deposit"
    key: list  # the words of the label
    near: list  # the words around the amount in its sentence
    doc: list  # the words of the file name and the first line of the document
    at: int


def is_comparison(question: str) -> bool:
    return bool(COMPARISON.search(question or ""))


def _norm(word: str) -> str:
    w = word.casefold()
    if w.startswith("\u0627\u0644") and len(w) > 4:  # the Arabic article
        w = w[2:]
    return w


def words(text: str, offset: int = 0) -> List[Tuple[str, int, int]]:
    """The words of a text as (word, start, end), Chinese and Japanese as pairs of characters; no short or empty word."""
    out = []
    for m in _WORD.finditer(text or ""):
        for run in _RUN.finditer(m.group(0)):
            start = offset + m.start() + run.start()
            piece = run.group(0)
            if re.match(f"[{_CJK}]", piece):
                out += [(piece[i:i + 2], start + i, start + i + 2) for i in range(len(piece) - 1)]
            elif len(piece) >= 3 and _norm(piece) not in STOP:
                out.append((_norm(piece), start, start + len(piece)))
    return out


def _same(a: str, b: str) -> bool:
    if a == b:
        return True
    if re.match(f"[{_CJK}]", a) or re.match(f"[{_CJK}]", b):
        return False
    if min(len(a), len(b)) >= 4 and (a.startswith(b) or b.startswith(a)):
        return True  # "tutar" and "tutarı", "importo" and "importi"
    return len(os.path.commonprefix([a, b])) >= 5


def _clean(context: str) -> str:
    from app.services import digit_notes
    return digit_notes.strip(context or "")


def _headings(text: str) -> Dict[str, list]:
    """The words of each file: its name and the first line of its text ("Invoice / Payment Reminder")."""
    out: Dict[str, list] = {}
    for m in _LABEL.finditer(text):
        name = m.group(1).strip()
        if name in out:
            continue
        first = next((ln for ln in text[m.end():].splitlines() if ln.strip() and not _LABEL.match(ln)), "")
        out[name] = [w for w, *_ in words(os.path.splitext(name)[0].replace("_", " ").replace("-", " "))] + \
                    [w for w, *_ in words(first)]
    return out


def _items(context: str) -> List[Amount]:
    from app.services.dates_service import AMOUNT, amount_parts
    from app.services.locale_rules import normalize_digits
    clean = _clean(context)
    labels = [(m.start(), m.group(1).strip()) for m in _LABEL.finditer(clean)]
    heads = _headings(clean)
    text = normalize_digits(clean)  # character for character: the places are those of the cleaned context
    out, seen = [], set()
    for a in AMOUNT.finditer(text):
        written, value, code = amount_parts(a, text)
        try:
            number = Decimal(value) if value is not None else None
        except InvalidOperation:
            number = None
        if number is None or (number, code) in seen:
            continue
        seen.add((number, code))
        file = next((name for at, name in reversed(labels) if at <= a.start()), "")
        start = text.rfind("\n", 0, a.start()) + 1
        end = text.find("\n", a.end())
        before = _MARKER.sub("", clean[start:a.start()])
        after = _CLAUSE.split(clean[a.end():end if end >= 0 else len(clean)], 1)[0]
        colon = _COLON.search(before)
        if colon:
            label, rest = before[:colon.start()], before[colon.end():]
        else:
            label, rest = _CLAUSE.split(before)[-1], ""
        rest = _CLAUSE.split(rest)[-1]
        label = label.strip()[-60:].strip() or rest.strip()[-60:].strip()
        out.append(Amount(number, written, code or "", file, label, [w for w, *_ in words(label)],
                          [w for w, *_ in words(rest + " " + after)], heads.get(file, []), a.start()))
    return out


def amounts(context: str) -> List[Tuple[Decimal, str, str, str]]:
    """The amounts of the passages as (value, number as written, currency, file), each value and currency once."""
    return [(i.value, i.written, i.code, i.file) for i in _items(context)]


def _score(side: List[Tuple[str, int, int]], item: Amount) -> Tuple[int, list]:
    """How well the words of one side of the question name an amount: a word of its label counts 2, a word of its
    sentence or of its document 1. Also the words that counted."""
    score, used = 0, []
    for word, start, end in side:
        weight = 2 if any(_same(word, w) for w in item.key) else \
            1 if any(_same(word, w) for w in item.near + item.doc) else 0
        if weight:
            score += weight
            used.append((start, end))
    return score, used


def _pick(side, items: List[Amount]) -> Optional[Tuple[Amount, list]]:
    """The amount one side of the question names, or None when none or several of different files fit as well. Of
    several of one file the first is taken: a bill's own amount comes before its late fee."""
    scored = [(_score(side, i), i) for i in items]
    best = max((s for (s, _), _ in scored), default=0)
    if best <= 0:
        return None
    top = [(i, used) for (s, used), i in scored if s == best]
    if len({i.file for i, _ in top}) > 1:
        return None
    return min(top, key=lambda t: t[0].at)


def sides(question: str) -> Tuple[list, list]:
    """The words of the two things a question compares: around its "or", else around its word of comparison."""
    q = question or ""
    comparison = COMPARISON.search(q)
    split = OR.search(q)
    if split:
        parts = [(0, split.start()), (split.end(), len(q))]
    elif comparison:
        parts = [(0, comparison.start()), (comparison.end(), len(q))]
    else:
        return [], []
    out = []
    for lo, hi in parts:
        found = [w for w in words(q[lo:hi], lo)
                 if not any(m.start() < w[2] and w[1] < m.end() for m in COMPARISON.finditer(q))]
        out.append(found)
    return out[0], out[1]


def comparison(question: str, items: List[Amount]):
    """(larger, smaller, words of the question naming the larger, ... the smaller) when the question names two amounts
    of one currency, else None."""
    left, right = sides(question)
    a, b = _pick(left, items), _pick(right, items)
    if not a or not b or a[0] is b[0] or a[0].code != b[0].code:
        return None
    phrase = lambda used: question[min(s for s, _ in used):max(e for _, e in used)]
    (x, ux), (y, uy) = (a, b) if a[0].value >= b[0].value else (b, a)
    return x, y, phrase(ux), phrase(uy)


def _show(i: Amount) -> str:
    where = ": ".join(p for p in (i.file, i.label) if p)
    return f"{i.written} {i.code}".strip() + (f" [{where}]" if where else "")


def section(question: str, context: str) -> str:
    """RULE and the AMOUNT COMPARISON of the two amounts the question names, or the AMOUNT ORDER of every amount when
    they are not found; "" for any other question or with fewer than two amounts of one currency in the passages."""
    if not is_comparison(question):
        return ""
    items = _items(context)
    found = comparison(question, items)
    if found:
        big, small, big_words, small_words = found
        sign, result = (" = ", "both are the same") if big.value == small.value else \
            (" > ", f"\"{big_words}\" is the larger one")
        return (RULE + "AMOUNT COMPARISON (worked out by StarkLLM; the two amounts the question names, the larger "
                "first):\n" + f"- {_show(big)}{sign}{_show(small)}\n"
                f"- \"{big_words}\" = {big.written} {big.code}, \"{small_words}\" = {small.written} {small.code}: "
                f"{result}.\n")
    by_currency: Dict[str, list] = {}
    for item in items:
        by_currency.setdefault(item.code, []).append(item)
    lines = []
    for code, group in by_currency.items():
        if len(group) < 2:
            continue
        group = sorted(group, key=lambda i: i.value, reverse=True)[:MAX_AMOUNTS]
        lines.append(" > ".join(_show(i) for i in group))
    if not lines:
        return ""
    return (RULE + ORDER_NOTE + "AMOUNT ORDER (worked out by StarkLLM; largest first):\n"
            + "\n".join(f"- {ln}" for ln in lines) + "\n")
