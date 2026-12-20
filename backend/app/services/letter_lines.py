"""A letter or a mail the user asks the chat to write: four lines in the language of the letter, in front of the last line
the model reads (api/chat.py).

Without them the models wrote as the recipient or to the user, put in a date nobody had named (the Gregorian day turned
into a wrong Persian one) or opened with a religious formula. Read in Persian, 20 Dec 2026, five letters three times each,
those that could be sent as they were: gemma3:12b 5 of 15, with the lines 14; qwen3:14b 5 and 10; gemma3:4b 7 and 11;
qwen3:8b no better (eval/model-languages).

Only when the prompt holds no passage of a document and no web result: such a letter takes names and dates from there,
and the rules for that stand in api/chat.py. Words and lines of the ten languages: letter_lines.json.
"""
import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

from app.services.locale_rules import gregorian_to_jalali

_LANGUAGES = {name: d for name, d in json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8")).items()
              if isinstance(d, dict)}
_ASKS = [re.compile(p, re.I) for d in _LANGUAGES.values() for p in d["asks"]]
_FRIENDS = re.compile("|".join(f"(?:{d['friends']})" for d in _LANGUAGES.values()), re.I)
_PART = 1500  # a longer message holds a pasted text; the request stands at its beginning or its end
_PERSIAN_DIGITS = str.maketrans("0123456789", "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9")


def asks_for_letter(message: str) -> bool:
    """A letter to an office, a landlord, a school ... One to friends or family is not meant: with the lines it opened
    with "Dear Ms" or ended with "Kind regards"; without them the models write it warmly."""
    text = message or ""
    if len(text) > 2 * _PART:
        text = text[:_PART] + "\n" + text[-_PART:]
    return any(p.search(text) for p in _ASKS) and not _FRIENDS.search(text)


def _language(ct) -> Optional[str]:
    """The language the letter is written in, when these lines are for it."""
    if ct.tool_result_turn or ct.ws_context or ct.kb_context or (ct.web_section and not ct.web_empty) or len(ct._wished) > 1:
        return None
    name = ct._wished[0] if ct._wished else ct._lang
    return name if name in _LANGUAGES and asks_for_letter(ct.req.message) else None


def for_chat(ct) -> str:
    """The lines, with a line break behind them; "" when the user asks for no letter."""
    name = _language(ct)
    return "\n".join(_LANGUAGES[name]["lines"]) + "\n" if name else ""


def _solar(day: date) -> str:
    year, month, number = gregorian_to_jalali(day)
    words = _LANGUAGES["Persian"]
    return f"{words['weekdays'][day.weekday()]} {number} {words['months'][month - 1]} {year}".translate(_PERSIAN_DIGITS)


def today_for_chat(ct) -> str:
    """Behind the line that names today, for a letter in Persian: the same two days in the calendar of Iran."""
    if _language(ct) != "Persian":
        return ""
    return (f"- In the calendar of Iran (Solar Hijri) today is {_solar(ct._today)} and tomorrow is "
            f"{_solar(ct._today + timedelta(days=1))}. In a Persian answer use these; never convert a date yourself.\n")
