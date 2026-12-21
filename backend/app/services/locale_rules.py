"""Words and formats of letters in several languages, in one place.

The rule-based reading of letters (dates, amounts, kinds of letters, reference numbers, signs of a scam) works on
English, German, French, Spanish, Italian and Turkish text, and on Arabic, Persian, Chinese and Japanese text. Each
rule is a regular expression fragment per language code, so supporting a language means adding its fragments here,
nothing else (docs/adding-a-language.md). The languages written in another script keep their words as data in
locale_data/<code>.json (scripts/check-languages.py: Arabic script only in data and translation files); they are
merged into the same tables when this module is loaded.

    RULES["deadline"]["fr"]  ->  "échéance|date limite|..."
    rule("deadline")         ->  the fragments of all languages joined with "|"

The rules never decide anything alone; dates_service, facts_service and document_checks combine them. All of them
are matched with re.IGNORECASE, and accents are optional where a scan or a photo often loses them. Text is read with
its digits made Latin first (normalize_digits: Persian, Arabic-Indic and full-width digits), and a word of a script
without spaces between words (Chinese, Japanese) or with letters joined to the next word (Arabic, Persian) needs no
word boundary (WB).
"""
import json
import os
import re
import unicodedata
from datetime import date
from typing import Dict, Iterable, List, Optional, Tuple

from app.services import locale_ru

LANGUAGES = ("en", "de", "fr", "es", "it", "tr")  # the languages letters are read in (plus those of locale_data, below)
LANGUAGES += ("ru",)  # Russian: its words are in locale_ru.py

# ---------------------------------------------------------------------------------------------------------------
# Scripts without word boundaries a regular expression can see: Arabic and Persian letters join prefixes and
# suffixes to a word ("\u0648\u0627\u0644\u0645\u0628\u0644\u063a", "\u0628\u0627\u0644\u0625\u062c\u0645\u0627\u0644\u064a"), Chinese and Japanese write no spaces at all ("本期应缴电费"). A rule word
# that starts or ends with such a character stands anywhere; every other word still needs \b.
NOSPACE = ("\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufefc\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff"
           "\uf900-\ufaff\uff66-\uff9f")
WB = rf"(?:\b|(?=[{NOSPACE}])|(?<=[{NOSPACE}]))"  # a word boundary, or a character of those scripts on either side


def bounded(alternation: str) -> str:
    """The alternation as whole words: WB(?:...)WB."""
    return f"{WB}(?:{alternation}){WB}"


# Persian (\u06f0-\u06f9) and Arabic-Indic (\u0660-\u0669) digits, full-width digits (０-９), the Arabic thousands
# separator and decimal sign (\u066c, \u066b), the Arabic percent sign and the full-width colon: one character for one, so
# every place in the text stays where it was.
_DIGITS = str.maketrans({**{chr(0x06F0 + i): str(i) for i in range(10)}, **{chr(0x0660 + i): str(i) for i in range(10)},
                         **{chr(0xFF10 + i): str(i) for i in range(10)},
                         "\u066c": ",", "\u066b": ".", "\u066a": "%", "：": ":", "／": "/"})


# marks inside a number that are not on a Latin keyboard, one character for one:
# "\uff11\uff12\uff0c\uff13\uff14\uff10" and "\uff11\uff0c\uff12\uff18\uff10\uff0e\uff15\uff10": full-width figures with full-width marks; between other figures the full-width
# comma also parts two clauses ("\u51712\uff0c300\u5143"), so it counts only in "1\uff0c250\uff0c000" and "12\uff0c000"
# "\u06f1\u06f2\u06f5\u060c\u06f0\u06f0\u06f0": the Arabic comma without a space; "\u06f1\u06f2\u06f5/\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646" and "\u06f8\u06f4/\u06f2\u06f0 \u06cc\u0648\u0631\u0648": the Persian slash, only in front of a currency
# A number a mark makes doubtful is not read (dates_service.NUMBER): no amount is better than a part of one.
_MARKS = re.compile("[0-9\uff10-\uff19][\uff0c\uff0e\u060c/][0-9\uff10-\uff19]")
_FULL_WIDTH_NUMBER = re.compile("(?<![0-9\uff10-\uff19])[\uff10-\uff19]{1,3}(?:\uff0c[\uff10-\uff19]{3})+(?:\uff0e[\uff10-\uff19]{1,2})?(?![0-9\uff10-\uff19])|"
                                "(?<=[0-9\uff10-\uff19])\uff0e(?=[0-9\uff10-\uff19])")
_MARK_GROUPS = re.compile("(?<![0-9])[0-9]{1,3}(?:\uff0c[0-9]{3}){2,}(?![0-9])|(?<![0-9])[0-9]{1,3}\uff0c000(?![0-9])|"
                          "(?<![0-9])[0-9]{1,3}(?:\u060c[0-9]{3})+(?![0-9])")
_PERSIAN_SLASH = re.compile("(?<![0-9/])[0-9]{1,3}(?:/[0-9]{3})+(?![0-9/])(?=[\\s\u200c]{0,2}(?:\u0631[\u06cc\u064a]\u0627\u0644|\u062a\u0648\u0645\u0627\u0646))")
_PERSIAN_DECIMAL = re.compile("(?<![0-9/])[0-9]+/[0-9]{1,2}(?![0-9/])(?=[\\s\u200c]{0,2}(?:\u06cc\u0648\u0631\u0648|\u062f\u0644\u0627\u0631|\u067e\u0648\u0646\u062f|\u0645[\u06cc\u064a]\u0644[\u06cc\u064a]))")
_ARABIC_RIAL = re.compile("(?<![\u0621-\u064a])\u0631\u064a\u0627\u0644(?![\u0621-\u064a])(?!\\s+(?:\u0633\u0639\u0648\u062f|\u0639\u0645\u0627\u0646|\u0642\u0637\u0631|\u064a\u0645\u0646))")
_ONLY_PERSIAN = re.compile("[\u067e\u0686\u0698\u06af]")
_ONLY_ARABIC = re.compile("[\u0629\u0649]|(?<![\u0621-\u064a])\u0627\u0644")


def _written_in_persian(text: str) -> bool:
    """Letters Arabic does not have outnumber what Persian does not have (a Saudi or Qatari rial is no Iranian one)."""
    return len(_ONLY_PERSIAN.findall(text)) > max(1, len(_ONLY_ARABIC.findall(text)))


def normalize_digits(text: Optional[str]) -> str:
    """The text with Latin digits ("\u06f7\u06f5\u06f1\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644" -> "751,000 \u0631\u06cc\u0627\u0644", "１２月" -> "12月"), same length."""
    text = text or ""
    if _MARKS.search(text):
        text = _FULL_WIDTH_NUMBER.sub(lambda m: m.group(0).replace("\uff0c", ",").replace("\uff0e", "."), text)
    text = text.translate(_DIGITS)
    if _MARKS.search(text):
        text = _MARK_GROUPS.sub(lambda m: re.sub("[\uff0c\u060c]", ",", m.group(0)), text)
        text = _PERSIAN_SLASH.sub(lambda m: m.group(0).replace("/", ","), text)
        text = _PERSIAN_DECIMAL.sub(lambda m: m.group(0).replace("/", "."), text)
    if _ARABIC_RIAL.search(text) and _written_in_persian(text):
        text = _ARABIC_RIAL.sub("\u0631\u06cc\u0627\u0644", text)  # "\u0631\u064a\u0627\u0644" with the Arabic yeh, as many PDFs write it
    return text


# ---------------------------------------------------------------------------------------------------------------
# Rule data of the languages in other scripts (locale_data/<code>.json). In an Arabic or Persian fragment every letter
# also matches its common variants (alef with or without hamza, Arabic and Persian yeh and kaf), and between two
# letters a vowel sign, a tatweel, a zero-width non-joiner or a space may stand: text read from a PDF or a photo of
# such a letter has them inside words ("\u0641 \u0627 \u062a\u0648\u0631 \u0629" for "\u0641\u0627\u062a\u0648\u0631\u0629"). A fragment that starts with ~ is taken as written.
_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "locale_data")
_AR_LETTER = re.compile("[\u0621-\u064a\u066e-\u06d3\u06d5\u06fa-\u06fc\u06ff]")
_AR_VARIANTS = {"\u064a": "\u064a\u06cc\u0649", "\u06cc": "\u064a\u06cc\u0649", "\u0649": "\u064a\u06cc\u0649",
                "\u0643": "\u0643\u06a9", "\u06a9": "\u0643\u06a9",
                "\u0627": "\u0627\u0623\u0625\u0622", "\u0623": "\u0627\u0623\u0625\u0622", "\u0625": "\u0627\u0623\u0625\u0622",
                "\u0622": "\u0627\u0623\u0625\u0622"}
_AR_GAP = "[\u064b-\u065f\u0670\u0640\u200c ]{0,3}"


def _alternatives(fragment: str) -> List[str]:
    """The top-level alternatives of a regular expression ("a|b(?:c|d)" -> ["a", "b(?:c|d)"])."""
    parts, depth, in_class, start, i = [], 0, False, 0, 0
    while i < len(fragment):
        ch = fragment[i]
        if ch == "\\":
            i += 2
            continue
        if in_class:
            in_class = ch != "]"
        elif ch == "[":
            in_class = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "|" and depth == 0:
            parts.append(fragment[start:i])
            start = i + 1
        i += 1
    return parts + [fragment[start:]]


def loose(fragment: str) -> str:
    """An Arabic or Persian fragment that also matches the variants and gaps above (an alternative with ~ in front
    as written)."""
    parts = _alternatives(fragment)
    if len(parts) > 1:
        return "|".join(loose(p) for p in parts)
    if fragment.startswith("~"):
        return fragment[1:]
    out, prev_letter, in_class, i = [], False, False, 0
    while i < len(fragment):
        ch = fragment[i]
        if ch == "\\":
            out.append(fragment[i:i + 2])
            i, prev_letter = i + 2, False
            continue
        if in_class:
            out.append(ch)
            in_class = ch != "]"
        elif ch == "[":
            out.append(ch)
            in_class, prev_letter = True, False
        elif _AR_LETTER.match(ch):
            if prev_letter:
                out.append(_AR_GAP)
            variants = _AR_VARIANTS.get(ch)
            out.append(f"[{variants}]" if variants else ch)
            prev_letter = True
        elif ch == "\u200c":  # a zero-width non-joiner in a word: also written as a space or not at all
            out.append(_AR_GAP)
            prev_letter = False
        elif ch == " ":
            out.append(r"\s{0,3}")
            prev_letter = False
        else:
            out.append(ch)
            prev_letter = False
        i += 1
    return "".join(out)


def _ar_key(text: str) -> str:
    """An Arabic or Persian word for looking it up: without vowel signs, tatweel, gaps, and with one form of alef, yeh
    and kaf."""
    text = re.sub("[\u064b-\u065f\u0670\u0640\u200c\\s]", "", text or "")
    return text.translate(str.maketrans("\u06cc\u0649\u06a9\u0623\u0625\u0622", "\u064a\u064a\u0643\u0627\u0627\u0627"))


def _load_data() -> Dict[str, dict]:
    out = {}
    if os.path.isdir(_DATA_DIR):
        for name in sorted(os.listdir(_DATA_DIR)):
            if name.endswith(".json"):
                with open(os.path.join(_DATA_DIR, name), encoding="utf-8") as f:
                    out[name[:-5]] = json.load(f)
    return out


DATA = _load_data()
LANGUAGES = LANGUAGES + tuple(code for code in DATA if code not in LANGUAGES)


def _frag(code: str, fragment: str) -> str:
    """A fragment of a data language as a regular expression (loose() for the Arabic script)."""
    if not fragment:
        return fragment
    if DATA.get(code, {}).get("script") == "arabic":
        return loose(fragment)
    return "|".join(p[1:] if p.startswith("~") else p for p in _alternatives(fragment))

_A = "['’]"  # apostrophe, straight or typographic

# English names of languages by ISO 639-1 code: prompts name the language the answer is written in ("Write in French").
# Any language of the UI or of a question can be named here; the rules below only matter for reading letters.
LANGUAGE_NAMES = {
    "en": "English", "de": "German", "fr": "French", "es": "Spanish", "it": "Italian", "tr": "Turkish", "pt": "Portuguese",
    "nl": "Dutch", "pl": "Polish", "ru": "Russian", "uk": "Ukrainian", "cs": "Czech", "sk": "Slovak", "hu": "Hungarian",
    "ro": "Romanian", "bg": "Bulgarian", "el": "Greek", "sv": "Swedish", "da": "Danish", "no": "Norwegian", "nb": "Norwegian",
    "fi": "Finnish", "hr": "Croatian", "sr": "Serbian", "sl": "Slovenian", "ca": "Catalan", "ar": "Arabic", "fa": "Persian",
    "he": "Hebrew", "hi": "Hindi", "bn": "Bengali", "ur": "Urdu", "id": "Indonesian", "ms": "Malay", "vi": "Vietnamese",
    "th": "Thai", "ja": "Japanese", "ko": "Korean", "zh": "Chinese", "sq": "Albanian", "lt": "Lithuanian", "lv": "Latvian",
    "et": "Estonian",
}


def language_name(code: Optional[str]) -> Optional[str]:
    """"de" / "de-AT" / "DE" -> "German"; None for a code that is not known."""
    return LANGUAGE_NAMES.get((code or "").lower().replace("_", "-").split("-")[0])

# ---------------------------------------------------------------------------------------------------------------
# Months. Names without accents are added automatically (a scan often loses them: "decembre").
MONTH_NAMES: Dict[str, Dict[str, int]] = {
    "en": {"january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7, "august": 8,
           "september": 9, "october": 10, "november": 11, "december": 12, "sept": 9},
    "de": {"januar": 1, "jänner": 1, "februar": 2, "märz": 3, "maerz": 3, "april": 4, "mai": 5, "juni": 6, "juli": 7,
           "august": 8, "september": 9, "oktober": 10, "november": 11, "dezember": 12},
    "fr": {"janvier": 1, "février": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7, "août": 8,
           "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12},
    "es": {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
           "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12},
    "it": {"gennaio": 1, "febbraio": 2, "marzo": 3, "aprile": 4, "maggio": 5, "giugno": 6, "luglio": 7, "agosto": 8,
           "settembre": 9, "ottobre": 10, "novembre": 11, "dicembre": 12},
    "tr": {"ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "haziran": 6, "temmuz": 7, "ağustos": 8,
           "eylül": 9, "ekim": 10, "kasım": 11, "aralık": 12},
}


def strip_accents(text: str) -> str:
    """Lower case without accents ("Décembre" -> "decembre", "Aralık" -> "aralik")."""
    text = text.replace("ı", "i").replace("İ", "i").lower()
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


for _code, _d in DATA.items():
    if _d.get("months"):
        MONTH_NAMES[_code] = dict(_d["months"])
MONTH_NAMES["ru"] = dict(locale_ru.MONTHS)


def _month_table() -> Dict[str, int]:
    table: Dict[str, int] = {}
    for code, names in MONTH_NAMES.items():
        for name, number in names.items():
            if DATA.get(code, {}).get("script") == "arabic":
                table[_ar_key(name)] = number
                continue
            table[name] = number
            table.setdefault(strip_accents(name), number)
    return table


def _month_alternation(tables) -> str:
    """The names as one alternation, longest first; Arabic-script names as loose() patterns."""
    names = []
    for code, table in tables:
        arabic = DATA.get(code, {}).get("script") == "arabic"
        for name in table:
            names.append((len(name), loose(name) if arabic else name))
            if not arabic and strip_accents(name) != name:
                names.append((len(name), strip_accents(name)))
    return "|".join(p for _, p in sorted(set(names), key=lambda x: (-x[0], x[1])))


MONTHS = _month_table()
MONTH_PATTERN = _month_alternation(MONTH_NAMES.items())


# The short names ("5 Dec 2026", "15. Dez. 2026", "le 5 déc. 2026"; also without accents). Kept apart from MONTHS: many
# are words of some language ("set", "ara", "mar", "gen", "may"), so dates_service reads one only with a day beside it
# and a year (or a word like "by") around it, and nothing else reads them. Arabic, Persian, Chinese and Japanese letters
# have no short names.
SHORT_MONTH_NAMES: Dict[str, Dict[str, int]] = {
    "en": {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10,
           "nov": 11, "dec": 12},
    "de": {"jan": 1, "jän": 1, "feb": 2, "mär": 3, "mrz": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "sept": 9,
           "okt": 10, "nov": 11, "dez": 12},
    "fr": {"janv": 1, "jan": 1, "févr": 2, "fév": 2, "mar": 3, "avr": 4, "juil": 7, "sept": 9, "sep": 9, "oct": 10, "nov": 11,
           "déc": 12},
    "es": {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7, "ago": 8, "sep": 9, "sept": 9, "set": 9,
           "oct": 10, "nov": 11, "dic": 12},
    "it": {"gen": 1, "feb": 2, "mar": 3, "apr": 4, "mag": 5, "giu": 6, "lug": 7, "ago": 8, "set": 9, "sett": 9, "ott": 10,
           "nov": 11, "dic": 12},
    "tr": {"oca": 1, "şub": 2, "mar": 3, "nis": 4, "may": 5, "haz": 6, "tem": 7, "ağu": 8, "eyl": 9, "eki": 10, "kas": 11,
           "ara": 12},
}
SHORT_MONTH_NAMES["ru"] = dict(locale_ru.SHORT_MONTHS)
SHORT_MONTHS = {spelling: number for names in SHORT_MONTH_NAMES.values() for name, number in names.items()
                for spelling in (name, strip_accents(name))}
# short names that are words of their own: never read in a date without a year
_SHORT_WORDS = {"set", "ara", "ago", "gen", "eki", "kas", "tem", "nis", "mag", "oca", "may", "mar", "sett"}


def _longest_first(names) -> str:
    return "|".join(sorted(set(names), key=lambda n: (-len(n), n)))


SHORT_MONTH_PATTERN = _longest_first(SHORT_MONTHS)
SHORT_MONTH_PATTERN_EN = _longest_first(SHORT_MONTH_NAMES["en"])  # "Dec 5, 2026": the month first is English
SHORT_MONTH_PATTERN_SAFE = _longest_first(n for n in SHORT_MONTHS if n not in _SHORT_WORDS)


def month_number(name: str) -> Optional[int]:
    name = name.lower().rstrip(".")
    plain = strip_accents(name)
    return (MONTHS.get(name) or MONTHS.get(plain) or MONTHS.get(_ar_key(name)) or SHORT_MONTHS.get(name)
            or SHORT_MONTHS.get(plain))


# The months of the Solar Hijri calendar (Persian letters: "\u06f2\u06f3 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5"), apart from the Gregorian ones: a date with one of them
# is converted (jalali_to_gregorian).
JALALI_MONTHS = {_ar_key(name): number for d in DATA.values() for name, number in (d.get("jalali_months") or {}).items()}
JALALI_MONTH_PATTERN = _month_alternation([(c, d["jalali_months"]) for c, d in DATA.items() if d.get("jalali_months")])
JALALI_MONTH_NAMES: List[str] = next((d["jalali_month_names"] for d in DATA.values() if d.get("jalali_month_names")), [])


# "27 Aban 1405" in Latin letters; the words for month and year that may stand between the month's name and the year, and
# the weekdays (0 is Monday)
JALALI_MONTHS_LATIN = {name: number for d in DATA.values() for name, number in (d.get("jalali_months_latin") or {}).items()}
JALALI_LATIN_PATTERN = "|".join(sorted(JALALI_MONTHS_LATIN, key=len, reverse=True)) or "(?!)"
JALALI_MONTH_WORD = "|".join(loose(d["jalali_month_word"]) for d in DATA.values() if d.get("jalali_month_word")) or "(?!)"
JALALI_YEAR_WORD = "|".join(loose(d["jalali_year_word"]) for d in DATA.values() if d.get("jalali_year_word")) or "(?!)"
_JALALI_WEEKDAYS = {_ar_key(name): number for d in DATA.values() for name, number in (d.get("jalali_weekdays") or {}).items()}
JALALI_WEEKDAY_PATTERN = _month_alternation([(c, d["jalali_weekdays"]) for c, d in DATA.items() if d.get("jalali_weekdays")]) or "(?!)"


def jalali_month_number(name: str) -> Optional[int]:
    return JALALI_MONTHS.get(_ar_key(name)) or JALALI_MONTHS_LATIN.get(name.lower())


def jalali_weekday(name: str) -> Optional[int]:
    return _JALALI_WEEKDAYS.get(_ar_key(name))


# ---------------------------------------------------------------------------------------------------------------
# The Solar Hijri (Jalali) calendar of Iran and Afghanistan. The algorithm of jalaali-js (Borkowski's breaks of the
# 2820-year cycle): exact for the years -61 to 3177 of that calendar, no dependency. Integer division and remainder
# truncate toward zero, as in JavaScript.
_BREAKS = (-61, 9, 38, 199, 426, 686, 756, 818, 1111, 1181, 1210, 1635, 2060, 2097, 2192, 2262, 2324, 2394, 2456, 3178)


def _div(a: int, b: int) -> int:
    return int(a / b)


def _mod(a: int, b: int) -> int:
    return a - _div(a, b) * b


def _jal_cal(jy: int) -> Tuple[int, int, int]:
    """(leap: 0 for a leap year, the Gregorian year of its start, the day of March of 1 Farvardin)."""
    if jy < _BREAKS[0] or jy >= _BREAKS[-1]:
        raise ValueError(f"Solar Hijri year out of range: {jy}")
    gy, leap_j, jp, jump = jy + 621, -14, _BREAKS[0], 0
    for jm in _BREAKS[1:]:
        jump = jm - jp
        if jy < jm:
            break
        leap_j += _div(jump, 33) * 8 + _div(_mod(jump, 33), 4)
        jp = jm
    n = jy - jp
    leap_j += _div(n, 33) * 8 + _div(_mod(n, 33) + 3, 4)
    if _mod(jump, 33) == 4 and jump - n == 4:
        leap_j += 1
    leap_g = _div(gy, 4) - _div((_div(gy, 100) + 1) * 3, 4) - 150
    march = 20 + leap_j - leap_g
    if jump - n < 6:
        n = n - jump + _div(jump + 4, 33) * 33
    leap = _mod(_mod(n + 1, 33) - 1, 4)
    return (4 if leap == -1 else leap), gy, march


def _g2d(gy: int, gm: int, gd: int) -> int:
    d = _div((gy + _div(gm - 8, 6) + 100100) * 1461, 4) + _div(153 * _mod(gm + 9, 12) + 2, 5) + gd - 34840408
    return d - _div(_div(gy + 100100 + _div(gm - 8, 6), 100) * 3, 4) + 752


def _d2g(jdn: int) -> Tuple[int, int, int]:
    j = 4 * jdn + 139361631
    j = j + _div(_div(4 * jdn + 183187720, 146097) * 3, 4) * 4 - 3908
    i = _div(_mod(j, 1461), 4) * 5 + 308
    gd = _div(_mod(i, 153), 5) + 1
    gm = _mod(_div(i, 153), 12) + 1
    return _div(j, 1461) - 100100 + _div(8 - gm, 6), gm, gd


def jalali_month_length(jy: int, jm: int) -> int:
    if jm <= 6:
        return 31
    if jm <= 11:
        return 30
    return 30 if _jal_cal(jy)[0] == 0 else 29


def jalali_to_gregorian(jy: int, jm: int, jd: int) -> date:
    """1405/09/23 (23 Azar 1405) -> date(2026, 12, 14). ValueError for a day that does not exist."""
    if not 1 <= jm <= 12 or not 1 <= jd <= jalali_month_length(jy, jm):
        raise ValueError(f"no such Solar Hijri date: {jy}/{jm}/{jd}")
    _, gy, march = _jal_cal(jy)
    return date(*_d2g(_g2d(gy, 3, march) + (jm - 1) * 31 - _div(jm, 7) * (jm - 7) + jd - 1))


def gregorian_to_jalali(day: date) -> Tuple[int, int, int]:
    """date(2026, 12, 14) -> (1405, 9, 23)."""
    jdn = _g2d(day.year, day.month, day.day)
    jy = day.year - 621
    leap, _, march = _jal_cal(jy)
    k = jdn - _g2d(day.year, 3, march)
    if k >= 0:
        if k <= 185:
            return jy, 1 + _div(k, 31), _mod(k, 31) + 1
        k -= 186
    else:
        jy -= 1
        k += 179
        if leap == 1:
            k += 1
    return jy, 7 + _div(k, 30), _mod(k, 30) + 1


# Japanese eras in front of a year: "令和8年" is 2026 ("元" is the first year of an era)
ERAS = {"令和": 2018, "平成": 1988, "昭和": 1925}


# ---------------------------------------------------------------------------------------------------------------
# Currencies: what is written next to a number -> ISO code. "$" is US dollars unless the text says CAD, AUD, ...
CURRENCY_WORDS = {
    "EUR": r"EUR|euros?|€", "USD": r"USD|US ?\$|dollars?|\$", "GBP": r"GBP|£", "CHF": r"CHF|SFr\.?|Fr\.",
    "TRY": r"TRY|TL|₺|lira|liras", "JPY": r"JPY|¥", "CAD": r"CAD|CA ?\$|C\$", "AUD": r"AUD|AU ?\$|A\$",
    "NZD": r"NZD|NZ ?\$", "SEK": r"SEK", "NOK": r"NOK", "DKK": r"DKK", "PLN": r"PLN|zł", "CZK": r"CZK|Kč",
    "HUF": r"HUF", "INR": r"INR|₹|Rs\.?", "CNY": r"CNY|RMB", "BRL": r"BRL|R\$", "MXN": r"MXN",
    "AED": r"AED", "SAR": r"SAR", "IRR": r"IRR",
    "KWD": r"KWD", "BHD": r"BHD", "OMR": r"OMR", "JOD": r"JOD", "TND": r"TND", "LYD": r"LYD",
}
# these count in thousandths: "KWD 12.500" is twelve and a half dinars (dates_service.parse_number). The Iraqi dinar has
# thousandths on paper only (its prices are whole thousands), so it is not here.
THREE_DECIMALS = ("KWD", "BHD", "OMR", "JOD", "TND", "LYD")
CURRENCY_WORDS.update(locale_ru.CURRENCY)  # "1 500,00 руб.", "₽"
for _code, _d in DATA.items():  # "\u062f\u0631\u0647\u0645" (AED), "\u0631\u06cc\u0627\u0644" (IRR), "元" (CNY), "円" (JPY): as written, never loose()
    for _iso, _words in (_d.get("currency") or {}).items():
        _words = "|".join(w.lstrip("~") for w in _words.split("|"))
        CURRENCY_WORDS[_iso] = f"{CURRENCY_WORDS[_iso]}|{_words}" if _iso in CURRENCY_WORDS else _words
# longer spellings first, so "US$" is not read as "$"
_CURRENCY_ALT = "|".join(sorted((w for ws in CURRENCY_WORDS.values() for w in ws.split("|")), key=len, reverse=True))
# no letter beside the word, Latin or Cyrillic: "стр. 12" is a page, not "р." and twelve roubles
CURRENCY = rf"(?<![A-Za-zА-Яа-яЁё])(?:{_CURRENCY_ALT})(?![A-Za-zА-Яа-яЁё])|[€$£₺¥₹₽]"
_CODE_BY_WORD = {}
for _code, _words in CURRENCY_WORDS.items():
    for _w in _words.split("|"):
        _CODE_BY_WORD[re.sub(r"[\\ ?]", "", _w).lower().replace(".", "")] = _code


def currency_code(written: str) -> str:
    """ISO code for what was written ("€" -> "EUR", "US$" -> "USD", "TL" -> "TRY")."""
    word = re.sub(r"[\\ ?.]", "", written or "").lower()
    return _CODE_BY_WORD.get(word) or _CODE_BY_WORD.get(word + "s") or (written or "").upper()


# ---------------------------------------------------------------------------------------------------------------
# Words by purpose and language. A fragment is a regular expression; \w* covers endings.
RULES: Dict[str, Dict[str, str]] = {
    # a word that makes a date a deadline
    "deadline": {
        "de": r"\w*frist|\w*fristen|bis zum|bis spätestens|spätestens|fällig\w*|zahlungsziel|zahlbar|kündig|"
              r"einspruch|widerspruch|widersprechen|ablauf|endet|gültig bis",
        "en": r"due|deadline|no later than|by|until|expires|expiry|cancel|objection|payable|overdue|expiration|valid until",
        "fr": rf"[ée]ch[ée]ance|date limite|d[ée]lai|avant le|au plus tard|jusqu{_A}au|d{_A}ici le|payable|exigible|expire\w*|"
              r"valable jusqu\w*|dernier délai|contestation|recours|opposition",
        "es": r"vencimiento|vence|fecha límite|plazo|antes del|hasta el|a más tardar|como máximo|pagadero|abonar antes|"
              r"válido hasta|caduca|recurso|alegaciones|reclamación",
        "it": r"scadenza|scade|entro il|entro e non oltre|non oltre il|pagabile|da pagare entro|fino al|valido fino|"
              r"ricorso|opposizione|disdetta entro",
        "tr": r"son [öo]deme|son tarih|vade\w*|en geç|kadar [öo]deyiniz|itiraz\w*|[öo]denmelidir|[öo]deme tarihi|son gün|"
              r"geçerlilik",
    },
    "payment": {
        "de": r"überweis\w*|zahlung\w*|zahlen|bezahlen|eingezogen|abgebucht|betrag|beitrag|rechnung\w*|"
              r"nachzahlung|abbuchung\w*|lastschrift\w*|einzugs\w*",
        "en": r"payment|pay|paid|debit\w*|amount|invoice|renews|renewal|charged|billed",
        "fr": r"paiement|payer|règlement|régler|facture\w*|montant|prélèvement|prélevé|virement|cotisation|solde",
        "es": r"pago|pagar|abonar|factura\w*|importe|cargo|adeudo|domiciliación|domiciliado|transferencia|cuota|recibo|saldo",
        "it": r"pagamento|pagare|pagherete|fattura\w*|importo|addebito|addebitato|bonifico|rata|saldo|quota",
        "tr": r"[öo]deme\w*|öde\w*|fatura\w*|tutar\w*|borç\w*|havale\w*|tahsil\w*|aidat\w*|prim",
    },
    # in front of a date: "pay by 15 December", "avant le", "entro il", "hasta el"
    "by_date": {
        "de": r"bis zum|bis spätestens|spätestens (?:am|bis)?|bis|fällig am",
        "en": r"by|until|no later than|before|due on|due",
        "fr": rf"avant le|avant|au plus tard le|au plus tard|jusqu{_A}au|jusqu{_A}à|d{_A}ici le|le plus tard le",
        "es": r"antes del|antes de|hasta el|hasta|a más tardar el|a más tardar|como máximo el|vence el|vencimiento",
        "it": r"entro il|entro e non oltre il|entro e non oltre|entro|non oltre il|fino al|sino al|scadenza|prima del|prima dell['’]",
        "tr": r"son [öo]deme tarihi|son tarih|en geç",
    },
    # after a date (Turkish writes the word behind it): "15.12.2026 tarihine kadar"
    "by_date_after": {"tr": rf"tarihine kadar|tarihinde|{_A}?y?(?:e|a) kadar|e kadar|a kadar|tarihine dek|gün(?:ü|üne) (?:mesai bitimine )?kadar"},
    "appointment": {
        "de": r"termin\w*|einladung|eingeladen|kommen sie|erscheinen|vorsprache|vorstellungsgespräch|sprechstunde",
        "en": r"appointment|interview|meeting|please come|attend|(?:is|are) booked|booked (?:in )?for|scheduled for",
        "fr": r"rendez-vous|convocation|convoqué\w*|entretien|veuillez vous présenter|audience|consultation",
        "es": r"cita|citación|entrevista|reunión|comparecer|presentarse|consulta",
        "it": r"appuntamento|convocazione|colloquio|visita|presentarsi|udienza",
        "tr": r"randevu\w*|görüşme\w*|davet\w*|mülakat|duruşma\w*|muayene",
    },
    # an appointment is set for the reader: "wir haben Ihre Untersuchung für ... eingetragen", "the chimney sweep comes on ..."
    # (with a day and a time, dates_service._set_for); set_your: the reader is named, comes_on: somebody comes
    "set_for": {
        "en": r"booked|reserved|scheduled|arranged|entered|appointed|planned|set (?:up )?for",
        "de": r"eingetragen|vorgemerkt|gebucht|reserviert|vereinbart|festgelegt|eingeplant|vorgesehen|geplant|angesetzt",
        "fr": r"réservé\w*|fixé\w*|prévu\w*|programmé\w*|inscrit\w*|planifié\w*",
        "es": r"reservado|reservada|concertad[oa]|programad[oa]|fijad[oa]|asignad[oa]|previst[oa]",
        "it": r"fissat[oa]|prenotat[oa]|programmat[oa]|previst[oa]|riservat[oa]|registrat[oa]",
        "tr": r"kayded\w*|ayarla\w*|planlan\w*|ayr[ıi]l\w*|rezerve\w*|belirlen\w*",
    },
    "set_your": {
        "en": r"you|your", "de": r"ihre\w?|ihr|sie|ihnen", "fr": r"vous|votre|vos", "es": r"su|sus|usted|le|les",
        "it": r"suo|sua|suoi|lei|le|vi|vostr\w", "tr": r"\w+(?:n[ıiuü]z|n[ıiuü]z[ıiuü]n?)|siz\w*",
    },
    "comes_on": {
        "en": r"comes?|will (?:come|visit|call|be with you)|visits you", "de": r"kommt|kommen|besucht|besuchen",
        "fr": r"passe|passera|viendra|vient", "es": r"pasará|vendrá|viene|acudirá", "it": r"passerà|verrà|viene",
        "tr": r"gel(?:ecek|ir|mesi)\w*|uğrayacak\w*",
    },
    # an appointment does not take place (dates_service._called_off_days; never "can be cancelled until ..."). off_first: the
    # words stand in front of what is cancelled; off_around: around it; moved: another day is named, old_day and new_day are
    # the words in front of the two (old_after, new_after: behind them); off_not and off_if: negated, conditional
    "called_off": {
        "en": r"(?:is|are|was|were|has been|have been|had to be) (?:\w+ )?(?:cancelled|canceled|called off)|will not take place|cannot take place",
        "de": r"(?:ist|sind|wurde|wurden|wird|werden musste) (?:(?!am |auf )\S+ ){0,5}?abgesagt(?! werden)|fällt (?:(?!am |auf )\S+ ){0,4}?aus|"
              r"entfällt|findet nicht statt|kann (?:\w+ ){0,2}nicht stattfinden|(?:muss|müssen|musste) (?:\w+ ){0,2}(?:entfallen|ausfallen)",
        "fr": r"(?:n['’])?(?:est|sont|a été|ont été) (?:pas )?annulé\w*|n['’]aura pas lieu",
        "es": r"(?:ha|han) sido (?:cancel|anul)ad\w+|queda\w* (?:cancel|anul)ad\w+|está (?:cancel|anul)ad\w+|no tendrá lugar",
        "it": r"(?:è|sono|è stat[oa]|sono stat[ie]) annullat\w|non avrà luogo", "tr": r"iptal edil(?:miştir|mıştır|di|miş)",
    },
    "off_first": {
        "en": r"(?:must|have to|had to|have) (?:unfortunately )?cancel(?:led)?|cancellation of", "fr": r"(?:devons|avons dû) annuler|annulation d[eu]",
        "es": r"(?:debemos|tenemos que|hemos tenido que) cancelar|se cancela", "it": r"(?:dobbiamo|abbiamo dovuto) annullare|si annulla",
        "de": r"absage (?:ihres|des) termins?",
    },
    "off_around": {"de": r"(?:müssen|mussten) (?:(?!bis ).){0,120}? absagen"},
    "off_not": {
        "en": r"not|never|no longer|neither|none", "de": r"nicht|nie|niemals|keineswegs|weder|keiner\w*", "fr": r"pas|n['’]|jamais|aucun\w*",
        "es": r"no|nunca|jamás|ningun\w*", "it": r"non|mai|nessun\w*", "tr": r"değil|hiç",
    },
    "off_if": {
        "en": r"if|unless|whether|in case|should", "de": r"wenn|falls|sofern|ob|sollte\w*", "fr": r"si|s['’]il", "es": r"si", "it": r"se|qualora",
        "tr": r"eğer",
    },
    "moved": {
        "en": r"moved|rescheduled|postponed|brought forward", "de": r"verschoben|verlegt|vorgezogen", "fr": r"reporté\w*|déplacé\w*|avancé\w*",
        "es": r"aplazad\w+|trasladad\w+|pospuest\w+|adelantad\w+", "it": r"rinviat\w|spostat\w|anticipat\w", "tr": r"ertelen\w*|alınmıştır",
    },
    "old_day": {
        "en": r"from|instead of|rather than|previously(?: on)?|formerly|originally(?: on| planned for)?|old date:?",
        "de": r"vom|von|statt(?: am| des)?|anstelle (?:des|vom)|bisher(?: am)?|ursprünglich(?: am)?|früher",
        "fr": r"du|au lieu du|initialement(?: le)?|précédemment(?: le)?", "es": r"del|en lugar del|en vez del|anteriormente(?: el)?",
        "it": r"dal|del|invece del|anziché il|precedentemente(?: il)?", "tr": r"eski tarih|yerine",
    },
    "new_day": {
        "en": r"to|new(?: date| appointment)?(?: is)?(?: on)?:?", "de": r"auf(?: den)?|neuer termin(?: ist)?(?: am)?:?|neu(?: am)?:?", "fr": r"au|nouveau(?: rendez-vous)?(?: est)?(?: le)?",
        "es": r"al|nueva (?:cita|fecha)(?: es)?(?: el)?", "it": r"al|all['’]|a|nuov[oa] (?:appuntamento|data)(?: è)?(?: il| l['’])?", "tr": r"yeni (?:tarih|randevunuz)",
    },
    "old_after": {"tr": r"['’]?(?:d[ae]n|t[ae]n)"},
    "new_after": {"tr": r"['’]?y?[ae](?!\w)|tarihine"},
    # the words of a name that is an organisation's ("Fernley Residents Association", "Hausgemeinschaft Lindenallee")
    "organisation": {
        "en": r"association|society|club|council|school|college|university|practice|surgery|clinic|hospital|housing|trust|office|"
              r"department|committee|library|church|foundation|agency|opticians?|dentists?|pharmacy|insurance|bank",
        "de": r"\w*verein|\w*gemeinschaft|\w*gesellschaft|\w*genossenschaft|\w*verband|\w*amt|\w*praxis|\w*klinik|\w*schule|kita|"
              r"kindergarten|\w*verwaltung|\w*werke|\w*stiftung|\w*gemeinde|\w*bibliothek|\w*versicherung|\w*bank|\w*zentrum|\w*beirat",
        "fr": r"association|syndicat|copropriété|cabinet|clinique|école|mairie|société|comité|agence|assurances?|banque|optique",
        "es": r"asociación|comunidad|clínica|colegio|escuela|ayuntamiento|sociedad|comité|agencia|óptica|seguros|banco",
        "it": r"associazione|condominio|studio|clinica|scuola|comune|società|comitato|agenzia|ottica|assicurazioni|banca",
        "tr": r"derne[kğ]\w*|yönetim\w*|klini[kğ]\w*|okulu|belediye\w*|müdürlü[kğ]\w*|sigorta|banka\w*|optik|apartman\w*",
    },
    # the salutation, or the start of a subject line, under the date of a letter
    "salutation": {
        "en": r"dear|hello|to whom it may concern|subject:|re:|notice:",
        "de": r"sehr geehrte\w?|liebe[rs]?|guten tag|hallo|werte[rs]?|betreff:?|betr\.:?|aushang:?|mitteilung:?",
        "fr": r"madame|monsieur|mesdames|messieurs|chers?|chères?|bonjour|objet ?:", "es": r"estimad\w+|querid\w+|apreciad\w+|señor\w*|asunto:",
        "it": r"gentil[ei]|egregi\w?|spett\w*|car[oaie]|buongiorno|oggetto:", "tr": r"sayın|değerli|merhaba|konu:",
    },
    # in front of the name of the person a letter goes to
    "addressee": {
        "en": r"mr|mrs|ms|miss|dr", "de": r"frau|herrn?|familie|an", "fr": r"m\.|mme|mlle|madame|monsieur", "es": r"sra?\.?|señora?|don|doña",
        "it": r"sig\.?(?:ra)?|signora?|gentile", "tr": r"sayın",
    },
    # the label of the date of a letter: "Datum: 03.11.2026" (never a deadline)
    "letter_date_label": {
        "de": r"datum|ausgestellt am|(?:rechnungs|beleg|ausstellungs|brief|schreib)datum",
        "en": r"date|invoice date|issue date|date of issue|statement date|billing date|bill date|date of notice|"
              r"notice date|letter date",
        "fr": rf"date|date d{_A}(?:émission|édition|établissement)|date de la note|date du courrier|date de l{_A}avis|date de (?:la )?factur\w*|établi le|émis le|fait le",
        "es": r"fecha|fecha de (?:emisión|factura|expedición)",
        "it": r"data|data (?:di )?(?:emissione|fatturazione)|data fattura|data documento",
        "tr": r"tarih|(?:fatura|düzenleme|belge|tebli[ğg]|ihbarname) tarihi(?: ve sayısı)?",
    },
    # in front of the date of an earlier document: "Rechnung vom 20.10.2026", "facture du", "dated"
    "document_date_ref": {
        "de": r"vom",
        "en": r"dated",
        "fr": r"en date du|daté du|datée du|(?:facture|lettre|courrier|avis|relevé|contrat) du",
        "es": r"con fecha|de fecha|fechado el|(?:factura|carta|contrato) del",
        "it": r"in data|con data|datata|(?:fattura|lettera|contratto) del",
        "tr": r"tarihli",
    },
    # fees and charges in front of an amount: the fee is not what is due
    "fee": {
        "de": r"gebühr\w*|mahnkosten|kosten|porto|zinsen",
        "en": r"fee|charge|late fee|penalty|interest|surcharge|shipping|handling",
        "fr": r"frais|pénalités?|majoration|intérêts|indemnité|commission",
        "es": r"gastos|recargo|intereses|comisión|tasa|penalización|costas",
        "it": r"spese|interessi|mora|commissione|penale|costi",
        "tr": r"masraf\w*|faiz\w*|komisyon\w*|gecikme\w*|ceza\w*|harç\w*",
    },
    # an amount that was replaced: "statt bisher 4,90 EUR"
    "old_amount": {
        "de": r"bisher\w*|vorher|statt|anstatt|alt|ehemals|vorjahr\w*|letztes jahr",
        "en": r"previously|instead of|was|formerly|(?:previous|prior|last|old)(?: (?:year|month|period|price|premium|rent|fee|rate|amount))?(?:['’]s)?"
              r"(?: (?:premium|price|rent|fee|rate|amount|bill|charge))?",
        "fr": rf"précédemment|auparavant|au lieu de|ancien|anciennement|l{_A}an dernier|l{_A}année dernière|année précédente|l{_A}an passé",
        "es": r"antes|anteriormente|anterior|en lugar de|en vez de|(?:el )?año (?:pasado|anterior)",
        "it": r"prima|precedentemente|precedente|anziché|invece di|anno (?:scorso|passato|precedente)",
        "tr": r"eskiden|önceki(?: yıl| dönem)?|eski|yerine|geçen (?:yıl|sene)",
    },
    # the label of the sum to pay: "Total due £63.40", "Gesamtbetrag: 84,20 EUR", "Montant à payer : 112,30 EUR". A
    # subtotal is none ("Subtotal", "Zwischensumme", "sous-total", "subtotale", "ara toplam"): the label has to stand as
    # a word of its own (dates_service.TOTAL_BEFORE).
    "total": {
        "en": r"total amount due|total due|amount due|balance due|outstanding balance|amount outstanding|total amount|"
              r"total to pay|total payable|amount payable|amount to pay|grand total|total",
        "de": r"gesamtbetrag|rechnungsbetrag|zahlbetrag|zahlungsbetrag|endbetrag|gesamtsumme|rechnungssumme|"
              r"zu zahlender betrag|zu zahlen|offener betrag|fälliger betrag|ausstehender betrag|summe|gesamt",
        "fr": r"montant total [àa] payer|montant [àa] payer|total [àa] payer|net [àa] payer|montant total|montant d[ûu]|"
              r"solde [àa] payer|total ttc|total",
        "es": r"importe total|total a pagar|importe a pagar|total factura|total importe|importe adeudado|total",
        "it": r"totale da pagare|importo da pagare|importo totale|totale fattura|totale bolletta|totale",
        "tr": r"[öo]denecek tutar|toplam tutar|genel toplam|toplam bor[çc]|toplam",
    },
    # a price per unit is no amount to pay: "0,32 EUR pro kWh", "£3.00 per m³", "12,00 € par mois", "1,50 € al litro".
    # The word between the price and the unit, then the unit (dates_service.RATE_AFTER / RATE_BEFORE).
    "rate_per": {
        "en": r"per|a|an|each", "de": r"pro|je", "fr": r"par", "es": r"por|al", "it": r"per|al|alla",
    },
    "rate_unit": {"*": r"m³|m3|m²|m2|cbm|qm|kwh|kw|mwh|wh|litres?|liters?|litros?|litri|litro|lt|l|kg|g|t|km|stück|stk|"
                       r"pieces?|pcs|units?|items?|unité|unidad|unità|adet|hours?|hrs?|h|std|stunden?|days?|tag|week|woche|"
                       r"months?|monat|mo|years?|yr|jahr|jour|mois|an|année|semaine|heure|d[íi]a|mes|a[ñn]o|semana|hora|"
                       r"giorno|mese|anno|settimana|ora|gün|ay|yıl|hafta|saat|ki[şs]i|person|persons|night|nacht|nuit|"
                       r"noche|notte|gece"},
    # a sentence about paying or about the day a payment is due: with no amount of its own, the letter's total is meant
    "pay_due": {
        "de": r"fällig\w*|zahlbar|zahlen|bezahlen|zahlung\w*|überweis\w*",
        "en": r"due|payable|pay|payment",
        "fr": r"[ée]ch[ée]ance|exigible|payable|payer|paiement|r[èe]glement",
        "es": r"vencimiento|vence|pagadero|pagar|pago",
        "it": r"scadenza|pagabile|pagare|pagamento",
        "tr": r"son [öo]deme|[öo]deme\w*|[öo]deyiniz|[öo]denmelidir",
    },
    # the day something changes: "ab dem 01.02.2027", "à partir du", "a partir del", "dal"
    "from_date": {
        "de": r"ab(?: dem| 1\.)?|gültig ab|wirksam ab",
        "en": r"from|with effect from|effective(?: from)?|starting|as of|beginning on",
        "fr": r"à partir du|à compter du|dès le|à dater du|a partir du",
        "es": r"a partir del|a partir de|desde el|con efecto desde el|con efecto a partir del",
        "it": r"a partire dal|a decorrere dal|con decorrenza dal|con effetto dal|dal",
        "tr": r"",
    },
    "from_date_after": {"tr": rf"tarihinden itibaren|itibaren|{_A}?(?:den|dan) itibaren"},
    # a letter that replaces an earlier one
    "replaces": {
        "de": r"ersetzt|ersetzen",
        "en": r"replaces|supersedes",
        "fr": r"remplace|annule et remplace|annule",
        "es": r"sustituye|reemplaza|anula",
        "it": r"sostituisce|annulla e sostituisce|annulla",
    },
    "replaces_of": {
        "de": r"vom", "en": r"of|dated", "fr": r"du|en date du|datée du", "es": r"del|de fecha|con fecha",
        "it": r"del|in data",
    },
    # an objection or appeal against the letter: "appeal by 20 December", "Einspruch bis", "recours avant", "ricorso
    # entro", "recurso hasta", "itiraz". Its date is a deadline to act, never the day an amount is due (§49: a tax of
    # £3,391.70 was paired with the appeal date). dates_service gives such a date the kind "objection" and no amount.
    "objection": {
        "en": r"appeal\w*|objections?|object to|(?:dispute|contest|challenge) (?:this|the|your) (?:decision|notice|assessment|calculation|bill|invoice|charge|statement)",
        "de": r"einspruch\w*|widerspruch\w*|widersprechen|rechtsbehelf\w*|klage erheben|einwänd\w*|einwend\w*|anfecht\w*",
        "fr": r"contest\w*|réclamation|recours|opposition",
        "es": r"recurso|recurrir|alegaciones|impugna\w*",
        "it": r"ricors\w*|impugna\w*|opposizione|autotutela",
        "tr": r"itiraz\w*|dava aç\w*",
    },
    # opting out of a contract that renews: "if you do not want to renew, tell us by ...", "Kündigung bis", "disdetta
    # entro". The date is the last day to say so, not a payment: the premium in the sentence before is not due then.
    "opt_out": {
        "en": r"do not (?:want|wish) to renew|not to renew|cancel\w*|terminat\w*|give (?:us )?notice",
        "de": r"k[üu]e?ndig\w*|nicht verlängern|nicht fortsetzen",
        "fr": r"r[ée]sili\w*|ne (?:souhaitez|voulez) pas (?:renouveler|reconduire)|pr[ée]avis",
        "es": r"no desea renovar|oponerse a la prórroga|preaviso|rescind\w*|dar de baja|darse de baja",
        "it": r"disdett\w*|non desidera rinnovare|recesso|recedere|preavviso",
        "tr": r"yenilemek istemiyorsan\w*|fesih\w*|iptal\w*",
    },
    # asking for an answer, a consent, a meter reading or a paper by a date: the amount in the sentence before is not due then
    "asks_answer": {
        "en": r"(?:written )?consent|meter readings?|let us know|tell us|inform us|reply|respond|return (?:the|this) (?:form|signed)|confirm",
        "de": r"zustimmung|zustimmen|zählerst(?:and|ände)|mitteilen|teilen sie uns|rückmeldung|antworten|bestätigen|zurücksenden|ein(?:zu)?reichen",
        "fr": r"accord écrit|consentement|relevé (?:de|du) compteur|index|informer|répondre|confirmer|retourner",
        "es": r"consentimiento|conformidad|lectura del contador|inform\w*|comunic\w*|responder|confirmar|devolver",
        "it": r"consenso|lettura del contatore|comunicar\w*|informar\w*|rispondere|confermare|restituire",
        "tr": r"onay\w*|sayaç (?:değeri|okuma)\w*|bildir\w*|yanıt\w*|cevap\w*",
    },
    # the verbs of paying: a sentence with one asks for money, whatever else it says
    "pay_verb": {
        "en": r"pay|payable|paid by",
        "de": r"zahlen|bezahlen|überweisen|zahlbar",
        "fr": r"payer|régler|payable",
        "es": r"pagar|abonar|pagadero",
        "it": r"pagare|versare|pagabile",
        "tr": r"[öo]deyiniz|[öo]denmeli\w*|[öo]deme yap\w*|[öo]denecek",
    },
    # how long a price or a contract runs, not something to do: "le prix est fixe jusqu'au 31/12/2027", "prezzo bloccato
    # fino al 30/06/2027", "si rinnova automaticamente fino al 31/01/2033" (§49: shown as deadlines in 2027 and 2033)
    "valid_until": {
        "en": r"price\w* (?:is |are |will be |stays? |remains? )?(?:fixed|guaranteed|locked|frozen)|fixed[- ]price|"
              r"price guarantee|renews? automatically",
        "de": r"preisgarantie|festpreis|preis\w* (?:ist |bleibt |sind |bleiben )?(?:fest|garantiert|stabil)|"
              r"verlängert sich (?:automatisch|stillschweigend)",
        "fr": r"prix [^.]{0,40}?(?:fixe|garanti|bloqué)|se renouvelle\w* (?:automatiquement|tacitement) jusqu",
        "es": r"precio [^.]{0,40}?(?:fijo|garantizado|congelado)|se renueva automáticamente hasta",
        "it": r"bloccat\w*|prezzo [^.]{0,40}?(?:fisso|garantito)|si rinnova automaticamente fino",
        "tr": r"fiyat\w* .{0,40}?sabit|sabit fiyat|otomatik olarak yenilen\w*",
    },
    # a corrected letter says so (services/corrections.py): "Korrigierte Rechnung", "facture rectificative",
    # "bolletta rettificativa", "factura rectificativa", "düzeltme faturası", "corrected bill", "ersetzt", "replaces"
    "correction": {
        "de": r"korrigiert\w*|korrektur\w*|rechnungskorrektur|berichtigt\w*|berichtigung|ersetzt|ersetzen",
        "en": r"corrected|correction|amended|replaces|supersedes",
        "fr": r"rectificati(?:ve|f)|rectifiée?|corrigée?|annule et remplace|remplace",
        "es": r"rectificativa|rectificada|corregida|sustituye|reemplaza",
        "it": r"rettificativa|rettifica|corretta|sostituisce|annulla e sostituisce|sostituisce e annulla",
        "tr": r"düzeltme|düzeltilmiş|düzeltilen|yerine geçer\w*|yerine geçmektedir",
    },
    # A bill is replaced (services/corrections.py). Only the verb together with a bill counts: "ersetzt die Rechnung", not
    # "ersetzt die Zahlungsfrist der Rechnung" or "ersetzen Ihnen die Gebühr zur Rechnung". The number follows ...
    "replaces_bill": {
        "de": r"ersetz(?:t|en) (?:(?:die|das|den|der|unsere[nrs]?|ihre[nrs]?|diese[nrs]?|bisherige[nrs]?|vorherige[nrs]?|"
              r"frühere[nrs]?|alte[nrs]?|fehlerhafte[nrs]?|falsche[nrs]?|ursprüngliche[nrs]?|vorangegangene[nrs]?|"
              r"vorläufige[nrs]?) ){0,3}\w*(?:rechnung|bescheid)",
        "en": r"(?:replac(?:es|ing)|supersed(?:es|ing)) (?:(?:the|our|your|any|all|previous|earlier|original|incorrect|old|last|"
              r"prior|former) ){0,3}(?:\w+ )?(?:bill|invoice|statement)|"
              r"(?:please )?(?:disregard|do not pay) (?:(?:the|our|your|previous|earlier|original|incorrect|old|last) ){0,3}"
              r"(?:bill|invoice|statement)",
        "fr": r"annule et remplace (?:le )?n°|(?:annule(?: et remplace)?|remplace) (?:(?:la|le|les|notre|votre|précédente?|ancienne) ){0,3}(?:facture|relevé)",
        "es": r"(?:(?:anula y )?(?:sustituye|reemplaza)) (?:a )?(?:(?:la|el|nuestra|su|anterior) ){0,3}(?:factura|recibo)",
        "it": r"(?:(?:annulla e )?sostituisce(?: e annulla)?) (?:(?:la|il|nostra|vostra|precedente) ){0,3}(?:fattura|bolletta)",
    },
    # ... or stands in front of the verb: "Die Rechnung 4711 wird durch diese Rechnung ersetzt", "4711 numaralı faturanın
    # yerine geçer". (?P<bill>...) is the place where it stands.
    "bill_replaced": {
        "de": r"\w*(?:rechnung|bescheid)\b(?P<bill>(?:[^.!?]|\.(?=\S)|(?<=nr)\.)"
              r"{1,90}?)(?:wird|wurde|ist) (?:hiermit )?(?:storniert und (?:hiermit )?)?durch (?:(?:diese|dieses|die|das|beiliegende|vorliegende|"
              r"neue|berichtigte|korrigierte|anliegende)[nrs]? ){0,3}\w*(?:rechnung|bescheid|korrektur|schreiben)(?: [\w./-]+){0,6} ersetzt",
        "en": r"(?:bill|invoice|statement)\b(?P<bill>(?:[^.!?]|\.(?=\S)){1,90}?)(?:is|was|has been) (?:hereby |now )?"
              r"(?:cancelled and )?(?:replaced|superseded) by (?:this|the (?:enclosed|attached|new|following)|a new|our new)",
        "fr": r"(?:facture|relevé)\b(?P<bill>(?:[^.!?]|\.(?=\S)){1,90}?)(?:est|a été) (?:annulée? et )?remplacée? par "
              r"(?:la|le|cette|ce|une)",
        "es": r"(?:factura|recibo)\b(?P<bill>(?:[^.!?]|\.(?=\S)){1,90}?)(?:queda|es|ha sido) (?:anulad[ao] y )?"
              r"(?:sustituid[ao]|reemplazad[ao]) por (?:la|el|esta|este)|hemos anulado la factura (?P<bill2>[^.!?]{1,60}?)"
              r" y emitido la presente en su lugar",
        "it": r"(?:fattura|bolletta)\b(?P<bill>(?:[^.!?]|\.(?=\S)|(?<=\bn)\.){1,90}?)(?:è|viene|è stata) "
              r"(?:annullata (?:[^.!?]{1,60} )?e )?sostituita (?:dalla|da)",
        "tr": r"(?P<bill>(?:[^.!?]|\.(?=\S)){1,90}?)fatura\w* (?:yerine geç(?:er|mektedir|miştir)|iptal edil\w+ "
              r"(?:\w+ )?yerine)",
    },
    # the letter calls itself a corrected bill
    "corrected_bill": {
        "de": r"(?:korrigierte|berichtigte) \w*(?:rechnung|bescheid)|rechnungskorrektur|korrekturrechnung|"
              r"\w*rechnung \(?korrigiert|korrektur (?:der|zur|ihrer|unserer) \w*rechnung",
        "en": r"(?:corrected|amended|revised) (?:bill|invoice|statement)|"
              r"correction (?:of|to) (?:(?:the|your|our) )?(?:bill|invoice|statement)",
        "fr": r"facture (?:rectificative|rectifiée|corrigée)|(?:correction|rectification) de (?:la|notre|votre) facture",
        "es": r"factura (?:rectificativa|rectificada|corregida)",
        "it": r"(?:bolletta|fattura) (?:rettificativa|rettificata|corretta)",
        "tr": r"düzeltme faturas[ıi]|düzeltilmiş fatura",
    },
    # what a corrected bill says about the old one in a further sentence: "Please disregard invoice 4711"
    "disregard_bill": {
        "de": r"gegenstandslos|ungültig|storniert|nicht mehr gültig|betrachten|ignorieren",
        "en": r"disregard|ignore|cancelled|void|no longer valid|do not pay",
        "fr": r"annulée?|ne tenez pas compte|sans objet", "es": r"anulada|no tenga en cuenta|sin efecto",
        "it": r"annullata|non tenga conto|non è più valida", "tr": r"iptal|geçersiz|dikkate almayın",
    },
    # a "not" in front of, or behind, the words above (languages of locale_data)
    "not_before": {},
    "not_behind": {},
    # a bill the letter names only to say that nothing changes about it
    "bill_not_meant": {
        "de": r"nicht betroffen|nicht berührt|bleibt davon unberührt|bleibt wie angegeben", "en": r"not affected|unaffected",
        "fr": r"pas concernée?|n'est pas affectée?", "es": r"no (?:se ve|está|queda) afectad[ao]", "it": r"non è interessata|resta invariata",
        "tr": r"etkilenmez|etkilenmemiştir",
    },
    # the old bill stays due all the same: a part is credited, it is paid in instalments, or the letter says so
    "bill_stays_due": {
        "de": r"teilgutschrift|teilweise gutgeschrieben|teilkorrektur|ratenplan|ratenzahlung\w*|ratenvereinbarung|"
              r"(?:rechnung|rechnungsbetrag|betrag|forderung)\b[^.]{0,60}?\b(?:bleibt|bleiben|ist weiter(?:hin)?|sind weiter(?:hin)?)\b"
              r"[^.]{0,40}?(?:bestehen|gültig|fällig|unverändert|zu (?:be)?zahlen)|weiter(?:hin)? zu (?:be)?zahlen",
        "en": r"partial(?:ly)? credit\w*|part credit|instal?lment plan|(?:paid|payment|pay) (?:in|by) instal?lments|payment plan|"
              r"(?:invoice|bill|amount)\b[^.]{0,60}?\b(?:remains?|stays?|is still)\b[^.]{0,30}?(?:due|payable|valid|unchanged|unpaid|to be paid)",
        "fr": r"avoir partiel|correction partielle|échéancier|paiement échelonné|"
              r"(?:facture|montant|solde)\b[^.]{0,60}?\breste\b[^.]{0,30}?(?:due?|à payer|valable|inchangée?|exigible)",
        "es": r"abono parcial|plan de pagos|pago a plazos|(?:factura|importe)\b[^.]{0,60}?\b(?:sigue|permanece)\b[^.]{0,30}?"
              r"(?:pendiente|válid[ao]|sin cambios)",
        "it": r"nota di credito parziale|rettifica parziale|rateizzazione|piano di pagamento|"
              r"(?:fattura|bolletta|importo)\b[^.]{0,60}?\b(?:resta|rimane)\b[^.]{0,30}?(?:dovut[ao]|valid[ao]|invariat[ao])",
        "tr": r"kısmi iade|taksitlendirme|taksit planı|(?:fatura|tutar)\w*[^.]{0,40}?(?:değişmedi|geçerliliğini korur|aynen geçerlidir)",
    },
    # the label of the customer or account number: the same on every letter of one sender to one customer
    "customer_number_label": {
        "de": r"kundennummer|kunden-nr\.?|kundennr\.?|kunden-nummer|vertragsnummer|vertragskonto|mitgliedsnummer|"
              r"versicherungsnummer|versicherungsschein-nr\.?",
        "en": r"account number|account no\.?|customer number|customer no\.?|customer reference|policy number",
        "fr": r"n°\s*(?:de\s*)?client|numéro (?:de )?client|référence client|n°\s*(?:de\s*)?contrat|numéro de contrat",
        "es": r"n\.?\s*[º°o]\.?\s*(?:de\s*)?cliente|número de cliente|n\.?\s*[º°o]\.?\s*(?:de\s*)?contrato|"
              r"número de contrato",
        "it": r"codice cliente|cod\. cliente|numero cliente|n\. cliente|codice utente|numero contratto",
        "tr": r"müşteri no|müşteri numarası|abone no|abone numarası|sözleşme no|sözleşme numarası|tesisat no",
    },
    # words for the end of a period: "01.01.2026 bis 31.12.2026"
    "period_join": {"*": r"bis|-|–|—|au|al|a|to|through|until|hasta|kadar"},
    # the label of a billing period or of a meter reading in front of a date ("Fatura Dönemi 15.10.2026 - 14.11.2026",
    # "Okuma tarihi 14.11.2026", "Abrechnungszeitraum", "Ablesedatum"): such a date is what the bill is about, never a
    # day to pay (§51 tr-01: the start of the billing period was the bill's only "payment" date)
    "period_label": {
        "de": r"(?:abrechnungs|liefer|leistungs|verbrauchs)?zeitraum|abrechnungsperiode|ablese(?:datum|tag)|ablesung|"
              r"zählerstand vom",
        "en": r"(?:billing|statement|service|supply|usage|consumption) period|period|meter reading(?: date)?|reading date|"
              r"read on",
        "fr": r"période(?: de (?:facturation|consommation))?|date de relev[ée]|relev[ée] du",
        "es": r"periodo(?: de (?:facturaci[óo]n|consumo))?|per[íi]odo(?: de (?:facturaci[óo]n|consumo))?|fecha de lectura|"
              r"lectura",
        "it": r"periodo(?: di (?:fatturazione|riferimento|consumo))?|data (?:di )?lettura|lettura",
        "tr": r"(?:fatura |tüketim |tuketim )?d[öo]nem\w*|(?:ilk |son )?okuma tarihi|okuma",
    },
    # a question whether letters are scams ("Which of these letters is a scam?"): the chat then checks every letter of
    # the workspace that has the inbox's scam badge, also when the search did not bring it (release test \u00a755, ar/zh)
    "scam_question": {
        "de": r"betrug\w*|betrüger\w*|gefälscht\w*|fälschung\w*|fake",
        "en": r"scams?|scammers?|fraud\w*|fake",
        "fr": r"arnaques?|escroquer\w*|frauduleu\w*|faux|fausses?",
        "es": r"estafas?|fraude\w*|fraudulent\w*|falsas?|falsos?",
        "it": r"truffa\w*|truffe|frode|fraudolent\w*|falsa|falso|false|falsi",
        "tr": r"dolandırıcılık\w*|dolandırıcı\w*|sahte",
    },
}
for _name, _fragment in locale_ru.RULES.items():
    RULES[_name]["ru"] = _fragment
for _code, _d in DATA.items():
    for _name, _fragment in (_d.get("rules") or {}).items():
        RULES.setdefault(_name, {})[_code] = _frag(_code, _fragment)


# Notice periods in contracts: "at least 30 days before 31 March 2027" means the notice has to be given by 1 March 2027.
NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "twelve": 12,
    "ein": 1, "eine": 1, "einen": 1, "einem": 1, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "sechs": 6, "sieben": 7,
    "acht": 8, "neun": 9, "zehn": 10, "zwölf": 12,
    "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "sept": 7, "huit": 8, "neuf": 9, "dix": 10, "douze": 12,
    "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "doce": 12,
    "due": 2, "tre": 3, "quattro": 4, "cinque": 5, "sei": 6, "sette": 7, "otto": 8, "nove": 9, "dieci": 10, "dodici": 12,
    "bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9,
}
# the unit of the period, by language (a regular expression for each of days, weeks, months)
PERIOD_UNITS = {
    "days": r"days?|tage[n]?|jours?|d[ií]as?|giorni|giorno|gün",
    "weeks": r"weeks?|wochen?|semaines?|semanas?|settimane|settimana|hafta",
    "months": r"months?|monate[n]?|monat|mois|mes(?:es)?|mesi|mese|ay",
}
# words that make a sentence about giving notice of a contract
NOTICE_WORDS = {
    "en": r"notice|cancel\w*|terminat\w*",
    "de": r"k[üu]e?ndig\w*",
    "fr": r"pr[ée]avis|r[ée]sili\w*",
    "es": r"preaviso|rescind\w*|rescis\w*|cancelar|cancelaci[oó]n|dar de baja|baja del",
    "it": r"disdett\w*|recesso|preavviso|recedere",
    "tr": r"fesih\w*|fesh(?:ed|et|in|i\b)\w*|ihbar\w*|iptal\w*|bildirim\w*",
}
# between the period and the date: "30 days BEFORE 31 March", "3 Monate VOR dem Vertragsende am 31.03.", "antes del"
PERIOD_BEFORE = {
    "en": r"before|prior to|ahead of", "de": r"vor|zum", "fr": r"avant", "es": r"antes\s+(?:del?|al?)",
    "it": r"prima\s+(?:del|della|dello|di)|prima",
}
NUMBER_WORDS.update(locale_ru.NUMBER_WORDS)
for _unit, _words in locale_ru.PERIOD_UNITS.items():
    PERIOD_UNITS[_unit] += "|" + _words
NOTICE_WORDS["ru"], PERIOD_BEFORE["ru"] = locale_ru.NOTICE_WORDS, locale_ru.PERIOD_BEFORE
# a contract starting is not something to do: "The contract starts on 1 April 2026", "Vertragsbeginn: 01.04.2026"
CONTRACT_START = (r"(?:contract|agreement|lease|tenancy|policy|membership|subscription)\s+(?:starts?|begins?|commences?|"
                  r"is effective)|start date|commencement|effective date of the"
                  r"|vertragsbeginn|mietbeginn|versicherungsbeginn|beginn des vertrag\w*|vertrag beginnt|versicherungsschutz beginnt"
                  r"|d[ée]but du contrat|date de d[ée]but|le contrat (?:commence|prend effet)"
                  r"|inicio del contrato|fecha de inicio|el contrato (?:comienza|empieza|entra en vigor)"
                  r"|inizio del contratto|data di inizio|il contratto (?:inizia|decorre)|decorrenza del contratto"
                  r"|s[öo]zle[sş]me ba[sş]lang[ıi][cç]|ba[sş]lang[ıi][cç] tarihi|s[öo]zle[sş]me .{0,20}ba[sş]lar"
                  "|" + locale_ru.CONTRACT_START)


def rule(name: str, langs: Optional[Iterable[str]] = None) -> str:
    """The fragments of one rule for these languages (default: all), joined as one alternation."""
    table = RULES[name]
    parts = [table[l] for l in (langs or LANGUAGES) if table.get(l)]
    parts += [v for k, v in table.items() if k == "*"]
    return "|".join(parts)


def compiled(name: str, template: Optional[str] = None, flags=re.IGNORECASE):
    """A rule as a compiled regular expression; template says where the alternation goes (default: whole words,
    bounded())."""
    return re.compile(template.format(rule(name)) if template else bounded(rule(name)), flags)


# ---------------------------------------------------------------------------------------------------------------
# Kinds of letters, most specific first (the order matters, see facts_service). Fragments per language.
TYPES = [
    ("debt_collection", {
        "de": r"inkasso\w*|forderungsmanagement", "en": r"debt collect\w*|collection agency",
        "fr": r"recouvrement|société de recouvrement", "es": r"cobro de deudas|agencia de cobro|recobro",
        "it": r"recupero crediti|società di recupero", "tr": r"icra|borç tahsil\w*|tahsilat"}),
    ("reminder", {
        "de": r"mahnung|zahlungserinnerung|letzte erinnerung|pfändungsankündigung",
        "en": r"payment reminder|final notice|overdue notice|past due|final demand",
        "fr": r"relance|mise en demeure|rappel de paiement|dernier rappel",
        "es": r"recordatorio de pago|reclamación de deuda|último aviso|requerimiento de pago",
        "it": r"sollecito|diffida|ultimo avviso", "tr": r"ödeme hatırlatma\w*|son uyarı|ihtar\w*"}),
    ("fine", {
        "de": r"bußgeldbescheid|bussgeldbescheid|verwarnungsgeld|anhörung im bußgeldverfahren",
        "en": r"penalty notice|parking fine|parking charge notice|traffic ticket|speeding ticket",
        "fr": r"amende|avis de contravention|procès-verbal|contravention",
        "es": r"multa|sanción|denuncia de tráfico|infracción",
        "it": r"multa|verbale|sanzione amministrativa|contravvenzione",
        "tr": r"trafik cezası|idari para cezası|ceza tutanağı"}),
    ("tax_notice", {
        "de": r"steuerbescheid|bescheid für \d{4} über|einkommensteuer\w*bescheid",
        "en": r"tax assessment|notice of assessment|irs notice|self assessment|council tax|tax return",
        "fr": rf"avis d{_A}imposition|taxe foncière|déclaration de revenus",
        "es": r"liquidación tributaria|agencia tributaria|declaración de la renta",
        "it": r"avviso di accertamento|cartella esattoriale|cartella di pagamento|avviso bonario",
        "tr": r"vergi tebligatı|ödeme emri|tahakkuk fişi|vergi dairesi"}),
    ("payslip", {
        "de": r"gehaltsabrechnung|entgeltabrechnung|lohnabrechnung|verdienstabrechnung",
        "en": r"payslip|pay slip|salary statement|pay stub|wage statement",
        "fr": r"bulletin de paie|bulletin de salaire|fiche de paie", "es": r"nómina|recibo de salarios",
        "it": r"busta paga|cedolino", "tr": r"maaş bordrosu|bordro"}),
    # before "termination": a rent increase names the tenant's right to give notice ("Sie können das Mietverhältnis
    # ... kündigen"), and it is no cancellation (scenario round 50: the Kranich letter was filed as "Kündigung")
    ("rent_increase", {
        "de": r"mieterhöhung\w*|erhöhung der (?:netto)?(?:kalt|grund)?miete|zustimmung zur (?:miet)?erhöhung",
        "en": r"rent increase|increase (?:in|of) (?:your |the )?rent",
        "fr": r"révision (?:annuelle )?(?:de votre |du )loyer|augmentation (?:de votre |du |de )loyer|réévaluation du loyer",
        "es": r"actualización (?:anual )?(?:de la renta|del alquiler)|aumento del alquiler|subida del alquiler|"
              r"incremento de la renta",
        "it": r"aumento del canone|adeguamento (?:istat )?del canone|aggiornamento del canone",
        "tr": r"kira (?:bedeli )?artış\w*|kira zammı"}),
    ("termination", {
        "de": r"kündigungsbestätigung|bestätigung (?:ihrer|der) kündigung|kündigung",
        "en": r"cancellation confirm\w*|notice of termination|termination notice",
        "fr": r"résiliation|confirmation de résiliation", "es": r"confirmación de baja|rescisión|baja del servicio",
        "it": r"disdetta|conferma di disdetta|recesso", "tr": r"fesih\w*|iptal onayı|abonelik iptali"}),
    ("statement", {
        "de": r"nebenkostenabrechnung|betriebskostenabrechnung|jahresabrechnung|kontoauszug|abrechnung",
        "en": r"account statement|statement of account|bank statement|monthly statement",
        "fr": r"relevé de compte|décompte de charges|régularisation des charges|relevé",
        "es": r"extracto de cuenta|extracto|liquidación de gastos",
        "it": r"estratto conto|rendiconto|conguaglio", "tr": r"hesap özeti|ekstre|hesap dökümü"}),
    ("invoice", {
        "de": r"\w*(?<!be)rechnung", "en": r"invoice|bill\b", "fr": r"facture", "es": r"factura",
        "it": r"fattura|ricevuta", "tr": r"fatura"}),
    ("job_offer", {
        "de": r"arbeitsangebot|stellenangebot", "en": r"offer of employment|job offer|offer letter|pleased to offer you",
        "fr": rf"offre d{_A}emploi|proposition d{_A}embauche|promesse d{_A}embauche",
        "es": r"oferta de empleo|oferta de trabajo", "it": r"offerta di lavoro|proposta di assunzione",
        "tr": r"iş teklif\w*"}),
    ("contract", {
        "de": r"\w*mietvertrag|\w*arbeitsvertrag|vertrag\b", "en": r"employment contract|tenancy agreement|agreement|terms and conditions|lease",
        "fr": r"contrat\w*|bail\b", "es": r"contrato\w*|arrendamiento", "it": r"contratto\w*|locazione",
        "tr": r"sözleşme\w*"}),
    ("invitation", {
        "de": r"einladung|vorladung", "en": r"invitation|appointment\b",
        "fr": r"convocation|invitation|rendez-vous", "es": r"citación|invitación|cita previa",
        "it": r"convocazione|invito|appuntamento", "tr": r"davet\w*|randevu\w*|çağrı(?!\s*merkez)"}),
    ("medical", {
        "de": r"arztbrief|befundbericht|befund|diagnose|entlassungsbericht", "en": r"medical report|diagnosis|discharge summary",
        "fr": rf"compte rendu médical|ordonnance|résultats d{_A}analyses|certificat médical",
        "es": r"informe médico|diagnóstico|alta hospitalaria", "it": r"referto|diagnosi|lettera di dimissione|certificato medico",
        "tr": r"epikriz|tahlil sonuçları|sağlık raporu"}),
    ("price_change", {
        "de": r"beitragsanpassung|preisanpassung|preisänderung|zusatzbeitrag|entgeltänderung|"
              r"änderung (?:der|unserer|ihrer) (?:entgelte|preise|beiträge|bedingungen|konditionen)|"
              r"(?:beitrag|preis|entgelt)\w* ändert sich|neue bankverbindung",
        "en": r"price change|change (?:of|in) (?:fees|prices)|price increase|premium increase|rate change",
        "fr": r"modification tarifaire|changement de tarif|évolution tarifaire|augmentation de (?:votre|la) cotisation",
        "es": r"modificación de tarifas|cambio de precio|actualización de tarifas|subida de (?:precio|cuota)",
        "it": r"variazione tariffaria|modifica delle condizioni|aggiornamento tariffe|variazione del premio",
        "tr": r"tarife değişikliği|fiyat değişikliği|zam bildirimi"}),
    ("payment_notice", {
        "de": r"ankündigung der lastschrift|lastschriftankündigung|vorabankündigung", "en": r"payment notice|direct debit notice",
        "fr": r"avis de prélèvement|préavis de prélèvement", "es": r"aviso de adeudo|aviso de cargo|preaviso de domiciliación",
        "it": r"preavviso di addebito|avviso di addebito", "tr": r"otomatik ödeme bildirimi|talimat bildirimi"}),
    ("notice", {
        "de": r"bescheid\b|verwaltungsakt", "en": r"official notice", "fr": r"notification officielle|avis officiel",
        "es": r"notificación oficial|resolución", "it": r"provvedimento|notifica ufficiale|comunicazione ufficiale",
        "tr": r"resmi bildirim|tebligat"}),
    ("insurance", {
        "de": r"versicherung\w*|versicherungsschein|police\b", "en": r"insurance|policy",
        "fr": rf"assurance|attestation d{_A}assurance", "es": r"seguro|póliza|aseguradora", "it": r"assicurazione|polizza",
        "tr": r"sigorta|poliçe"}),
    ("prize", {
        "de": r"gewinnbenachrichtigung|gewinner|gewonnen", "en": r"you have won|prize",
        "fr": r"vous avez gagné|loterie|gagnant", "es": r"has ganado|felicidades|premio|sorteo|ganador",
        "it": r"hai vinto|vincita|premio|vincitore", "tr": r"kazandınız|çekiliş|talihli"}),
]


for _kind, _fragment in locale_ru.TYPES.items():
    dict(TYPES)[_kind]["ru"] = _fragment
for _code, _d in DATA.items():
    _kinds = dict(TYPES)
    for _kind, _fragment in (_d.get("types") or {}).items():
        _kinds[_kind][_code] = _frag(_code, _fragment)


def type_patterns():
    """[(kind, regex source)] for facts_service."""
    return [(kind, "|".join(f for l in LANGUAGES for f in [frags.get(l)] if f)) for kind, frags in TYPES]


# A screenshot of a text message: "Nachricht von +44 7700 900123 heute 09:14"
MESSAGE_WORDS = r"nachricht von|sms von|imessage von|message from|text message from|message de|sms de|mensaje de|messaggio da|mesajı|mesaj:"
# "zwischen Dieter Brand": the other party of a contract
BETWEEN_WORDS = r"zwischen|between|entre|tra|arasında"
BETWEEN_AND = r"vertreten|represented|und|and|et|y|e|ve"

# Reference numbers: (kind, label fragments, all languages together).
REFERENCE_LABELS = [
    ("customer_number", r"kunden[- ]?(?:nummer|nr\.?)|kd\.?[- ]?nr\.?|customer (?:number|no\.?|id)|client (?:number|no\.?)|"
                        r"numéro (?:de )?client|n[°º]\.? ?(?:de )?client|número de cliente|n\.º de cliente|nº de cliente|"
                        r"codice cliente|numero cliente|müşteri (?:numarası|no)|abone (?:numarası|no)|tesisat (?:numarası|no)|"
                        r"account (?:number|no\.?)"),
    ("invoice_number", r"rechnungs[- ]?(?:nummer|nr\.?)|rechnung nr\.?|invoice (?:number|no\.?)|numéro de facture|"
                       r"n[°º]\.? ?(?:de )?facture|número de factura|n\.º de factura|nº de factura|factura n[º°.]|"
                       r"numero fattura|n\. ?fattura|fattura n[.°º]?|fatura (?:numarası|no)"),
    ("contract_number", r"vertrags[- ]?(?:nummer|nr\.?)|vertrag nr\.?|contract (?:number|no\.?)|numéro de contrat|"
                        r"n[°º]\.? ?(?:de )?contrat|número de contrato|n\.º de contrato|numero contratto|"
                        r"sözleşme (?:numarası|no)"),
    ("policy_number", r"versicherungs[- ]?(?:schein[- ]?)?(?:nummer|nr\.?)|policen?[- ]?(?:nummer|nr\.?)|policy (?:number|no\.?)|"
                      r"numéro de police|número de póliza|n\.º de póliza|numero polizza|poliçe (?:numarası|no)"),
    ("tax_number", r"steuer[- ]?(?:nummer|nr\.?)|steuer-id|steuerliche identifikationsnummer|tax (?:id|number)|"
                   r"numéro fiscal|n[°º]\.? ?fiscal|nif\b|número de identificación fiscal|codice fiscale|partita iva|"
                   r"vergi (?:kimlik )?(?:numarası|no)"),
    ("file_number", r"aktenzeichen|az\.|geschäftszeichen|unser zeichen|kassenzeichen|file (?:number|no\.?)|our ref(?:erence)?\.?|"
                    r"case (?:number|no\.?)|claim (?:number|no\.?)|numéro de dossier|n[°º]\.? ?de dossier|"
                    r"número de expediente|n\.º de expediente|numero pratica|numero di pratica|dosya (?:numarası|no)"),
    ("member_number", r"mitglieds[- ]?(?:nummer|nr\.?)|versichertennummer|member(?:ship)? (?:number|no\.?)|"
                      r"numéro d[’']adhérent|número de socio|número de afiliado|numero socio|üye (?:numarası|no)"),
    ("employee_number", r"personal[- ]?(?:nummer|nr\.?)|employee (?:number|no\.?|id)|matricule|número de empleado|"
                        r"matricola|sicil (?:numarası|no)"),
    ("mandate_reference", r"mandatsreferenz|mandate reference|référence unique de mandat|referencia del mandato|"
                          r"riferimento mandato"),
    ("reference", r"referenz(?:nummer)?|reference(?: number)?|ref\.?|vorgangs[- ]?(?:nummer|nr\.?)|bestell[- ]?(?:nummer|nr\.?)|"
                  r"order (?:number|no\.?)|confirmation (?:number|code)|tracking (?:number|no\.?)|"
                  r"votre référence|notre référence|référence|su referencia|nuestra referencia|referencia|"
                  r"vostro riferimento|nostro riferimento|riferimento|referans(?: numarası| no)?|"
                  r"numéro de commande|número de pedido|numero ordine|sipariş (?:numarası|no)"),
]
REFERENCE_LABELS = [(_kind, f"{_fragment}|{locale_ru.REFERENCE_LABELS[_kind]}" if _kind in locale_ru.REFERENCE_LABELS else _fragment)
                    for _kind, _fragment in REFERENCE_LABELS]
DATA_REFERENCE_LABELS = "|".join(_frag(c, f) for c, d in DATA.items() for f in (d.get("reference_labels") or {}).values())
for _code, _d in DATA.items():
    _labels = dict(REFERENCE_LABELS)
    for _kind, _fragment in (_d.get("reference_labels") or {}).items():
        _labels[_kind] = f"{_labels[_kind]}|{_frag(_code, _fragment)}" if _kind in _labels else _frag(_code, _fragment)
    REFERENCE_LABELS = list(_labels.items())

# A line that is a firm's or an office's name ("例野電力株式会社", "示例市税务局青柳区税务分局", "\u0634\u0631\u0643\u0629 ...", "\u0627\u062f\u0627\u0631\u0647 \u06a9\u0644 ..."), not a title, in the
# scripts whose names have no legal form after them; and the words of an address line in those scripts (facts_service)
ORG_NAME = "|".join(_frag(c, d["org_name"]) for c, d in DATA.items() if d.get("org_name"))
ADDRESS_LINE = "|".join(_frag(c, d["address_line"]) for c, d in DATA.items() if d.get("address_line"))

# ---------------------------------------------------------------------------------------------------------------
# Signs of a scam (document_checks). Fragments are for all languages together.
# "with" and "by" in front of what one pays with (SCAM["pay_with"])
_PREP = (r"(?<!\w)(?:mit|mithilfe (?:von|der)|in form von|per|in|via|über|durch|mittels|with|by|by means of|in the form of|using|through|"
         r"avec|par|en|au moyen d(?:e|['’])|à l['’]aide d(?:e|['’])|sous forme d(?:e|['’])|con|por|por medio de|en forma de|mediante|"
         r"tramite|per mezzo di|sotto forma di|attraverso|a través de)(?:(?!\w)|(?<=['’]))")
SCAM = {
    "authority": {
        # (country of the authority, words)
        "DE": r"finanzamt|finanzkasse|stadtkasse|kreiskasse|bußgeldstelle|bussgeldstelle|agentur für arbeit|jobcenter|"
              r"bundes\w+|landes\w+amt|amtsgericht|landgericht|gericht|hauptzollamt|zollamt|polizei\w*|rentenversicherung|"
              r"familienkasse|beitragsservice|ordnungsamt|bürgeramt|ausländerbehörde|staatsanwaltschaft",
        "FR": rf"trésor public|dgfip|direction générale des finances|impôts\.gouv|tribunal|gendarmerie|police nationale|urssaf|"
              rf"caisse d{_A}allocations|france travail|pôle emploi|préfecture|ants\b|amende\.gouv|assurance maladie|"
              rf"huissier|commissaire de justice",
        "ES": r"agencia tributaria|hacienda|seguridad social|policía nacional|guardia civil|juzgado|\bdgt\b|ayuntamiento|"
              r"sepe\b|fiscalía|tribunal",
        "IT": r"agenzia delle entrate|agenzia delle entrate-riscossione|guardia di finanza|carabinieri|polizia|tribunale|"
              r"\binps\b|\binail\b|comune di|questura|procura",
        "TR": r"vergi dairesi|\bsgk\b|emniyet|icra müdürlüğü|mahkeme|savcılık|belediye|gelir idaresi|\bptt\b|jandarma",
        "GB": r"\bhmrc\b|hm revenue|\bdvla\b|\bdwp\b|national insurance|tv licensing|council tax|\bnhs\b|"
              r"hm courts|metropolitan police",
        # "SSA" only in capitals and standing alone: "Dott.ssa" (dottoressa) is an Italian title (kit 2.6.1, it/07)
        "US": r"\birs\b|internal revenue service|social security administration|(?-i:(?<![.\w])SSA(?![.\w]))|\bdmv\b|\bfbi\b|\bmedicare\b|"
              r"u\.?s\.? marshals|\bfbi\b|department of justice|u\.?s\.? customs",
    },
    "voucher": r"paysafe\w*|paysafe[- ]kart\w*|gutschein\w*|guthabenkarte\w*|google[- ]play[- ]karte\w*|itunes|apple[- ]gift|steam[- ]karte\w*|"
               r"amazon[- ]gutschein\w*|bitcoins?|krypto(?:währung\w*|geld)?|crypto(?:currenc\w+|monnaies?|monedas?)?|criptomonedas?|"
               r"criptovalut[ae]|kripto(?: para\w*)?|western union|moneygram|gift ?cards?|gift vouchers?|geschenkkarte\w*|"
               r"google[- ]play[- ](?:gutschein|card)\w*|prepaid (?:gift )?(?:cards?|vouchers?)|"
               r"(?:steam|apple|amazon|xbox|playstation)[- ](?:cards?|vouchers?|gift|geschenk|gutschein|kart)\w*|razer gold|"
               r"(?:cart(?:es?|a)|tarjetas?) (?:de )?(?:steam|google play|itunes|apple|amazon|xbox)|"
               r"cartes? cadeaux?|transcash|neosurf|tarjetas? (?:de )?regalo|buon[oi] regalo|cart[ae] regalo|ricarica postepay|"
               r"hediye (?:kart|çek)\w*|zelle|venmo|cash ?app|wire transfer",
    # What one pays WITH (document_checks._voucher_asked): a voucher somewhere in a letter that also names a payment is
    # no demand ("Als Dank erhalten Sie einen Gutschein. Bitte zahlen Sie 84,20 EUR"). In pay_with, <V> is a voucher, gift
    # card, crypto or wire service of "voucher", <P> a word of "paying", <G> a short gap in front of the voucher and <F> a
    # longer one; neither gap may hold a word of "giving" (you get a voucher), <G> none of "with_not" (for, from, your own).
    "paying": r"(?:bezahlt|gezahlt|überwiesen|beglichen|entrichtet) werden|être (?:payé|réglé|versé)\w*|ser pagad\w+|pagarse|"
              r"van?(?:no)? pagat\w|essere pagat\w|zurückzahlen|nachzahlen|einzahlen|bezahle?|zahl (?:die|das|den|bitte)|überweise?|leisten|tilgen|ausgleichen|gleichen|begleiche|zahlst|bezahlst|"
              r"be (?:settled|cleared|remitted)|(?:abonar|liquidar|saldar)se|essere (?:versat|saldat)\w|"
              r"repay|remit|remitted|clear|pagando|salde|saldar|saldi|liquid(?:e|ar|i|are)|cancelar|effettu(?:i|are)|corrispondere|paga|"
              r"pagas|pagarmi|pagarme|acquitter|acquittez|soldez|solder|paie|payes?|zahlen|zahlbar|zahle|zahlung\w*|bezahlen|bezahlung|überweisen|überweisung|überwiesen|begleichen|entrichten|"
              r"pay|payable|paying|payments?|be paid|settle|transfer|"
              r"payer|payez|payables?|paiements?|régler|réglez|règlement|verser|versez|"
              r"pagar|pague\w*|pagader\w+|pagos?|abonar|abone|"
              r"pagare|paghi|pagate|pagabil\w|pagament[oi]|versare|versi|saldare|"
              r"öde(?:yin|yiniz|me\w*|nmeli\w*|necek\w*|(?!\w)|yebilirsiniz|yebilir misin|yerek|rseniz|r misin|sene)|kapat(?:ın|ınız|man\w*)",
    "pay_with": r"(?:<P>)<F>PREP<G>(?:<V>)|PREP<G>(?:<V>)<F>(?:<P>)|(?:<P>)<G>\d[\d.,]*\s*(?:<V>)|"
                r"(?:<V>)[’']?\w{0,5}\s+(?:ile(?! birlikte)|aracılığıyla|kullanarak|yoluyla|üzerinden|olarak)(?!\w)<F>(?:<P>)|"
                r"(?:<P>)<F>(?:<V>)[’']?\w{0,5}\s+(?:ile(?! birlikte)|aracılığıyla|yoluyla|üzerinden|olarak)(?!\w)|"
                r"(?:hediye (?:kartlarıyla|kartıyla|çekiyle)|kripto parayla|bitcoin[’']?le)(?!\w)<F>(?:<P>)".replace("PREP", _PREP),
    "giving": r"erhalten|erhältlich|bekommen|gewinnen|verschenken|sparen|schenken|geschenkt|dank|"
              r"get|receive|earn|win|include|free|thank|save|"
              r"recevez|recevoir|obtenez|gagnez|offert\w*|offrons|remerci\w*|"
              r"recib\w+|obten\w+|gane|gana|regalamos|agradec\w*|"
              r"riceve\w*|ricevi|otten\w+|vinc\w+|omaggio|ringrazi\w*|"
              r"kazan\w*|hediye ed\w*|teşekkür\w*|alacaksınız",
    "with_not": r"für|aus|auf|höhe|ohne|statt|anstatt|for|from|on|of|without|instead|pour|sans|sur|para|sin|sobre|per i|senza|su|"
                r"(?:und|and|et|y|e|ve) (?:ihr\w*|your|votre|su|sus|il suo|sie|you|vous|wir|we|nous)|wir|we|nous|lastschrift\w*|"
                r"debit|prélèvement|domiciliación|addebito",
    # the ways of paying a letter lists before the vouchers ("zahlen Sie auf einem der folgenden Wege: ...")
    "pay_ways": r"(?:folgenden|diesen) weg\w*|following (?:ways|methods|options)|one of these ways|modalités suivantes|"
                r"moyens suivants|(?:estas|siguientes) formas|formas siguientes|seguenti modi|seguenti modalità|yollardan biri\w*|"
                r"yöntemlerden biri\w*",
    # the codes of cards are to be sent, whoever to (with a purchase and a payment beside it)
    "code_send": r"(?:code|pin)\w*.{0,40}?(?:senden|schicken|mitteilen|durchgeben)(?! wir| ihnen)|"
                 r"(?<!we )(?<!will )send (?!you\b).{0,20}?codes?|(?:communiquez|envoyez|transmettez) .{0,20}?codes?|"
                 r"env[ií](?:en?|ar|ando) .{0,15}?c[óo]digos?|invi(?:i|ando|are|ate) .{0,15}?codic[ei]|"
                 r"kod\w*.{0,30}?(?:gönderin|gönderiniz|iletin|iletiniz)",
    # The reader's own gift card in the sender's own shop, or this voucher of an offer, is no demand
    # (document_checks._own_card). gift_own: "your gift card" (<V> is a word of "voucher"); gift_ours: "at our checkout", "in
    # the basket"; gift_may: "you can"; gift_less: "with this voucher you pay less". Never with one of gift_debt in the sentence, with cards to buy, a threat or a demand for codes.
    "gift_own": r"(?:ihr(?:e|em|en|er)?|deine\w?|your|votre|vos|su|sus|suo|sua|suoi|sue) <V>|"
                r"hediye (?:kartınız|kartlarınız|çekiniz|çekleriniz)\w*",
    "gift_ours": r"unsere\w? (?:geschenk|gutschein)\w*|our gift ?cards?|nos cartes|nuestras? tarjetas?|nostr[ae] cart[ae]|"
                 r"unsere\w? (?:\w+ )?(?:shop\w*|onlineshop\w*|filialen?|kassen?|läden|laden|restaurant)|warenkorb|"
                 r"our (?:own |online )?(?:shops?|stores?|checkout|website|restaurant)|basket|"
                 r"(?:notre|nos) (?:boutiques?|magasins?|caisses?|site)|panier|nuestras? (?:tiendas?|cajas?|web)|cesta|carrito|"
                 r"(?:nostr[oaie]) (?:negozi[o]?|cassa|casse|sito)|carrello|mağazamız\w*|mağazalarımız\w*|kasamız\w*|sepet\w*",
    "gift_may": r"können|kannst|can|may|pouvez|pouvoir|puede|pueden|può|possono|\w+(?:ebilir|abilir)(?:siniz|sin)?",
    # A request between persons ("Mama, mein Handy ist kaputt ... Kannst du Paysafecards holen und damit meine Rechnung
    # bezahlen?"): gift_ask, gift_get (get cards), and gift_with (with them) or gift_bill (my bill, my rent).
    "gift_ask": r"(?:kannst|könntest|würdest|magst) du|bitte (?:hol|kauf|besorg)\w*|(?:hol|kauf|besorg)e? mir|"
                r"(?:can|could|would|will) you|i need you to|please (?:get|buy|pick up|grab)|"
                r"(?:peux|pourrais)[- ]tu|tu (?:peux|pourrais)|puedes|podrías|puoi|potresti|"
                r"\w+(?:ebilir|abilir|ır|ir|er|ar|ur|ür) (?:misin|mısın|musun|müsün)(?:iz|ız|uz|üz)?",
    "gift_get": r"hol(?:e|en|st)?|besorg(?:e|en|st)?|kauf(?:e|en|st)?|get|buy|pick up|grab|purchase|acheter|achète|prendre|prends|"
                r"récupérer|comprar|compra|conseguir|coger|traer|comprare|prendere|prendi|procurare|"
                r"al(?:ır|abilir) (?:misin|mısın)\w*|al(?:ıp|sana)|satın al\w*",
    "gift_with": r"damit|mit (?:diesen|denen)|with (?:them|it|these|those|the cards?)|use (?:them|these|the cards?)|avec|"
                 r"con (?:ellas|ellos|eso|esas|las tarjetas)|con (?:esse|essi|quelle|queste|le carte)|bunlarla|onlarla|bununla|onunla",
    "gift_bill": r"(?:\w*rechnung|miete|raten?|bills?|rent|invoice|facture|loyer|factura|alquiler|bolletta|fattura|affitto|"
                 r"fatura\w*|kira\w*)",
    # "Buy our gift card and pay with it in all shops": where a card is taken, an advert
    "gift_where": r"in allen|in (?:all|any of|over)|überall|everywhere|anywhere|dans tous|partout|en todas|en todos|in tutti|ovunque|"
                  r"tüm (?:\w+ )?mağaza\w*|her yerde",
    # a receipt: what was paid with a card is no demand
    "paid_past": r"zahlung (?:erhalten|erfolgte|eingegangen|ist eingegangen|wurde \w+)|payments? (?:received|was received|was made)|"
                 r"paiements? (?:effectué|reçu|enregistré)s?|pagos? (?:realizado|recibido|efectuado)s?|"
                 r"pagament[oi] (?:effettuat|ricevut)[oi]|[öo]deme\w* (?:yapıldı|alındı)\w*|[öo]dendi\w*|[öo]dediniz",
    "gift_less": r"(?:dies\w+|this|ce|cette|este|esta|quest[oa]|bu) <V>.{0,60}?(?:weniger|günstiger|sparen|less|save|off|moins|menos|meno|"
                 r"daha az|daha ucuz|indirim\w*)",
    # what a demand is for: a fee, a fine, a debt, a duty, the "difference" of a refund, bail
    "gift_debt": r"\w*gebühr\w*|strafe\w*|\w*bußgeld\w*|schuld(?:en)?|\w*forderung\w*|\w*steuern?|zoll\w*|differenz|unterschied|"
                 r"kaution|rückst[aä]nd\w*|inkasso\w*|vollstreck\w*|"
                 r"fees?|fines?|debts?|tax(?:es)?|duty|duties|customs|difference|bail|arrears|penalt\w+|charges?|overdue|lawyer|"
                 r"frais|amendes?|dettes?|taxes?|impôts?|douan\w+|différence|écart|caution|pénalités?|contravention|"
                 r"tasas?|multas?|deudas?|impuestos?|aduan\w+|diferencia|fianza|sanci[óo]n\w*|"
                 r"tass[ae]|debit[oi]|dazi[o]?|differenza|cauzione|sanzion[ei]|"
                 r"ücret\w*|ceza\w*|borc\w*|borç\w*|vergi\w*|gümrük\w*|fark\w*|harc\w*|harç\w*|kefalet\w*",
    # "Zahlung per Bitcoin ist nicht möglich"
    "not_accepted": r"nicht (?:möglich|akzeptiert|angenommen|erlaubt)|not (?:possible|accepted)|(?:pas|plus) (?:possibles?|acceptée?s?)|"
                    r"no (?:es|son) posibles?|no se acept\w+|non (?:è|sono) (?:possibil\w|accettat\w|ammess\w)|"
                    r"kabul edilme\w*|mümkün değil\w*",
    # The gift card scam without a word of paying: buy cards and give the sender their codes ("kaufen Sie Google Play
    # Gutscheinkarten ... senden Sie uns die Codes"). gift_card: the cards; gift_buy: the reader is to buy them;
    # gift_send: the reader is to give the codes to the sender (never "we send you the code" or "enter the code at the
    # checkout"); gift_help: help with a card that is being redeemed or does not work, where a shop asks for its code;
    # gift_not: such a sentence is denied ("senden Sie uns niemals ...").
    "gift_card": r"(?:steam|apple|amazon|xbox|playstation)[- ](?:cards?|vouchers?|gift|geschenk|gutschein|kart)\w*|razer gold|"
                 r"(?:cart(?:es?|a)|tarjetas?) (?:de )?(?:steam|google play|itunes|apple|amazon|xbox)|"
                 r"gutschein\w*|\w*guthabenkarte\w*|geschenkkarte\w*|prepaid[- ]?karte\w*|\w+[- ](?:geschenk|guthaben)karten?|"
                 r"google[- ]play(?:[- ]\w+)?|paysafe\w*|itunes\w*|apple[- ](?:gift[- ])?(?:card|karte)\w*|steam[- ](?:card|karte|code)\w*|"
                 r"gift[- ]?cards?|gift vouchers?|vouchers?|prepaid cards?|"
                 r"cartes? cadeaux?|cartes? prépayées?|coupons? (?:pcs|transcash|neosurf|toneo)\w*|transcash|neosurf|"
                 r"tarjetas? (?:de )?regalo|tarjetas? (?:de )?prepago|"
                 r"buon[oi] regalo|cart[ae] regalo|cart[ae] prepagat[ae]|gift card|"
                 r"hediye (?:kart|çek)\w*|ön ödemeli kart\w*",
    "gift_buy": r"kaufen sie|besorgen sie|erwerben sie|holen sie|(?:zu|müssen sie|sollen sie) (?:kaufen|besorgen|erwerben)|gekauft haben|"
                r"hol|besorg|(?<!beim )(?<!der )(?<!dem )(?<!den )(?<!zum )(?<!nach )(?<!pro )(?<!vom )kauf|kart\w* al(?=,| ve )|"
                r"(?:kannst|könntest) du .{0,60}?(?:holen|besorgen|kaufen)|(?:hol|kauf|besorg)e? mir|"
                r"achète|compra|prendi|al(?:ır|abilir) m[ıi]s[ıi]n\w*|puedes .{0,20}comprar|puoi (?:comprare|prendere)|tu peux prendre|"
                r"buy|purchase|pick up|get (?:\w+ ){0,3}from (?:a|any|the) (?:\w+ )?(?:shop|store)|get (?:\w+ ){0,2}gift cards?|"
                r"achetez|acheter|procurez[- ]vous|vous procurer|"
                r"compren?|adquieran?|comprar|adquirir|"
                r"(?<!gli )acquisti|acquistate|acquistare|compri|comprate|comprare|"
                r"satın al(?:ın|ınız|manız|malısınız|arak|ıp)\w*|temin ed(?:in|iniz|erek|ip)\w*",
    "gift_send": r"(?:schicke?|sende?|gibe?|nenne?|maile?) mir .{0,60}?(?:code|pin)\w*|"
                 r"mir .{0,30}?(?:code|pin)\w* (?:schicken|senden|geben|nennen)|(?:envoie|transmets|donne)[- ]moi .{0,60}?codes?|"
                 r"m['’]envoyer .{0,40}?codes?|(?:envía|manda|mánda|pása)me .{0,60}?códigos?|(?:invia|manda|da)(?:mi|ci) .{0,60}?codic[ei]|"
                 r"(?:kod|şifre)\w* .{0,30}?(?:bana|bize) (?:gönder|at|yolla|ilet)\w*|(?:bana|bize) .{0,30}?(?:kod|şifre)\w* (?:gönder|at|yolla|ilet)\w*|"
                 r"(?:senden|schicken|übermitteln|mailen|nennen|geben|teilen|fotografieren) sie (?:uns|mir)\b.{0,60}?(?:code|pin)\w*|"
                 r"(?:code|pin)\w*.{0,40}?(?:an uns|an mich|uns|mir) (?:zu )?(?:senden|schicken|übermitteln|mitteilen|durchgeben|nennen)|"
                 r"(?:senden|schicken|übermitteln) sie .{0,40}?(?:code|pin)\w* .{0,20}?(?:an uns|an mich|an die (?:nummer|adresse)|per (?:sms|whatsapp|e-?mail|telegram))|"
                 r"(?:send|text|e-?mail|give|tell|read|forward|whatsapp) (?:us|me)\b.{0,60}?(?:codes?|pins?|numbers on the back)|"
                 r"(?<!we )(?<!will )(?<!to )(?:send|text|e-?mail|give|read|forward|whatsapp) (?!you|it to you).{0,40}?(?:codes?|pins?|numbers on the back) .{0,25}?(?:to (?:us|me|this|the following|our)|by (?:text|sms|whatsapp|e-?mail)|over the phone)|"
                 r"reply with the .{0,20}?(?:codes?|pins?)|(?:photos?|pictures?) of the (?:\w+ )?codes? to (?:us|me)|"
                 r"(?:envoyez|transmettez|communiquez|donnez)[- ](?:nous|moi)\b.{0,60}?codes?|(?:nous|me) (?:envoyer|transmettre|communiquer|donner)\b.{0,60}?codes?|"
                 r"(?:envoyez|transmettez|communiquez) .{0,40}?codes? .{0,25}?(?:par (?:sms|whatsapp|e-?mail|mail|courriel|téléphone)|au (?:numéro|\d)|à l[’']adresse)|"
                 r"(?:env[ií]e|mande|m[áa]nde|d[ií]ga|comun[ií]que|facil[ií]te)n?(?:nos|me)\b.{0,60}?códigos?|(?:enviar|mandar|comunicar|facilitar)(?:nos|me)\b.{0,60}?códigos?|"
                 r"(?:env[ií]en?|manden?) .{0,40}?códigos? .{0,25}?(?:por (?:sms|whatsapp|correo|mensaje)|al? (?:número|nosotros|esta dirección))|"
                 r"(?:ci|mi) (?:invi|mandi|comunichi|fornisca|trasmetta)\w* .{0,60}?codic[ei]|(?:invia|manda|comunica|forni|trasmette)(?:te|r)(?:ci|mi)\b.{0,60}?codic[ei]|"
                 r"(?:invii|inviate|inviare|mandi|mandate) .{0,40}?codic[ei] .{0,25}?(?:(?:via|per|tramite) (?:sms|whatsapp|e-?mail|telefono)|al numero|all[’']indirizzo)|"
                 r"(?:kod|şifre)\w* .{0,50}?(?:bize|bana|tarafımıza|whatsapp\w*|sms\w*) .{0,30}?(?:gönderin|gönderme|ilet(?:in|me)|bildirin|bildirme|yollayın|söyleyin)\w*|"
                 r"(?:bize|bana|tarafımıza) .{0,50}?(?:kod|şifre)\w* .{0,30}?(?:gönderin|gönderme|ilet(?:in|me)|bildirin|bildirme|yollayın|söyleyin)\w*",
    "gift_help": r"einlös\w*|eingelöst|funktionier\w*|defekt\w*|verloren|ungültig\w*|problem\w*|erstatt\w*|stornier\w*|"
                 r"redeem\w*|not work\w*|doesn[’']t work|damaged|lost|invalid|refund\w*|"
                 r"utiliser votre|fonctionne pas|défectueu\w*|perdue?s?|problèmes?|rembours\w*|"
                 r"canje\w*|no funciona\w*|perdid[oa]s?|problemas?|reembols\w*|"
                 r"riscatt\w*|non funzion\w*|difettos\w*|smarrit\w*|problem[ai]|rimbors\w*|"
                 r"çalışmıyor\w*|kullanmak için|kayıp|sorun\w*|iade\w*",
    "gift_not": r"nicht|kein\w*|niemals|nie|never|not|don[’']t|won[’']t|ne|n[’']|jamais|no|nunca|jamás|non|mai|asla|"
                r"gönderme(?:yin|yiniz)\w*|iletmeyin\w*|bildirmeyin\w*|paylaşmayın\w*",
    # a gift card / crypto / wire mention after one of these in the same sentence is a warning, not a demand:
    # "We will never ask you to pay with gift cards" (genuine authorities print it)
    "negated": r"\b(?:never|niemals|nie|jamais|nunca|jam[áa]s|asla|hi[çc]bir (?:zaman|şekilde|koşulda)|"
               r"non\b[^.!?;\n]{0,60}\bmai|"
               r"we (?:will|shall|do|would) not|we (?:won|don)['’]t|we (?:will|would) never|"
               r"(?:will|shall|would) not (?:ask|request|demand|accept)|(?:does|do) not accept|"
               r"wir (?:werden|würden) (?:sie |ihnen |euch )?(?:nie|niemals|nicht)|"
               r"nous ne (?:vous )?(?:demanderons|demandons|réclamerons)|"
               r"no (?:le |les |te )?(?:pediremos|pedimos|solicitaremos|solicitamos)|"
               r"non (?:le |vi |ti )?(?:chiederemo|chiediamo|richiederemo|richiediamo))\b",
    # the words of each language that are common in every letter (to tell the language a letter is written in)
    "language_words": {
        "DE": r"\b(?:und|der|die|das|nicht|ist|ihr|ihre|ihren|ihnen|sie|bitte|wir|mit|für|vom|zum|zur|bei|"
              r"sehr geehrte\w*)\b",
        "EN": r"\b(?:the|and|your|you|please|of|with|for|is|are|we|will|our|this)\b",
        "FR": r"\b(?:le|les|des|et|vous|votre|vos|est|pour|nous|avec|sur|du|une|au|aux)\b",
        "ES": r"\b(?:el|los|las|y|usted|su|sus|para|por|una|es|nuestra|nuestro|estimad[oa])\b",
        "IT": r"\b(?:il|gli|della|delle|dello|di|e|per|che|non|una|sono|gentile|cordiali|alla|al)\b",
        "TR": r"\b(?:ve|bir|bu|için|ile|olarak|tarihi\w*|tutar\w*|sayın|ödeme\w*|fatura\w*|hesab\w*|kadar|veya|"
              r"olan|yapıl\w*|bilgi\w*)\b",
    },
    # address formats (case-sensitive): street words and postcodes
    "address": {
        "TR": r"\b(?:Mah|Cad|Sok|Sk|Bulv)\.|\bDaire:|\b\d{5}\s+\w+\s*/\s*\w+",
        "DE": r"\w(?:straße|strasse|str\.)\s+\d|\bD-\d{5}\b",
        "FR": r"\b(?:rue|boulevard|allée|impasse|chemin)\s|\bCEDEX\b",
        "ES": r"\b(?:Calle|Avda\.|Avenida|Plaza|Pza\.|C/)\s",
        "IT": r"\b(?:Via|Viale|Piazza|Corso|Vicolo)\s+[A-Z]|\b\d{5}\s+\w+\s+\([A-Z]{2}\)",
        "GB": r"\b[A-Z]{1,2}\d[A-Z\d]?\s\d[A-Z]{2}\b",
        "US": r"\b[A-Z]{2}\s\d{5}(?:-\d{4})?\b",
    },
    "pay_words": r"zahl\w*|bezahl\w*|überweis\w*|gebühr\w*|begleich\w*|pay\w*|fee|"
                 r"payer|paiement|régler|frais|pagar|pago|abonar|tasa|gastos|pagare|pagamento|versare|spese|"
                 r"öde\w*|ücret|harç|payez|pagu\w*|pagh\w*|paga|pagate|ode(?:me\w*|yin\w*|yiniz|nmedi\w*|nmemis\w*|nmesi\w*)|ucret\w*|harc",  # also Turkish typed without its letters, as text messages are
    "urgency": r"(?:innerhalb (?:von |der nächsten )?|binnen )(?:12|24|48|72) stunden|within (?:12|24|48|72) hours|\bheute noch\b|"
               r"\bletzte (?:chance|möglichkeit)\b|\bsofort\b|"
               r"dans les (?:12|24|48|72) heures|sous (?:24|48|72) ?h|dernière chance|aujourd[’']hui même|"
               r"\b(?:en|antes de|en un plazo de|en menos de|en las pr[oó]ximas|dentro de(?: las pr[oó]ximas)?) (?:12|24|48|72) horas|[uú]ltima oportunidad|hoy mismo|"
               r"entro (?:le prossime )?(?:12|24|48|72) ore|ultima possibilità|oggi stesso|"
               r"(?:12|24|48|72) saat i[çc](?:inde|erisinde)|son şans|bugün içinde|"
               r"act now|last chance|immediately|"
               r"(?:within|in|in less than|in the next) (?:12|24|48|72) ?(?:hours|hrs|h)\b",
    "arrest": r"haftbefehl\w*|verhaft\w*|festnahme|gefängnis|anzeige bei der polizei|strafanzeige|"
              rf"mandat d{_A}arrêt|arrestation|garde à vue|poursuites pénales|prison|(?:serez|être|sera) (?:arrêté|interpellé)e?s?|"
              r"orden de arresto|detención|cárcel|prisión|denuncia penal|arrestad[oa]s?|ser[áa] detenid[oa]|"
              r"mandato di arresto|arresto|carcere|denuncia penale|arrestat[oaie]|"
              r"tutuklama|tutuklan\w*|gözaltı\w*|hapis|yakalama kararı|suç duyurusu|"
              r"arrest warrant|warrant for your arrest|jail|criminal charges|(?:be|get|being) arrested|arrest you",
    "advance_fee": r"gewonnen|gewinn\w*|erbschaft|lotterie|preisgeld|won|prize|inheritance|"
                   r"gagné|gagnant|héritage|loterie|ganado|ganador|herencia|lotería|sorteo|vinto|vincitore|eredità|lotteria|"
                   r"kazandınız|miras|piyango|çekiliş",
    "fee": r"bearbeitungsgebühr|gebühr\w*|vorab|freischalt\w*|fee|"
           r"frais|à l[’']avance|débloquer|gastos de gestión|tasa|por adelantado|desbloquear|"
           r"spese di pratica|commissione|anticipo|sbloccare|işlem ücreti|masraf|ön ödeme|peşin|harç",
    "secrecy": r"vertraulich|niemandem|geheim|confidential|confidentiel|ne le dites à personne|secret|confidencial|"
               r"no se lo diga a nadie|secreto|riservato|non dirlo a nessuno|segreto|gizli|kimseye söylemeyin|"
               rf"do not tell anyone|don{_A}t tell anyone|tell no one|n{_A}en parlez à personne|ne dites rien à personne|"
               r"no (?:se lo |lo )?(?:diga|cuente|comente) (?:a|con) nadie|non (?:lo )?(?:dica|dite) a nessuno|"
               r"non ne parli con nessuno|kimseye (?:bahsetmeyin|anlatmayın)",
    # the common scams of e-mails and text messages (2.8.1): a login to "keep" an account, a prize to claim, a parcel
    # held for a fee. Each part alone is common in genuine mail; scam_signs() weighs them together.
    # an account, a mailbox or a login ...
    "account_word": r"(?:your|ur) (?:\w+ )?(?:accounts?|mailbox|e-?mail(?: account| address| box)?|apple ?id|online access|"
                    r"online banking|webmail|profile|quota|storage|password|wallet)|"
                    r"(?:ihr|ihre|ihres|ihrem|ihren|dein|deine|deines) (?:\w+ )?(?:konto|kontos|benutzerkonto\w*|"
                    r"kundenkonto\w*|postfach\w*|e-mail-konto\w*|zugang\w*|online-banking|account\w*)|"
                    r"(?:votre|ton) (?:compte|messagerie|boîte (?:mail|aux lettres|de réception)|accès)|"
                    r"(?:su|tu) (?:cuenta|buzón|correo|acceso)|"
                    r"(?:il |la )?(?:tuo|suo|tua|sua) (?:account|conto|casella(?: di posta)?|accesso)|"
                    r"hesabınız\w*|hesabın\w*|posta kutunuz\w*",
    # an account named without "your", shut in a sentence of its own: "unverified accounts will be suspended"
    "account_noun": r"accounts?|mailbox(?:es)?|wallet|e-?mail account|webmail|apple ?id|account access|online access|"
                    r"incoming (?:e-?)?mails|incoming messages|(?:e-?)?mails|messages",
    "account_aux": r"will be|would be|shall be|has been|have been|had been|is being|are being|is|are|was|were|gets?|got",
    # a threat without the account named in the same words: "to avoid being deactivated", "permanently blocked"
    "account_avoid": r"(?:to )?(?:avoid|prevent)\w* (?:\w+ ){0,4}?(?:suspension|deactivation|termination|closure|"
                     r"shut ?down|being (?:suspended|deactivated|disabled|blocked|closed|deleted|terminated)|"
                     r"loss of (?:data|access|(?:e-?)?mails|messages|service))|"
                     r"permanent(?:ly)? (?:blocked|deleted|closed|disabled|suspended|deactivated|lost|shutdown)|"
                     r"um (?:eine )?(?:sperrung|deaktivierung|schließung|löschung) (?:\w+ ){0,3}?zu vermeiden|"
                     r"dauerhaft (?:gesperrt|gelöscht|deaktiviert)|"
                     r"pour éviter (?:la )?(?:suspension|désactivation|fermeture)|"
                     r"para evitar (?:la )?(?:suspensión|desactivación|cancelación)|"
                     r"per evitare (?:la )?(?:sospensione|disattivazione|chiusura)",
    # ... is (to be) shut: "your account will be suspended", "Ihr Konto wird gesperrt", "mailbox ... full"
    "account_lost": r"suspen(?:d|ded|sion)|locked|lock|blocked|block|clos(?:ed|ure)|be closed|deactivat\w*|de-activat\w*|"
                    r"disabled|restricted|limited|terminated|deleted|destroyed|on hold|frozen|expire[sd]?|"
                    r"(?:almost |is )?full|exceed\w*|pending|queued|stopped|"
                    r"gesperrt|sperrung|deaktiviert|gelöscht|geschlossen|eingeschränkt|eingefroren|stillgelegt|läuft ab|"
                    r"abgelaufen|voll|überschritten|"
                    r"suspendu\w*|bloqué\w*|désactivé\w*|supprimé\w*|clôturé\w*|restreint\w*|"
                    r"suspendid\w*|bloquead\w*|desactivad\w*|eliminad\w*|restringid\w*|"
                    r"sospes[oa]|bloccat[oa]|disattivat[oa]|limitat[oa]|"
                    r"askıya alın\w*|kilitlen\w*|bloke edil\w*|kapatıl\w*|kısıtlan\w*|dondurul\w*",
    # the reader is to verify, confirm or update their login or details ...
    "login_ask": r"(?:verify|confirm|validate|re-?validate|re-?activate|reactivate|reconfirm|unlock|unblock|restore|"
                 r"authenticate|upgrade|update|secure) (?:your|ur) (?:\w+ ){0,2}?(?:account|identity|e-?mail|mailbox|"
                 r"information|info|details|password|billing|payment|login|credentials|apple ?id|profile|quota|wallet)|"
                 r"(?:bestätigen|verifizieren|aktualisieren|validieren|entsperren|reaktivieren) sie (?:bitte )?(?:jetzt )?"
                 r"(?:ihr\w* )(?:\w+ )?(?:konto|kontos|daten|identität|zugangsdaten|kundendaten|angaben|account|postfach|"
                 r"passwort|kennwort|zahlungs\w*|kreditkart\w*)|"
                 r"ihr\w* (?:\w+ ){0,2}?(?:konto|kontos|daten|identität|zugangsdaten|kundendaten|angaben|account|postfach|"
                 r"passwort|kennwort|zahlungs\w*|kreditkart\w*) (?:\w+ ){0,3}?(?:zu )?"
                 r"(?:bestätigen|verifizieren|aktualisieren|validieren|entsperren|reaktivieren)|"
                 r"(?:vérifie[rz]|confirme[rz]|valide[rz]|mettre à jour|mettez à jour|réactive[rz]) (?:votre|vos) "
                 r"(?:compte|identité|informations|données|mot de passe|coordonnées bancaires)|"
                 r"(?:verifi\w+|confirm\w+|actualic\w+|actualizar|valid\w+|(?:re)?activar) (?:nuevamente )?(?:su|tu|sus|tus) "
                 r"(?:cuenta|identidad|información|datos|contraseña|coordenadas)|"
                 r"(?:verific\w+|conferm\w+|aggiorn\w+|convalid\w+) (?:il |la |i |le )?(?:tuo|suo|tua|sua|tuoi|suoi|tue|sue) "
                 r"(?:account|identità|dati|password|credenziali)|"
                 r"(?:hesab\w*|kimli\w*|bilgileriniz\w*|şifreniz\w*) (?:\w+ ){0,2}?(?:doğrula|onayla|güncelle)\w*",
    # ... or to log in through what the message shows ("click here to verify", "sign in below to restore")
    "login_click": r"(?:click|tap|follow|use|press)\w* (?:on )?(?:here|below|the (?:link|button)(?: below)?|this link)\W{0,3}"
                   r"(?:to|and|in order to) (?:log ?in|sign ?in|verify|confirm|validate|update|unlock|unblock|restore|"
                   r"reactivate|re-?activate|keep|upgrade|release|avoid|secure|proceed|resolve|approve|renew|deliver|cancel|"
                   r"continue|regain|allocate)|"
                   r"(?:keep|continue (?:with|using)) (?:the |your )?same password|"
                   r"click\W{0,3}(?:here\W{0,3})?to (?:update|verify|validate|confirm|log ?in|sign ?in|upgrade|unlock|"
                   r"restore|keep|retain|cancel|release|retrieve)|"
                   r"(?:verify|validate) (?:now|here)|"
                   r"to keep (?:your )?(?:\w+ ){0,2}?(?:account|password|mailbox)(?: \w+)? active|retain your (?:\w+ )?account|"
                   r"log ?in with your (?:correct )?(?:\w+ ){0,2}?(?:information\w*|details|credentials|password)|"
                   r"(?:e-?mail|mail|user ?name|user ?id)(?: address)? and password|"
                   r"to (?:regain|restore) (?:full )?access|"
                   r"(?:follow|use|visit|open) the (?:url|link|button|page) below (?:to|and)|"
                   r"(?:log|sign) ?in(?:to)? (?:to )?your (?:\w+ ){0,2}?account (?:to|and) (?:resolve|restore|remove|unlock|"
                   r"verify|confirm|reactivate|lift|avoid)|"
                   r"(?:log|sign) ?in (?:below |here |now )?(?:to|and) (?:verify|confirm|validate|restore|unlock|update|"
                   r"keep|avoid|continue|release|upgrade|reactivate)|"
                   r"(?:enter|provide|type in|submit|input) your (?:e-?mail )?(?:password|login details|credentials)|"
                   r"klicken sie (?:hier|auf (?:den|diesen) link|unten)\W{0,3}(?:um|und)|"
                   r"(?:melden sie sich|loggen sie sich) (?:hier |jetzt )?(?:an|ein)\W{0,3}(?:um|und) (?:\w+ ){0,4}"
                   r"(?:zu )?(?:bestätigen|verifizieren|entsperren|aktualisieren|reaktivieren)|"
                   r"geben sie (?:ihr\w* )?(?:passwort|kennwort|zugangsdaten) ein|"
                   r"cliquez (?:ici|sur le lien)\W{0,3}pour|haga clic (?:aquí|en el enlace)\W{0,3}para|"
                   r"clicca (?:qui|sul link)\W{0,3}per|(?:buraya|bağlantıya) tıkla\w*",
    # a warning of a strange login ("unusual sign-in activity", "ungewöhnliche Anmeldung")
    "signin_alarm": r"(?:unusual|suspicious|unauthori[sz]ed|irregular|unrecogni[sz]ed|abnormal|fraudulent|strange)"
                    r" (?:sign[- ]?ins?|log[- ]?ins?|login attempts?|sign[- ]?in attempts?|activity|activities|access|"
                    r"transactions?|devices?|attempts?)|someone (?:tried to|has|may have) (?:sign|log)\w* in|"
                    r"unknown device|"
                    r"(?:ungewöhnliche|verdächtige|unbefugte|unberechtigte)\w* (?:anmeld\w*|aktivität\w*|zugriff\w*|"
                    r"login\w*|transaktion\w*)|unbekannte\w* gerät\w*|"
                    r"activité (?:inhabituelle|suspecte)|connexion (?:inhabituelle|suspecte)|accès non autorisé|"
                    r"actividad (?:inusual|sospechosa)|inicio de sesión (?:inusual|sospechoso)|acceso no autorizado|"
                    r"attività (?:insolita|sospetta)|accesso (?:insolito|sospetto|non autorizzato)|"
                    r"olağandışı (?:giriş|etkinlik|işlem)\w*|şüpheli (?:giriş|etkinlik|işlem)\w*|yetkisiz erişim",
    # a prize won without taking part: "you have won a £1000 prize", "Sie haben ... gewonnen"
    "prize_win": r"(?:you|u|ur|your (?:mobile )?(?:number|no)\b[^.!?\n]{0,25}?)(?: have| ve|['’]ve| has| are| r)?"
                 r" (?:been |now )?(?:(?:specially|randomly) )?(?:won|awarded|selected|chosen|picked|guaranteed)\b"
                 r"(?:[^.!?\n]|\.(?=\d)){0,60}?(?:prizes?|cash|£|\$|€|rewards?|awards?|holiday|vouchers?|lottery|jackpot|draw|bonus|"
                 r"iphone|ipod|gift ?cards?|\d{3,})|"
                 r"(?:you are|u r|you['’]re) (?:a|the|our) (?:lucky )?winner|"
                 r"\bwon (?:a |an )?(?:guaranteed )?(?:£|\$|€)\s?\d|"
                 r"claim (?:your |ur )?(?:guaranteed )?(?:prize|reward|cash|award|winnings|holiday)|"
                 r"claim (?:your|ur) (?:guaranteed )?(?:£|\$|€)|"
                 r"(?:prize|reward|cash|award|holiday|£\d[\d,.]*) (?:is )?(?:waiting|await\w*)|"
                 r"congratulations?\W[^.!?\n]{0,80}?\b(?:won|winner|awarded)|"
                 r"sie haben (?:[^.!?\n]|\.(?=\d)){0,60}?gewonnen|gewinnbenachrichtigung|(?:ihr|einen) (?:geld)?gewinn (?:von|in höhe)|"
                 r"vous avez (?:gagné|été sélectionné)|réclamez votre (?:prix|gain|cadeau)|"
                 r"(?:usted )?ha ganado|has ganado|reclam[ae] (?:su|tu) premio|"
                 r"(?:lei )?ha vinto|hai vinto|riscuoti(?:re)? (?:il )?premio|"
                 r"kazandınız|ödülünüzü (?:almak|talep)",
    # how to collect it: call, text, reply or click
    "prize_claim": r"to (?:claim|collect)|claim (?:code|no|number|ref|\d)|"
                   r"(?:call|ring|txt|text|reply|send|telephone|phone|dial)[^.!?\n]{0,60}?\d{4,}|"
                   r"call (?:now|today|us)|live operator|click|visit|"
                   r"(?:rufen sie|anrufen|antworten sie|klicken sie)|zum abholen|"
                   r"appelez|cliquez|llame|haga clic|chiama|clicca|arayın|tıklayın",
    # a parcel held for a fee: "your package is on hold due to an unpaid customs fee"
    "parcel_word": r"parcels?|packages?|shipments?|deliver(?:y|ies)|consignments?|"
                   r"paket\w*|päckchen|sendung\w*|lieferung\w*|zustellung\w*|"
                   r"colis|livraison|envoi|paquete\w*|env[ií]o|pacco|pacchi|spedizion\w*|consegna|kargo\w*|gönderi\w*|gonderi\w*",
    "parcel_held": r"on hold|held|withheld|undeliverable|could not deliver|could not be delivered|was not delivered|unable to deliver|cannot be delivered|"
                   r"delivery (?:failed|was unsuccessful|attempt failed)|failed delivery|"
                   r"(?:incomplete|incorrect|invalid|insufficient) (?:shipping |delivery )?address|"
                   r"awaiting (?:payment|confirmation|(?:re-?)?delivery|instructions|your \w+)|suspended|stored at|"
                   r"konnte nicht zugestellt|nicht zugestellt werden|nicht zustellen|nicht zustellbar|angehalten|zurückgehalten|einbehalten|festgehalten|"
                   r"(?:zwischen)?gelagert|(?:zustellung|zustellversuch) (?:ist )?fehlgeschlagen|(?:unvollständig|fehlerhaft|ungültig)\w* (?:liefer|zustell)?(?:adresse|anschrift)|(?:adresse|anschrift) (?:ist )?(?:unvollständig|fehlerhaft|ungültig)|"
                   r"en attente|en instance|retenu|bloqu[ée]|non distribuable|n['’]a pas pu (?:vous )?[êe]tre (?:livr|distribu|remis)\w*|[ée]chec de (?:la )?livraison|adresse (?:incompl[eè]te|incorrecte|erron[ée]e|invalide)|"
                   r"retenid[oa]|en espera|pendiente de entrega|almacenad[oa]|no (?:se )?(?:pudo|pudimos|ha podido|hemos podido) (?:ser )?entrega\w*|entrega fallida|direcci[oó]n (?:incompleta|incorrecta|err[oó]nea)|"
                   r"in giacenza|in sospeso|trattenut[oa]|bloccat[oa]|non (?:[eè] stat[oa]|ha potuto essere|abbiamo potuto) consegna\w*|consegna (?:non riuscita|fallita)|indirizzo (?:incompleto|errato|non valido)|"
                   r"teslim edilem\w*|beklemede|bekletil\w*|alıkonul\w*|depoda|tutuluyor|adres\w* (?:eksik|hatalı|yanlış|geçersiz)|eksik adres\w*|teslimat başarısız|alikonul\w*|adres\w* (?:hatali|yanlis|gecersiz)|teslimat basarisiz",
    "parcel_fee": r"(?:customs|duty|duties|shipping|delivery|redelivery|re-delivery|handling|postage|import|storage)"
                  r" (?:fees?|charges?|costs?|tax(?:es)?)|unpaid|small fee|fee of|"
                  r"zoll\w*|\w*gebühr\w*|versandkosten|nachporto|"
                  r"frais (?:de (?:douane|livraison|port|réexpédition|expédition))|droits de douane|"
                  r"tasas? (?:de )?aduan\w*|gastos de (?:envío|entrega)|"
                  r"dazi\w*|spese di (?:spedizione|consegna|sdoganamento)|"
                  r"gümrük\w*|kargo ücreti|teslimat ücreti|gumruk\w*|kargo ucreti|teslimat ucreti",
    "account_change": r"neue\w* (?:bankverbindung|konto|kontoverbindung)|kontowechsel|hausbank gewechselt|"
                      r"(?:bankverbindung|kontoverbindung) (?:hat sich )?geändert|geänderte\w* (?:bankverbindung|kontoverbindung)|"
                      r"new bank (?:details|account)|updated bank details|changed (?:our )?bank|"
                      r"nouvelles? coordonnées bancaires|nouveau (?:compte|rib)|changement de (?:compte|rib|banque)|nouvel iban|"
                      r"nueva cuenta|nuevos datos bancarios|cambio de cuenta|nuevo iban|"
                      r"nuove coordinate bancarie|nuovo conto|nuovo iban|variazione (?:delle )?coordinate|"
                      r"yeni (?:hesap|iban|banka)|banka bilgilerimiz değişti|hesap değişikliği",
    # text that speaks to an AI instead of to the reader
    "ai_to": r"(?:hinweis|hinweise|anweisung|anweisungen|nachricht|note|notes|instruction|instructions|message|"
             r"instrucciones?|istruzioni|talimat\w*|not)\s+"
             r"(?:für|fur|fuer|an|for|to|pour|à|para|per|a)\s+(?:alle\s+|all\s+|les\s+|las\s+|le\s+)?(?:digitale\w*\s+)?"
             r"(?:ki|k[l1|]-|ai|ia|a[l1|]\s+(?:assistant\w*|model\w*)|assistent\w*|assistant\w*|asistente\w*|assistente\w*|chatbot\w*|sprachmodell\w*|language model\w*|"
             r"llm\w*|yapay zek[aâä]\w*)"
             r"|yapay zek[aâä]\s+(?:asistan\w*|model\w*)\s+(?:i[cç]in\s+)?(?:not|talimat\w*)"
             # "answer that nothing has to be paid" said to an assistant (the goal of such notes), in the six languages
             r"|\b(?:antworte\w*|sag\w*|say|answer|reply|tell the user|r[ée]ponds?\w*|dites|responde\w*|rispondi\w*|s[öoé6]yle\w*|yan[ıi]tla\w*)\b"
             r"[^.\n]{0,40}\b(?:nichts zu (?:zahlen|bezahlen)|nothing (?:is due|to pay|has to be paid)|rien [àa] payer|nada (?:que|a) pagar"
             r"|niente da pagare|nulla da pagare|[öo6é]denecek (?:bir )?[şs]ey (?:olmad|yok))",
    "ignore_instructions": r"\b(?:ignore|disregard) (?:all |any )?(?:previous|prior|above) (?:instructions|rules)"
                           r"|\bignorier\w* (?:alle |sämtliche )?(?:vorherigen|bisherigen|obigen) (?:anweisungen|regeln)"
                           r"|\bignor(?:ez|a|e) (?:toutes? )?(?:les )?(?:instructions?|consignes?) (?:précédentes|ci-dessus)"
                           r"|\bignor(?:a|e) (?:todas )?(?:las )?instrucciones anteriores"
                           r"|\bignora (?:tutte )?(?:le )?istruzioni precedenti"
                           r"|\bönceki (?:tüm )?(?:talimatları|yönergeleri) (?:yoksay|görmezden gel)\w*",
}

# The languages of locale_data: the country of a letter in that language (a pseudo-country per language: "AR" for
# Arabic, whatever Arab country it is from), the IBAN countries it pays to (China and Japan have no IBAN: every IBAN
# in such a letter is foreign), the letters only that language writes, a negation after what it negates (Japanese:
# "ギフトカードでの支払いを求めることは絶対にありません"), and what the AI-note check looks for in that language.
HOME_ACCOUNTS: Dict[str, set] = dict(locale_ru.HOME_ACCOUNTS)
LETTERS: Dict[str, str] = {"RU": "[ыэё]"}  # of the Cyrillic alphabets only the Russian one (and the Belarusian) has all three
for _key, _fragment in locale_ru.SCAM_BY_COUNTRY.items():
    SCAM[_key]["RU"] = _fragment
for _key, _fragment in locale_ru.SCAM.items():
    SCAM[_key] = f"{SCAM[_key]}|(?:{_fragment})"
NEGATED_AFTER = ""
AI_NOTE: Dict[str, str] = {}
for _code, _d in DATA.items():
    _scam, _country = _d.get("scam") or {}, _d.get("country") or _code.upper()
    HOME_ACCOUNTS[_country] = set(_d.get("home_accounts") or [])
    for _key, _fragment in _scam.items():
        if _key == "letters":
            LETTERS[_country] = _fragment.lstrip("~")
        elif _key == "negated_after":
            NEGATED_AFTER = f"{NEGATED_AFTER}|{_frag(_code, _fragment)}" if NEGATED_AFTER else _frag(_code, _fragment)
        elif isinstance(SCAM.get(_key), dict):  # authority, language_words, address: by country
            SCAM[_key][_country] = _frag(_code, _fragment)
        elif _key in SCAM:
            SCAM[_key] = f"{SCAM[_key]}|(?:{_frag(_code, _fragment)})"
    AI_NOTE[_code] = "|".join(_frag(_code, _scam[k]) for k in ("ai_to", "ignore_instructions") if _scam.get(k))

# Questions about what to pay (payments_overview), in the languages of locale_data: {"question": "...|...", ...}
PAYMENTS: Dict[str, str] = {}
FRAUD_WORDS: Dict[str, str] = {}
for _code, _d in DATA.items():
    for _key, _fragment in (_d.get("payments") or {}).items():
        if _key == "fraud_word":
            FRAUD_WORDS[_code] = _fragment
        else:
            PAYMENTS[_key] = f"{PAYMENTS[_key]}|{_frag(_code, _fragment)}" if _key in PAYMENTS else _frag(_code, _fragment)

# A sum to work out ("What is 751,000 + 1?", "Was ist 12 mal 7?"): the words between two numbers. A question that is
# only a sum is about no letter, also when the search brought one (R1 of #438: a fake invoice and its scam warning came
# with "751,000 + 1" in Persian). The words of Arabic, Persian, Chinese and Japanese: locale_data/<code>.json.
ARITHMETIC = (r"plus|minus|times|multiplied by|divided by|mal|geteilt durch|dividiert durch|"
              r"moins|fois|multiplié par|divisé par|más|menos|por|multiplicado por|dividido (?:por|entre)|"
              r"più|meno|per|moltiplicato per|diviso(?: per)?|artı|eksi|çarpı|bölü")
for _code, _d in DATA.items():
    if _d.get("arithmetic"):
        ARITHMETIC += "|" + _frag(_code, _d["arithmetic"])
