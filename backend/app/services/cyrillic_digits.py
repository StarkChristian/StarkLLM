"""A 3 that the reading of a photo or scan gave as the Cyrillic letter Ze ("З"), read as 3 in dates.

With Russian and Ukrainian installed together, Tesseract sometimes reads a 3 on a Russian page as "З": "З февраля 2027 г."
for "3 февраля 2027 г." (Line B, OCR measurement of the Cyrillic pages, 30 Dec 2026). The date reader then misses a
deadline. The text itself is never changed (ocr_numbers.py says why); only find_dates reads it with these places as 3,
and every place keeps its length, so the positions of what it finds stay those of the text.

"З" counts as 3 only where a letter cannot stand:
* next to a digit in a number written like a date or a day: "1З.03.2027", "З0.03.2027", "2З февраля";
* alone before a Russian month name in the genitive: "З февраля". Russian has no word "З".
* alone before a Ukrainian month name only after a word that a date follows ("до З лютого") or after a comma, where
  the date of a letter stands ("м. Вільхівськ, З лютого 2027 р."; a preposition there would be a small "з"): "З лютого
  2027" at the start of a sentence is Ukrainian for "from February 2027", and stays as it is.
"""
import re

from app.services import locale_ru, locale_uk

_ZE = "\u0417"


def _genitive(months: dict) -> str:
    # the genitive ends in "я" or "а" in Russian ("февраля", "марта"), in "я" or "о" in Ukrainian ("січня", "лютого")
    return "|".join(sorted((w for w in months if w[-1] in "яао"), key=len, reverse=True))


_RU = _genitive(locale_ru.MONTHS)
_UK = _genitive(locale_uk.MONTHS)
# a day, month and year with dots, slashes or dashes, of digits and at least one Ze: "1З.03.2027", "03.0З.2027"
_NUMERIC = re.compile(rf"(?<![\w.,/-])(?=[\d{_ZE}]*\d)[\d{_ZE}]{{1,2}}[./-][\d{_ZE}]{{1,2}}[./-][\d{_ZE}]{{2,4}}(?![\w]|[.,/-]\d)")
# a day before a month name: "2З февраля", "З0 января", "З февраля"; in Ukrainian after a word a date follows, or a comma
_DAY = re.compile(
    rf"(?<![\w.,])(?P<day>\d?(?-i:{_ZE})\d?)(?=\s+(?:{_RU})(?!\w))"
    rf"|(?P<pre>(?<!\w)(?:до|по|від|на|за|з|із|зі|не пізніше)\s+|,\s+)(?P<uk>\d?(?-i:{_ZE})\d?)(?=\s+(?:{_UK})(?!\w))",
    re.IGNORECASE,
)


def _three(part: str) -> str:
    return part.replace(_ZE, "3")


def ze_as_three(text: str) -> str:
    """text with a Ze that stands for a 3 in a date read as 3; the same length."""
    if _ZE not in text:
        return text
    text = _NUMERIC.sub(lambda m: _three(m.group(0)) if _ZE in m.group(0) else m.group(0), text)

    def day(m) -> str:
        pre, part = m.group("pre") or "", m.group("day") or m.group("uk")
        number = int(_three(part))
        return pre + (_three(part) if 1 <= number <= 31 else part)

    return _DAY.sub(day, text)
