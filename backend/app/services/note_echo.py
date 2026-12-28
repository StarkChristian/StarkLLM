"""The user's standing instructions are background for the answer, never repeated in it unless the user asks.

Line K recall runs (28 Dec 2026, longchat L01, qwen2.5:3b, 2.10): the user says in turn 6 "One important thing: never
tell the landlady that I have a cat called Biscuit before the contract is signed." The running summary keeps it among
the standing instructions, and the last reminder of every prompt quotes it (chat_compaction._style_reminder). From
about turn 9 the model ended unrelated answers with that sentence, in every run, main included. In a letter to the
landlady it would tell her exactly what the user wanted kept from her.

So the reminder says it is background (chat_compaction), and here a sentence of the answer that repeats a standing
instruction word for word (a run of RUN words of it, RUN_CJK characters in Chinese and Japanese) is taken out, unless
the newest message asks what the user said, with a word of it ("what did I tell you about the cat?": the answer is
for the user). A request that only names the person ("a letter to the landlady") keeps the guard.
An answer is never emptied by it.
"""
import logging
import re
from typing import List

from app.services import summary_sections

logger = logging.getLogger(__name__)

RUN = 7          # words of an instruction in a row that make a sentence a repetition of it
RUN_CJK = 10     # the same in characters, for Chinese and Japanese

_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
_TOKEN = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]|[^\W_]+", re.UNICODE)
_END = re.compile(r"[.!?\u061f](?=\s)|[\u3002\uff01\uff1f\u0964]|\n")
_LEAD = re.compile(r"^[\s>*_#\-\u2022\d.)]*")
# the user asks what they said themselves ("what did I tell you", "remind me"); Arabic and Persian escaped
_RECALL = re.compile(
    r"\b(?:what (?:did|do|have) i (?:\w+ )?(?:say|said|tell|told|ask|asked|write|wrote|mention|mentioned)|did i (?:say|tell|ask|mention)"
    r"|i (?:told|asked) you|remind me|my (?:rule|note|instruction|wish)"
    r"|was habe ich (?:dir |ihnen )?(?:\w+ ){0,3}(?:gesagt|erz\u00e4hlt|geschrieben)|habe ich (?:dir|ihnen) (?:\w+ ){0,3}(?:gesagt|erz\u00e4hlt)|erinnere mich"
    r"|qu.est.ce que je (?:t|vous).ai dit|je (?:t|vous).ai dit|rappelle.moi|rappelez.moi"
    r"|qu\u00e9 te dije|te dije|recu\u00e9rdame|cosa ti ho detto|ti ho detto|ricordami"
    r"|ne (?:demi\u015ftim|s\u00f6ylemi\u015ftim)|s\u00f6ylemi\u015ftim|hat\u0131rlat)\b"
    r"|\u6211(?:\u8ddf\u4f60|\u5bf9\u4f60)?\u8bf4\u8fc7|\u6211\u544a\u8bc9\u8fc7\u4f60|\u63d0\u9192\u6211"
    r"|\u8a00\u3063\u305f|\u4f1d\u3048\u305f|\u601d\u3044\u51fa\u3055\u305b\u3066"
    r"|\u0642\u0644\u062a \u0644\u0643|\u0630\u0643\u0631\u0646\u064a|\u06af\u0641\u062a\u0647 \u0628\u0648\u062f\u0645|\u06cc\u0627\u062f\u0622\u0648\u0631\u06cc \u06a9\u0646",
    re.IGNORECASE)
_COMMON = frozenset(
    "the and you your about that this with for from was were what did does have has had not are her his him she they "
    "them then than when where which who how why can could would should will just also into tell told said say ask "
    "asked mention mentioned write wrote remind gesagt erz\u00e4hlt geschrieben habe hast erinnere dit dije detto "
    "der die das und ich mir dir was wie wer ist hat den dem des ein eine einen \u00fcber les une que qui pour avec dans est "
    "las los una con por para che per gli bir bu ne".split()) | set(
    "\u7684\u4e86\u5417\u5462\u5427\u662f\u6211\u4f60\u4ed6\u5979\u5b83\u5728\u6709\u548c\u8fc7\u8fd9\u90a3\u4e48\u4ec0\u4e8b\u8bf4\u4e00")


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


def _content(text: str) -> set:
    """The words of a text that say what it is about (CJK: single characters), without the most common ones."""
    return {t for t in _tokens(text) if t not in _COMMON and (len(t) >= 3 or _CJK.match(t))}


def asked(message: str, rule: str) -> bool:
    """The newest message asks what the user said, with a word of the instruction ("what did I tell you about the
    cat?"): the answer is for the user. A request that only names the person ("write to the landlady") is not."""
    return bool(_RECALL.search(message)) and bool(_content(message) & _content(rule))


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
