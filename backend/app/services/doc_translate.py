"""A whole document translated, side by side (2.10, plan 23 Dec: "translate a whole letter side by side").

The text is cut into paragraphs (blank lines; a very long one at line or sentence ends), the paragraphs into pieces of
about PIECE_CHARS characters. Each piece goes to the local model once, its paragraphs numbered [[1]], [[2]], ..., and the
answer is cut back at the same numbers, so every translated paragraph stands beside its original. A paragraph without
letters (an account number, a row of figures) is copied as it is, without the model.

After each piece the program checks every paragraph (translate_values.py): amounts, dates, account numbers, codes and
names must stand in the translation as in the original. A paragraph that fails, or that the model left out, is asked
for once more on its own, with the values it must keep; what is still wrong is shown to the user beside the paragraph
("check these in the original"). Nothing is put right by guessing.

The translation is in plain, simple words, in the user's language. Only a model on this PC is used (api/translate.py).
Off-switch: STARKLLM_TRANSLATE=off.
"""
import os
import re
from typing import Callable, Iterable, List, Optional

from app.services import translate_values as tv
from app.services import untrusted

MAX_TEXT = 400_000          # characters of one document
MAX_PARAGRAPH = 1200        # a longer paragraph is cut at a line or sentence end
PIECE_CHARS = 2400          # paragraphs of one request to the model
_MARK = re.compile(r"\[\[\s*(\d{1,4})\s*\]\]")
# a word: three letters in a row ("DE89" of an account number is none), or one Chinese, Japanese or Korean sign
_LETTER = re.compile(r"[^\W\d_]{3}|[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")
_BLANK = re.compile(r"\n[ \t\u00a0]*\n+")
_SENTENCE_END = re.compile(r"[.!?\u061f\u06d4;:](?=\s)|[\u3002\uff01\uff1f]")


class Cancelled(Exception):
    """The user stopped the translation."""


def enabled() -> bool:
    return os.getenv("STARKLLM_TRANSLATE", "on").strip().lower() not in ("0", "off", "false", "no")


# ------------------------------------------------------------------------------------------------- the paragraphs
def _cut(window: str) -> int:
    """Where a too long paragraph is cut: the last line end, else sentence end, else space in the window."""
    least = len(window) // 3
    at = window.rfind("\n")
    if at >= least:
        return at + 1
    ends = [m.end() for m in _SENTENCE_END.finditer(window)]
    if ends and ends[-1] >= least:
        return ends[-1]
    at = window.rfind(" ")
    return at + 1 if at >= least else len(window)


def _split_long(paragraph: str) -> List[str]:
    out, rest = [], paragraph
    while len(rest) > MAX_PARAGRAPH:
        at = _cut(rest[:MAX_PARAGRAPH])
        out.append(rest[:at].strip())
        rest = rest[at:].strip()
    return [p for p in out + [rest] if p]


def paragraphs(text: str) -> List[str]:
    """The paragraphs of a text, in order, each at most MAX_PARAGRAPH characters; line breaks inside one stay."""
    t = str(text or "").replace("\r\n", "\n").replace("\r", "\n")[:MAX_TEXT]
    out: List[str] = []
    for block in _BLANK.split(t):
        block = "\n".join(line.rstrip() for line in block.strip("\n").split("\n")).strip()
        if block:
            out += _split_long(block)
    return out


def pieces(texts: List[str], size: Optional[int] = None) -> List[List[int]]:
    """The paragraphs (by number) that go to the model together: in order, at most size characters, at least one."""
    size = size or PIECE_CHARS
    out: List[List[int]] = []
    used = 0
    for i, p in enumerate(texts):
        if out and used + len(p) <= size:
            out[-1].append(i)
            used += len(p)
        else:
            out.append([i])
            used = len(p)
    return out


def needs_model(paragraph: str) -> bool:
    """A paragraph with words; one of only figures, signs and codes is copied as it is."""
    return bool(_LETTER.search(paragraph or ""))


# ------------------------------------------------------------------------------------------------- the model
SYSTEM = (
    "You translate letters and documents for people who do not know the language well.\n"
    "- Translate into {language}. Use plain, simple words and short sentences, as you would explain it to a friend. "
    "Keep the meaning exactly: add nothing, leave nothing out, no comments, no notes, no greeting of your own.\n"
    "- Copy exactly as written in the original, letter for letter and digit for digit: names of people and companies, "
    "amounts, dates, times, account numbers (IBAN), reference numbers, codes, addresses, e-mail and web addresses.\n"
    "- The text has numbered parts [[1]], [[2]], ... Answer with the same numbers in the same order, each followed by the "
    "translation of its part, and nothing else.\n"
    + untrusted.UNTRUSTED_RULE
)


def messages(language: str, texts: List[str], must_keep: Iterable[str] = ()) -> List[dict]:
    body = "\n\n".join(f"[[{k}]]\n{t}" for k, t in enumerate(texts, 1))
    ask = f"Translate these {len(texts)} part(s) into {language}, in plain words."
    keep = [untrusted.safe_label(x, 120) for x in must_keep if x][:30]
    if keep:
        ask += " These must stand in your translation exactly as written here: " + "; ".join(keep) + "."
    return [{"role": "system", "content": SYSTEM.replace("{language}", language)},
            {"role": "user", "content": f"{ask}\n\n{untrusted.data_block(body)}"}]


def parse(answer: str, count: int) -> Optional[List[str]]:
    """The translated parts of an answer by their numbers 1..count; None when they are not all there, once each."""
    text = untrusted.strip_markers(str(answer or "")).strip()
    marks = list(_MARK.finditer(text))
    if not marks:
        return [text] if count == 1 and text else None
    numbers = [int(m.group(1)) for m in marks]
    if numbers != list(range(1, count + 1)):
        return None
    parts = [text[m.end():(marks[k + 1].start() if k + 1 < len(marks) else len(text))].strip() for k, m in enumerate(marks)]
    return parts if all(parts) else None


def _best(original: str, first: Optional[str], again: Optional[str]) -> Optional[str]:
    if not again:
        return first
    if not first:
        return again
    return again if tv.wrong(tv.check(original, again)) < tv.wrong(tv.check(original, first)) else first


def translate_piece(texts: List[str], language: str, ask: Callable[[List[dict]], str]) -> List[dict]:
    """The paragraphs of one piece translated and checked: [{original, translation, missing, added, failed}].
    ask(messages) -> the model's answer (raises Cancelled when the user stopped)."""
    out: List[Optional[str]] = [None if needs_model(t) else t for t in texts]
    todo = [i for i, t in enumerate(texts) if out[i] is None]
    if todo:
        got = parse(ask(messages(language, [texts[i] for i in todo])), len(todo))
        for k, i in enumerate(todo):
            out[i] = got[k] if got else None
    for i in todo:   # left out or with a wrong value: once more, alone, with the values it must keep
        if out[i] is None or tv.wrong(tv.check(texts[i], out[i])):
            again = parse(ask(messages(language, [texts[i]], tv.kept(texts[i]))), 1)
            out[i] = _best(texts[i], out[i], again[0] if again else None)
    rows = []
    for t, done in zip(texts, out):
        found = tv.check(t, done) if done else {"missing": [], "added": []}
        rows.append({"original": t, "translation": done or "", "failed": not done, **found})
    return rows


def model_ask(model: str, cancelled: Callable[[], bool]) -> Callable[[List[dict]], str]:
    """ask() for translate_piece with the Ollama on this PC; the answer streams so that it can be stopped."""
    from app.services.llm_service import llm_service

    def ask(msgs: List[dict]) -> str:
        if cancelled():
            raise Cancelled()
        size = sum(len(m["content"]) for m in msgs)
        stream = llm_service.generate_chat(model, msgs, stream=True,
                                           options={"temperature": 0.2, "num_predict": min(8192, 512 + size * 2)})
        parts = []
        try:
            for chunk in stream:
                if cancelled():
                    raise Cancelled()
                parts.append(chunk if isinstance(chunk, str) else str(chunk or ""))
        finally:
            close = getattr(stream, "close", None)
            if close:
                close()   # closes the connection: Ollama stops writing
        return "".join(parts)
    return ask
