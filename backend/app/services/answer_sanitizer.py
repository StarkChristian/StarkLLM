"""What the user sees of an answer: never the model's own reasoning, never the instructions.

2.7.0 rc1 test (report §50): a Chinese question to qwen3.8:27b (Ollama, thinking switched off) came back with 520
words, starting with the model's English reasoning ("The user is asking in Chinese…", "Response plan:") and with
sentences copied from the system prompt ("If the message asks for facts about the user's own company…"). Some models
write their reasoning into the answer itself, with <think> tags, with only a closing tag, with a tag that is never
closed, or with no tag at all.

AnswerSanitizer works on a streamed answer (feed() per chunk, finish() at the end) and holds back only what it still
has to decide: a part of a <think> tag, the unfinished sentence, and the reasoning at the start until it ends.
sanitize_answer() is the same for a whole answer.
"""
import re
from typing import Iterable, Iterator, Optional

from app.services.language_detect import script_weights
from app.services.untrusted import strip_markers

_OPEN, _CLOSE = "<think>", "</think>"

# the start of a line: list marks, headings and bold around the first words
_LEAD = r"^[\s>*#_\-•\d.)]*"

# reasoning that is never part of an answer
_STRONG = re.compile(
    _LEAD + r"(the user(?:'s)? (?:is |was )?(?:ask|want|writ|request|question|message|query|need|said|say)|"
    r"(?:so,? |okay,? |ok,? |alright,? |hmm,? |well,? )?(?:the user|user) (?:is asking|asks|wants|wrote|has asked|"
    r"is writing|is requesting|needs|said)|"
    r"(?:my |the )?(?:response|answer|reply) (?:plan|strategy|outline|draft)\s*:|"
    r"plan\s*:|thinking(?: process)?\s*:|reasoning\s*:|analysis\s*:|thoughts?\s*:|internal (?:notes|reasoning)\s*:|"
    r"(?:so,? |okay,? |now,? )?(?:i|we) (?:need|have|should|must|will need) to (?:answer|respond|reply|write|check|"
    r"figure|find|look|consider|make sure|follow|explain|address|provide)|"
    r"according to (?:the |my )?(?:instructions|system prompt|rules|guidelines)|"
    r"(?:the )?(?:instructions|system prompt) (?:say|says|tell|require))",
    re.I)

# words that start reasoning, but also an answer ("Let me explain…"): reasoning only with words about the task
_WEAK = re.compile(_LEAD + r"(okay|ok|alright|hmm|so|well|now|first|let me|let's|i'll|i will|i should|i must|"
                   r"i think|i need|we need|the question|the message|the query|the request|the task|"
                   r"to answer|wait|actually)\b", re.I)
_META = re.compile(r"\b(the user|user's|the question|the query|the request|instructions?|system prompt|respond|"
                   r"response|answer (?:in|with)|reply in|in (?:chinese|japanese|korean|arabic|english|german|french|"
                   r"spanish|italian|turkish|russian|portuguese|dutch|polish)|language|the documents? (?:say|show|"
                   r"mention|contain)|draft|let me (?:check|think|look|see|recall|figure)|they (?:want|ask|are asking|"
                   r"need|would like)|i(?: should| will|'ll| need to| must)|we (?:need|should))\b", re.I)

_MID = re.compile(_LEAD + r"(?:the user(?:'s)? (?:is asking|asks|wants|question|message)|"
                  r"(?:response|answer) plan\s*:)", re.I)
_OTHER_SCRIPT = {"Chinese", "Japanese", "Korean", "Arabic", "Persian", "Urdu", "Hebrew", "Greek", "Thai", "Hindi",
                 "Russian", "Ukrainian"}

_LIST_ITEM = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
_WORD = re.compile(r"[^\W_]+", re.U)
_CJK = re.compile(r"[぀-ヿ㐀-䶿一-鿿가-힯]")

# the label the prompt puts before each retrieved passage (api/chat.py): "[Document: a.pdf (Page 1)]",
# "[Personal KB Document: ...]", "[Summary of a.pdf, ...]"; at the start of a line it begins a raw copy of the context
_PASSAGE_LABEL = re.compile(r"^[\s>*_\-•]*\[(?:Personal KB Document|Document|Summary of)\b[^\]\n]*\]\s*")

# the end of a sentence: the unit the sanitizer decides on (a streamed answer comes out sentence by sentence)
# (not the colon of a passage label "[Document: a.pdf]": the label and its text are one unit, §54)
_UNIT_END = re.compile(r"\n|(?<!\[Document)[.!?:](?=\s)|[。！？]")

# Names the prompt has (or had) for its parts. A model wrote them into the answer ("According to the Retrieved Workspace
# Context, ...", test of 1 December): the user never sees them. With the words around them they are replaced by what
# they mean, in the language of the answer.
_PROMPT_NAME = (r"(?:Retrieved\s+(?:Workspace|Knowledge\s+Base|Document)\s+Context|Workspace\s+Context|"
                r"Passages\s+from\s+the\s+user'?s\s+documents|STRICT\s+DOCUMENT\s+RAG\s+MODE|DOCUMENT-AWARE\s+MODE|"
                r"RAG\s*(?:\u2014|-)\s*DOCUMENT\s+CONTEXT)")
_HEADING_LINE = re.compile(r"^[\s\-\u2550=*#_>]*" + _PROMPT_NAME + r"[\s\-\u2550=*#_:]*$", re.IGNORECASE)
_IN_TEXT = re.compile(r"(?P<article>\b(?:the|your|den|dem|der|die|das|le|la|les|el|los|il|lo)\s+)?[\"'\u201c\u201d\u201e\u2018\u2019\u00ab\u00bb*_`]*"
                      + _PROMPT_NAME + r"[\"'\u201c\u201d\u201e\u2018\u2019\u00ab\u00bb*_`]*", re.IGNORECASE)
_MEANT = {"German": "Ihren Dokumenten", "French": "vos documents", "Spanish": "sus documentos", "Italian": "i Suoi documenti",
          "Turkish": "belgeleriniz", "Persian": "\u0633\u0646\u062f\u0647\u0627\u06cc \u0634\u0645\u0627",
          "Arabic": "\u0645\u0633\u062a\u0646\u062f\u0627\u062a\u0643", "Chinese": "\u60a8\u7684\u6587\u6863",
          "Japanese": "\u304a\u6301\u3061\u306e\u6587\u66f8"}


def without_prompt_names(text: str, language: Optional[str] = None) -> str:
    """The text without the names of the prompt's parts; a line that is only such a heading goes."""
    if "ontext" not in text and "assages" not in text and "MODE" not in text and "ONTEXT" not in text:
        return text
    if _HEADING_LINE.match(text.strip()):
        return ""
    meant = _MEANT.get(language or "", "your documents")

    def say(m):
        capital = text[:m.start()].strip() == "" and meant[:1].isascii()
        return (meant[:1].upper() + meant[1:]) if capital else meant
    return _IN_TEXT.sub(say, text)


ECHO_MIN_WORDS = 8          # a sentence this long (in words) is checked against the instructions
ECHO_MIN_CJK = 16           # ...or this long in Chinese, Japanese or Korean characters
SHINGLE = 5                 # words per shingle
ECHO_SHARE = 0.6            # this share of its shingles in the instructions: the sentence is copied from them
COPY_SHARE = 0.85           # ...after a passage label: this share of its shingles in the passages (the copy goes on)


def _norm(text: str) -> str:
    return " ".join(w.lower() for w in _WORD.findall(text or ""))


def _shingles(words, n=SHINGLE):
    return {" ".join(words[i:i + n]) for i in range(max(0, len(words) - n + 1))}


class AnswerSanitizer:
    def __init__(self, instructions: str = "", language: Optional[str] = None, passages: str = ""):
        """instructions: the instruction text of the prompt WITHOUT the user's documents, web results or memory (an
        answer may quote those); language: the answer language ("Chinese"), or None; passages: the document passages
        of the prompt (a raw copy of them is not an answer, §54)."""
        self.language = language
        self.instructions = _norm(instructions)
        self.inst_shingles = _shingles(self.instructions.split()) if self.instructions else set()
        self.passages = _norm(passages)
        self._passage_shingles = None
        self.copying = False       # inside a copy of a passage ("[Document: ...]" and its text)
        self.copied = False        # something was left out as a raw copy of a passage
        self.buf = ""
        self.in_think = False
        self.started = False       # something of the answer was given out
        self.dropping = False      # inside reasoning at the start
        self.line_start = True     # the next unit starts a line
        self.line_shown = False    # something of this line was given out
        self.line_cut = False      # something of this line was taken out
        self.dropped = []          # what was held back (the fallback when nothing else is left)
        self.blank = ""            # blank lines between parts of the answer, given out with the next part

    # ── public ──
    def feed(self, chunk: str) -> str:
        self.buf += chunk or ""
        return self._drain(final=False)

    def finish(self) -> str:
        out = self._drain(final=True)
        if not self.started and self.dropped:
            # the whole answer looked like reasoning: better a cleaned answer than none
            rest = "".join(self.dropped)
            rest = strip_markers(rest.replace(_OPEN, "").replace(_CLOSE, ""))
            rest = "\n".join(without_prompt_names(line, self.language) for line in rest.split("\n"))
            kept = [ln for ln in rest.split("\n") if ln.strip() and not self._echo(ln) and not _STRONG.match(ln)]
            out += "\n".join(kept).strip() or ""
            self.started = bool(out.strip())
        return out

    # ── inside ──
    def _drain(self, final: bool) -> str:
        out = []
        while True:
            if self.in_think:
                k = self.buf.find(_CLOSE)
                if k < 0:
                    keep = _partial_tag(self.buf, _CLOSE) if not final else 0
                    self.dropped.append(self.buf[:len(self.buf) - keep])
                    self.buf = self.buf[len(self.buf) - keep:] if keep else ""
                    return "".join(out)
                self.dropped.append(self.buf[:k])
                self.buf = self.buf[k + len(_CLOSE):]
                self.in_think = False
                continue
            o, c = self.buf.find(_OPEN), self.buf.find(_CLOSE)
            if c >= 0 and (o < 0 or c < o):
                # a closing tag without an opening one: what came before it was reasoning (when nothing was given
                # out yet; else only the tag goes)
                head = self.buf[:c]
                if not self.started:
                    self.dropped.append(head)
                    self.blank = ""
                    self.dropping = False
                    self.line_start = True
                else:
                    out.append(self._units(head, final=True))
                self.buf = self.buf[c + len(_CLOSE):]
                continue
            if o >= 0:
                out.append(self._units(self.buf[:o], final=True))
                self.buf = self.buf[o + len(_OPEN):]
                self.in_think = True
                continue
            keep = 0 if final else max(_partial_tag(self.buf, _OPEN), _partial_tag(self.buf, _CLOSE))
            text, self.buf = (self.buf[:len(self.buf) - keep], self.buf[len(self.buf) - keep:]) if keep else (self.buf, "")
            out.append(self._units(text, final=final))
            return "".join(out)

    def _units(self, text: str, final: bool) -> str:
        """Sentences and lines of text; an unfinished last one goes back to the buffer (unless final)."""
        out = []
        pos = 0
        for m in _UNIT_END.finditer(text):
            out.append(self._unit(text[pos:m.end()]))
            pos = m.end()
        rest = text[pos:]
        if rest:
            if final:
                out.append(self._unit(rest))
            else:
                self.buf = rest + self.buf
        return "".join(out)

    def _unit(self, unit: str) -> str:
        # "<<<BEGIN_DOCUMENT_DATA>>>": the frame of the documents in the prompt is never part of an answer (\u00a755).
        # A unit ends only at a line end or an end mark, never inside such a marker, so it is whole here.
        unit = strip_markers(unit)
        if without_prompt_names(unit, self.language) == "":
            unit = "\n" if unit.endswith("\n") else ""
        else:
            unit = without_prompt_names(unit, self.language)
        at_line_start = self.line_start
        if at_line_start:
            self.line_shown = self.line_cut = False
        self.line_start = unit.endswith("\n")
        body = unit.strip()
        if not body:
            # blank lines: kept between parts of the answer, never before it; the end of a line that was taken out
            # goes with it
            if self.line_cut and not self.line_shown and unit.startswith("\n"):
                unit = unit[1:]
                self.line_cut = False
            if self.started:
                self.blank += unit
            else:
                self.dropped.append(unit)
            return ""
        if self._copy(body, at_line_start):
            # a raw passage is never part of the answer, and never its fallback either (not in self.dropped)
            self.copied = True
            self.line_cut = True
            return ""
        if self._drop(body, at_line_start):
            self.dropped.append(unit)
            self.line_cut = True
            return ""
        lead = self.blank if self.started else ""
        if not self.started:
            unit = unit.lstrip()
        self.blank = ""
        self.started = True
        self.line_shown = True
        return lead + unit

    def _drop(self, body: str, at_line_start: bool) -> bool:
        if self.dropping:
            if self._continues_reasoning(body, at_line_start):
                return True
            self.dropping = False
        if at_line_start and self._is_reasoning(body):
            self.dropping = True
            return True
        return self._echo(body)

    def _foreign(self, text: str) -> bool:
        """Latin-letter text (the model's English) in an answer that should be in a language of another script"""
        if self.language not in _OTHER_SCRIPT:
            return False
        weights = script_weights(text)
        return bool(weights) and set(weights) == {"Latin"}

    def _is_reasoning(self, line: str) -> bool:
        if self.started:
            # in the middle of an answer only the plainest forms, and only when the answer is in another script (a
            # document may well speak of "the user")
            return bool(_MID.match(line)) and self._foreign(line)
        if _STRONG.match(line):
            return True
        if _WEAK.match(line) and _META.search(line):
            return True
        # English talk about the question while the answer should be in Chinese (or another script)
        return self._foreign(line) and bool(_META.search(line))

    def _continues_reasoning(self, text: str, at_line_start: bool) -> bool:
        """Inside the reasoning: does this sentence still belong to it? (the answer may follow on the same line)"""
        if self._foreign(text):
            return True
        if at_line_start and _LIST_ITEM.match(text):
            return True
        return bool(_STRONG.match(text) or _META.search(text))

    def _from_passages(self, text: str, min_words: int = 3, share: float = ECHO_SHARE) -> bool:
        """A sentence copied word for word from the document passages of the prompt"""
        if not self.passages:
            return False
        norm = _norm(text)
        words = norm.split()
        if len(words) < min_words and len(_CJK.findall(text)) < ECHO_MIN_CJK:
            return False
        if norm and norm in self.passages:
            return True
        if self._passage_shingles is None:
            self._passage_shingles = _shingles(self.passages.split())
        sh = _shingles(words)
        return bool(sh) and len(sh & self._passage_shingles) / len(sh) >= share

    def _copy(self, body: str, at_line_start: bool) -> bool:
        """A raw copy of a retrieved passage instead of an answer (2.7.0 rc6 §54, ja-02: a Japanese question got
        "[Document: 04-harbourline-insurance-renewal.pdf (Page 1)] This year (2026) Next year ..." in English)."""
        label = _PASSAGE_LABEL.match(body) if at_line_start else None
        if label:
            rest = body[label.end():].strip()
            if not rest or self._from_passages(rest, 1, COPY_SHARE) or self._foreign(rest):
                self.copying = True
                return True
        if self.copying:
            if self._from_passages(body, 1, COPY_SHARE) or self._foreign(body):
                return True
            self.copying = False
            return False
        # before the answer has started: a sentence of the documents in another script than the answer's
        return not self.started and self._foreign(body) and self._from_passages(body)

    def _echo(self, text: str) -> bool:
        """A sentence copied from the instructions (a long word-for-word overlap)"""
        if not self.inst_shingles:
            return False
        norm = _norm(text)
        words = norm.split()
        cjk = len(_CJK.findall(text))
        if len(words) < ECHO_MIN_WORDS and cjk < ECHO_MIN_CJK:
            return False
        if cjk >= ECHO_MIN_CJK and len(words) < ECHO_MIN_WORDS:
            # no spaces between the words: the sentence as a whole
            return len(norm) >= ECHO_MIN_CJK and norm in self.instructions
        if norm in self.instructions:
            return True
        sh = _shingles(words)
        return bool(sh) and len(sh & self.inst_shingles) / len(sh) >= ECHO_SHARE


def _partial_tag(text: str, tag: str) -> int:
    """How many characters at the end of text can still be the start of tag ("<thi" -> 4)"""
    for n in range(min(len(tag) - 1, len(text)), 0, -1):
        if text.endswith(tag[:n]):
            return n
    return 0


def sanitize_stream(chunks: Iterable[str], instructions: str = "", language: Optional[str] = None,
                    passages: str = "") -> Iterator[str]:
    s = AnswerSanitizer(instructions, language, passages)
    for chunk in chunks:
        out = s.feed(chunk)
        if out:
            yield out
    out = s.finish()
    if out:
        yield out


def sanitize_answer(text: str, instructions: str = "", language: Optional[str] = None, passages: str = "") -> str:
    """The cleaned answer; "" when it was only a raw copy of a passage (the caller shows a note instead, §54)."""
    if not text:
        return text
    s = AnswerSanitizer(instructions, language, passages)
    out = s.feed(text) + s.finish()
    if out.strip():
        return out.strip()
    if s.copied:
        return ""
    text = strip_markers(text.replace(_OPEN, "").replace(_CLOSE, ""))
    return "\n".join(without_prompt_names(line, language) for line in text.split("\n")).strip()


def instructions_only(system_prompt: str, data_parts) -> str:
    """The system prompt without the parts that hold the user's data (documents, web results, memory, dates): an
    answer may quote those word for word."""
    text = system_prompt or ""
    for part in sorted((p for p in data_parts if p and len(p) >= 20), key=len, reverse=True):
        text = text.replace(part, "\n")
    return text
