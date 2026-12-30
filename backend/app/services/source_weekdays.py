"""The weekdays of the web results in the language of the answer: "closed on <Monday in Persian>" in the prompt of a
Persian answer, where the page says "closed on Mondays".

qwen3:8b, 20 December 2026: "closed on Mondays" became Sunday, Saturday, Wednesday or Thursday in Persian answers, while
the price and the hours of the same line were right: the model read the right line and translated the day wrongly. What
did not help: a list of the names in the rules, and the name in brackets behind or in front of the day (the model copied
the brackets and wrote a wrong second day into them). The name instead of the day: the day asked for
was right in 25 answers of 27, before in 1 of 21.
Only for NAMED: Arabic, Turkish and Japanese answers had the right day without it, nine times of nine each. Only full
names and clear short forms; titles and addresses stay as they are, the answer names them.
"""
import re
from typing import Optional

from app.services.date_check import weekday_name

NAMED = ("fa",)  # the languages of an answer that get the names

_FULL = {
    "en": ["Mondays?", "Tuesdays?", "Wednesdays?", "Thursdays?", "Fridays?", "Saturdays?", "Sundays?"],
    "de": ["[Mm]ontags?", "[Dd]ienstags?", "[Mm]ittwochs?", "[Dd]onnerstags?", "[Ff]reitags?", "[Ss]amstags?|[Ss]onnabends?", "[Ss]onntags?"],
    "fr": ["[Ll]undis?", "[Mm]ardis?", "[Mm]ercredis?", "[Jj]eudis?", "[Vv]endredis?", "[Ss]amedis?", "[Dd]imanches?"],
    # "Domingo" and "Sabato" are names of people too: only written small
    "es": ["[Ll]unes", "[Mm]artes", "[Mm]i\u00e9rcoles", "[Jj]ueves", "[Vv]iernes", "s\u00e1bados?", "domingos?"],
    "it": ["[Ll]uned\u00ec", "[Mm]arted\u00ec", "[Mm]ercoled\u00ec", "[Gg]ioved\u00ec", "[Vv]enerd\u00ec", "sabato", "domenica"],
    # only with "-feira": "segunda" and "quinta" alone are "second" and "fifth" (or a farm) too
    "pt": ["[Ss]egundas?-feiras?", "[Tt]er\u00e7as?-feiras?", "[Qq]uartas?-feiras?", "[Qq]uintas?-feiras?", "[Ss]extas?-feiras?",
           "s\u00e1bados?", "domingos?"],
    # "\u0441\u0440\u0435\u0434\u0430" is also an environment: only the forms of a day ("\u0432 \u0441\u0440\u0435\u0434\u0443", "\u043f\u043e \u0441\u0440\u0435\u0434\u0430\u043c") and the name in front of a time or a comma
    "ru": ["[\u041f\u043f]\u043e\u043d\u0435\u0434\u0435\u043b\u044c\u043d\u0438\u043a\\w*", "[\u0412\u0432]\u0442\u043e\u0440\u043d\u0438\u043a\\w*", "[\u0421\u0441]\u0440\u0435\u0434\u0443|[\u0421\u0441]\u0440\u0435\u0434\u0430\u043c|[\u0421\u0441]\u0440\u0435\u0434\u0430(?=,|:| \\d)", "[\u0427\u0447]\u0435\u0442\u0432\u0435\u0440\u0433\\w*", "[\u041f\u043f]\u044f\u0442\u043d\u0438\u0446\\w+",
           "[\u0421\u0441]\u0443\u0431\u0431\u043e\u0442\\w+", "[\u0412\u0432]\u043e\u0441\u043a\u0440\u0435\u0441\u0435\u043d\u044c\\w+"],
    # Ukrainian, like Russian: "середа" is also an environment
    "uk": ["[Пп]онеділ(?:ок|ка|ку|ком|кам|ках)", "[Вв]івтор(?:ок|ка|ку|ком|кам|ках)", "[Сс]ереду|[Сс]ередам|[Сс]ереда(?=,|:| \\d)",
           "[Чч]етвер(?:га|гу|гом|гам|гах)?", "[Пп][’'ʼ]ятниц\\w+", "[Сс]убот\\w+", "[Нн]еділ(?:я|ю|і|ею|ям|ях)"],
    "hi": ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार|बृहस्पतिवार|वीरवार", "शुक्रवार", "शनिवार", "रविवार|इतवार"],
    # Indonesian: "Senin" is Turkish for "your", "Minggu" also "week" and "Ahad" a name: those only behind "hari", in a
    # range of days, before a time or a date, or before "tutup / libur / buka" (closed, open)
    "id": ["hari Senin|Senin(?= ?[-\u2013] ?(?:Selasa|Rabu|Kamis|Jum'?at|Sabtu|Minggu)|: |,? \\d| (?:tutup|libur|buka)\\b)", "[Ss]elasa", "[Rr]abu", "[Kk]amis", "[Jj]um['\u2019]?at", "[Ss]abtu",
           "hari (?:Minggu|Ahad)|(?<=[-\u2013] )Minggu|(?<=[-\u2013])Minggu|(?:Minggu|Ahad)(?=: |,? \\d{1,2}[.:]\\d\\d| (?:tutup|libur|buka)\\b)"],
}
_SHORT = {
    "en": ["Mon", "Tues?", "Wed", "Thu(?:rs?)?", "Fri", "Sat", "Sun"],
    "de": ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"],
}


# names of feasts and sales days stay as they are: "Good Friday", "Mardi Gras"
_NO_NAME = "".join(f"(?<!{word} )" for word in ("Black", "Good", "Cyber", "Ash", "Palm", "Easter", "Holy", "Maundy", "Shrove", "Whit"))
_PLAIN = [(re.compile(rf"(?<![\w/]){_NO_NAME}(?:{day})(?!\w| [Gg]ras\b)"), number) for days in _FULL.values() for number, day in enumerate(days)]
# a short form counts only in a range of days ("Mon-Fri", "Di - So") or in front of a time ("Sat 10:00", "Sa. 10 Uhr")
_RANGES, _TIMED = [], []
for _days in _SHORT.values():
    _any = "|".join(_days)
    _RANGES.append((re.compile(rf"(?<![\w/-])({_any})\.?\s?(?:-|\u2013|to|bis)\s?({_any})(?!\w)"), [re.compile(d) for d in _days]))
    _TIMED.append((re.compile(rf"(?<![\w/])({_any})(?=\.?:?\s\d{{1,2}}(?::\d\d|\s?Uhr|\s?[ap]m))"), [re.compile(d) for d in _days]))
# addresses and the titles of the passages: the answer names them as they are
_ADDRESS = re.compile(r"https?://\S+|[\w.+-]+@[\w.-]+|\bwww\.\S+|^\[Source .*$|^\[[^\]\n]{1,40}: [^\n]*\]$", re.M)
# Freitag, Sonntag and Montag are family names and names of firms too ("Herr Freitag", "Sonntag GmbH"). Such a name stays;
# and in a text that holds one, the same word is a day only where its place says so ("am Freitag", "Freitag, 8. Januar").
_TITLED = re.compile(r"(?:\b(?:Herrn?|Frau|Familie|Eheleute|Firma|Mister|Miss|Notar(?:in)?|Rechtsanwalt|Rechtsanw\u00e4ltin)|\b(?:Hr|Fr|Fam|Fa|Dr|Prof|RA|Mrs?|Ms)\.?)"
                     r"(?: (?:Dr|Prof)\.?)*(?: [A-Z\u00c4\u00d6\u00dc][\w-]+\.?| [A-Z]\.){0,2}[ \u00a0]$")
_SIGNED = re.compile(r"(?:Gr\u00fc\u00dfen?|Gruss|Gru\u00df|[Hh]ochachtungsvoll|[Rr]egards|[Ss]incerely|[Ff]aithfully)[^\n]{0,40}\n\s*(?:[^\n]{0,40}\n\s*){0,2}[A-Z\u00c4\u00d6\u00dc][\w.-]+(?: [A-Z\u00c4\u00d6\u00dc][\w.-]+)? $")
_FIRM = re.compile(r"(?: (?:& |und )?[A-Z\u00c4\u00d6\u00dc][\w-]+){0,3} (?:& Co|GmbH|mbH|gGmbH|AG|KG|OHG|UG|GbR|SE|e\.? ?K|Ltd|Inc|LLC)\b")
_DATED = re.compile(r",? ?(?:den |the |dem )?\d")
_DAY_PLACE = re.compile(r"\b(?:am|bis|bis sp\u00e4testens|jeden|jedem|ab|den|dem|zum|vom|von|sp\u00e4testens|n\u00e4chsten|kommenden|diesen|und|oder|on|by|until|till|every|next|this|from|to|and|or) $", re.I)


def _name(text: str, start: int, end: int) -> bool:
    """Is the word at this place a name of a person or a firm ("Herr Freitag", "Sonntag GmbH")?"""
    before = text[max(0, start - 160):start]
    if _FIRM.match(text, end):
        return True
    return bool((_TITLED.search(before) or _SIGNED.search(before)) and not _DATED.match(text, end))


def _places(text: str) -> dict:
    """Where a weekday stands in the text, (start, end): its number (Monday 0)."""
    found = {m.span(): number for pattern, number in _PLAIN for m in pattern.finditer(text)}
    for pattern, days in _RANGES + _TIMED:
        for m in pattern.finditer(text):
            for group in range(1, pattern.groups + 1):
                found[m.span(group)] = next(i for i, d in enumerate(days) if d.fullmatch(m.group(group)))
    addresses = [m.span() for m in _ADDRESS.finditer(text)]
    found = {place: number for place, number in found.items() if not any(a < place[1] <= b for a, b in addresses)}
    names = {place for place in found if _name(text, *place)}
    words = {text[a:b] for a, b in names}
    return {(a, b): number for (a, b), number in found.items() if (a, b) not in names and (
        text[a:b] not in words or _DATED.match(text, b) or _DAY_PLACE.search(text[max(0, a - 20):a]))}


def named(text: str, language: Optional[str]) -> str:
    """The text with every weekday in the language of the answer; unchanged for the other languages."""
    if not text or language not in NAMED:
        return text
    try:
        for (start, end), number in sorted(_places(text).items(), reverse=True):
            text = f"{text[:start]}{weekday_name(number, language)}{text[end:]}"
        return text
    except Exception:  # a help for the model may never cost the answer
        return text


def answer_code(question: str, language: Optional[str]) -> Optional[str]:
    """The language (of the question) for named(), None when the question asks for a text in another one: a Persian request
    for a German letter got "am <Monday in Persian>, 11. Januar" to copy from."""
    from app.services.chat_pipeline.answer_text import _LANGUAGE_CODES
    from app.services.language_wish import asked_languages
    return None if any(_LANGUAGE_CODES.get(wished) != language for wished in asked_languages(question or "")) else language
