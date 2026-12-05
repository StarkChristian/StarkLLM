"""Whether two letters are about the same bill, by their numbers.

Quality review, 30 Nov 2026 (A11): the package for the tax advisor counted an invoice and its reminder twice, and left
out the second of two bills (two children, same day and amount) as a duplicate. The rules:

* the same invoice number from the same sender is the same bill; different numbers never are;
* a customer or contract number is on every bill of a sender, so it only tells letters apart, or confirms a copy when
  neither letter has an invoice number;
* when the numbers do not settle it, nothing is merged and nothing dropped: both stay, shown as "possibly the same".
"""
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Dict, Iterable, List, Optional, Set, Tuple

# letters that follow an earlier bill and ask for (or confirm) the same money
FOLLOW_UP_KINDS = frozenset({"reminder", "debt_collection", "payment_notice", "receipt"})
MAX_DAYS = 120   # a reminder without a number is at most this much later than its bill


def _norm(value: Optional[str]) -> str:
    return "".join(ch for ch in (value or "").lower() if ch.isalnum())


def numbers(facts: Dict) -> Dict[str, Set[str]]:
    """{"bill": the invoice numbers, "all": every reference number} of a letter's facts."""
    refs = [r for r in facts.get("references", []) if r.get("value")]
    return {"bill": {_norm(r["value"]) for r in refs if r.get("kind") == "invoice_number"},
            "all": {_norm(r["value"]) for r in refs}}


def compare(a: Dict[str, Set[str]], b: Dict[str, Set[str]]) -> str:
    """"same", "different" or "unknown" for two letters of one sender, day, kind and amount (numbers() of each)."""
    if a["bill"] and b["bill"]:
        return "same" if a["bill"] & b["bill"] else "different"
    if a["all"] and b["all"]:
        if not a["all"] & b["all"]:
            return "different"
        return "unknown" if a["bill"] or b["bill"] else "same"
    return "unknown"


def entry(key, facts: Dict, kind: Optional[str], day: Optional[str], number, currency, due: Optional[str] = None) -> Dict:
    """What relations() needs of one letter. number: its amount ("120.00"), or None."""
    try:
        value = Decimal(str(number)) if number not in (None, "") else None
    except InvalidOperation:
        value = None
    return {"key": key, "kind": kind, "case": facts.get("case"), "day": day or "", "due": due, "numbers": numbers(facts),
            "amount": value, "currency": currency}


def _days(a: str, b: str) -> Optional[int]:
    try:
        return (date.fromisoformat(b[:10]) - date.fromisoformat(a[:10])).days
    except ValueError:
        return None


def _pair(a: Dict, b: Dict) -> Optional[str]:
    """"same" or "possible" for two letters, or None."""
    if a["currency"] != b["currency"]:
        return None
    follow = [x for x in (a, b) if x["kind"] in FOLLOW_UP_KINDS]
    equal = a["amount"] == b["amount"]
    shared = a["numbers"]["bill"] & b["numbers"]["bill"]
    if shared:
        if not a["case"] or a["case"] != b["case"]:
            # a collection agency writes about the bill of another firm; a short number ("77") can also be chance
            return "possible" if equal or (follow and any(len(n) >= 4 for n in shared)) else None
        if follow or (equal and (a["day"] == b["day"] or (a["due"] and a["due"] == b["due"]))):
            return "same"
        return "possible"  # two bills with one number: a correction, or the instalments of it
    if not a["case"] or a["case"] != b["case"] or not equal or compare(a["numbers"], b["numbers"]) == "different":
        return None
    if a["kind"] == b["kind"]:
        return "possible" if a["day"] == b["day"] else None
    if len(follow) == 1:
        later, first = (a, b) if follow[0] is a else (b, a)
        days = _days(first["day"], later["day"])
        return "possible" if days is not None and 0 <= days <= MAX_DAYS else None
    return None


def relations(entries: Iterable[Dict]) -> Tuple[Dict, Dict]:
    """(groups, possible) over the letters with an amount. groups: {key: the key that names the group} for letters that
    are certainly about one bill; possible: {key: [keys of letters that may be about the same bill]}."""
    entries = [e for e in entries if e["amount"] is not None]
    buckets: Dict[tuple, List[int]] = {}
    for i, e in enumerate(entries):
        for n in e["numbers"]["bill"]:
            buckets.setdefault(("number", n), []).append(i)
        if e["case"]:
            buckets.setdefault(("amount", e["case"], e["amount"], e["currency"]), []).append(i)
    parent = list(range(len(entries)))

    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i

    pairs, seen = [], set()
    for members in buckets.values():
        for x, i in enumerate(members):
            for j in members[x + 1:]:
                if (i, j) in seen:
                    continue
                seen.add((i, j))
                found = _pair(entries[i], entries[j])
                if found == "same":
                    parent[root(j)] = root(i)
                elif found:
                    pairs.append((i, j))
    size: Dict[int, int] = {}
    for i in range(len(entries)):
        size[root(i)] = size.get(root(i), 0) + 1
    groups = {e["key"]: entries[root(i)]["key"] for i, e in enumerate(entries) if size[root(i)] > 1}
    possible: Dict = {}
    for i, j in pairs:
        if root(i) != root(j):  # else already known to be the same
            possible.setdefault(entries[i]["key"], []).append(entries[j]["key"])
            possible.setdefault(entries[j]["key"], []).append(entries[i]["key"])
    return groups, possible


def counted(members: List[Dict]) -> Set:
    """The keys of one group whose amounts are added up: the bills (each number once), or the letter that follows them
    when it asks for more (the fee of the reminder). members: {"key", "kind", "number" (Decimal), "bill" (set)}."""
    bills, follow = {}, []
    for m in members:
        if m["kind"] in FOLLOW_UP_KINDS:
            follow.append(m)
            continue
        name = min(m["bill"], default=m["key"])
        if name not in bills or m["number"] > bills[name]["number"]:
            bills[name] = m
    best = max(follow, key=lambda m: m["number"], default=None)
    if best is not None and best["number"] > sum((m["number"] for m in bills.values()), Decimal("0")):
        return {best["key"]}
    return {m["key"] for m in bills.values()}
