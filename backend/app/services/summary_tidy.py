"""Lines of a chat summary that are not what they stand for, put right by rules (summary_check.checked), and the wish for
another language that is over (chat_compaction.for_prompt).

Read in the runs with long chats of 19 December 2026 (2.8.3: qwen3.8:27b on the MSI, qwen3:14b on Topol):
- "Answer in English from now on" stayed a standing instruction after the user had gone back to German, so German
  questions were answered in English. A wish for a language ends when the user takes it back, or when it was written in
  that language and the user writes in another one since. Somebody who writes German and asks for English answers keeps
  them until taking it back.
- "Hallo, ich bin Jule, 34" and a length only an answer had named stood among the standing instructions;
- the user's plain questions stood as goals, and open questions were carried on after the talk had moved on;
- a weekday nobody had named stood in a decision;
- "never mention the current company", where the user had said: never mention my current salary.

Rules only, no model call; the ten languages of the app. A line is left out only when the messages themselves say so."""
import re
from typing import List, Optional

from app.services import chat_values as cv
from app.services import summary_sections as sec
from app.services.language_detect import language_of
from app.services.language_wish import _NAMES, asked_languages

GOALS, DECISIONS, OPEN = "GOALS", "DECISIONS AND AGREEMENTS", "OPEN QUESTIONS"
TOUCHED = 2               # words an open question and a new message must share to still be talked about

_QUOTES = "\"'\u201c\u201d\u201e\u00ab\u00bb\u2018\u2019\u300c\u300d "
_ASKS = re.compile(r"[?\uff1f\u061f]")


def _name_rules() -> dict:
    """{language: a rule that finds its name in any of the app's languages}"""
    out = {}
    for language, names in _NAMES.items():
        every = list(dict.fromkeys(n for group in names for n in group.split("|")))
        latin, other = [n for n in every if max(n) <= "\u024f"], [n for n in every if max(n) > "\u024f"]
        out[language] = re.compile(rf"\b(?:{'|'.join(latin)})(?:e[rnms]?)?\b|{'|'.join(other)}", re.I)
    return out


_NAMED = _name_rules()
# a line about how to answer: with a language's name it is a wish for that language
_ANSWERING = re.compile(r"\b(?:answer|respon|repl|antwort|r\u00e9pon|r\u00e9ponse|respuesta|contest|rispost|rispond|yan\u0131t|cevap)\w*"
                        "|\u067e\u0627\u0633\u062e|\u062c\u0648\u0627\u0628|\u0623\u062c\u0628|\u0627\u062c\u0628|\u0627\u0644\u0631\u062f|\u0627\u0644\u0625\u062c\u0627\u0628|回答|回复|答复|答え|返事|返信", re.I)
_BACK = re.compile(r"\b(?:back|again|return|wieder|zur\u00fcck|reven\w+|retour\w*|repass\w+|nouveau|volv\w+|vuelv\w+|nuevo|regres\w+|torn\w+|nuovo|"
                   r"yine|yeniden|tekrar|d\u00f6n\w*)\b|\u0644\u0646\u0639\u062f|\u0646\u0639\u0648\u062f|\u0639\u062f \u0625\u0644\u0649|\u0627\u0644\u0639\u0648\u062f\u0629|\u0645\u062c\u062f\u062f|\u062f\u0648\u0628\u0627\u0631\u0647|\u0628\u0631\u06af\u0631\u062f|换回|回到|改回|转回|戻", re.I)
# "answer in German", or "from now on ... in German": no letter in German, no answer to somebody else
_FROM_NOW = re.compile(r"\b(?:from now on|from here on|ab jetzt|ab sofort|k\u00fcnftig|in zukunft|d\u00e9sormais|dor\u00e9navant|\u00e0 partir de maintenant|"
                       r"a partir de ahora|de ahora en adelante|d'ora in poi|da ora in poi|da adesso|bundan sonra|art\u0131k)\b"
                       r"|^\W*(?:(?:please|bitte|s'il te pla\u00eet|por favor|per favore|l\u00fctfen)\W+)?(?:answer|reply|respond|antworte|antworten sie|r\u00e9ponds|r\u00e9pondez|"
                       r"responde|contesta|rispondi|risponda)\b(?! (?:to|auf (?:die|den|das)|\u00e0|a) )"
                       "|\u0627\u0632 \u0627\u06cc\u0646 \u0628\u0647 \u0628\u0639\u062f|\u0627\u0632 \u062d\u0627\u0644\u0627|\u0645\u0646 \u0627\u0644\u0622\u0646|从现在|以后|これから|今後", re.I)
_GREETING = re.compile(r"^(?:hello|hi|hey|good (?:morning|day|evening|afternoon)|hallo|guten (?:tag|morgen|abend)|servus|bonjour|bonsoir|salut|"
                       r"hola|buenos d\u00edas|buenas (?:tardes|noches)|ciao|salve|buongiorno|buonasera|merhaba|selam|iyi (?:g\u00fcnler|ak\u015famlar))\b"
                       "|^(?:\u0633\u0644\u0627\u0645|\u062f\u0631\u0648\u062f|\u0645\u0631\u062d\u0628|\u0627\u0644\u0633\u0644\u0627\u0645 \u0639\u0644\u064a\u0643\u0645|\u0623\u0647\u0644\u0627|\u0627\u0647\u0644\u0627|你好|您好|こんにちは|こんばんは|はじめまして|初めまして)", re.I)
_REQUEST = re.compile(r"\b(?:please|bitte|pl[ae]\u00eet|stp|por favor|per favore|per piacere|l\u00fctfen|answer|antwort|r\u00e9pon|respon|rispond|yan\u0131tla|cevap)\w*"
                      "|\u0644\u0637\u0641\u0627|\u0645\u0646 \u0641\u0636\u0644|\u067e\u0627\u0633\u062e|\u062c\u0648\u0627\u0628|\u0623\u062c\u0628|请|ください|お願い", re.I)


def languages_in(text: str) -> List[str]:
    return [name for name, rule in _NAMED.items() if rule.search(text or "")]


def wished(line: str, instruction: bool) -> Optional[str]:
    """The one language a line of the summary asks answers in. instruction: it stands among the standing instructions,
    where naming a language is enough."""
    named = languages_in(line)
    if len(named) != 1:
        return None
    return named[0] if instruction or named == asked_languages(line) or _ANSWERING.search(line) else None


def _takes_back(text: str, language: str) -> bool:
    """The message asks for answers in another language than `language`: back to it, or from now on."""
    others = [n for n in languages_in(text) if n != language]
    return len(others) == 1 and not _ASKS.search(text) and len(text) < 200 and bool(_BACK.search(text) or _FROM_NOW.search(text))


def _asked_at(language: str, said: List[str]) -> Optional[int]:
    """Where the user last asked for answers in this language."""
    return max((i for i, t in enumerate(said) if language in languages_in(t) and (language in asked_languages(t) or _ANSWERING.search(t))), default=None)


def is_over(language: str, line: str, said: List[str], clear: int = 1) -> bool:
    """The wish for answers in `language` does not hold any more. said: what the user wrote, the oldest first; clear: so
    many of the newest messages must be in another language."""
    asked = _asked_at(language, said)
    since = said if asked is None else said[asked + 1:]
    if asked is not None and any(_takes_back(t, language) for t in since):
        return True
    if language_of(line if asked is None else said[asked]) != language:
        return False      # asked for in another language than the wished one: it holds although the user writes that one
    newest = [x for x in (language_of(t) for t in since[-6:]) if x][-clear:]
    return len(newest) == clear and all(x != language for x in newest)


def _over(section: str, line: str, said: List[str], clear: int) -> bool:
    if section not in (sec.STANDING, GOALS, DECISIONS):
        return False
    language = wished(line, section != DECISIONS)
    if section == GOALS and language and _asked_at(language, said) is None:
        return False      # "learn Italian" is a goal; "practise English" beside the wish for English answers goes with it
    return bool(language) and is_over(language, line, said, clear)


def names_a_wish(summary: str) -> bool:
    """A line of the summary asks for a language: only then the messages of the chat are read for it."""
    return any(wished(ln, name != DECISIONS) for name, lines in sec.read(summary).items()
               if name in (sec.STANDING, GOALS, DECISIONS) for ln in lines)


def for_now(summary: str, said: List[str]) -> str:
    """The summary for the prompt of this turn, without a wish for a language that is over; else unchanged."""
    sections = sec.read(summary)
    kept = {name: [ln for ln in lines if not _over(name, ln, said, 1)] for name, lines in sections.items()}
    return summary if kept == sections else sec.write(kept)


# ------------------------------------------------------------------------------------------------ the new summary

def _weekday_rules() -> list:
    """(a rule for the names of a weekday in the ten languages, its number); longer names first."""
    from app.services import weekday_calendar as wc
    names = {}
    for days in [wc.WEEKDAYS, wc._persian_weekdays(), *(v.split() for v in wc.LOCAL_WEEKDAYS.values())]:
        for i, day in enumerate(days):
            names[day.lower().replace("\u200c", " ")] = i
    for i, day in enumerate("一二三四五六日"):
        names[f"周{day}"] = names[f"星期{day}"] = i
    names["星期天"] = names["周天"] = 6
    return sorted(names.items(), key=lambda x: -len(x[0]))


_DAYS: list = []


def weekdays(text: str, whole: bool = False) -> set:
    """The weekdays a text names, 0 = Monday; whole: as words of their own ("pazarlama" is no Sunday)."""
    if not _DAYS:
        _DAYS.extend(_weekday_rules())
    text, out = (text or "").lower().replace("\u200c", " "), set()
    for name, i in _DAYS:
        if name in text:
            if not whole or re.search(rf"(?<!\w){re.escape(name)}\w{{0,3}}(?!\w)" if max(name) < "\u3000" else re.escape(name), text):
                out.add(i)
            text = text.replace(name, " ")     # the Persian Saturday stands inside every other day
    return out


def weekday_words(text: str) -> List[str]:
    """The names of weekdays that stand in the text, as they are in the rules."""
    return [name for name, _ in _DAYS if name in (text or "").lower().replace("\u200c", " ")] if weekdays(text) else []


def _numbers(text: str) -> set:
    return {v.key for v in cv.values(text) if v.kind not in ("date", "time")}


def _doubt_day(line: str, named: set) -> str:
    """"(?)" behind every weekday nobody named. The line stays: it may hold a date or a name that is right."""
    for name, i in _DAYS:
        if i in named:
            continue
        here = re.escape(name).replace("\\ ", "[ \u200c]?")
        m = re.search(rf"(?<!\w){here}\w{{0,3}}(?!\w)(?! ?\(\?\))" if max(name) < "\u3000" else rf"{here}(?! ?\(\?\))", line, re.I)
        if m and not weekdays(m.group(0), whole=True) & named:
            line = f"{line[:m.end()]} (?){line[m.end():]}"
    return line


def _never_in_his_words(line: str, told: List[str], rest: str = "") -> str:
    """A "never ..." of the summary that says more or something else than the user did, in the user's own words. A line
    with a value that stands nowhere in the rest of the summary stays as it is: the value would be gone."""
    from app.services import summary_check as sc
    if not sc._NEVER.search(line) or any(v.strong and not cv.find(v, cv.values(rest)) for v in cv.values(line)):
        return line
    def about(text):        # without the "never" itself: every such wish has it
        return sc._words(sc._NEVER.sub(" ", text))
    words, best = about(line), (0, line)
    for text in told:
        if len(text) > sc.MAX_WISH_MESSAGE or "\n" in text.strip():
            continue
        pieces = sc._pieces(text)
        for i, piece in enumerate(pieces):
            if sc._NEVER.search(piece) and sc._ORDER.search(piece) and not _ASKS.search(piece):
                # "She hates talk about her divorce. Never mention it, not even as a joke.": the sentence before says what
                if i and words & about(pieces[i - 1]) - about(piece):
                    piece = f"{pieces[i - 1]} {piece}"
                best = max(best, (len(words & about(piece)), piece), key=lambda x: x[0])
    shared, piece = best
    return piece if shared >= 2 and shared < 0.6 * len(words) else line


_NO_SOURCE = re.compile(r"\s*[(\uff08][^()\uff08\uff09]*\(\?\)[^()\uff08\uff09]*[)\uff09]")


def _standing(sections: dict, told: List[str]) -> None:
    from app.services import summary_check as sc
    out, facts = [], sections.setdefault(sec.FACTS, [])
    said = {n for t in told for n in _numbers(t)}
    for line in sections.get(sec.STANDING) or []:
        bare = line.strip(_QUOTES)
        if _GREETING.search(bare) and not _REQUEST.search(bare):
            if not any(bare in f for f in facts):
                facts.append(bare)
            continue
        numbers = _numbers(line)
        if told and numbers and not numbers & said:
            # only an answer named this number: no rule of the user, but the words beside it may be ("under five minutes")
            sections.setdefault(DECISIONS, []).append(line if "(?)" in line else f"{line} (?)")
            continue
        if "(?)" in line:          # "(approx. (?) words)": a number nobody wrote, beside the user's own wish
            line = _NO_SOURCE.sub("", line).strip()
            others = [sc._words(o) for o in sections[sec.STANDING] if "(?)" not in o]
            if "(?)" in line and any(len(sc._words(line) & o) >= 2 for o in others):
                continue
        line = _never_in_his_words(line, told, "\n".join(ln for n, lines in sections.items() if n != sec.STANDING for ln in lines))
        if line not in out:
            out.append(line)
    sections[sec.STANDING] = out


def tidy(sections: dict, old: dict, said_in: list, told: List[str]) -> None:
    """Called at the end of the check. said_in: the messages folded now (summary_check.turns); told: everything the user
    wrote in this chat, the oldest first."""
    from app.services import summary_check as sc
    told = [t or "" for t in told] or [t.text for t in said_in if t.user]
    _standing(sections, told)
    for name in (sec.STANDING, GOALS, DECISIONS):
        sections[name] = [ln for ln in sections.get(name) or [] if not _over(name, ln, told, 2)]
    sections[GOALS] = [ln for ln in sections[GOALS] if not _ASKS.search(ln)]
    new = [sc._words(t.text) for t in said_in if t.user]
    before = [sc._words(ln) for ln in old.get(OPEN) or []]

    def moved_on(line):
        words = sc._words(line)
        carried = any(len(words & b) >= 0.7 * max(1, len(words)) for b in before)
        return carried and not any(len(words & n) >= min(TOUCHED, len(words)) for n in new)
    sections[OPEN] = [ln for ln in sections.get(OPEN) or [] if "(?)" in ln or not moved_on(ln)]     # a doubtful figure is no question
    named = set().union(*(weekdays(t) for t in told), *(weekdays(t.text) for t in said_in), *(weekdays(ln) for lines in old.values() for ln in lines))
    sections[DECISIONS] = [ln if weekdays(ln, whole=True) <= named else _doubt_day(ln, named) for ln in sections[DECISIONS]]
