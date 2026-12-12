"""Numbers in Arabic-Indic or Persian digits get their Latin form next to them in the text the model reads (2.8.1).

Topol test of 12 Dec 2026 (2.8.1-beta.1, qwen3:14b, Arabic letters of the user): the right piece was sent, and the
model still read the monthly rent "\u0661\u0662\u0660\u0660" as 1300 and put the end of a notice period one day off. The same questions with
Latin digits (Chinese, Japanese) were all right. Small local models read the digits \u0660-\u0669 and \u06f0-\u06f9 far less
surely than 0-9, so a number in them is followed by its Latin form: "\u0661\u0662\u0660\u0660 (1200)". The text stays as written
(quotes and the answer's own digits keep working), only the model's copy has the note: the sources the user sees
are not changed. The conversion is locale_rules.normalize_digits (the facts use it): Persian and Arabic thousands and
decimal marks, and a Persian slash between thousands before rial or toman.
"""
import re

from app.services.locale_rules import normalize_digits

_NATIVE = "\u0660-\u0669\u06f0-\u06f9"
# a number: native digits, with thousands or decimal marks, slashes, hyphens or colons between them (not at its end),
# so a date "\u0662\u0660\u0662\u0666-\u0661\u0662-\u0661\u0662" or a time "\u0661\u0660:\u0663\u0660" gets one note
_NUMBER = re.compile(f"[{_NATIVE}](?:[{_NATIVE}]|[\u066b\u066c,./:\\-](?=[{_NATIVE}]))*")
_ANY = re.compile(f"[{_NATIVE}]")


def annotate(text: str) -> str:
    """The text with "(<Latin digits>)" after every number written in Arabic-Indic or Persian digits."""
    if not text or not _ANY.search(text):
        return text or ""
    latin = normalize_digits(text)
    same = len(latin) == len(text)  # normalize_digits keeps the length; if not, each number alone
    return _NUMBER.sub(lambda m: f"{m.group(0)} ({latin[m.start():m.end()] if same else normalize_digits(m.group(0))})",
                       text)


_NOTE = re.compile(f"(?<=[{_NATIVE}]) \\([0-9][0-9,./:\\-]*\\)")


def strip(text: str) -> str:
    """The text without the notes of annotate() (an answer or a passage, before quotations are compared)."""
    return _NOTE.sub("", text or "")
