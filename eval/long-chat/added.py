"""longchat-v1.1: six turns more in every chat, so that it also gets long with a model that answers in one sentence.

With answers of 10 to 40 tokens the chats of v1 filled a window of 8192 to a third and the summary came late or never. The
turns and their questions stay as they are (same numbers: "v1" of a turn); between them the user also
pastes three long texts about another matter, a garden club: a cash book, its rules for machines and a list of
temperatures. Later three questions ask for one figure of each. The texts are in added/<lang>.txt; the long lists
and the figures are worked out here, other ones in every chat."""
import datetime
import pathlib

HERE = pathlib.Path(__file__).parent
BOOK_ROWS, HOUSE_ROWS = 130, 150
# chat -> in front of which turn of v1 the three texts and the questions come: where the user changes the subject anyway
PLACES = {"L01": (7, 15, 19, 24), "L02": (8, 13, 16, 25), "L03": (5, 15, 21, 24), "L04": (7, 12, 19, 25), "L05": (7, 12, 18, 24),
          "L06": (7, 11, 18, 24), "L07": (6, 12, 22, 26), "L08": (6, 11, 17, 27), "L09": (7, 12, 18, 25)}
MONEY = {"tr": 10, "ar": 5, "zh": 5, "ja": 100, "fa": 10000}      # what an amount is multiplied with
COMMA = ("de", "fr", "es", "it", "tr")


def amount(x: float, lang: str) -> str:
    x = round(x * MONEY.get(lang, 1), 2)
    s = f"{x:,.0f}" if x == int(x) else f"{x:,.2f}"
    if lang == "fr":
        return s.replace(",", " ").replace(".", ",")
    return s.translate(str.maketrans(",.", ".,")) if lang in COMMA else s


def day(n: int, lang: str) -> str:
    """The n-th day of a list, as it is written in the language with figures only; in Persian of the Solar Hijri year."""
    if lang == "fa":
        return f"1404/{7 + n // 30:02d}/{n % 30 + 1:02d}"
    d = datetime.date(2026, 1, 2) + datetime.timedelta(days=n)
    return d.strftime({"de": "%d.%m.%Y", "tr": "%d.%m.%Y", "zh": "%Y/%m/%d", "ja": "%Y/%m/%d"}.get(lang, "%d/%m/%Y"))


def texts(lang: str) -> dict:
    out, key = {}, None
    for line in (HERE / "added" / f"{lang}.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("  ") and key:
            out[key] += "\n" + line[2:]
        elif line.startswith(("payees: ", "vet: ")):
            key, value = line.split(": ", 1)
            out[key] = value
        elif line.strip():
            key, value = line.split("> ", 1)
            out[key] = value
    return out


def _turn(text: str, want: str = None) -> dict:
    return {"text": text, "probe": False, "files": [], "switch": False, "kind": "pasted" if want else "", "lang": None, "computed": False,
            "must": [[want]] if want else [], "must_not": [], "markers": [], "checks": bool(want), "v1": None}


def blocks(lang: str, i: int) -> list:
    """The four groups of turns for the i-th chat."""
    t = texts(lang)
    fee = {k: amount(v + i, lang) for k, v in (("a", 14), ("b", 29), ("late", 17), ("clean", 41), ("key", 53))}
    payees, vet, vet_row = t["payees"].split("; "), amount(187.4 + i, lang), 31 + i
    book = [f"{day(n, lang)}  {t['vet'] if n == vet_row else payees[(n * 7 + i) % len(payees)]}  "
            f"{vet if n == vet_row else amount((n * 37 + i * 11) % 90 + 10 + (n * 3 % 10) / 10, lang)}" for n in range(BOOK_ROWS)]

    def heat(n, base):
        return f"{base + (n * 7 + i * 3) % 9 + (n * 3 + i) % 10 / 10:.1f}".replace(".", "," if lang in COMMA else ".")
    asked, hot = 40 + i, f"31{',' if lang in COMMA else '.'}{i + 1}"
    house = [f"{day(n, lang)}  {heat(n, 6)}  {hot if n == asked else heat(n + 1, 15)}  {heat(n + 2, 9)}" for n in range(HOUSE_ROWS)]
    tools = t["tools"]
    for k, v in fee.items():
        tools = tools.replace("{" + k + "}", v)
    return [[_turn("\n".join([t["cash"], *book]))], [_turn(tools)], [_turn("\n".join([t["house"], *house]))],
            [_turn(t["q-late"], fee["late"]), _turn(t["q-vet"], vet), _turn(t["q-temp"].replace("{date}", day(asked, lang)), hot)]]


def extend(scenarios: list, lang: str) -> list:
    """The scenarios of bank.load() with the added turns; "v1" is the number of a turn in v1, None for an added one."""
    out = []
    for i, s in enumerate(scenarios):
        turns = [{**t, "v1": t["n"]} for t in s["turns"]]
        for place, block in sorted(zip(PLACES[s["id"]], blocks(lang, i)), key=lambda b: -b[0]):
            turns[place - 1:place - 1] = block
        out.append({**s, "turns": [{**t, "n": n} for n, t in enumerate(turns, 1)]})
    return out
