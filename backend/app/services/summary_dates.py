"""Dates of a chat's running summary that stand beside a better one (summary_check.py calls mend()).

A date only an answer gave is marked "(?)", and for the model that is a date all the same. MSI, 20 December 2026,
qwen3.8:27b: "date of issue: 20 Dey 1405 (?)" stood in 10 of 12 summaries, in 4 of them beside the right day, and the
invoice was then written with the wrong one. So, by rules that need no language:

- a date line about a thing for which the user, a document or the calendar gives a date goes, when its own date was only
  worked out by an answer. Both lines must speak of the same thing (the words beside the date), and nothing else that
  counts may stand in the line. With no better date it stays, marked;
- a "(?)" the model left out when it copied a line of the summary before comes back (the section of the documents too);
- a wrong weekday beside a date is put right by the calendar, unless the user or a pasted letter wrote it so."""
import re
from datetime import date
from typing import List, Optional

from app.services import chat_values as cv
from app.services import pasted_texts
from app.services import summary_sections as sec

UNSURE = "(?)"
DOCUMENTS = "DOCUMENTS AND FILES"
SAME_OF_DOUBTFUL, SAME_OF_SURE = 0.7, 0.5      # the share of the words of the two lines that must be the other's too
_CLAUSE = re.compile(r"[;,\u060c\u061b\u3001\uff0c\uff1b\u3002()\uff08\uff09]|[.!?\u061f](?=\s|$)")
# words that name no thing: "date: 5 May (?)" may be the date of anything
_BARE = ("date day time deadline datum tag frist termin jour d\u00e9lai \u00e9ch\u00e9ance fecha plazo d\u00eda data giorno scadenza tarih g\u00fcn s\u00fcre "
            "\u65e5\u671f \u65e5\u4ed8 \u671f\u9650 \u622a\u6b62 \u65f6\u95f4 \u6642\u9593 \u062a\u0627\u0631\u064a\u062e \u0645\u0648\u0639\u062f \u064a\u0648\u0645 \u062a\u0627\u0631\u06cc\u062e \u0645\u0647\u0644\u062a \u0631\u0648\u0632 \u0632\u0645\u0627\u0646")


def _words(text: str) -> set:
    from app.services.summary_check import _words as words
    return words(text)


def marked(line: str, v) -> bool:
    return line[v.end:].lstrip(" *").startswith(UNSURE)


def _thing(line: str, values: list, at=None) -> set:
    """The words beside the dates of a line, without the dates and the weekdays; at: only the clause with this date."""
    from app.services import summary_tidy
    start, end = 0, len(line)
    if at is not None:
        cuts = [m for m in _CLAUSE.finditer(line) if not any(v.start <= m.start() < v.end for v in values)]
        start = max((m.end() for m in cuts if m.end() <= at.start), default=0)
        end = min((m.start() for m in cuts if m.start() >= at.end), default=len(line))
    for v in sorted(values, key=lambda v: -v.start):
        if start <= v.start and v.end <= end:
            line, end = line[:v.start] + " " + line[v.end:], end - (v.end - v.start) + 1
    text = line[start:end]
    return _words(text) - _words(" ".join(summary_tidy.weekday_words(text)))


def _better_one(sections: dict, own: list) -> int:
    """The lines whose only date an answer worked out go, when another line has a date for the same thing from the user, a
    document or the calendar. own: the dates and amounts only answers gave."""
    doubtful, sure = [], []
    for section in [s for s in sections if s not in (sec.WARNINGS, sec.STANDING)]:
        for line in sections[section]:
            values = [v for v in cv.values(line) if cv.worth_keeping(v)]
            dates = [v for v in values if v.kind == "date"]
            bad = [v for v in dates if marked(line, v) or cv.find(v, own)]
            if dates and len(bad) == len(values):
                doubtful.append((section, line, _thing(line, values), bad))
            sure += [(_thing(line, values, v), v) for v in dates if v not in bad]
    gone = 0
    for section, line, words, bad in doubtful:
        if any(words - _words(_BARE) and len(words & w) >= SAME_OF_DOUBTFUL * len(words) and len(words & w) >= SAME_OF_SURE * len(w) and not cv.find(v, bad) for w, v in sure):
            sections[section].remove(line)
            gone += 1
    return gone


def _marks_back(sections: dict, old: dict) -> int:
    """"(?)" behind a date of the documents that the summary before had marked, and nothing has confirmed."""
    was = [v for lines in old.values() for ln in lines for v in cv.values(ln) if v.kind == "date" and marked(ln, v)]
    was = [v for v in was if not any(cv.same(v, o) and not marked(ln, o) for lines in old.values() for ln in lines for o in cv.values(ln))]
    back = 0
    for at, line in enumerate(sections.get(DOCUMENTS) or [] if was else []):
        for v in reversed(cv.values(line)):
            if cv.find(v, was) and not marked(line, v) and not pasted_texts.without_label(line):
                line, back = f"{line[:v.end]} {UNSURE}{line[v.end:]}", back + 1
        sections[DOCUMENTS][at] = line
    return back


def _weekdays(sections: dict, told: List[str], today: Optional[date]) -> int:
    from app.services import date_check, summary_tidy, weekday_fix
    changed = 0
    for section in [s for s in sections if s not in (sec.WARNINGS, sec.STANDING)] if today else []:
        for at, line in enumerate(sections[section]):
            wrong = [] if pasted_texts.without_label(line) else date_check.wrong_weekday_words(line, today)
            if not wrong:
                continue
            said = summary_tidy.weekdays(" ".join(line[s:e] for _, _, (s, e) in wrong))
            dates = [v for v in cv.values(line) if v.kind == "date"]
            if any(said & summary_tidy.weekdays(t) and any(cv.find(v, cv.values(t)) for v in dates) for t in told):
                continue       # the user, or the letter, wrote it like that
            sections[section][at] = weekday_fix.fix(line, today, None)
            changed += sections[section][at] != line
    return changed


def mend(sections: dict, old: dict, own: list, told: List[str], today: Optional[date]) -> int:
    """sections (lists of lines) put right. old: the summary before; own: the values only answers gave; told: all the
    user wrote; today: the day of the newest message. The number of changes."""
    return _marks_back(sections, old) + _better_one(sections, own) + _weekdays(sections, told, today)
