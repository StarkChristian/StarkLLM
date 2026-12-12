"""Which amount is the larger one, worked out by the program and given to the model (2.8.1).

Topol test of 2.8.1-beta.2 (12 Dec 2026, qwen3:14b, Italian): "Which is higher, the rent or the bill?" The answer named
both amounts right, rent 780 EUR and bill 1,050 EUR, and then wrote "L'affitto (780) e piu alto della fattura (1050)".
Comparing numbers is the program's job, as counting days is (date_facts.py): for a question that compares, the amounts
of the passages go into the prompt in order, the largest first, each with its file ("1,050 EUR [bill.txt] > 780 EUR
[contract.txt]"). The numbers are read like the payment overview reads them (dates_service.AMOUNT, amount_parts):
thousands and decimal separators of every country, Persian and Arabic digits, the Chinese and Japanese ten-thousands.
The words that make a question a comparison are those of the ten languages of the app (Arabic script escaped).
The block is labelled like the DATE FACTS, so a sentence that names it is not shown (answer_sanitizer._WORKED_LABEL).
"""
import re
from decimal import Decimal, InvalidOperation
from typing import Dict, List, Optional, Tuple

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
    r"更高|更多|更少|更低|更贵|更貴|哪个高|哪個高|"
    r"比较|比較|哪个多|哪个贵|哪一个|どちら|どっち|"
    r"高い|安い|多い|少ない|"
    # Persian: more, less, higher, dearer, compare
    "بیشتر|کمتر|بالاتر|"
    "گران[‌ ]?تر|مقایسه|"
    # Arabic: higher, more, less, bigger, smaller, compare, comparison
    "أعلى|أكثر|أقل|أكبر|أصغر|"
    "قارن|مقارنة",
    re.IGNORECASE)

_LABEL = re.compile(r"^\[(?:Personal KB Document|Document): ([^\]\n]+?)(?: \([^)\]]*\))?\]\s*$", re.M)

RULE = ("- AMOUNTS: which amount is larger is in the AMOUNT ORDER below, worked out by StarkLLM; never compare numbers\n"
        "  yourself. Write the comparison as a plain fact and never name this list.\n")


def is_comparison(question: str) -> bool:
    return bool(COMPARISON.search(question or ""))


def amounts(context: str) -> List[Tuple[Decimal, str, str, str]]:
    """The amounts of the passages as (value, number as written, currency, file), each value and currency once."""
    from app.services.dates_service import AMOUNT, amount_parts
    from app.services.locale_rules import normalize_digits
    out, seen = [], set()
    labels = [(m.start(), m.group(1).strip()) for m in _LABEL.finditer(context or "")]
    text = normalize_digits(context or "")  # character for character: the places are those of the context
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
        out.append((number, written, code or "", file))
    return out


def section(question: str, context: str) -> str:
    """RULE and the AMOUNT ORDER for a question that compares amounts, "" for any other question or with fewer than two
    amounts of one currency in the passages."""
    if not is_comparison(question):
        return ""
    by_currency: Dict[str, list] = {}
    for item in amounts(context):
        by_currency.setdefault(item[2], []).append(item)
    lines = []
    for code, items in by_currency.items():
        if len(items) < 2:
            continue
        items = sorted(items, key=lambda i: i[0], reverse=True)[:MAX_AMOUNTS]
        lines.append(" > ".join(f"{w} {c}".strip() + (f" [{f}]" if f else "") for _, w, c, f in items))
    if not lines:
        return ""
    return RULE + "AMOUNT ORDER (worked out by StarkLLM; largest first):\n" + "\n".join(f"- {ln}" for ln in lines) + "\n"
