"""Quotations in an answer that are not in the documents (MSI night test of 2.3.0, N44).

A model can write a quotation that sounds like the book and present it as the document's words: "his wife, a very
fat, very good-natured woman, named Houck" was given as a quote from Moby-Dick, chapter 3, with the book's pages as
sources, but no page of the book contains it. After an answer is written, every quotation in it is looked up in the
passages the answer was given (and the summaries); one that is not there is shown to the user with a warning.
Rules only, no model call.
"""
import re
from difflib import SequenceMatcher
from typing import Iterable, List

# “…”  "…"  „…“  «…»  »…«  ‚…‘  '…' is left out: apostrophes ("Ahab's") would open false quotations
QUOTE = re.compile(r'“([^”]{12,})”|"([^"\n]{12,})"|„([^“”\n]{12,})[“”]|«([^»]{12,})»|»([^«]{12,})«|‚([^‘’\n]{12,})[‘’]')
ELLIPSIS = re.compile(r"\.\s?\.\s?\.|…|\[\s*\.\.\.\s*\]")


def _removed() -> re.Pattern:
    """The bracket the app puts in place of a phone number or link of a scam message (scam_contacts.py), in any of the
    ten languages. Kit 2.8.1 (Topol, zh Q8): the answer quoted the scam SMS, its link became that bracket, and the
    quotation was then called not found in the documents. The words on both sides of it are checked, each on its own,
    as on both sides of "..."."""
    from app.services.scam_contacts import TEXTS
    return re.compile("|".join(re.escape(b) for b in sorted({t[0] for t in TEXTS.values()}, key=len, reverse=True)))


REMOVED = _removed()
GAP = re.compile(ELLIPSIS.pattern + "|" + REMOVED.pattern)
WORD = re.compile(r"\w+", re.UNICODE)
MIN_WORDS = 6          # shorter quotations are names, titles or labels
MIN_SEGMENT_WORDS = 4  # a piece between "..." that is checked on its own
MATCH = 0.85           # share of a piece's words that must stand in the passages in one run


def _words(text: str) -> List[str]:
    return [w.lower() for w in WORD.findall(text or "")]


# code (```…``` and `…`) is never a quotation of a document: workflow names, paths, fields
CODE = re.compile(r"```.*?```|`[^`\n]*`", re.S)
# bold markdown inside a quotation is the answer's own emphasis, not the document's words
BOLD = re.compile(r"\*\*|__")


def quotations(answer: str) -> List[str]:
    out = []
    for m in QUOTE.finditer(CODE.sub(" ", answer or "")):
        quote = BOLD.sub("", next(g for g in m.groups() if g)).strip()
        if len(_words(quote)) >= MIN_WORDS and quote not in out:
            out.append(quote)
    return out


def _found(piece: List[str], passages: List[List[str]], joined: List[str]) -> bool:
    text = " ".join(piece)
    if any(text in j for j in joined):
        return True
    need = MATCH * len(piece)
    for words in passages:
        m = SequenceMatcher(None, piece, words, autojunk=False).find_longest_match(0, len(piece), 0, len(words))
        if m.size >= need:
            return True
    return False


def unverified(answer: str, passages: Iterable[str], known: Iterable[str] = ()) -> List[str]:
    """The quotations of the answer whose words are not in the passages (each piece between "..." checked).

    Only for an answer given from documents: without passages (a chat with n8n, a tool result) nothing is checked.
    Topol, 16 Dec 2026 (de/en/fa): in n8n chats the note listed workflow names, status lines, file names and bold
    text as if they were quotations of documents. known: other texts of the turn (a tool result): a quotation that
    stands in one of them is that tool's value, not a document's."""
    texts = [p for p in passages if p and p.strip()]
    from app.services import harness_switches
    if not texts or not harness_switches.on("quote_check"):
        return []
    quotes = quotations(answer)
    own = [" ".join(_words(k)) for k in known if k]
    quotes = [q for q in quotes if not any(" ".join(_words(q)) in k for k in own)]
    if not quotes:
        return []
    words = [_words(p) for p in texts]
    joined = [" ".join(w) for w in words]
    out = []
    for quote in quotes:
        pieces = [_words(p) for p in GAP.split(quote)]
        # all pieces short: the quotation as a whole, but never the app's own bracket (its longest piece instead)
        pieces = [p for p in pieces if len(p) >= MIN_SEGMENT_WORDS] or (
            [max(pieces, key=len)] if REMOVED.search(quote) else [_words(quote)])
        if not all(_found(p, words, joined) for p in pieces):
            out.append(quote)
    return out
