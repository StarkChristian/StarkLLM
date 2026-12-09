"""Reasoning that a model writes into the middle of an answer.

MSI test of 8 December 2026 (qwen3.8:27b via Ollama, thinking switched off): the answer started normally and then went
on with the model's thinking as plain text: "Wait, often in these problems, if the formula isn't given, it's
either:", "*Self-Correction:* In many test scenarios, ...", "*Wait, let me re-read the prompt's instruction:* ...",
"Warten Sie. Schauen wir uns Chunk 7 genauer an.", "*Korrektur:* ...", with cut-off quotes of the instructions
("Never calculate... If a letter gives a period..."). With thinking off, Ollama sends no separate thinking: the model
writes it into the answer itself, without tags.

MidReasoning decides per line of the answer (AnswerSanitizer calls it at every line start once the answer has
begun). A line that begins with a marker of reasoning ("Wait," with words about the task, "*Self-Correction:*",
"Let me re-read", "Moment," / "Warte," with such words, "Selbstkorrektur", ...) starts the reasoning. It goes on:
  - nested under the line that began it (the same list or deeper), when that line was indented;
  - otherwise for each following paragraph or list item that is itself reasoning (talks of "I", "the prompt",
    "Chunk 7", ...);
and ends at the first paragraph that is answer again, or at a line like "**Answer Formulation:**" / "**Ende
Antwort.**", which is dropped itself. "Wait for the letter before you reply." or "Warten Sie ab." stay: an
interjection counts only with a mark after it and with words about the task.
"""
import re

_ITEM = r"^\s*(?:>\s*)*(?:(?:[-*•+]|\d+[.)])\s+)?"
_EM = r"[*_]{0,3}"
# "However, let me re-check", "But wait,", "Aber warte,"
_CONN = r"(?:(?:however|but|so|okay|ok|now|aber|doch|also|اما|ولی)\s*,?\s+)?"

# "Wait," "*Wait*," "Moment," "Warten Sie." "Hmm," ...: reasoning only with words about the task (_CUE) after them
_INTERJECTION = re.compile(
    _ITEM + _EM + _CONN + r"(?:wait|hold on|hmm+|moment|warte|warten sie|augenblick|"
    r"صبر\s*کن(?:ید)?|等等|等一下)"
    + _EM + r"(?=\s*[,.;:!?…—–\-،，。]|\s*$)", re.I)
# ...the same, when it is all there is of the unit so far ("Warten Sie."): the next sentence decides
_BARE = re.compile(_INTERJECTION.pattern + r"\s*[,.;:!?…—–\-،，。]?[*_\s]*$", re.I)

# labels and phrases that are reasoning by themselves
_LABEL = re.compile(
    _ITEM + r"(?:"
    # "*Self-Correction:*", "Selbstkorrektur:" (any emphasis)
    + _EM + r"(?:(?:self[- ]?correction|selbst-?korrektur)\b|خود\s*اصلاحی|"
    r"اصلاح\s*به\s*خود|自我(?:修正|纠正))|"
    # "*Correction based on ...:*", "*Korrektur:*", "*Re-reading closely:*": only as an italic label (a "**Correction:**"
    # in bold may be the answer to "correct my text")
    r"(?:\*(?!\*)|_(?!_))(?:correction|korrektur|re-?reading|rereading|wartung|"
    r"تصحیح|اصلاح)\b[^*_\n]{0,60}[*_]|"
    # "Let me re-read", "Actually, looking at", "Re-reading the prompt", "Lassen Sie mich die Passagen erneut prüfen"
    + _EM + _CONN + r"(?:let(?: me|'s| us) (?:re-?read|re-?check|double[- ]check|check again|look again|reconsider|"
    r"re-?examine|re-?evaluate)|actually,? (?:looking|re-?reading|checking|wait|let me|i (?:missed|need|should|must))|"
    r"re-?reading\b[^\n]{0,40}:|re-?reading (?:the |my )?(?:prompt|instructions?|question|text|passages?|context|"
    r"chunks?|documents?)|lass(?:en sie)? (?:mich|uns)\b[^\n.]{0,50}\b(?:erneut|nochmal|noch einmal|genauer)|"
    r"بگذار(?:ید)? (?:دوباره|مجدد)|"
    r"让我(?:再|重新))|"
    # the model's outline of its own answer
    + _EM + r"(?:(?:answer|response) (?:structure|outline|plan)|antwortstruktur|zusammenfassung für die antwort|"
    r"final check)" + _EM + r"\s*:)", re.I)

# the end of the reasoning: the line goes, what follows is answer again
_END = re.compile(_ITEM + r"[*_#\s]*(?:(?:strict |final |draft )?answer formulation|ende (?:der )?antwort|"
                  r"end of (?:my )?(?:reasoning|thinking))[\s.:*_]*$", re.I)

# words about the task, the prompt and the model itself
_CUE = re.compile(
    r"\b(?:i|i'm|i've|i'll|i'd|me|my|let's|let me|we)\b|\bthe (?:prompt|system prompt|instructions?|user|question|"
    r"rules|constraints)\b|\bprompt's\b|\b(?:chunks?|rag|passages?|re-?read\w*|double[- ]check|these problems|"
    r"this problem|is there a chance)\b|"
    r"\b(?:ich|mich|mir|wir|uns|schauen wir|anweisung\w*|vorgabe\w*|passagen?|erneut|nochmal|noch einmal|"
    r"übersehen)\b|"
    r"(?<!\w)(?:من|بگذارید|بگذار|"
    r"دستورالعمل\w*|پرامپت|"
    r"دوباره|مجدد)(?!\w)|"
    r"我|让我|提示词|指令", re.I)

_LIST = re.compile(r"^\s*(?:>\s*)*(?:[-*•+]|\d+[.)])\s+")

# what the model says before it quotes its instructions ("because the instructions say:")
INTRO = re.compile(r"(?:\b(?:instructions?|system prompt|prompt|rules|guidelines|anweisung\w*|vorgabe\w*|regeln)\b|"
                   r"دستورالعمل|指令|提示)"
                   r"[^\n]{0,40}:[*_\s]*$", re.I)
_OPENERS, _CLOSERS = "\"“„«", "\"”“»"
QUOTED = re.compile("[" + _OPENERS + "]([^" + _OPENERS + _CLOSERS + "\n]{3,400})(?:[" + _CLOSERS + "]|$)")
ELLIPSIS = re.compile(r"\.{2,}|…")
# a piece cut off with "...": more of it may follow on the line
CUT_OFF = re.compile(r"(?:\.{2,}|…)[\"”“»*_\s]*$")
PIECES = re.compile(r"\.{2,}|…|[" + _OPENERS + _CLOSERS + "]")


def quote_open(text: str) -> bool:
    """A quote of the text is still open at its end ("..." and „..." alike)."""
    inside = False
    for ch in text:
        if inside and ch in _CLOSERS:
            inside = False
        elif not inside and ch in _OPENERS:
            inside = True
    return inside


def starts_quote(text: str) -> bool:
    return text.lstrip(" *_")[:1] in _OPENERS


def _indent(line: str) -> int:
    line = line.expandtabs(4)
    return len(line) - len(line.lstrip(" "))


def is_marker(line: str) -> bool:
    if _LABEL.match(line):
        return True
    m = _INTERJECTION.match(line)
    return bool(m) and bool(_CUE.search(line[m.end():]))


def is_bare(unit: str) -> bool:
    """The unit is only an interjection ("Warten Sie."): the sentence after it decides."""
    return bool(_BARE.match(unit))


class MidReasoning:
    def __init__(self):
        self.active = False      # inside reasoning that began in the middle of the answer
        self.indent = 0          # the indentation of the line that began it
        self.blank = True        # a blank line came before this line
        self.block_indent = 0    # the first line of the current paragraph or list item
        self.block_item = False
        self.block_drop = False  # the current paragraph or list item is reasoning

    def blank_line(self):
        self.blank = True

    def line(self, text: str) -> bool:
        """At the start of a line (text: the line so far): True when the line is reasoning."""
        indent, item = _indent(text), bool(_LIST.match(text))
        new = (self.blank or indent < self.block_indent
               or (item and self.block_item and indent <= self.block_indent))
        self.blank = False
        if _END.match(text):
            self.active = self.block_drop = False
            self.block_indent, self.block_item = indent, item
            return True
        if is_marker(text):
            # also inside a list item ("*   *Correction ...:*" under "*   **Deadline:**")
            self.indent = min(self.indent, indent) if self.active else indent
            self.active = self.block_drop = True
            self.block_indent, self.block_item = indent, item
            return True
        if not new:
            return self.block_drop
        self.block_indent, self.block_item = indent, item
        if self.active and (indent > self.indent or (indent == self.indent and self.indent > 0)
                            or _CUE.search(text)):
            self.block_drop = True
        else:
            self.active = self.block_drop = False
        return self.block_drop
