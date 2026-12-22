"""The title of a chat in the chat list: its first question (or task), in one line, without a list mark in front, cut
at a word boundary with an ellipsis (2.8 rc2: titles were cut in the middle of a word, and one began with a stray
bullet of a pasted list item). The same rule is in frontend/src/utils/webTask.js (chatTitleOf)."""
import re

LIMIT = 50
# a bullet in front ("\u2022 question"), also without a space; a Markdown mark or a number of a list only with one
_LIST_MARK = re.compile(r"^(?:[\u2022\u25cf\u25e6\u2023\u2043\u00b7\u30fb\u25aa\u25a0]+\s*|(?:[*>#-]+|\d{1,3}[.)])\s+)")
_TRAILING = " ,.;:-\u060c\u061b"


def chat_title(text, limit: int = LIMIT) -> str:
    one = " ".join(str(text or "").split())
    while True:
        cleaned = _LIST_MARK.sub("", one, count=1).strip()
        if cleaned == one:
            break
        one = cleaned
    if len(one) <= limit:
        return one
    cut = one[:limit]
    space = cut.rfind(" ")
    if space >= limit // 2:  # a very long first word is cut where it must be
        cut = cut[:space]
    return cut.rstrip(_TRAILING) + "\u2026"
