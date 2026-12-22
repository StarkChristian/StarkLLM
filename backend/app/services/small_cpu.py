"""Shorter document text for a small PC without a graphics card (the "small CPU" profile).

Test PC with 8 GB and no graphics card, 22 Dec 2026 (qwen3:4b-instruct and gemma3:4b, eleven documents): two of three
answers about the documents took 160 to 200 seconds although the model was loaded; a question that three documents
answered took 117 seconds. The processor reads a prompt at a few dozen tokens per second, so the time is the length of
the prompt, and most of the prompt was document text: the best passages, their neighbouring pieces up to 7000
characters, and up to 4000 characters of the knowledge base (Persian text is about three times as many tokens per
character as English).

On such a PC (`active`) the document text of one answer is at most PASSAGE_TOKENS estimated tokens
(context_budget.estimate_tokens, by script), workspace and knowledge base together:

- at most MAX_PASSAGES passages of each, the search's best first; a passage with an exact code of the question or with
  a number the question names always comes before the others;
- a passage that says what an earlier one says is left out (the same file in the workspace and in the knowledge base);
- the passage that does not fit whole is shortened sentence by sentence: sentences with a number of the question,
  with a word of the question and with any number (amounts, dates, reference numbers) stay first. No sentence is cut
  in the middle, so an amount or a date is never half there;
- the whole workspace is only read when it fits in that budget, and the neighbouring pieces only fill what is left.

Everything here looks at data, never at the wording of a language. A PC with a graphics card of its own, a Mac with
Apple Silicon, a PC with more memory and every cloud provider get what they got before.
"""
import logging
import os
import re
from typing import Dict, List, Optional, Tuple

from app.services import context_budget

logger = logging.getLogger(__name__)

GIB = 1024 ** 3
RAM_MAX = 12 * GIB         # "8 GB" and "12 GB" PCs; with 16 GB the larger models and windows are in use
PASSAGE_TOKENS = 1800      # document text of one answer: workspace and knowledge base together
KB_SHARE = 0.4             # of it for the knowledge base when both have passages
MAX_PASSAGES = 12          # per collection; short passages: the tokens decide, not the number
HEADER_TOKENS = 12         # "[Document: name (Page n)]" in front of every passage (retrieval_plan.PIECE_HEADER_TOKENS)
MIN_PIECE_TOKENS = 60      # less room than this: the next passage is left out, not shortened to a stub
ENV = "STARKLLM_SMALL_CPU"  # "1": always, "0": never (test PCs and the tests)

_DIGITS = re.compile(r"\d+")
_WORD = re.compile(r"[^\W\d_]{4,}")
# the end of a sentence in Latin, Arabic-script and CJK text, or a line break (as rag_service._compress_context)
_SENTENCE = re.compile(r"(?<=[.?!\u061f\u06d4])\s+|(?<=[\u3002\uff01\uff1f])\s*|\s*\n\s*")


def is_small(hw: Optional[dict]) -> bool:
    """The PC answers on its processor and has little memory: no graphics card of its own, no Apple Silicon, and at
    most RAM_MAX of memory. False when the memory is not known."""
    from app.services import model_fit
    hw = hw or {}
    ram = hw.get("ram_total") or 0
    if not ram or ram > RAM_MAX:
        return False
    return not (model_fit.graphics_card(hw) or model_fit.unified_graphics(hw))


def active(provider: Optional[str] = None, base_url: Optional[str] = None) -> bool:
    """The profile holds for this answer: the local Ollama on a small PC (is_small). Never raises."""
    if (provider or "ollama") != "ollama" or base_url:
        return False
    forced = os.environ.get(ENV)
    if forced in ("0", "1"):
        return forced == "1"
    try:
        return is_small(context_budget._hardware())
    except Exception as e:  # the hardware unknown: as every PC before
        logger.debug(f"small CPU profile: hardware unknown ({type(e).__name__})")
        return False


def tokens(text) -> int:
    return context_budget.estimate_tokens(text)


def numbers(text) -> set:
    """The numbers of two and more digits in text, in Latin digits (Persian and Arabic-Indic digits are read too)."""
    return {str(int(n)) if len(n) < 15 else n for n in _DIGITS.findall(str(text or "")) if len(n) >= 2}


def _words(text) -> set:
    return {w.casefold() for w in _WORD.findall(str(text or ""))}


def _key(text) -> str:
    return "".join(c for c in str(text or "").casefold() if c.isalnum())


def must_keep(passage: Dict, question_numbers: set) -> bool:
    """The search found an exact code of the question in it, or it holds a number the question names."""
    return bool(passage.get("_exact_code")
                or (question_numbers and question_numbers & numbers(passage.get("content"))))


def shorten(text: str, budget: int, question: str = "") -> str:
    """Whole sentences of text within budget tokens, in their order: first those with a number of the question, then
    with a word of the question, then with any number, then the rest from the beginning. "" when not one fits."""
    text = str(text or "")
    if tokens(text) <= budget:
        return text
    asked_numbers, asked_words = numbers(question), _words(question)
    parts = [p.strip() for p in _SENTENCE.split(text) if p and p.strip()]

    def weight(sentence: str) -> int:
        own = numbers(sentence)
        return ((4 if asked_numbers & own else 0) + (2 if asked_words & _words(sentence) else 0)
                + (1 if _DIGITS.search(sentence) else 0))

    keep, used = set(), 0
    for i in sorted(range(len(parts)), key=lambda i: (-weight(parts[i]), i)):
        cost = tokens(parts[i]) + 1
        if used + cost <= budget:
            keep.add(i)
            used += cost
    out, last = [], -1
    for i in sorted(keep):
        if out and i != last + 1:
            out.append("[...]")
        out.append(parts[i])
        last = i
    return "\n".join(out)


def without_repeats(results: List[Dict], seen: Optional[List[str]] = None) -> List[Dict]:
    """results without a passage whose text an earlier one (or one of `seen`) already holds; `seen` grows."""
    seen = [] if seen is None else seen
    out = []
    for r in results or []:
        key = _key(r.get("content"))
        if key and any(key in s for s in seen):
            continue
        if key:
            seen.append(key)
        out.append(r)
    return out


def fit(results: List[Dict], question: str, budget: int, limit: int = MAX_PASSAGES) -> List[Dict]:
    """At most `limit` of the passages within budget tokens, in the order they came in. Chosen in this order: the
    passages that must stay (must_keep), then the others as the search ranked them. The one that does not fit whole
    is shortened (shorten); the search's fields of a passage are kept."""
    asked = numbers(question)
    order = sorted(range(len(results or [])), key=lambda i: (not must_keep(results[i], asked), i))
    kept: Dict[int, Dict] = {}
    used = 0
    for i in order:
        if len(kept) >= limit:
            break
        r = results[i]
        text = r.get("content") or ""
        cost = tokens(text) + HEADER_TOKENS
        if used + cost <= budget:
            kept[i] = r
            used += cost
            continue
        room = budget - used - HEADER_TOKENS
        if room < MIN_PIECE_TOKENS:
            continue  # a shorter passage further down may still fit whole
        short = shorten(text, room, question)
        if short:
            kept[i] = {**r, "content": short, "_raw_chars": r.get("_raw_chars", len(text))}
            if r.get("for_model"):
                kept[i]["for_model"] = shorten(r["for_model"], room, question) or short
            used += tokens(short) + HEADER_TOKENS
    return [kept[i] for i in sorted(kept)]


def fit_both(ws: List[Dict], kb: List[Dict], question: str, budget: int = PASSAGE_TOKENS,
             ws_limit: Optional[int] = None) -> Tuple[List[Dict], List[Dict]]:
    """(workspace passages, knowledge base passages) within budget tokens together. The knowledge base gets at most
    KB_SHARE of it while the workspace has passages, and what the workspace leaves free. ws_limit: another number of
    workspace passages than MAX_PASSAGES."""
    seen: List[str] = []
    ws = without_repeats(ws, seen)
    kb = without_repeats(kb, seen)
    kb_need = sum(tokens(r.get("content")) + HEADER_TOKENS for r in kb[:MAX_PASSAGES])
    ws = fit(ws, question, budget - (min(kb_need, int(budget * KB_SHARE)) if ws else 0), ws_limit or MAX_PASSAGES)
    kb = fit(kb, question, budget - used_tokens(ws))
    return ws, kb


def used_tokens(results: List[Dict]) -> int:
    return sum(tokens(r.get("for_model") or r.get("content")) + HEADER_TOKENS for r in results or [])


def neighbour_chars(ws: List[Dict], kb: List[Dict], budget: int = PASSAGE_TOKENS) -> int:
    """How many characters the workspace passages may have with their neighbouring pieces (neighbours.with_neighbours
    counts characters): what they have now and what the budget leaves free, at their own characters per token."""
    chars = sum(len(r.get("content") or "") for r in ws or [])
    used = sum(tokens(r.get("content")) for r in ws or [])
    free = max(0, budget - used_tokens(ws) - used_tokens(kb))
    return chars + int(free * (chars / used if used else 1.0))
