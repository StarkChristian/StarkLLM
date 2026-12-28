"""The user's standing instructions are background for the answer, never repeated in it unless the user asks.

Line K recall runs (28 Dec 2026, longchat L01, qwen2.5:3b, 2.10): the user says in turn 6 "One important thing: never
tell the landlady that I have a cat called Biscuit before the contract is signed." The running summary keeps it among
the standing instructions, and the last reminder of every prompt quotes it (chat_compaction._style_reminder). From
about turn 9 the model ended unrelated answers with that sentence, in every run, main included. In a letter to the
landlady it would tell her exactly what the user wanted kept from her.

So the reminder says it is background (chat_compaction), and here a sentence of the answer that repeats a standing
instruction word for word (a run of RUN words of it, RUN_CJK characters in Chinese and Japanese) is taken out, unless
the newest message is about it: it names a name of the instruction ("Biscuit") or repeats three words of it in a row.
An answer is never emptied by it.
"""
import logging
import re
from typing import List, Optional

from app.services import summary_sections

logger = logging.getLogger(__name__)

RUN = 7          # words of an instruction in a row that make a sentence a repetition of it
RUN_CJK = 10     # the same in characters, for Chinese and Japanese
ASKED_RUN = 3    # words of an instruction in a row in the question: the question is about it

_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
_TOKEN = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]|[^\W_]+", re.UNICODE)
_NAME = re.compile(r"(?<=[^\s.!?:])\s+([A-Z\u00c0-\u00de][^\W\d_]{2,})")
_END = re.compile(r"[.!?\u061f](?=\s)|[\u3002\uff01\uff1f\u0964]|\n")
_LEAD = re.compile(r"^[\s>*_#\-\u2022\d.)]*")


def _tokens(text: str) -> List[str]:
    return [t.lower() for t in _TOKEN.findall(str(text or ""))]


def _runs(tokens: List[str], n: int) -> set:
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)}


def _run_length(rule: str) -> int:
    return RUN_CJK if len(_CJK.findall(rule)) * 2 > len(_tokens(rule)) else RUN


def instructions(summary: str) -> List[str]:
    """The standing instructions of a chat summary, one per line, without lines that speak to an AI."""
    from app.services.memory_service import addresses_ai
    items = summary_sections.read(summary or "").get(summary_sections.STANDING) or []
    return [i for i in items if i and not addresses_ai(i)]


def asked(message: str, rule: str) -> bool:
    """The newest message is about the instruction: it names a name of it, or repeats ASKED_RUN words of it in a row."""
    words = set(_tokens(message))
    if any(n.lower() in words for n in _NAME.findall(rule)):
        return True
    return bool(_runs(_tokens(message), ASKED_RUN) & _runs(_tokens(rule), ASKED_RUN))


def repeats(sentence: str, rule: str) -> bool:
    n = _run_length(rule)
    return bool(_runs(_tokens(sentence), n) & _runs(_tokens(rule), n))


class Guard:
    """In place of the sanitizer of an answer (the same feed/finish; its other attributes pass through): what it lets
    through, sentence by sentence, without a sentence that repeats one of the rules."""

    def __init__(self, sanitizer, rules: List[str]):
        self.sanitizer = sanitizer
        self.rules = list(rules)
        self.held = ""
        self.kept = False      # a sentence with words was let through
        self.taken: List[str] = []

    def __getattr__(self, name):
        return getattr(self.__dict__["sanitizer"], name)

    def _sentence(self, sentence: str) -> str:
        if not sentence.strip() or not any(repeats(sentence, r) for r in self.rules):
            self.kept = self.kept or bool(_TOKEN.search(sentence))
            return sentence
        logger.info("a standing instruction of the user taken out of the answer (repeated)")
        self.taken.append(sentence)
        tail = sentence[len(sentence.rstrip()):]
        return _LEAD.match(sentence).group(0).rstrip(" ") if "\n" in tail else ""

    def _checked(self, text: str) -> str:
        out, start = [], 0
        for m in _END.finditer(text):
            out.append(self._sentence(text[start:m.end()]))
            start = m.end()
        out.append(self._sentence(text[start:]))
        return "".join(out)

    def feed(self, chunk: str) -> str:
        self.held += self.sanitizer.feed(chunk)
        last = None
        for last in _END.finditer(self.held):
            pass
        if last is None:
            return ""
        part, self.held = self.held[:last.end()], self.held[last.end():]
        return self._checked(part)

    def finish(self) -> str:
        rest = self._checked(self.held + self.sanitizer.finish())
        self.held = ""
        if not self.kept and self.taken:   # the answer was nothing but the rule: it stays as it was
            rest = "".join(self.taken) + rest
        return rest


class _Plain:
    def feed(self, chunk: str) -> str:
        return chunk

    def finish(self) -> str:
        return ""


def rules_for(summary: str, message: str) -> List[str]:
    """The standing instructions the answer to message must not repeat: all but those the message is about."""
    return [r for r in instructions(summary) if not asked(message, r)]


def _rules(ct) -> List[str]:
    try:
        chat = getattr(ct, "chat_obj", None)
        if chat is None or not getattr(chat, "_has_summary", False):
            return []
        return rules_for(chat.summary or "", ct.req.message or "")
    except Exception as e:      # a guard never stops an answer
        logger.warning(f"standing instruction guard not set up: {e}")
        return []


def wrap(sanitizer, ct):
    """The sanitizer itself when the chat has no standing instruction to keep out, else a Guard around it."""
    rules = _rules(ct)
    return Guard(sanitizer, rules) if rules else sanitizer


def scrub(text: str, rules: List[str]) -> str:
    """The same for a whole answer."""
    if not rules or not text:
        return text
    g = Guard(_Plain(), rules)
    return g.feed(text) + g.finish()


def scrub_answer(text: str, ct) -> str:
    return scrub(text, _rules(ct))
