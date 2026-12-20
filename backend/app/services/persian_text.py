"""Persian text as a person would read it aloud: numbers, dates, amounts, times and phone numbers as words, without the
marks of the formatting and without emoji. The Persian voice (persian_voice.py) gets nothing but words, Latin words and
punctuation. The words themselves are in persian_words.json.

The vowel signs written here (a kasra for the -e that joins two words) are kept by the reader of the voice.
"""
import json
import os
import re
import unicodedata

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "persian_words.json"), encoding="utf-8") as _f:
    WORDS = json.load(_f)
# the words with a fixed reading: numbers, dates and amounts, and words of the app's own texts the reader says wrongly, with
# the reading of a dictionary (docs/reading-aloud.md)
KNOWN = {**WORDS["sounds_of_the_dictionary"], **WORDS["sounds"]}

KASRA, HAMZA, ZWNJ = "\u0650", "\u0654", "\u200c"
LETTER = "\u0621-\u063a\u0641-\u064a\u066e-\u06d3\u06fa-\u06ff"          # letters of the Persian alphabet
_MARKS = "\u064b-\u0655"
_SAME = {"\u064a": "\u06cc", "\u0649": "\u06cc", "\u0643": "\u06a9", "\u06c0": "\u0647" + HAMZA, "\u0640": "", "\u060c": ",", "\u061f": "?", "\u061b": ";",
         "\u066a": "%", "\u066c": "'", "\u066b": "\u066b", "\u00a0": " ", "\u202f": " ", "\u2009": " ", "\u2212": "-", "\u2011": "-", "\u2013": "-",
         "\u2014": " - ", "\u2192": ", ", "\u2022": "\n", "\u2026": "...", "\u00b7": ",", "|": ", "}
NUMBER = r"\d+(?:[',.\u066b]\d+)*"
_AND = f" {WORDS['and']} "
_MONTHS = {**{m: i for i, m in enumerate(WORDS["months"], 1)}, **{m: i for i, m in enumerate(WORDS["solar_months"], 1)},
           **dict.fromkeys(WORDS["more_months"])}


def _names(words):
    return "|".join(sorted(map(re.escape, words), key=len, reverse=True))


def number(n):
    """1405 -> "one thousand and four hundred and five", in Persian."""
    if n < 0:
        return f"{WORDS['minus']} {number(-n)}"
    if n < 20:
        return WORDS["ones"][n]
    parts, scale = [], 0
    while n and scale < len(WORDS["scales"]):
        n, group = divmod(n, 1000)
        if group:
            words = []
            if group >= 100:
                words.append(WORDS["hundreds"][group // 100])
            if 0 < group % 100 < 20:
                words.append(WORDS["ones"][group % 100])
            else:
                words += [w for w in (WORDS["tens"][group % 100 // 10], WORDS["ones"][group % 10] if group % 10 else "") if w]
            said = _AND.join(words)
            parts.append(WORDS["scales"][1] if scale == 1 and group == 1 else f"{said} {WORDS['scales'][scale]}".strip())
        scale += 1
    return _AND.join(reversed(parts))


def bare(word):
    """A word as it is in KNOWN: without the sign for the joining -e."""
    if word in KNOWN:
        return word
    short = word.rstrip(KASRA + HAMZA)
    return short if short in KNOWN else short[:-1] if word.endswith("\u0648\u06cc") else word


def digits(text):
    return " ".join(WORDS["ones"][int(d)] for d in text)


def joined(word):
    """The word with the -e that joins it to the next one."""
    if word.endswith(WORDS["ones"][3]) or word in WORDS["months"] and word[-2:-1] == "\u06cc":
        return word + HAMZA                    # se-ye, zhanviye-ye
    if word.endswith((WORDS["ones"][2], "\u0627")):
        return word + "\u06cc"                  # do-ye
    return word + KASRA


def parse(token):
    """"1.234,56" -> (1234, "56"): which sign separates the decimals, in Persian, German and English writing."""
    token = token.replace("'", "")
    if "\u066b" in token:
        whole, _, rest = token.replace(",", "").replace(".", "").partition("\u066b")
    elif "," in token and "." in token:
        last = max(token.rfind(","), token.rfind("."))
        whole, rest = re.sub("[,.]", "", token[:last]), token[last + 1:]
    else:
        pieces = re.split("[,.]", token)
        thousands = len(pieces) > 1 and all(len(p) == 3 for p in pieces[1:]) and len(pieces[0]) <= 3 and pieces[0] != "0"
        whole, rest = ("".join(pieces), "") if thousands or len(pieces) == 1 or len(pieces) > 2 else pieces
    return int(re.sub(r"\D", "", whole) or 0), re.sub(r"\D", "", rest)


def decimal(token):
    whole, rest = parse(token)
    rest = rest.rstrip("0")
    if not rest:
        return number(whole)
    if rest == "5":
        return number(whole) + _AND + WORDS["half"] if whole else WORDS["half"]
    zeros = len(rest) - len(rest.lstrip("0"))
    tail = digits(rest) if len(rest) > 3 else " ".join(filter(None, (digits("0" * zeros), number(int(rest)))))
    return f"{number(whole)} {WORDS['point']} {tail}"


def _plain_number(token):
    """A number, or a version like 2.8.3, which has more than one point."""
    pieces = re.split("[,.]", token)
    if len(pieces) > 2 and not all(len(p) == 3 for p in pieces[1:]) and len(set(re.findall("[,.]", token))) == 1:
        return f" {WORDS['dot']} ".join(number(int(re.sub(r"\D", "", p))) for p in pieces)
    return decimal(token)


def amount(token, unit):
    """12.13 and the sign of the euro -> twelve euro and thirteen cent."""
    main, small = WORDS["currencies"][unit]
    whole, rest = parse(token)
    if not small or len(rest) > 2:
        return f"{decimal(token)} {main}"
    cents = int(rest.ljust(2, "0")) if rest else 0
    said = [f"{number(whole)} {main}"] if whole or not cents else []
    return _AND.join(said + ([f"{number(cents)} {small}"] if cents else []))


def date(day, month, year=None):
    """15, "Dey", 1405 -> panzdah-e dey-e hezar ..."""
    last = number(day).split()[-1]
    said = joined(ordinal(day) if last in WORDS["ordinals"] else number(day)) + " "
    return said + (f"{joined(month)} {number(year)}" if year else month)


def _numeric_date(m):
    a, b, c = (int(x) for x in m.groups())
    year, month, day = (a, b, c) if a > 31 else (c, b, a)
    if not (1 <= month <= 12 and 1 <= day <= 31 and (1200 <= year <= 1500 or 1800 <= year <= 2200)):
        return m.group(0)
    return date(day, WORDS["solar_months" if year < 1600 else "months"][month - 1], year)


def _time(m):
    hour, minute = int(m.group(1)), int(m.group(2) or 0)
    if hour > 24 or minute > 59:
        return m.group(0)
    said = number(hour)
    if minute:
        short = {15: WORDS["quarter"], 30: WORDS["half"]}.get(minute) if hour <= 12 else None
        said += _AND + (short or f"{number(minute)} {WORDS['minute']}")
    return f"{joined(WORDS['hour'])} {joined(said) + ' ' + m.group(3) if (m.lastindex or 0) > 2 else said}"


def _phone(m):
    said = m.group(0)
    if sum(c.isdigit() for c in said) < 7:
        return said
    groups = re.findall(r"\d+", said)
    if len(groups) == 1:                       # 09121234567: in the groups people say it in
        groups = [groups[0][:4], *re.findall(r"\d{3}(?!\d$)|\d+$", groups[0][4:])]
    return (WORDS["plus"] + " " if said.startswith("+") else "") + ", ".join(map(digits, groups)) + " "


def _code(m):
    """An IBAN or another long number that nobody reads as an amount: digit by digit."""
    return ", ".join(" ".join(digits(p) if p.isdigit() else " ".join(p) for p in re.findall(r"\d+|[A-Za-z]+", g)) for g in m.group(0).split()) + " "


def _address(m):
    said = re.sub(r"^www\.", "", m.group(0).rstrip("."))
    for sign, word in (("@", "at"), (".", "dot"), ("-", "dash"), ("_", "underscore"), ("/", "dash")):
        said = said.replace(sign, f" {WORDS[word]} " if sign != "/" else " ")
    return said + "." * (len(m.group(0)) - len(m.group(0).rstrip(".")))


def _formatting(text):
    text = re.sub(r"```[\s\S]*?(?:```|$)", "\n", text)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"(?m)^[ \t]*\|?[ \t:|-]*-{3,}[ \t:|-]*$", "", text)
    text = re.sub(r"(?m)^[ \t]*\||\|[ \t]*$", "", text)
    text = re.sub(r"(?m)^[ \t]*(?:#{1,6}|>|[-*+])[ \t]+(?:\[[ xX]\][ \t]+)?", "", text)
    return re.sub(r"\*+|__|`|~~", "", text)


def _letters(text):
    """One way of writing the letters, digits 0-9, no emoji and no invisible signs (the half space stays)."""
    out = []
    for c in unicodedata.normalize("NFC", text):
        c = _SAME.get(c, c)
        if len(c) == 1 and c not in "\n\u066b" + ZWNJ:
            kind = unicodedata.category(c)
            if kind == "Nd":
                c = str(unicodedata.digit(c))
            elif c in WORDS["units"] or c in WORDS["currencies"] or c in "\u00b2\u00b3":
                pass
            elif c == "\t":
                c = " "
            elif kind in ("So", "Sk", "Cf", "Cc", "Cs", "Co", "Cn", "Me") or "\ufe00" <= c <= "\ufe0f":
                c = ""
        out.append(c)
    return "".join(out).replace("\u06be.", "\u0647.")


def _numbers(text):
    months, money, units = _names(_MONTHS), _names(WORDS["currencies"]), _names(WORDS["units"])
    end = f"(?![{LETTER}{ZWNJ}])"
    part = rf"(?:\s+({_names(WORDS['day_parts'])}){end})?"
    year_mark = rf"(?:\s*{WORDS['gregorian_mark']}\.?(?=\s|$|[,;)]))"
    steps = [
        (r"\d{16,}", lambda m: f" {digits(m.group(0))} "),
        (r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b", _code),
        (r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+\.?|\b(?:www\.)?(?:[A-Za-z0-9-]+\.)+(?:com|org|net|de|ir|at|ch|io|eu|fr|it|es|info)\b(?:/[\w./-]*)?", _address),
        (r"\b(?=\w*[A-Za-z])[\w-]+\.(?=[A-Za-z]{2,4}\b|mp3\b)", lambda m: m.group(0)[:-1] + f" {WORDS['dot']} "),
        (r"(?m)^\s*(\d{1,3})[.)](?=\s)", lambda m: number(int(m.group(1))) + ","),
        (r"(?<![\d.])(\d{1,4})[./-](\d{1,2})[./-](\d{1,4})(?![\d.]\d|\d)", _numeric_date),
        (rf"(?<!\d)(\d{{4}}){year_mark}", lambda m: f"{number(int(m.group(1)))} {WORDS['gregorian']}"),
        (rf"(?<![\d.,])(\d{{1,2}})(?:\s*{WORDS['ones'][1][-1]}?{ZWNJ}?\u0627?\u0645)?\s+({months}){end}(?:\s*,?\s*(\d{{4}})(?!\d))?",
         lambda m: date(int(m.group(1)), m.group(2), int(m.group(3)) if m.group(3) else None) if 1 <= int(m.group(1)) <= 31 else m.group(0)),
        (r"(?<=\d)\s*-\s*(?=\d{1,2}:\d)", f" {WORDS['to']} "),
        (rf"(?<=:\d\d\s{WORDS['to']}\s)(\d{{1,2}}):(\d\d)(?!\d)", lambda m: _time(m).split(" ", 1)[1]),
        (rf"(?:{WORDS['hour']}[{KASRA}]?\s+)?(?<![\d:])(\d{{1,2}}):(\d{{2}})(?::\d{{2}})?(?![\d:]){part}", _time),
        (rf"{WORDS['hour']}[{KASRA}]?\s+(\d{{1,2}})()(?![\d.,:'\u066b]\d|\d){part}", _time),
        (r"(?<![\w.,'])(?:\+|00?)[1-9][\d ()/-]{5,}\d(?![.,']\d)", _phone),
        (rf"(?<![\w.,'])\d{{9,}}(?![.,']?\d)(?!\s*(?:{money}|{WORDS['percent']}|%))", _code),
        (r"\b[A-Za-z]+(?:-\d+)+\b", lambda m: m.group(0).replace("-", ", ")),
        (rf"(?<![\w.,/])({NUMBER})\s*-\s*(?={NUMBER})", lambda m: f"{m.group(1)} {WORDS['to']} "),
        (rf"(?<![\w.,])-(?={NUMBER})", WORDS["minus"] + " "),
        (rf"({_names(c for c in WORDS['currencies'] if not c.isalpha())})\s*({NUMBER})", lambda m: amount(m.group(2), m.group(1))),
        (rf"({NUMBER})\s*({money})(?![A-Za-z])(?:{end})", lambda m: amount(m.group(1), m.group(2))),
        (rf"({NUMBER})\s*%", lambda m: f"{decimal(m.group(1))} {WORDS['percent']}"),
        (rf"({NUMBER})\s*({units})(?![A-Za-z\u00b2\u00b3])", lambda m: f"{decimal(m.group(1))} {WORDS['units'][m.group(2)]}"),
        (rf"(?:(?<={WORDS['before_a_number']['§'][:-1]} )§\s*(?=\d))", ""),
        (rf"(?<![{LETTER}])({_names(WORDS['before_a_number'])})\.?\s*(?=\d)", lambda m: WORDS["before_a_number"][m.group(1)] + " "),
        (r"(?<![\d/])\d/\d(?![\d/])", lambda m: WORDS["fractions"].get(m.group(0), m.group(0))),
        (r"(?<![\d/])(\d+)/(\d+)(?![\d/])", lambda m: f"{number(int(m.group(1)))} {WORDS['point']} {number(int(m.group(2)))}"),
        (rf"(\d+)\s?{ZWNJ}?(?:\u0627)?\u0645(\u06cc\u0646)?{end}", lambda m: ordinal(int(m.group(1))) + (m.group(2) or "")),
        (NUMBER, lambda m: f" {_plain_number(m.group(0))} "),
    ]
    for pattern, said in steps:
        text = re.sub(pattern, said, text)
    return text


def ordinal(n):
    """5 -> panjom, 23 -> bist o sevvom"""
    before, _, last = number(n).rpartition(" ")
    return f"{before} {WORDS['ordinals'].get(last, last + chr(0x645))}".strip()


_NO, _NINE = WORDS["no"], WORDS["ones"][9]
_ALONE = rf"(?<![{LETTER}{_MARKS}{ZWNJ}]){_NO}(?![{LETTER}{_MARKS}{ZWNJ}])"
_NUMBER_WORDS = _names([*WORDS["tens"][2:], *WORDS["hundreds"][1:], *WORDS["scales"][1:]])


def _no_or_nine(text):
    """"No" and "nine" are written alike. It is always "no", which must never be turned round, but for what is surely a
    number: directly before something counted, before "and a half", after "hour", "number" or "page", and after "twenty
    and". "Neither ... nor" (the word twice in a sentence, not after those) is "no" also before a day or a year, and so is "not ... but rather". The
    nine of our own numbers carries its vowel sign and is not touched here."""
    sure = (rf"(?:(?<![{LETTER}{ZWNJ}])(?:{_names(WORDS['before_nine'])})[{KASRA}{HAMZA}]? |(?<![{LETTER}{ZWNJ}])(?:{_NUMBER_WORDS}){_AND})")
    text = re.sub(f"({sure}){_ALONE}", lambda m: m.group(1) + _NINE, text)
    counted = rf"(?= (?:{_names(WORDS['counted'])})(?![{LETTER}])|{_AND}(?:{WORDS['half']}|{WORDS['quarter']})(?![{LETTER}]))"
    parts = re.split(r"([.?!\n])", text)
    return "".join(p if len(re.findall(_ALONE, p)) > 1 or WORDS["but_rather"] in p else re.sub(_ALONE + counted, _NINE, p) for p in parts)


def _pairs(text):
    """The -e between two words that always belong together ("rental contract"); the reader does not always hear it."""
    for pair, said in WORDS["joined_pairs"].items():
        text = re.sub(rf"(?<![{LETTER}]){pair}(?![{LETTER}])", said, text)
    return text


def spoken(text):
    """The text as it is read: one sentence or list item per line, each with a mark at its end."""
    text = _letters(_formatting(text))
    for short, full in WORDS["abbreviations"].items():
        text = re.sub(rf"(?<![{LETTER}]){re.escape(short).replace('[.]', '.').replace(chr(92) + '.', chr(92) + '.[ ]?')}\.?(?![{LETTER}])", full, text)
    text = re.sub(r"\b(Dr|Prof|Mr|Mrs|Ms|Nr|St|Str|Co|Inc|Ltd|ca|etc)\.(?=\s)", r"\1", text)
    text = _numbers(text)
    for sign, word in WORDS["signs"].items():
        text = text.replace(sign, f" {word} ")
    text = re.sub(r"(?<=\w)-(?=\w)", " ", text)
    text = re.sub(r"\s-+\s|[()\[\]{}]", ", ", text)
    text = re.sub(rf"[^\w\s,.?!;:{ZWNJ}{_MARKS}']", " ", text)
    text = re.sub(r"_|(?<![A-Za-z])'|'(?![A-Za-z])", " ", text)
    lines = []
    for line in text.split("\n"):
        line = re.sub(r"\s+", " ", line).strip()
        line = re.sub(r"\s+(?=[,.?!;:])", "", line)
        line = re.sub(r"[,;:]+(?=[,.?!;:])", "", line).lstrip(",.?!;: ")
        line = re.sub(r"\.{2,}", ".", line)
        line = re.sub(r"([,.?!;:])(?=[^\s,.?!;:])", r"\1 ", line)
        if re.search(r"\w", line):
            line = _pairs(_no_or_nine(line))
            lines += re.split(r"(?<=[.?!])\s+", line if line[-1] in ".?!" else line.rstrip(",;: ") + ".")
    return "\n".join(lines)
