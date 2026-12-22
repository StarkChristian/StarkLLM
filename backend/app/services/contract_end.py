"""The earliest end of a contract, by rule: the minimum term and the notice period kept apart (#619).

Topol, 2.8.1 baseline (15 Dec 2026, qwen3:14b, everyday-v1.1 Q17, "If I cancel my phone and internet contract today,
when is the earliest date it can end?"): in several languages the answer mixed up the two periods of the contract, the
minimum term ("24 months, until 31 July 2027") and the notice period ("30 days' notice to the end of the minimum
term"): it added the notice period to the end of the minimum term, or took one for the other.

For a question about ending a contract (date_facts.NOTICE, or "earliest", "baja", ...), each passage with a minimum
term and its end date on one line (MIN_TERM, ten languages) gives one line of CONTRACT END FACTS: the end of the
minimum term. The last day to give notice is worked out in one place only (notice_end.py). Written in English for the
prompt, the dates in the calendar of the question (date_facts.say). Arabic and Persian script as escapes (docs/RULES.md, R2).
"""
import re
from datetime import date
from typing import List, Tuple

from app.services import contract_terms, date_facts
from app.services.locale_rules import bounded, normalize_digits

# the label of the minimum term on its line: "Minimum term: 24 months (until 31 July 2027)"
MIN_TERM = re.compile(bounded(
    r"minimum (?:contract )?(?:term|period|duration)|initial term|fixed term|commitment period|"
    r"mindest(?:vertrags)?laufzeit|erstlaufzeit|vertragsbindung|"
    r"dur[\u00e9e]e d['\u2019]engagement|p[\u00e9e]riode d['\u2019]engagement|dur[\u00e9e]e minimale|"
    r"compromiso de permanencia|periodo de permanencia|permanencia m[\u00edi]nima|duraci[\u00f3o]n m[\u00edi]nima|"
    r"durata minima|vincolo contrattuale|periodo di vincolo|vincolo|"
    r"taahh[\u00fcu]t s[\u00fcu]resi|asgari s[\u00fcu]re|"
    r"\u0645\u062f\u0629 \u0627\u0644\u0627\u0644\u062a\u0632\u0627\u0645|\u0627\u0644\u062d\u062f \u0627\u0644\u0623\u062f\u0646\u0649 \u0644\u0645\u062f\u0629|\u0645\u062f\u0629 \u0627\u0644\u0639\u0642\u062f \u0627\u0644\u062f\u0646\u064a\u0627|\u062d\u062f\u0627\u0642\u0644 \u0645\u062f\u062a|\u0645\u062f\u062a \u062a\u0639\u0647\u062f|"
    r"\u5408\u7ea6\u671f|\u6700\u4f4e\u4f7f\u7528\u671f|\u6700\u77ed\u671f\u9650|\u6700\u4f4e\u670d\u52a1\u671f|"
    r"\u6700\u4f4e\u5229\u7528\u671f\u9593|\u6700\u4f4e\u5951\u7d04\u671f\u9593"), re.IGNORECASE)
# a question about ending a contract beside the notice words of date_facts: "earliest", "pido la baja", "\u6700\u65e9"
ASKS = re.compile(
    r"earliest|frühestens|au plus t[\u00f4o]t|m[\u00e1a]s temprana|lo antes|la baja|al pi[\u00f9u] presto|prima data|en erken|"
    r"\u0623\u0642\u0631\u0628|\u0623\u0628\u0643\u0631|\u0623\u0644\u063a\u064a|\u0623\u0644\u063a\u064a\u062a|\u0625\u0644\u063a\u0627\u0621|\u0625\u0646\u0647\u0627\u0621|\u064a\u0646\u062a\u0647\u064a|\u0632\u0648\u062f\u062a\u0631\u06cc\u0646|\u0641\u0633\u062e|\u0644\u063a\u0648|\u062a\u0645\u0627\u0645 \u0645\u06cc|\u6700\u65e9|\u9000\u8ba2|\u7ec8\u6b62|\u6700\u77ed|\u89e3\u7d04|\u53d6\u6d88[^\uff0c\u3002\uff1f]{0,8}(?:\u4f1a\u5458|\u4f1a\u7c4d|\u8ba2\u9605|\u5408\u540c|\u5408\u7ea6|\u5957\u9910)|(?:\u4f1a\u5458|\u4f1a\u7c4d|\u8ba2\u9605|\u5408\u540c|\u5408\u7ea6|\u5957\u9910)[^\uff0c\u3002\uff1f]{0,14}\u53d6\u6d88", re.IGNORECASE)
_BLOCK = re.compile(r"\[(?:Personal KB )?Document: ([^\]\n]+)\]\n")

RULE = ("CONTRACT END FACTS (worked out by StarkLLM from the contracts). The minimum term and the notice period are two "
        "different periods: never add the notice period to the end of the minimum term, and never take one for the "
        "other. Take the dates from here:\n")


def asked(question: str) -> bool:
    q = normalize_digits(question or "")
    return bool(date_facts.NOTICE.search(q) or ASKS.search(q) or MIN_TERM.search(q))


def _blocks(passages: str) -> List[Tuple[str, str]]:
    """(file, text) of each passage; one block without a name when the passages carry none."""
    parts = _BLOCK.split(passages or "")
    if len(parts) == 1:
        return [("", passages or "")]
    return [(re.sub(r"\s*\((?:Page|Seite|Chunk)[^)]*\)\s*$", "", parts[i]).strip(), parts[i + 1]) for i in range(1, len(parts) - 1, 2)]


def terms(passages: str) -> List[Tuple[str, date]]:
    """(file, end of the minimum term) of the passages, each document once."""
    out, seen = [], set()
    for name, text in _blocks(passages):
        for line in normalize_digits(text).splitlines():
            if not contract_terms.has_term(line):  # also "no minimum term, start 1 January 2027"
                continue
            dates = contract_terms.ends_in(line)  # the start of the term is no end of it
            if not dates:
                continue
            if (name, max(dates)) not in seen:
                seen.add((name, max(dates)))
                out.append((name, max(dates)))
            break
    return out


def section(today: date, question: str, passages: str, cal: str = "gregorian") -> str:
    """CONTRACT END FACTS for a question about ending a contract, or ""."""
    if not asked(question):
        return ""
    lines = []
    for name, end in terms(passages)[:3]:
        who = f"[{name}]" if name else "The contract"
        say = lambda d: date_facts.say(d, cal)
        if end < today:
            lines.append(f"- {who}: the minimum term ended on {say(end)}; it is over, so only the notice period and the "
                         "contract's rules for the time after the minimum term apply.")
            continue
        lines.append(f"- {who}: the minimum term ends on {say(end)}. Without an early termination fee the contract ends at the earliest on "
                     f"{say(end)}, if the notice is given in time; the notice period is the one written in the contract. An earlier end only "
                     "where the contract allows it (for example with an early termination fee).")
    return RULE + "\n".join(lines) + "\n" if lines else ""
