"""The sections of a chat's running summary (chat_compaction.py): reading them, writing them and keeping them short.

The model writes "HEADING" lines and "- " lines below them. Small models number the headings, set them in bold or write
on the same line; some stop in the middle. Everything here is plain text work, no model call."""
import re

from app.services import context_budget

STANDING, WARNINGS, FACTS = "STANDING INSTRUCTIONS", "WARNINGS", "FACTS THE USER GAVE"
SECTIONS = (STANDING, WARNINGS, FACTS, "GOALS", "DECISIONS AND AGREEMENTS", "DOCUMENTS AND FILES", "OPEN QUESTIONS")
# what goes first when a summary is too long; warnings and standing instructions never do
LEAST_FIRST = ("OPEN QUESTIONS", "GOALS", "DECISIONS AND AGREEMENTS", "DOCUMENTS AND FILES", FACTS)
MIN_TOKENS, MAX_TOKENS, WINDOW_SHARE = 1000, 3000, 0.15   # the room of a summary: a share of the model's window
LINE_MAX_CHARS = 600

# "nothing in this section", as models write it in the ten languages (Arabic and Persian escaped)
_NONE = {"none", "nothing", "n/a", "-", "keine", "keiner", "keines", "nichts", "aucun", "aucune", "rien", "ninguno", "ninguna",
         "nada", "nessuno", "nessuna", "niente", "yok", "hi\u00e7biri", "\u65e0", "\u6ca1\u6709", "\u306a\u3057", "\u7279\u306b\u306a\u3057",
         "\u0644\u0627 \u064a\u0648\u062c\u062f", "\u0644\u0627 \u0634\u064a\u0621", "\u0647\u06cc\u0686",
         "\u0646\u062f\u0627\u0631\u062f", "\u0645\u0648\u0631\u062f\u06cc \u0646\u06cc\u0633\u062a"}
_NUMBERED = re.compile(r"^\d{1,2}\s*[.)]\s*")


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
            item = line.lstrip("-*\u2022 ").strip()
            if item and not is_none(item) and item not in out[current]:
                out[current].append(item)
    return out


def write(sections: dict) -> str:
    return "\n".join(f"{name}:\n" + "\n".join(f"- {i}" for i in sections.get(name) or ["none"]) for name in SECTIONS)


def room(window) -> int:
    """Tokens a summary may take in a window: it is never cut from the prompt, so a small window gets a short one."""
    return int(min(MAX_TOKENS, max(MIN_TOKENS, (window or context_budget.DEFAULT_CONTEXT) * WINDOW_SHARE)))


def shorten(sections: dict, tokens: int, chars: int) -> int:
    """Lines leave the sections until they fit: the oldest of the least important section first. Returns how many."""
    def fits():
        text = write(sections)
        return len(text) <= chars and context_budget.estimate_tokens(text) <= tokens
    for name, lines in sections.items():
        sections[name] = [ln if len(ln) <= LINE_MAX_CHARS else ln[:LINE_MAX_CHARS].rsplit(" ", 1)[0] + " \u2026" for ln in lines]
    gone = 0
    for name in LEAST_FIRST:
        while sections.get(name) and not fits():
            sections[name].pop(0)
            gone += 1
    return gone
