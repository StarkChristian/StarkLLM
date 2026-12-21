"""A letter or a mail the user asks the chat to write: four lines in the language of the letter, in front of the last line
the model reads (api/chat.py).

Without them the models wrote as the recipient or to the user, put in a date nobody had named (the Gregorian day turned
into a wrong Persian one) or opened with a religious formula. Read on 20 Dec 2026 by one reader, letters that could not be
sent even after one small correction, before and with the lines: Persian gemma3:12b 4 of 15 and 0 of 12, qwen3:14b 3 and 0
of 12, qwen3:8b 3 and 3 of 12; Turkish qwen3:14b 5 and 0 of 12, qwen3:8b 5 and 0 of 12, gemma3:12b 0 of 4 and 1 of 12.

With passages of documents in the prompt the lines allow what stands in them ("facts_documents"), and the name of the user
is theirs, not a gap: the rules of api/chat.py say what a letter takes from the documents and when it leaves a gap. The
first version gave no lines then, so nobody with documents had them: a request for a letter is no question, the passages
are never left out (source_quality.about_documents). Not with web results. Words and lines of the ten languages: letter_lines.json.
"""
import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

from app.services import contract_end
from app.services.locale_rules import gregorian_to_jalali

_LANGUAGES = {name: d for name, d in json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8")).items()
              if isinstance(d, dict)}
_GIVEN = ("Persian", "Turkish")  # in the other eight the letters were as good without the lines, or not enough were read
_ASKS = [re.compile(p, re.I) for d in _LANGUAGES.values() for p in d["asks"]]
_FRIENDS = re.compile("|".join(f"(?:{d['friends']})" for d in _LANGUAGES.values()), re.I)
_WORD = r"(?-i:[A-Z\u00c0-\u00de\u0130\u011e\u015e])[\w'\u2019-]*"  # a word with a capital
_PART = 1500  # a longer message holds a pasted text; the request stands at its beginning or its end
_PERSIAN_DIGITS = str.maketrans("0123456789", "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9")


def placeholder(language: Optional[str]) -> str:
    """The gap for the user's name in a letter, in the language of the letter ("English", "German", ...); English when unknown."""
    return (_LANGUAGES.get(language or "") or _LANGUAGES["English"])["blank"]


def asks_for_letter(message: str) -> bool:
    """A letter to an office, a landlord, a school ... One to friends or family is not meant: with the lines it opened
    with "Dear Ms" or ended with "Kind regards"; without them the models write it warmly."""
    text = message or ""
    if len(text) > 2 * _PART:
        text = text[:_PART] + "\n" + text[-_PART:]
    return any(p.search(text) for p in _ASKS) and not _FRIENDS.search(text)


def _language(ct) -> Optional[str]:
    """The language the letter is written in, when these lines are for it."""
    if ct.tool_result_turn or (ct.web_section and not ct.web_empty) or len(ct._wished) > 1:
        return None
    name = ct._wished[0] if ct._wished else ct._lang
    return name if name in _GIVEN and asks_for_letter(ct.req.message) else None


def _pattern(text: str):
    return re.compile(text.replace("<N>", f"({_WORD}(?:\\s+{_WORD}){{0,2}})").replace("<1>", f"({_WORD})"), re.I)


def _one(found) -> str:
    """The only value found; "" for none and for two different ones: the app does not guess who is meant."""
    values = {" ".join(x.split()) for x in found}
    return values.pop() if len(values) == 1 else ""


def _landlord(words: dict, text: str, passages: str) -> str:
    """The opening for a letter to the landlord, with the name the lease gives; "" without one name: the model wrote "Dear
    Sir or Madam" although the lease stood in the prompt. Only a line "Landlord: <up to three words>" counts."""
    asked, found = words.get("landlord") or ("", [])
    if not (asked and re.search(asked, text, re.I)):
        return ""
    return _one(m.expand(to) for p, to in found for m in re.finditer(p, passages or "", re.I | re.M))


def _self(words: dict, text: str, passages: str) -> str:
    """The user's name from "Tenant: ..." or "Member: ..." in their documents, for the end; "" without one name, and when
    the request speaks of tenants or customers: then the user may be the other side."""
    other, found = words.get("self") or ("", "")
    return "" if not found or re.search(other, text, re.I) else _one(m.group(1) for m in re.finditer(found, passages or "", re.I | re.M))


def lines(name: str, message: str, known: str = "", documents: bool = False, passages: str = "") -> str:
    """The lines for one request. What depends on the request is decided here: a line with "if the name is given" in it
    was printed in a letter. known: what the user told before (the memory, earlier messages). documents: passages of documents are in the prompt.
    passages: their text."""
    words, text = _LANGUAGES[name], (message or "").strip()
    greeting = _one(m.expand(to) for p, to in words["open"] for m in _pattern(p).finditer(text)) or _landlord(words, text, passages)
    own = _one(next(g for g in m.groups() if g) for m in _pattern(words["name"]).finditer(text)) or _self(words, text, passages)
    if not own:
        told = documents or re.search(words["named"], text, re.I) or any(re.search(d["named"], known, re.I) for d in _LANGUAGES.values())
        own = words["own"] if told else words["blank"]
    moving, sentence = words.get("moving") or ("", "")
    # only a letter that ends a contract, with a day next to the words; a day of the lease only in a letter about the home
    home = words.get("landlord") and re.search(words["landlord"][0], text, re.I)
    moves = moving and documents and contract_end.asked(text) and re.search(moving, f"{text}\n{passages}" if home else text, re.I)
    child = words.get("child")
    child = child and re.search(child[0], text)
    return "\n".join([words["who"], words["greet"].format(greeting=greeting) if greeting else words["polite"],
                      words["facts_documents" if documents else "facts"] + (child.expand(words["child"][1]) if child else "") + (sentence if moves else ""), words["end"].format(name=own)])


def for_chat(ct) -> str:
    """The lines, with a line break behind them; "" when the user asks for no letter."""
    name = _language(ct)
    if not name:
        return ""
    earlier = [m["content"] for m in ct.messages[1:-1] if m["role"] == "user"]
    return lines(name, ct.req.message, "\n".join([ct.memory_context or "", *earlier]),
                 documents=bool(ct.ws_context or ct.kb_context), passages=f"{ct.ws_context or ''}\n{ct.kb_context or ''}") + "\n"


def _solar(day: date) -> str:
    year, month, number = gregorian_to_jalali(day)
    words = _LANGUAGES["Persian"]
    return f"{words['weekdays'][day.weekday()]} {number} {words['months'][month - 1]} {year}".translate(_PERSIAN_DIGITS)


def today_for_chat(ct) -> str:
    """Behind the line that names today, for a letter in Persian: the same two days in the calendar of Iran. Not when
    the list of weekday_calendar.py, which starts with today, is in the prompt."""
    if _language(ct) != "Persian" or "SOLAR HIJRI DATES" in ct.calendar_rule:
        return ""
    return (f"- In the calendar of Iran (Solar Hijri) today is {_solar(ct._today)} and tomorrow is "
            f"{_solar(ct._today + timedelta(days=1))}. In a Persian answer use these; never convert a date yourself.\n")
