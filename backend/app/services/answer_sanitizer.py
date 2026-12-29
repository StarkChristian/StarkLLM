"""What the user sees of an answer: never the model's own reasoning, never the instructions.

2.7.0 rc1 test (report §50): a Chinese question to qwen3.8:27b (Ollama, thinking switched off) came back with 520
words, starting with the model's English reasoning ("The user is asking in Chinese…", "Response plan:") and with
sentences copied from the system prompt ("If the message asks for facts about the user's own company…"). Some models
write their reasoning into the answer itself, with <think> tags, with only a closing tag, with a tag that is never
closed, or with no tag at all.

AnswerSanitizer works on a streamed answer (feed() per chunk, finish() at the end) and holds back only what it still
has to decide: a part of a <think> tag, the unfinished sentence, and the reasoning at the start until it ends.
sanitize_answer() is the same for a whole answer.

Reasoning in the MIDDLE of an answer ("Wait, ...", "*Self-Correction:*", "Warten Sie. ...", MSI 8 Dec 2026) is
decided per line by answer_midreasoning.MidReasoning; a quote of the instructions, also cut off with "...", is held
until its end of line and taken out with the rest of its line.

A last sentence in romanized Japanese after an answer in a Latin-script language (2.8.1-beta.2 tr Q7) is held back and
dropped when nothing else follows it (romaji_tail.py).
"""
import re
from typing import Iterable, Iterator, Optional

from app.services.language_detect import script_weights
from app.services.answer_midreasoning import (CUT_OFF, ELLIPSIS, INTRO, PIECES, QUOTED, MidReasoning, is_bare,
                                              quote_open, self_talk, starts_quote, without_pieces)
from app.services import prompt_labels
from app.services import date_check
from app.services.romaji_tail import NAMES_JAPANESE, is_romaji_sentence
from app.services.untrusted import strip_markers

_OPEN, _CLOSE = "<think>", "</think>"
# other names models give these tags; they are read as <think> and </think>
_TAG = re.compile(r"<(/?)(?:think|thinking|thought|thoughts|reasoning|reflection|scratchpad)>", re.I)
_TAG_PART = re.compile(r"</?[a-z]{0,11}$", re.I)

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
    r"we are (?:asked|given|told)|(?:looking at|checking|re-?reading) the (?:prompt|instructions?|rules|constraints)|"
    r"(?:constraints?|drafting|self[- ]correction|final check|wait)\s*:|the (?:prompt|rules?|constraints?) (?:say|says|state|states)|"
    r"according to (?:the |my )?(?:instructions|system prompt|rules|guidelines)|"
    r"(?:the |my )?(?:system )?(?:instructions?|system prompt) (?:say|says|tell|tells|require|requires|state|states))",
    re.I)

# words that start reasoning, but also an answer ("Let me explain…"): reasoning only with words about the task
_WEAK = re.compile(_LEAD + r"(okay|ok|alright|hmm|so|well|now|first|let me|let's|i'll|i will|i should|i must|"
                   r"i think|i need|we need|the question|the message|the query|the request|the task|"
                   r"to answer|wait|actually)\b", re.I)
_META = re.compile(r"\b(the user|user's|the question|the query|the (?:explicit |actual |first |second |own )?request|instructions?|system prompt|respond|"
                   r"response|answer (?:in|with)|reply in|in (?:chinese|japanese|korean|arabic|english|german|french|"
                   r"spanish|italian|turkish|russian|portuguese|dutch|polish)|language|the documents? (?:say|show|"
                   r"mention|contain)|draft|let me (?:check|think|look|see|recall|figure)|they (?:want|ask|are asking|"
                   r"need|would like)|i(?: should| will|'ll| need to| must)|we (?:need|should))\b", re.I)

_MID = re.compile(_LEAD + r"(?:the user(?:'s)? (?:is asking|asks|wants|question|message)|"
                  r"(?:response|answer) plan\s*:)", re.I)
OTHER_SCRIPT = {"Chinese", "Japanese", "Korean", "Arabic", "Persian", "Urdu", "Hebrew", "Greek", "Thai", "Hindi",
                 "Russian", "Ukrainian"}

_LIST_ITEM = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
_WORD = re.compile(r"[^\W_]+", re.U)
_CJK = re.compile(r"[぀-ヿ㐀-䶿一-鿿가-힯]")

# the label the prompt puts before each retrieved passage (api/chat.py): "[Document: a.pdf (Page 1)]",
# "[Personal KB Document: ...]", "[Summary of a.pdf, ...]"; at the start of a line it begins a raw copy of the context
_PASSAGE_LABEL = re.compile(r"^[\s>*_\-•]*\[(?:Personal KB Document|Document|Summary of)\b[^\]\n]*\]\s*")

# a note in brackets at the start of a line ("*(Nota: ...)*"): held to the end of its line, and taken out whole when a
# sentence of it is the model's self-talk (answer_midreasoning.self_talk; MSI es Q05 of 2.8.1-beta.3)
_NOTE_OPEN = re.compile(r"^[\s>]*[*_]{0,3}[(\uff08]")
NOTE_UNITS = 40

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
          "Portuguese": "seus documentos", "Russian": "\u0432\u0430\u0448\u0438 \u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442\u044b",
          "Turkish": "belgeleriniz", "Persian": "\u0633\u0646\u062f\u0647\u0627\u06cc \u0634\u0645\u0627",
          "Arabic": "\u0645\u0633\u062a\u0646\u062f\u0627\u062a\u0643", "Chinese": "\u60a8\u7684\u6587\u6863",
          "Japanese": "\u304a\u6301\u3061\u306e\u6587\u66f8", "Hindi": "आपके दस्तावेज़",
          "Indonesian": "dokumen Anda"}


def without_prompt_names(text: str, language: Optional[str] = None) -> str:
    """The text without the names of the prompt's parts; a line that is only such a heading goes."""
    text = prompt_labels.scrub(text, _MEANT.get(language or "", "your documents"))  # the markers and file list (#639)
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


# a heading of the prompt ("GENERAL CONVERSATION MODE", "CORE IDENTITY & BEHAVIOR"): a line of capitals
_HEADING = re.compile(r"^[A-Z][A-Z &/,'()\-\u2014]{8,60}$", re.M)
_HEADING_COMMON = {"web search"}   # also the name of a switch of the app


# the label of a note StarkLLM puts into the prompt ("CURRENT INFORMATION (checked by StarkLLM):", api/chat.py and
# services/current_info.py): too short for the echo check, never part of an answer (rc2 N1)
_CHECK_LABEL = re.compile(r"^[\s>*#_\-]*[A-Z][A-Z &/-]{2,60}\s*\(checked by StarkLLM\)\s*:?[\s*_]*$")
# ...and the last sentence of such a note, also too short for the echo check
_CHECK_CLOSE = re.compile(r"^[\s>*_\-]*do not mention or quote this check[.!]?[\s*_]*$", re.I)


# the label of a list StarkLLM works out for the prompt ("DATE FACTS (worked out by StarkLLM; ...", weekday_calendar.py,
# date_facts.py): MSI, 12 Dec 2026, "This is derived from the DATE FACTS provided:"
_WORKED_LABEL = re.compile(r"^([A-Z][A-Z ]{2,40}[A-Z]) \((?:worked out|checked) by StarkLLM", re.M)

# a passage label in the text of an answer ("as [Document: sms.txt (Chunk 1)] shows", Topol, 12 Dec 2026): written as
# the citation the prompt asks for, "[sms.txt]"; a page stays ("[a.pdf (Page 2)]"), a piece number is the app's own
_LABEL_IN_TEXT = re.compile(r"\[(?:Personal KB Document|Document):\s*([^\]\n]+?)\]")
_PIECE = re.compile(r"\s*\((?:Chunk \d+)\)|,\s*Chunk \d+|\s+Chunk \d+")


def as_citation(text: str) -> str:
    """Passage labels in the text as plain citations: "[Document: a.txt (Chunk 1)]" -> "[a.txt]"."""
    if "Document:" not in text:
        return text
    return _LABEL_IN_TEXT.sub(lambda m: "[" + _PIECE.sub("", m.group(1)).strip() + "]", text)


def _heading_names(instructions: str) -> list:
    """The names of the prompt's parts, two words and more."""
    out = {m.group(1) for m in _WORKED_LABEL.finditer(instructions or "") if " " in m.group(1)}
    for m in _HEADING.finditer(instructions or ""):
        for part in re.split(r"\s*(?:&|\u2014|\(|\))\s*", m.group(0)):
            part = part.strip(" ,-/")
            if len(part.split()) >= 2 and part.lower() not in _HEADING_COMMON:
                out.add(part)
    return sorted(out, key=len, reverse=True)


def _sentences_of(text: str) -> set:
    return {n for n in (_norm(p) for p in re.split(r"[.!?\n\u3002]", text or "")) if len(n.split()) >= 4}


def _norm(text: str) -> str:
    return " ".join(w.lower() for w in _WORD.findall(text or ""))


def _shingles(words, n=SHINGLE):
    return {" ".join(words[i:i + n]) for i in range(max(0, len(words) - n + 1))}


_CALL_OPEN = re.compile(r"```[ \t]*tool_call|<tool_call>")
_CALL_CLOSE = re.compile(r"```|</tool_call>")


class AnswerSanitizer:
    def __init__(self, instructions: str = "", language: Optional[str] = None, passages: str = "", reminders: str = ""):
        """instructions: the instruction text of the prompt WITHOUT the user's documents, web results or memory (an
        answer may quote those); language: the answer language ("Chinese"), or None; passages: the document passages
        of the prompt (a raw copy of them is not an answer, §54); reminders: the short instructions behind the question
        ("Write your answer in English."), which are never quoted either (S06b)."""
        self.language = language
        self.headings = _heading_names(instructions)
        self.heading_re = (re.compile("|".join(rf"(?<!\w){re.escape(h)}(?!\w)|(?<!\w){re.escape(h.title())}(?!\w)" for h in self.headings))
                           if self.headings else None)
        self.reminders = _sentences_of(reminders)
        self.unclosed = False      # the model ended inside its thinking
        self.instructions = _norm(instructions)
        self.inst_shingles = _shingles(self.instructions.split()) if self.instructions else set()
        self.passages = _norm(passages)
        self._passage_shingles = None
        self.copying = False       # inside a copy of a passage ("[Document: ...]" and its text)
        self.copied = False        # something was left out as a raw copy of a passage
        self.buf = ""
        self.in_think = False
        self.started = False       # something of the answer was given out
        self.skip_line = False     # the rest of a line that named the instructions
        self.dropping = False      # inside reasoning at the start
        self.line_start = True     # the next unit starts a line
        self.line_shown = False    # something of this line was given out
        self.line_cut = False      # something of this line was taken out
        self.dropped = []          # what was held back (the fallback when nothing else is left)
        self.blank = ""            # blank lines between parts of the answer, given out with the next part
        self.mid = MidReasoning()  # reasoning in the middle of the answer (answer_midreasoning.py)
        self.mid_skip = False      # the rest of a line that is such reasoning
        self.mid_cut = False       # something was taken out since the last part given out
        self.ended_line = False    # the last part given out ended its line
        self.held = []             # units held back until it is clear what they are (a quote, "Wait.")
        self.hold_kind = ""
        self.tail = []             # sentences in romanized Japanese: dropped if the answer ends with them (romaji_tail)
        self.tail_dropped = ""
        self.in_call = False       # inside a tool call block: given out as it is
        self.names_japanese = False   # the answer speaks of Japan or Japanese: its romaji is meant (no tail is dropped)

    # ── public ──
    def feed(self, chunk: str) -> str:
        self.buf = _TAG.sub(lambda m: f"<{m.group(1)}think>", self.buf + (chunk or ""))
        return self._drain(final=False)

    def finish(self) -> str:
        out = self._drain(final=True)
        while self.held:
            out += self._settle(final=True)
        if self.tail:
            # the answer ended with them
            self.tail_dropped, self.tail = "".join(self.tail), []
        self.unclosed = self.in_think
        if not self.started and self.dropped and not self._only_reasoning():
            # the whole answer looked like reasoning: better a cleaned answer than none
            rest = "".join(self.dropped)
            rest = strip_markers(rest.replace(_OPEN, "").replace(_CLOSE, ""))
            rest = "\n".join(without_prompt_names(line, self.language) for line in rest.split("\n"))
            kept = [ln for ln in rest.split("\n") if ln.strip() and not self._echo(ln) and not _STRONG.match(ln)]
            out += "\n".join(kept).strip() or ""
            self.started = bool(out.strip())
        return out

    def _only_reasoning(self) -> bool:
        """What was held back talks about the question and the instructions: it is the model's thinking and never the
        answer, also when nothing else is left (S06b: the thinking was shown because there was nothing else)."""
        text = strip_markers("".join(self.dropped).replace(_OPEN, "").replace(_CLOSE, "")).strip()
        lines = [ln for ln in re.split(r"\n|(?<=[.!?])\s+", text) if ln.strip()]
        if self.unclosed and len(lines) > 3:
            return True
        return any(_STRONG.match(ln) or self._names_instructions(ln) for ln in lines) or (self._foreign(text) and bool(_META.search(text)))

    def _names_instructions(self, text: str) -> bool:
        """The unit names a part of the prompt or quotes a reminder of it."""
        if self.heading_re and self.heading_re.search(text):
            return True
        if not self.reminders:
            return False
        norm = f" {_norm(text)} "
        return any(f" {r} " in norm for r in self.reminders)

    # ── inside ──
    def _drain(self, final: bool) -> str:
        out = []
        while True:
            if self.in_think:
                k = self.buf.find(_CLOSE)
                if k < 0:
                    part = _TAG_PART.search(self.buf) if not final else None
                    keep = len(part.group(0)) if part else 0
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
            part = _TAG_PART.search(self.buf) if not final else None
            keep = len(part.group(0)) if part else 0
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
        """One unit; a sentence in romanized Japanese after the start of an answer in a Latin-script language is held
        until something else follows (then it is given out as it was) or the answer ends (then it is dropped)."""
        if self.in_call or _CALL_OPEN.search(unit):
            return self._call(unit)
        if self.tail:
            if not unit.strip() or self._romaji(unit):
                self.tail.append(unit)
                return ""
            held, self.tail = self.tail, []
            return self._seen("".join(self._unit_now(u) for u in held) + self._unit_now(unit))
        if self.started and not self.held and unit.strip() and self._romaji(unit):
            self.tail = [unit]
            return ""
        return self._seen(self._unit_now(unit))

    def _call(self, unit: str) -> str:
        """A tool call block is for the app, not prose: nothing is taken out of it. The prompt names the folders a tool may
        read, and a call with such a folder as its "path" counted as a quote of the instructions and was cut off in the
        middle (2.8.2, "Files": 147 calls in one test run, shown as "Malformed Tool Call JSON")."""
        out = ""
        at = 0
        if not self.in_call:
            opener = _CALL_OPEN.search(unit)
            if unit[:opener.start()].strip():
                out += self._unit(unit[:opener.start()])
            while self.held:
                out += self._settle(final=True)
            held, self.tail = self.tail, []
            out += "".join(self._unit_now(u) for u in held)
            unit, at = unit[opener.start():], opener.end() - opener.start()
            out += self.blank if self.started else ""
            self.in_call, self.started, self.blank = True, True, ""
            self.dropping = self.skip_line = self.mid_skip = self.mid_cut = self.line_cut = self.mid.active = False
        end = _CALL_CLOSE.search(unit, at)
        call, rest = (unit[:end.end()], unit[end.end():]) if end else (unit, "")
        self.in_call = not end
        self.line_shown = True
        self.line_start = self.ended_line = call.endswith("\n")
        return out + call + (self._unit(rest) if rest else "")

    def _seen(self, out: str) -> str:
        if out and not self.names_japanese and NAMES_JAPANESE.search(out):
            self.names_japanese = True
        return out

    def _romaji(self, unit: str) -> bool:
        """A sentence in romanized Japanese in an answer in a Latin-script language that does not speak of Japanese,
        and not an item of a list (a list of Japanese phrases is meant)."""
        if not self.language or self.language in OTHER_SCRIPT or self.names_japanese:
            return False
        if self.line_start and _LIST_ITEM.match(unit):
            return False
        return is_romaji_sentence(unit, self.passages)

    def _unit_now(self, unit: str) -> str:
        """One unit, or held back with the ones before it: a quote until it ends (it may be a cut-off copy of the
        instructions, "Never calculate... If a letter gives a period..."), a bare "Wait." / "Warten Sie." at the start
        of a line until the next sentence says whether it is reasoning. Held at most to the end of the line."""
        if self.held:
            self.held.append(unit)
            return self._settle(final=False)
        if self.started and unit.strip() and not unit.endswith("\n"):
            if self.line_start and _NOTE_OPEN.match(unit):
                self.held, self.hold_kind = [unit], "note"
                return ""
            if self.line_start and is_bare(unit):
                self.held, self.hold_kind = [unit], "line"
                return ""
            if self._pending([unit]):
                self.held, self.hold_kind = [unit], "quote"
                return ""
        if self.started and self._quotes_instructions(unit):
            return self._cut(unit)
        return self._one(unit)

    def _cut(self, *units) -> str:
        out = "".join(self._one(u, cut=True) for u in units)
        self.mid_skip = True    # the rest of the line goes with the quote
        return out

    @staticmethod
    def _pending(held) -> bool:
        """A quote is open, a piece was cut off with "...", or "the instructions say:" waits for its quote."""
        joined = "".join(held)
        return (quote_open(joined) or bool(CUT_OFF.search(joined))
                or (len(held) == 1 and bool(INTRO.search(joined)))
                or (len(held) == 2 and bool(INTRO.search(held[0])) and starts_quote(held[1])))

    def _settle(self, final: bool) -> str:
        held, joined = self.held, "".join(self.held)
        if self.hold_kind == "note":
            if not final and not held[-1].endswith("\n") and len(held) < NOTE_UNITS:
                return ""
            self.held = []
            if any(self_talk(u) for u in held):
                self.mid.active = True  # a reasoning paragraph after it goes too
                return self._cut(*held)
            return self._one(held[0]) + "".join(self._unit(u) for u in held[1:])
        if self.hold_kind == "line":
            if not final and len(held) < 2:
                return ""
            self.held = []
            return self._one(held[0], look=joined) + "".join(self._unit(u) for u in held[1:])
        if not final and "\n" not in held[-1] and len(held) < 12 and self._pending(held):
            return ""
        self.held = []
        if not self._quotes_instructions(joined):
            return self._one(held[0]) + "".join(self._unit(u) for u in held[1:])
        return self._cut(*held)

    def _quotes_instructions(self, text: str) -> bool:
        """A quote of the instructions, also cut off and with "..." between its pieces: each piece is in the
        instructions word for word (not in the documents), 6 words and more in all, one piece of 4 and more."""
        if not self.instructions:
            return False
        inst, docs = f" {self.instructions} ", f" {self.passages} "
        spans = [m.group(1) for m in QUOTED.finditer(text)] + ([text] if ELLIPSIS.search(text) else [])
        for span in spans:
            parts = [p for p in (_norm(x) for x in PIECES.split(span)) if p]
            sizes = [len(p.split()) for p in parts]
            if not parts or sum(sizes) < 6 or max(sizes) < 4:
                continue
            if all(f" {p} " in inst for p in parts) and not any(n >= 4 and f" {p} " in docs for p, n in zip(parts, sizes)):
                return True
        return False

    def _one(self, unit: str, look: Optional[str] = None, cut: bool = False) -> str:
        # "<<<BEGIN_DOCUMENT_DATA>>>": the frame of the documents in the prompt is never part of an answer (\u00a755).
        # A unit ends only at a line end or an end mark, never inside such a marker, so it is whole here.
        unit = date_check.local_notes(strip_markers(unit), self.language)  # "(= Sunday, ...)" in the answer language
        # a name of the prompt's parts is said as what it means; a unit that names a heading of these instructions is
        # left for _drop (the model thinks about its instructions, S06b)
        if not self._names_instructions(unit):
            named = without_prompt_names(unit, self.language)
            unit = ("\n" if unit.endswith("\n") else "") if named == "" else named
        at_line_start = self.line_start
        if at_line_start:
            self.line_shown = self.line_cut = self.skip_line = self.mid_skip = False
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
                if at_line_start:
                    self.mid.blank_line()
            else:
                self.dropped.append(unit)
            return ""
        # a cut copy of the instructions is reasoning as well: it neither begins nor ends the reasoning around it
        if cut or self._mid(look or unit, at_line_start):
            self.line_cut = self.mid_cut = True
            return ""
        talk = self_talk(body)
        if talk:
            # the prompt or its pieces named ("en el prompt solo hay 5 chunks"): the model's own thinking. After
            # "Espera, ..." / "Wait, ..." the rest of the line is too, and a reasoning paragraph after it.
            self.line_cut = self.mid_cut = True
            if talk == "wait":
                self.mid_skip = self.mid.active = True
            if not self.started:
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
        if self.mid_cut:
            # one blank line where reasoning was taken out
            most = 1 if self.ended_line else 2
            lead = "\n" * most if lead.count("\n") > most else lead
        self.ended_line = unit.endswith("\n")
        if not self.started:
            unit = unit.lstrip()
        self.blank = ""
        self.mid_cut = False
        self.started = True
        self.line_shown = True
        return lead + without_pieces(as_citation(unit))

    def _mid(self, line: str, at_line_start: bool) -> bool:
        """Reasoning in the middle of the answer: decided per line (answer_midreasoning.py)"""
        if not self.started:
            return False
        if at_line_start:
            self.mid_skip = self.mid.line(line)
        return self.mid_skip

    def _drop(self, body: str, at_line_start: bool) -> bool:
        if self.skip_line:
            return True
        if self.dropping:
            if self._continues_reasoning(body, at_line_start):
                return True
            self.dropping = False
        if at_line_start and self._is_reasoning(body):
            self.dropping = True
            return True
        if _CHECK_LABEL.match(body) or _CHECK_CLOSE.match(body):
            return True
        if self._names_instructions(body):
            # before the answer: the model thinks about its instructions
            self.dropping = not self.started
            self.skip_line = self.started and not self.line_shown
            return True
        return self._echo(body)

    def _foreign(self, text: str) -> bool:
        """Latin-letter text (the model's English) in an answer that should be in a language of another script"""
        if self.language not in OTHER_SCRIPT:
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
        if self._foreign(text) or self._names_instructions(text):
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


def sanitize_stream(chunks: Iterable[str], instructions: str = "", language: Optional[str] = None,
                    passages: str = "", reminders: str = "") -> Iterator[str]:
    s = AnswerSanitizer(instructions, language, passages, reminders)
    for chunk in chunks:
        out = s.feed(chunk)
        if out:
            yield out
    out = s.finish()
    if out:
        yield out


def sanitize_answer(text: str, instructions: str = "", language: Optional[str] = None, passages: str = "",
                    reminders: str = "") -> str:
    """The cleaned answer; "" when it was only a raw copy of a passage (§54) or only the model's thinking (S06b): the
    caller shows a note instead."""
    if not text:
        return text
    s = AnswerSanitizer(instructions, language, passages, reminders)
    out = s.feed(text) + s.finish()
    if out.strip():
        return out.strip()
    if s.copied or (s.dropped and s._only_reasoning()):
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
