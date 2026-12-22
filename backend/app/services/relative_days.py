"""The date of "tomorrow" in what the user wrote, for the running summary of a chat (chat_compaction.py).

The messages go into a summary without the day they were written, and the summary is read days later: "the dentist is
tomorrow" then names the wrong day. dated() writes the date behind such a word, worked out from the day of the message and
never by a model: "tomorrow (2026-12-20)". Only for what the user typed: "tomorrow" in a pasted letter counts from the day
of the letter, which nobody knows here. Arabic and Persian escaped (scripts/check-languages.py)."""
import re
from datetime import date, datetime, timedelta, timezone

# the words per day, the longer ones first where one holds the other
_WORDS = {
    2: r"day after tomorrow|\u00fcbermorgen|apr\u00e8s-demain|pasado ma\u00f1ana|dopodomani|\u00f6b\u00fcr g\u00fcn|\u00f6b\u00fcrs\u00fc g\u00fcn",
    -2: r"day before yesterday|vorgestern|avant-hier|anteayer|antier|l'altro ieri|evvelsi g\u00fcn|\u00f6nceki g\u00fcn",
    1: r"tomorrow|demain|domani|yar\u0131n"
       r"|(?<!guten )(?<!jeden )(?<!am )(?<!diesen )(?<!den )(?<!von )(?<!heute )(?<!gestern )morgen(?!s)"
       r"|(?<!la )(?<!esta )(?<!cada )(?<!una )(?<!de )(?<!buena )ma\u00f1ana",
    -1: r"yesterday|gestern|hier|ayer|ieri|d\u00fcn",
    0: r"today|tonight|heute|aujourd'hui|ce soir|hoy|esta noche|oggi|stasera|bug\u00fcn",
}
_OTHER = {
    2: "\u5f8c\u5929|\u540e\u5929|\u660e\u5f8c\u65e5|\u3042\u3055\u3063\u3066|\u0628\u0639\u062f (?:\u0627\u0644)?\u063a\u062f|\u067e\u0633[ \u200c]?\u0641\u0631\u062f\u0627",
    -2: "\u524d\u5929|\u4e00\u6628\u65e5|\u304a\u3068\u3068\u3044|\u0623\u0648\u0644 \u0623\u0645\u0633|\u067e\u0631\u06cc\u0631\u0648\u0632",
    1: "\u660e\u5929|\u660e\u65e5|(?<![\u0600-\u06ff])(?:\u063a\u062f\u064b?\u0627\u064b?|\u0628\u0643\u0631\u0629|\u0641\u0631\u062f\u0627)(?![\u0600-\u06ff])",
    -1: "\u6628\u5929|\u6628\u65e5|(?<![\u0600-\u06ff])(?:\u0623\u0645\u0633|\u062f\u06cc\u0631\u0648\u0632)(?![\u0600-\u06ff])",
    0: "\u4eca\u5929|\u4eca\u65e5|(?<![\u0600-\u06ff])(?:\u0627\u0645\u0631\u0648\u0632|\u0627\u0645\u0634\u0628)(?![\u0600-\u06ff])"
       "|(?<!\u0641\u064a )(?<![\u0600-\u06ff])\u0627\u0644\u064a\u0648\u0645(?= |[.,!\u060c]|$)",
}
_ORDER = (2, -2, 1, -1, 0)
_DAY = re.compile("|".join(rf"(?P<d{i}>\b(?:{_WORDS[n]})\b|{_OTHER[n]})" for i, n in enumerate(_ORDER)), re.IGNORECASE)
# French "hier" is German "here", in a text that looks German
_GERMAN = re.compile(r"\b(?:ich|der|die|das|ist|und|nicht|mein\w*|wir|sie|ein\w*|bitte)\b", re.IGNORECASE)
_NOTE = re.compile(r" ?\((\d{4}-\d{2}-\d{2})\)")


def local_day(created_at) -> date:
    """The day of a message on this computer; the database keeps UTC without a zone."""
    if not isinstance(created_at, datetime):
        return None
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    return created_at.astimezone().date()


def find(text: str) -> list:
    """[(days from the day it is said, start, end, the date written behind it or None)]"""
    german = bool(_GERMAN.search(text or ""))
    out = []
    for m in _DAY.finditer(text or ""):
        if german and m.group(0).lower() == "hier":
            continue
        note = _NOTE.match(text, m.end())
        out.append((_ORDER[int(m.lastgroup[1:])], m.start(), m.end(), note.group(1) if note else None))
    return out


def dated(text: str, day: date) -> str:
    """The typed part of a message (its first line; a pasted text stands below it) with the date behind every "tomorrow".
    A sentence that names a date itself stays as it is ("today, 8 March 2027")."""
    if not day or not text:
        return text
    from app.services import chat_values
    first, line_end, rest = text.partition("\n")
    out, done = "", 0
    for m in re.finditer(r"[^.!?\u061f\u3002\uff01\uff1f]+(?:[.!?\u061f\u3002\uff01\uff1f]+|$)(?=\s|$|[\u3000-\u9fff])|\S+\s*", first):
        sentence, places = m.group(0), find(m.group(0))
        if places and not any(v.kind == "date" for v in chat_values.values(sentence)):
            for n, _, end, note in reversed(places):
                if not note:
                    sentence = f"{sentence[:end]} ({(day + timedelta(days=n)).isoformat()}){sentence[end:]}"
        out += first[done:m.start()] + sentence
        done = m.end()
    return out + first[done:] + line_end + rest


def only_today(text: str, start: int) -> bool:
    """The date at `start` is the note behind a "today": the day of the message, nothing the user gave."""
    return any(n == 0 and note and end <= start <= end + 3 for n, _, end, note in find(text))


def fill_in(line: str, said: list) -> str:
    """A line of the summary whose "tomorrow" lost its date, with the date of the sentences it was made from (said: the
    texts about the same thing). Unchanged when they disagree or say nothing."""
    for n, _, end, note in reversed(find(line)):
        if note:
            continue
        dates = {d for text in said for k, _, _, d in find(text) if k == n and d}
        if len(dates) == 1:
            line = f"{line[:end]} ({dates.pop()}){line[end:]}"
    return line
