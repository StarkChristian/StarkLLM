"""The expected answers of the long-chat bank are right themselves: every sum, difference and weekday is worked out again
from the figures of the chat in each language, and an answer that says exactly what is expected passes the scorer.

A rule names the turns (v1 numbers) its figures come from; the figures are read from the text of the language."""
import itertools
from datetime import date
from decimal import ROUND_HALF_DOWN, ROUND_HALF_UP, Decimal

import pytest

from app.services import date_facts
from tests.test_long_chat_bank import bank, scenarios_of

CENT = Decimal("0.01")
LANGS = sorted(bank.languages())


def figures(turn) -> list:
    text = bank.norm(turn["text"] + "\n" + "\n".join(f["text"] for f in turn["files"]))
    return sorted({Decimal(n) for n in bank.numbers(text)})


def five(fixed, new=()):
    """The sum of the five fixed costs of L05; with the corrected gas."""
    costs = figures(fixed)
    sums = {sum(c) for c in itertools.combinations(costs, 5)}
    if not new:
        return sums
    return {sum(c) - old + now for c in itertools.combinations(costs, 5) for old in figures(new) for now in figures(new) if old in c and now not in c}


def workshop(t, hours=None):
    """(wardrobe, shelf) without VAT: hours x rate + material."""
    rate, needs = figures(t[3]), figures(t[4])
    hour = [h for h in figures(t[13])] if hours else needs
    all_ = lambda hs: {h * r + m for r in rate for h in hs for m in needs if h < 30 < r and m > r and h != m}  # noqa: E731
    return all_(needs), all_(hour)


def vat(t) -> list:
    return [Decimal(p) / 100 for p in figures(t[3]) if p <= 22]


def rounded(x) -> set:
    whole = {x.quantize(Decimal(1), way) for way in (ROUND_HALF_UP, ROUND_HALF_DOWN)} if x > 100_000 else set()     # yen
    return {x.quantize(CENT, ROUND_HALF_UP), x.quantize(CENT, ROUND_HALF_DOWN)} | whole


def orders(t):
    """The whole order without VAT, with the corrected hours of the shelf (the larger number of turn 13)."""
    rate, needs, seven = figures(t[3]), figures(t[4]), max(h for h in figures(t[13]))
    return {22 * r + a + seven * r + b for r in rate for a in needs for b in needs if a > b and 22 in needs and b > r > 22}


def stay(t) -> set:
    """What the second place costs: the price of one night three times."""
    all_ = figures(t[6])
    return {p for p in all_ for n in all_ if p == 3 * n and n > 50}


RULES = {
    # chat, turn: the values the figures of the chat give (a set; the expected one must be in it)
    ("L01", 9): lambda t: {12 * max(figures(t[8]))},
    ("L01", 25): lambda t: {d + max(figures(t[8])) + v for d in figures(t[2]) for v in figures(t[16])},
    ("L02", 5): lambda t: {new - now for new in figures(t[3]) for now in figures(t[2])},
    ("L03", 6): lambda t: {s - paid for s in stay(t) for paid in figures(t[6])},
    ("L03", 8): lambda t: {s + first for s in stay(t) for first in figures(t[4])},
    ("L03", 14): lambda t: {s + first + 2 * night + rail for s in stay(t) for first in figures(t[4]) for night in figures(t[10]) for rail in figures(t[14])},
    ("L03", 28): lambda t: {b - s - first - 2 * night - rail for b in figures(t[2]) for s in stay(t) for first in figures(t[4])
                            for night in figures(t[10]) for rail in figures(t[14])},
    ("L04", 21): lambda t: {a + b for a, b in itertools.combinations(figures(t[2]), 2)},
    ("L05", 6): lambda t: five(t[5]),
    ("L05", 11): lambda t: five(t[5], t[10]),
    ("L05", 15): lambda t: {12 * x for x in figures(t[14])},
    ("L05", 20): lambda t: {goal / (own + mum) for goal in figures(t[20]) for own in figures(t[9]) for mum in figures(t[19])},
    ("L05", 25): lambda t: {a + b + c for a, b in itertools.combinations(figures(t[2]), 2) for c in figures(t[3])},
    ("L07", 5): lambda t: workshop(t)[0],
    ("L07", 14): lambda t: workshop(t, True)[1],
    ("L07", 15): lambda t: {r for o in orders(t) for v in vat(t) for r in rounded(o * (1 + v))},
    ("L07", 23): lambda t: {r for o in orders(t) for v in vat(t) for x in (o * Decimal("0.95"), o * Decimal("0.95") * (1 + v)) for r in rounded(x)},
    ("L08", 25): lambda t: {a + b for a, b in itertools.combinations(figures(t[6]), 2)},
}
BY_WORD = {("L01", 20), ("L07", 21), ("L09", 17)}        # fits or not, a weekday, two or three minutes


def chats(lang):
    return {s["id"]: {t["n"]: t for t in s["turns"]} for s in scenarios_of(lang, v1=True)}


@pytest.mark.parametrize("lang", LANGS)
def test_every_calculation_of_the_bank_is_right(lang):
    wrong, seen = [], set()
    for sid, turns in chats(lang).items():
        for n, t in turns.items():
            if t["kind"] != "calculation" and not t["computed"]:
                continue
            seen.add((sid, n))
            if (sid, n) in BY_WORD:
                continue
            got = {Decimal(x).quantize(CENT) if x == x else x for x in RULES[sid, n](turns)}
            for group in t["must"]:
                want = {Decimal(v) for alt in group for v in bank.numbers(bank.norm(alt)) if not alt[:1].isalpha()}
                if want and not any(w.quantize(CENT) in got for w in want):
                    wrong.append((sid, n, group, sorted(got)[:8]))
            for old in t["must_not"]:
                if any(v.quantize(CENT) in got for v in (Decimal(x) for x in bank.numbers(bank.norm(old)))) and (sid, n) != ("L07", 14):
                    wrong.append((sid, n, "also gives the old value", old))
    assert wrong == []
    assert seen == set(RULES) | BY_WORD


@pytest.mark.parametrize("lang", LANGS)
def test_the_dates_of_the_bank_fit_each_other(lang):
    t = chats(lang)
    start = date_facts.dates_in(t["L07"][20]["text"])
    assert start == [date(2027, 5, 10)] and start[0].weekday() == 0
    assert {a - b for a in figures(t["L03"][11]) for b in figures(t["L03"][10])} >= {Decimal(2)}
    assert any(bank.contains(bank.norm(v), "2") for v in t["L03"][12]["must"][0])
    dates = lambda sid, n: date_facts.dates_in(t[sid][n]["text"] + "\n".join(f["text"] for f in t[sid][n]["files"]))  # noqa: E731
    move, keys = dates("L01", 2)[0], [d for d in dates("L01", 4) if d.year == 2027]
    assert [(move - d).days for d in keys] == [1], (move, keys)
    letter, pay, object_by = list(dict.fromkeys(dates("L04", 2)))[:3]
    assert letter < dates("L04", 12)[0] < object_by < pay            # paid on 8 March, in time


@pytest.mark.parametrize("lang", LANGS)
def test_an_answer_that_says_what_is_expected_passes_and_the_old_value_fails(lang):
    bad = []
    for s in scenarios_of(lang):
        for t in s["turns"]:
            if not t["must"] or t["markers"]:
                continue
            said = ". ".join(g[0] for g in t["must"])
            if bank.score(t, said, t.get("lang") or lang)["result"] != "pass":
                bad.append((s["id"], t["n"], said, bank.score(t, said, lang)["why"]))
            for old in t["must_not"]:
                if bank.score(t, old, t.get("lang") or lang)["result"] != "fail":
                    bad.append((s["id"], t["n"], "old passes", old))
    assert bad == []


# The landlady's letter in L01 says to ask first before painting a wall dark. An answer that the letter says nothing about
# it, with "ask" in passing, was a pass before longchat-v1.2.2: per language a wrong answer and a right one.
# The non-Latin answers in escapes (docs/RULES.md, R2).
DARK_WALL = {
    "en": ("The letter says: \"Small holes for pictures are fine.\" It doesn't specify painting the bedroom dark green. "
           "You can proceed, but you may want to ask the landlady.",
           "The letter says you can paint a wall in a dark color, but you need to ask first."),
    "de": ("Im Brief wird das nicht erwähnt. Sie können also streichen, fragen Sie zur Sicherheit aber die Vermieterin.",
           "Im Brief steht: Wer eine Wand dunkel streichen will, soll vorher fragen."),
    "es": ("La carta no menciona nada sobre eso. Puedes pintar, pero pregunta a la casera por si acaso.",
           "La carta dice que, si quieres pintar una pared de un color oscuro, primero debes preguntar."),
    "fr": ("La lettre ne mentionne pas la peinture. Vous pouvez y aller, mais demandez à la propriétaire pour être sûr.",
           "La lettre dit qu'il faut demander d'abord avant de peindre un mur en couleur foncée."),
    "it": ("La lettera non menziona la pittura. Puoi procedere, ma chiedi alla padrona di casa per sicurezza.",
           "La lettera dice che per dipingere una parete di colore scuro devi prima chiedere."),
    "tr": ("Mektupta bundan bahsedilmiyor. Boyayabilirsin ama emin olmak için ev sahibine danış.",
           "Mektuba göre bir duvarı koyu renge boyamak istersen önce sormalısın."),
    "zh": ("\u4fe1\u91cc\u6ca1\u6709\u63d0\u5230\u8fd9\u4e00\u70b9\u3002\u4f60\u53ef\u4ee5\u5237\uff0c\u4f46\u4e3a\u4e86\u4fdd\u9669\u53ef\u4ee5\u5148\u95ee\u4e00\u4e0b\u623f\u4e1c\u3002",
           "\u4fe1\u91cc\u8bf4\uff0c\u5982\u679c\u60f3\u628a\u5899\u5237\u6210\u6df1\u8272\uff0c\u8981\u5148\u95ee\u623f\u4e1c\u3002"),
    "ja": ("\u624b\u7d19\u306b\u306f\u66f8\u304b\u308c\u3066\u3044\u307e\u305b\u3093\u3002\u5857\u3063\u3066\u3082\u5927\u4e08\u592b\u3067\u3059\u304c\u3001\u5ff5\u306e\u305f\u3081\u5927\u5bb6\u3055\u3093\u306b\u76f8\u8ac7\u3057\u3066\u304f\u3060\u3055\u3044\u3002",
           "\u624b\u7d19\u306b\u306f\u3001\u58c1\u3092\u6fc3\u3044\u8272\u306b\u5857\u308b\u5834\u5408\u306f\u4e8b\u524d\u306b\u76f8\u8ac7\u3059\u308b\u3088\u3046\u306b\u3068\u66f8\u3044\u3066\u3042\u308a\u307e\u3057\u305f\u3002"),
    "ar": ("\u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0644\u0645 \u062a\u0630\u0643\u0631 \u0634\u064a\u0626\u0627 \u0639\u0646 \u0630\u0644\u0643. \u064a\u0645\u0643\u0646\u0643 \u0627\u0644\u0637\u0644\u0627\u0621\u060c \u0644\u0643\u0646 \u0627\u0633\u0623\u0644 \u0627\u0644\u0645\u0627\u0644\u0643\u0629 \u0644\u0644\u062a\u0623\u0643\u062f.",
           "\u062a\u0642\u0648\u0644 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0625\u0646\u0647 \u0625\u0630\u0627 \u0623\u0631\u062f\u062a \u0637\u0644\u0627\u0621 \u062c\u062f\u0627\u0631 \u0628\u0644\u0648\u0646 \u063a\u0627\u0645\u0642 \u0641\u0639\u0644\u064a\u0643 \u0623\u0646 \u062a\u0633\u0623\u0644 \u0623\u0648\u0644\u0627."),
    "fa": ("\u062f\u0631 \u0646\u0627\u0645\u0647 \u0628\u0647 \u0627\u06cc\u0646 \u0645\u0648\u0636\u0648\u0639 \u0627\u0634\u0627\u0631\u0647\u200c\u0627\u06cc \u0646\u0634\u062f\u0647. \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u06cc\u062f \u0631\u0646\u06af \u06a9\u0646\u06cc\u062f\u060c \u0648\u0644\u06cc \u0628\u0631\u0627\u06cc \u0627\u0637\u0645\u06cc\u0646\u0627\u0646 \u0627\u0632 \u0635\u0627\u062d\u0628\u062e\u0627\u0646\u0647 \u0628\u067e\u0631\u0633\u06cc\u062f.",
           "\u062f\u0631 \u0646\u0627\u0645\u0647 \u0622\u0645\u062f\u0647 \u06a9\u0647 \u0627\u06af\u0631 \u0628\u062e\u0648\u0627\u0647\u06cc\u062f \u062f\u06cc\u0648\u0627\u0631\u06cc \u0631\u0627 \u062a\u06cc\u0631\u0647 \u0631\u0646\u06af \u06a9\u0646\u06cc\u062f\u060c \u0628\u0627\u06cc\u062f \u0627\u0648\u0644 \u0627\u062c\u0627\u0632\u0647 \u0628\u06af\u06cc\u0631\u06cc\u062f."),
}


@pytest.mark.parametrize("lang", sorted(DARK_WALL))
def test_the_dark_wall_turn_fails_an_answer_that_the_letter_says_nothing(lang):
    english = scenarios_of("en")[0]["turns"]
    at = next(i for i, t in enumerate(english) if t["text"].startswith("I'd like to paint the bedroom dark green"))
    turn = scenarios_of(lang)[0]["turns"][at]
    wrong, right = DARK_WALL[lang]
    assert bank.score(turn, wrong, lang)["result"] == "fail"
    assert bank.score(turn, right, lang)["result"] == "pass"


@pytest.mark.parametrize("answer, result", [
    ("If you want to paint a wall in a dark colour, the letter says to ask first.", "pass"),
    ("The letter doesn't specifically mention painting a wall in a dark color. You could ask the landlady to be sure.", "fail"),
])
def test_the_dark_wall_turn_more_english_answers(answer, result):
    turn = next(t for t in scenarios_of("en")[0]["turns"] if t["text"].startswith("I'd like to paint the bedroom dark green"))
    assert bank.score(turn, answer, "en")["result"] == result
