"""Amounts an answer worked out before the user corrected one of the figures behind them (summary_check.py).

MSI, 20 December 2026, qwen3.8:27b: "the shelf is not 5 hours but 7" changed the price of the shelf, the sum, the tax and
the total. The hours were put right in the summary, the old total of 23,529,000 was kept as valid, and an answer named it
twenty messages later.

No model is asked and no word is read: the correction says by how much a figure changed. An old amount and one an answer
gave after the correction belong together when they differ by exactly that: the change itself, or the change times a
number the user gave (the price of an hour), with or without a percentage the user gave (the tax). Then the new amount
takes the place of the old one. The amounts that follow from the old figure alone (5 hours x the price, and the material)
are marked "(?)", and so are the sums they stand in, when no answer has given the new one yet. Amounts the user, a document or a pasted letter gave are never
touched."""
import re
from decimal import Decimal
from itertools import combinations
from typing import List, NamedTuple

from app.services import chat_values as cv
from app.services import pasted_texts
from app.services import summary_sections as sec
from app.services.locale_rules import normalize_digits

UNSURE = "(?)"
MOST_NUMBERS = 120         # numbers of the user a change is multiplied with
EXACT = Decimal("0.02")    # cents are rounded
CENT = Decimal("0.01")
THOUSANDS = 1000           # "4,080" without a currency is an amount, "480" is not
SMALLEST = 100             # under this an amount may fit by chance
MOST_AMOUNTS = 16          # amounts tried as parts of a sum
MAX_CORRECTION = 400       # characters of a message the user typed
MOST_CHANGES = 20          # the newest corrections of a chat
_NUMBER = re.compile(r"\d(?:[\d.,\u066b\u066c\u060c'\u2019\u00a0\u202f ]*\d)?")


class Change(NamedTuple):
    at: int                 # the place among the user's messages
    old: Decimal
    new: Decimal
    values: tuple           # the two, as chat_values.Value


def _figure(v) -> Decimal:
    return v.key[0] if v.kind == "num" else Decimal(re.match(r"\d+", normalize_digits(v.text))[0])


def changes(told: List[str]) -> List[Change]:
    """What the user corrected in plain words: "not 5 hours but 7", "870 instead of 850"."""
    from app.services import summary_check as sc
    from app.services import summary_corrections
    out = []
    for at, text in enumerate(told):
        if len(text) > MAX_CORRECTION or not any(c.isdecimal() for c in text):
            continue
        for piece in sc._pieces(text):
            # Japanese "6 hours" is read as "6 o'clock" with one more sign: unit() knows
            values = [v for v in cv.values(piece) if v.kind == "num" or v.kind == "time" and summary_corrections.unit(piece, v) == "hour"]
            if len(values) < 2:
                continue
            said = sc._said(piece, values, sc.USER, 0)
            old = [v for v in values if sc._negated(v, said)]
            new = [v for v in values if v not in old]
            if len(old) == len(new) == 1 and not cv.same(old[0], new[0]) \
                    and len({summary_corrections.unit(piece, v) for v in old + new} - {None}) <= 1:
                out.append(Change(at, _figure(old[0]), _figure(new[0]), (old[0], new[0])))
    return out[-MOST_CHANGES:]


def _factors(numbers: list, percents: list) -> tuple:
    """(what a figure is multiplied with, what a share of it is)"""
    shares = [Decimal(1)]
    for p in percents:
        shares += [p / 100, 1 + p / 100, 1 - p / 100]
    shares += [a * b for a in shares[1:] for b in shares[1:]]
    return [Decimal(1)] + numbers, list(dict.fromkeys(shares))


class _Figures(NamedTuple):
    given: list             # values the user, a document, a tool or a pasted letter gave
    numbers: list           # their numbers, for the multiplications
    percents: list


def _figures(told: list, said_in: list) -> _Figures:
    texts = list(told) + [p for t in said_in for p in t.passages] + [t.text for t in said_in if not t.user and not t.alone]
    read = [(v, i) for i, text in enumerate(texts) for v in cv.values(text)]       # once: a long price list takes seconds
    given = [v for v, _ in read]
    mine = [(v, texts[i]) for v, i in read if i < len(told) and v.kind == "num"]
    percents = {v.key[0] for v, text in mine if _is_percent(text, v)}
    numbers = {v.key[0] for v, text in mine if not _is_percent(text, v) and v.key[0] > 0}
    return _Figures(given, sorted(numbers)[:MOST_NUMBERS], sorted(p for p in percents if 0 < p < 100)[:6])


def _is_percent(text: str, v) -> bool:
    from app.services import summary_corrections
    return summary_corrections.unit(text, v) == "percent"


def _amount(line: str, v, given: list) -> bool:
    """An amount of money or a long number nobody but an answer gave."""
    return v.kind == "num" and (v.strong or v.key[0] >= THOUSANDS and cv.worth_keeping(v)) and v.key[0] >= SMALLEST and not _is_percent(line, v) and not cv.find(v, given)


def _place(told: list, said_in: list) -> int:
    """The place in told of the first message folded now (the text of a folded message may have dates filled in)."""
    mine = [t.text[:12] for t in said_in if t.user]
    fits = [sum(a == b[:12] for a, b in zip(mine, told[i:])) for i in range(len(told))]
    return fits.index(max(fits)) if fits else 0


def _marked(line: str, v) -> bool:
    return line[v.end:].lstrip(" *").startswith(UNSURE)


class Stale:
    """The old amounts of this chat: mend() puts the new ones in their place."""

    def __init__(self, told: list, said_in: list, summaries: tuple = ()):
        """told: all the user wrote in this chat, the oldest first; said_in: the messages folded now (summary_check.turns);
        summaries: the sections of the summary before and of the new one, where a new amount may stand too"""
        told = [str(t or "") for t in told] or [t.text for t in said_in if t.user]
        self.changes, self.after = changes(told), []
        if not self.changes:
            return
        self.given, numbers, percents = _figures(told, said_in)
        times, self.shares = _factors(numbers, percents)
        self.numbers, self._from = numbers, {}
        self.parts = [(c, q, (c.new - c.old) * q) for c in self.changes for q in times]
        at = _place(told, said_in) - 1
        for t in said_in:
            at += t.user
            if not t.user and at >= self.changes[0].at:     # an answer after the first correction
                self.after.append((at, self._amounts(t.text)))
        self.noted = [v for sections in summaries for name, lines in sections.items() if name != sec.WARNINGS for ln in lines for v in self._amounts(ln)]

        self.old = self._old_ones([n for t in said_in if not t.user for n in self._amounts(t.text)] + self.noted)

    def _old_ones(self, amounts: list) -> set:
        """The amounts that rest on the old figure: those that follow from it, and the sums of them with others of these
        amounts or the user's own, with or without the tax."""
        after = {n.key[0] for _, values in self.after for n in values}
        pool = list(dict.fromkeys(n.key[0] for n in amounts if n.key[0] not in after))[:MOST_AMOUNTS]
        old = {n for n in pool if self.follows(n)}
        mine = [n for n in self.numbers if n >= THOUSANDS][:MOST_AMOUNTS - 4]
        still = [n for n in dict.fromkeys(n.key[0] for n in amounts) if n in after and not self._new(n)][:4]      # "the fence is still 2,400"
        for _ in range(2):         # the sum, and the total worked out from the sum
            others = [n for n in pool if n not in old] + still + mine
            sums = {a * s for a in old for s in self.shares}
            sums |= {(a + sum(more)) * s for a in old for k in (1, 2, 3) for more in combinations(others, k) for s in self.shares} if old else set()
            old |= {n for n in pool if n in sums and not self._new(n)}
        return old

    def _amounts(self, text: str) -> list:
        return [v for v in cv.values(text) if _amount(text, v, self.given)]

    def new_of(self, v):
        """The amount of a later answer that took the place of this one, or None when there is none or more than one."""
        if not self._rests(v):
            return None
        found = []
        for at, values in self.after + [(self.changes[-1].at, self.noted)]:
            for n in values:
                gap = n.key[0] - v.key[0]
                if gap and not cv.find(n, found) and any(c.at <= at and abs(part * s - gap) < EXACT for c, _, part in self.parts for s in self.shares):
                    found.append(n)
        if len(found) != 1:
            return None
        # an answer that names the old amount without the new one takes it for right
        return None if any(cv.find(v, values) and not cv.find(found[0], values) for _, values in self.after) else found[0]

    def _gives(self, figure: Decimal, amount: Decimal, taxed: bool = False) -> bool:
        """The amount is the figure times a number of the user, perhaps with another of their numbers added; taxed: or with
        a percentage of the user on it."""
        if figure not in self._from:
            added = [Decimal(0)] + [n for n in self.numbers if n >= SMALLEST]
            self._from[figure] = {figure * q + m for q in [Decimal(1)] + self.numbers if q != 1 for m in added}
        if amount in self._from[figure]:
            return True
        # the cents were rounded: 4,855.20 / 1.19
        near = [(amount / s).quantize(CENT) + d for s in self.shares if s != 1 for d in (0, CENT, -CENT)] if taxed else []
        return any(n in self._from[figure] for n in near)

    def follows(self, amount: Decimal) -> bool:
        """The amount comes from the old figure, and not from the new one."""
        return self._gives_any(False, amount) and not self._new(amount)

    def _new(self, amount: Decimal) -> bool:
        return self._gives_any(True, amount)

    def _gives_any(self, new: bool, amount: Decimal, taxed: bool = False) -> bool:
        return any(self._gives(c.new if new else c.old, amount, taxed) for c in self.changes)

    def _rests(self, v) -> bool:
        """The amount rests on the old figure and has a successor. "Shelf 3,500, both 5,900" also differ by a number of the
        user times the change, and 3,500 is right."""
        n = v.key[0]
        if self._gives_any(True, n, True):
            return False
        return n in self.old or self._gives_any(False, n, True)

    def put(self, line: str, unsure: bool = False) -> str:
        if pasted_texts.without_label(line):
            return line         # what a letter says stays what the letter says
        here = cv.values(line)
        for v in reversed(here):
            if not _amount(line, v, self.given):
                continue
            new = self.new_of(v)
            if new is not None:
                if not cv.find(new, here):
                    mark = f" {UNSURE}" if unsure and not _marked(line, v) else ""
                    line = line[:v.start] + _NUMBER.sub(lambda m: _NUMBER.search(new.text)[0], v.text, count=1) + mark + line[v.end:]
            elif v.key[0] in self.old and not any(cv.find(v, values) for _, values in self.after) and not _marked(line, v):
                line = f"{line[:v.end]} {UNSURE}{line[v.end:]}"
        return line

    def mend(self, sections: dict, unsure: bool = False) -> int:
        """The lines of sections with the new amounts; unsure: with "(?)" behind them (the summary before: what an answer
        worked out is not brought back from it as a fact). The number of changed lines."""
        changed = 0
        for section in [s for s in sections if s not in (sec.WARNINGS, sec.STANDING)] if self.changes else []:
            lines = [self.put(line, unsure) for line in sections[section]]
            changed += sum(a != b for a, b in zip(lines, sections[section]))
            sections[section] = lines
        return changed
