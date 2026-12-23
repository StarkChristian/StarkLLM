"""The sections of a chat's running summary (chat_compaction.py): reading them, writing them and keeping them short.

The model writes "HEADING" lines and "- " lines below them. Small models number the headings, set them in bold or write
on the same line; some stop in the middle. Everything here is plain text work, no model call."""
import re

from app.services import context_budget

STANDING, WARNINGS, FACTS = "STANDING INSTRUCTIONS", "WARNINGS", "FACTS THE USER GAVE"
SECTIONS = (STANDING, WARNINGS, FACTS, "GOALS", "DECISIONS AND AGREEMENTS", "DOCUMENTS AND FILES", "OPEN QUESTIONS")
# what goes first when a summary is too long; warnings and standing instructions never do
LEAST_FIRST = ("OPEN QUESTIONS", "GOALS", "DECISIONS AND AGREEMENTS", "DOCUMENTS AND FILES", FACTS)
BACK_FIRST = ("DECISIONS AND AGREEMENTS", FACTS, "DOCUMENTS AND FILES", "GOALS", "OPEN QUESTIONS")
MIN_TOKENS, MAX_TOKENS, WINDOW_SHARE = 450, 3000, 0.15   # the room of a summary: a share of the model's window
LINE_MAX_CHARS = 600

# "nothing in this section", as models write it in the ten languages (Arabic and Persian escaped)
_NONE = {"none", "nothing", "n/a", "-", "keine", "keiner", "keines", "nichts", "aucun", "aucune", "rien", "ninguno", "ninguna",
         "nada", "nessuno", "nessuna", "niente", "yok", "hi\u00e7biri", "\u65e0", "\u6ca1\u6709", "\u306a\u3057", "\u7279\u306b\u306a\u3057",
         "\u0644\u0627 \u064a\u0648\u062c\u062f", "\u0644\u0627 \u0634\u064a\u0621", "\u0647\u06cc\u0686",
         "\u0646\u062f\u0627\u0631\u062f", "\u0645\u0648\u0631\u062f\u06cc \u0646\u06cc\u0633\u062a"}
_NUMBERED = re.compile(r"^\d{1,2}\s*[.)]\s*")
# several items written behind one another: "- a. - b. - c"
_NEXT_ITEM = re.compile(r"\s+[-\u2022]\s+(?=\S)")
_SENTENCE_END = re.compile(r"(?<=[.!?\u061f\u06d4;\u061b])\s+|(?<=[\u3002\uff01\uff1f\uff1b])")
ITEM_MIN_CHARS, ONE_LINE_CHARS = 15, 120


def _heading(line: str):
    """(section, the rest of the line) when the line is or starts with a heading, else None."""
    bare = _NUMBERED.sub("", line.strip().strip("*# ")).strip("*# ")
    head, colon, rest = bare.partition(":")
    head = head.strip("*# ").upper()
    if head in SECTIONS and (colon or not rest):
        return head, rest.strip("* ").strip()
    return None


def is_none(item: str) -> bool:
    return item.strip().lower().strip(".\u3002()") in _NONE


def _whole(part: str) -> bool:
    """No quotation or bracket is left open: a dash inside one does not begin an item."""
    return part.count('"') % 2 == 0 and all(part.count(a) == part.count(b) for a, b in ("()", "\u00ab\u00bb")) \
        and part.count("\u201e") + part.count("\u201d") <= 2 * part.count("\u201c") and part.count("\u201c") <= part.count("\u201e") + part.count("\u201d")


def _items(line: str, beside_heading: bool) -> list:
    """The items of one line. Models write a whole section in one line at times; each item counts on its own then. A
    dash begins an item after a full stop, and in a long line right behind the heading ("Berlin - Hamburg" is one item)."""
    whole = line.lstrip("-*\u2022 ").strip()
    parts = [p.strip() for p in _NEXT_ITEM.split(whole)]
    if len(parts) < 2 or min(map(len, parts)) < ITEM_MIN_CHARS or not all(map(_whole, parts)):
        return [whole]
    ended = all(p[-1] in ".!?\u061f\u06d4\u3002\uff01\uff1f" for p in parts[:-1])
    return parts if ended or (beside_heading and len(line) > ONE_LINE_CHARS) else [whole]


def _pieces(line: str) -> list:
    """A line too long for one, in pieces that end with a sentence; only a single sentence that is too long is cut."""
    if len(line) <= LINE_MAX_CHARS:
        return [line]
    out = [""]
    for part in _SENTENCE_END.split(line):
        if out[-1] and len(out[-1]) + len(part) >= LINE_MAX_CHARS:
            out.append("")
        out[-1] = f"{out[-1]} {part}".strip()
    return [p if len(p) <= LINE_MAX_CHARS else p[:LINE_MAX_CHARS].rsplit(" ", 1)[0] + " \u2026" for p in out if p]


def read(summary: str) -> dict:
    """{section: [lines]} of a summary; a section the text does not name is missing, an empty one is []."""
    out, current = {}, None
    for raw in str(summary or "").splitlines():
        line = raw.strip()
        head = _heading(line)
        if head:
            current, line = head
            out.setdefault(current, [])
        if current and line:
            for item in _items(line, bool(head)):
                if item and not is_none(item) and item not in out[current]:
                    out[current].append(item)
    return out


def starts_again(summary: str):
    """Where the model begins to write the summary once more: its first heading a second time, or any heading a third
    time. None when it does not. A second block without the first heading may still bring lines of its own."""
    seen, first, at = {}, None, 0
    for line in str(summary or "").splitlines(keepends=True):
        head = _heading(line)
        if head:
            first = first or head[0]
            seen[head[0]] = seen.get(head[0], 0) + 1
            if seen[head[0]] > (1 if head[0] == first else 2):
                return at
        at += len(line)
    return None


def without_cut_end(summary: str) -> str:
    """A summary that stopped at the length limit, without the item it was writing."""
    text = str(summary or "")
    if text.endswith("\n"):
        return text
    return text[:max(text.rfind("\n"), max((m.start() for m in _NEXT_ITEM.finditer(text)), default=-1), 0)]


def write(sections: dict) -> str:
    return "\n".join(f"{name}:\n" + "\n".join(f"- {i}" for i in sections.get(name) or ["none"]) for name in SECTIONS)


def room(window) -> int:
    """Tokens a summary may take in a window: it is never cut from the prompt, so a small window gets a short one."""
    return int(min(MAX_TOKENS, max(MIN_TOKENS, (window or context_budget.DEFAULT_CONTEXT) * WINDOW_SHARE)))


def shorten(sections: dict, tokens: int, chars: int) -> int:
    """Lines leave the sections until they fit: the oldest of the least important section first. A long line that went
    leaves room behind it: the short ones that fit there come back, the decisions first and the newest of each ("the user
    takes the second offer" had gone for a list of prices); no doubtful figure, no heading. Returns how many are gone."""
    def fits():
        text = write(sections)
        return len(text) <= chars and context_budget.estimate_tokens(text) <= tokens
    for name, lines in sections.items():
        sections[name] = [p for ln in lines for p in _pieces(ln)]
    gone = []
    for name in LEAST_FIRST:
        while sections.get(name) and not fits():
            gone.append((name, sections[name].pop(0)))
    back = 0
    for name, line in sorted(reversed(gone), key=lambda g: BACK_FIRST.index(g[0])):
        if "(?)" in line or line.endswith((":", "\uff1a")):
            continue
        sections[name].insert(0, line)
        if fits():
            back += 1
        else:
            sections[name].pop(0)
    return len(gone) - back
