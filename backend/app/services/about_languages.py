"""The languages of the app: "Which languages do you speak?", "Persian too?", and an answer that denies one of them.

A local model knows only what it learned about itself: it lists six European languages and says "No, I do not speak
Persian", although it answers in Persian when somebody writes in it. Two steps:

1. A question about the languages is a question about the app (about_question.py, kind "languages"): the ready texts
   answer it. They promise no quality: that depends on the model (note() is the place for what tests find out).
2. denied() finds a sentence in which the assistant says that it cannot speak or write one of the fifteen languages of
   the app. In a question about the app the check takes it out; in another turn Guard puts the ready text in its place,
   when the user named the language. Other languages, other people and quoted sentences are left alone.

Names, patterns and texts: about_data/<code>.json ("languages", "texts"); those other than en and de are drafts.
"""
import re
from functools import lru_cache
from typing import Iterable, List, Optional, Set, Tuple

from app.services.about_facts import DATA, Model, text
from app.services.about_text import QUOTED, SENTENCE, fold, letters

CODES = ("en", "zh", "hi", "es", "ar", "fr", "pt", "ru", "id", "de", "ja", "tr", "fa", "it", "uk")  # the order of README.md
CJK = ("zh", "ja")
OTHER = "other"     # a language the app has no menus in
LOOKED_AT = 3       # sentences at the start of an answer in which Guard looks for a denial


def note(model: Model, language: str, code: str) -> str:
    """What is known about this model in this language, as a sentence in the language `code`, or "". Nothing is measured
    yet: the place for "this model writes Persian poorly"."""
    return ""


def any_language(code: str) -> str:
    """The pattern of one language name, as the language `code` writes it."""
    data = DATA[code]["languages"]
    return letters("(?:" + "|".join([n["find"] for n in data["names"].values()] + [data["others"]]) + ")")


@lru_cache(maxsize=None)
def _finders(code: str) -> List[Tuple[str, "re.Pattern"]]:
    data = DATA[code]["languages"]
    edge = ("", "") if code in CJK else (r"(?<!\w)", r"(?!\w)")
    rows = [(c, n["find"]) for c, n in data["names"].items()] + [(OTHER, data["others"])]
    return [(c, re.compile(f"{edge[0]}(?:{letters(find)}){edge[1]}")) for c, find in rows]


def named(folded: str, code: str) -> Tuple[str, ...]:
    """The languages a text names: the codes of the fifteen, OTHER for any other."""
    return tuple(c for c, find in _finders(code) if find.search(folded))


def ready(code: str, model: Model, asked: Iterable[str] = (), yes: bool = False) -> str:
    """The right answer: the list, or yes to the languages asked for with the offer to go on in them. yes: never the
    list, also when the language asked for is the one of the answer."""
    names = {c: n["name"] for c, n in DATA[code]["languages"]["names"].items()}
    comma = "\u3001" if code in CJK else "\u060c " if code in ("ar", "fa") else ", "
    every, parts = comma.join(names[c] for c in CODES), []
    wanted = [c for c in asked if c in names]
    new = [c for c in wanted if c != code]
    if new or (yes and wanted):
        shown = comma.join(names[c] for c in wanted)
        parts = [text("language_one", code, lang=shown, model=model.name), *(note(model, c, code) for c in wanted),
                 text("language_go_on", code, lang=comma.join(names[c] for c in new)) if new else ""]
    elif OTHER not in asked:
        parts = [text("languages", code, langs=every, model=model.name)]
    if OTHER in asked:
        parts.append(text("language_other", code, langs=every, model=model.name))
    return ("" if code in CJK else " ").join(p for p in parts if p)


@lru_cache(maxsize=None)
def _denials(code: str) -> Tuple["re.Pattern", "re.Pattern"]:
    data, gap = DATA[code]["languages"], "" if code in CJK else " "
    lead, stop = letters(data["lead"]), letters(data["stop"])
    deny = letters("|".join(data["deny"])).replace("<lang>", f"(?P<lang>{any_language(code)})")
    for i in range(deny.count("(?P<lang>")):
        deny = deny.replace("(?P<lang>", f"(?P<l{i}>", 1)
    only = letters(data["only"]).replace("<lang>", any_language(code))
    return (re.compile(f"(?:{lead}{gap})*(?:{deny})(?:{gap}(?:{stop})(?:{gap}.*)?)?"),
            re.compile(f"(?:{lead}{gap})*(?:{only})"))


def denied(sentence: str, wanted: Optional[Set[str]] = None) -> bool:
    """The sentence says that the assistant cannot use one of the fifteen languages (of `wanted`, when given). "I only
    speak English" counts in a question about the app, where `wanted` is not given."""
    if len(sentence) > 600:
        return False
    plain = fold(QUOTED.sub(" \u25a1 ", sentence)).rstrip(" .!?\u061f\u3002\uff01\u0964")
    for code in DATA:
        said = plain.replace(" ", "") if code in CJK else plain
        deny, only = _denials(code)
        m = deny.fullmatch(said)
        if m:
            found = {c for name in m.groupdict().values() if name for c in named(name, code)} - {OTHER}
            if found if wanted is None else found & wanted:
                return True
        if wanted is None and only.fullmatch(said):
            return True
    return False


class Guard:
    """Around the answer stream of a turn in which the user names a language or writes in another one than the menus:
    the first sentences are held until each is complete, and a denial is replaced."""

    def __init__(self, inner, code: str, model: Model, wanted: Set[str]):
        self.inner, self.code, self.model, self.wanted = inner, code, model, wanted
        self.held, self.seen = "", 0

    def __getattr__(self, name):  # copied, ... of the sanitizer
        return getattr(self.inner, name)

    def _sentence(self, sentence: str) -> str:
        self.seen += 1
        if not denied(sentence, self.wanted):
            return sentence
        end = sentence[len(sentence.rstrip()):]
        return ready(self.code, self.model, [c for c in CODES if c in self.wanted], yes=True) + end

    def _whole_sentences(self) -> str:
        out = ""
        while self.seen < LOOKED_AT:
            m = SENTENCE.search(self.held)
            # the pause behind the last sentence may still grow
            if not m or (m.end() == len(self.held) and self.code not in CJK):
                return out
            if self.held[:m.start()].strip():
                out += self._sentence(self.held[:m.end()])
            else:
                out += self.held[:m.end()]
            self.held = self.held[m.end():]
        out, self.held = out + self.held, ""
        return out

    def feed(self, chunk: str) -> str:
        self.held += self.inner.feed(chunk)
        return self._whole_sentences()

    def finish(self) -> str:
        self.held += self.inner.finish()
        out = self._whole_sentences()
        rest, self.held = self.held, ""
        return out + (self._sentence(rest) if rest.strip() and self.seen < LOOKED_AT else rest)


def wanted(message: str, code: str, menus: str) -> Set[str]:
    """The languages whose denial would be wrong in this turn: those the message names, and its own when the menus are in
    another one. None when the message itself denies a language: "Write to my neighbour that I speak no Turkish"."""
    if not message or len(message) > 1000:
        return set()
    out: Set[str] = set()
    for c in ((code,) if code in DATA else CODES):  # a short message whose language is not known: each of them
        folded = fold(message).replace(" ", "") if c in CJK else fold(message)
        found = set(named(folded, c)) - {OTHER}
        if found and re.search(letters(DATA[c]["languages"]["no"]), folded):
            return set()
        out |= found
    return out | ({code} if code in DATA and menus in DATA and menus != code else set())


class Whole:
    """The text of a complete answer, as a stream of one piece (the chat's answer without streaming)."""

    def feed(self, chunk: str) -> str:
        return chunk

    def finish(self) -> str:
        return ""


def fix(answer: str, code: str, model: Model, languages: Set[str]) -> str:
    guard = Guard(Whole(), code, model, languages)
    return guard.feed(answer) + guard.finish()
