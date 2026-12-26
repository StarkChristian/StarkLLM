"""Shorter document text for a small PC without a graphics card (the "small CPU" profile).

Test PC with 8 GB and no graphics card, 22 Dec 2026 (qwen3:4b-instruct and gemma3:4b, eleven documents): two of three
answers about the documents took 160 to 200 seconds although the model was loaded; a question that three documents
answered took 117 seconds. The processor reads a prompt at a few dozen tokens per second, so the time is the length of
the prompt, and most of the prompt was document text: the best passages, their neighbouring pieces up to 7000
characters, and up to 4000 characters of the knowledge base (Persian text is about three times as many tokens per
character as English).

On such a PC (`active`) the document text of one answer is at most passage_tokens(window) estimated tokens
(context_budget.estimate_tokens, by script), workspace and knowledge base together: PASSAGE_TOKENS in a window below
16384, LARGE_WINDOW_TOKENS in a window of 16384 and more. There the old plan read up to 24 passages, and with 1800
tokens the passage with the answer was left out more often than before (tests/test_small_cpu.py, Persian 10/11 ->
7/11); choosing the sentences by words, by the stand-in embedding or per document did not bring it back, more room
did (from 3400 tokens on).

- a passage with an exact code of the question or with a number the question names stays whole;
- a passage that says what an earlier one says is left out (the same file in the workspace and in the knowledge base);
- when the passages do not fit, every passage is shortened sentence by sentence instead of leaving the lower ranked
  ones out: sentences with a number of the question, with a word of the question and with any number (amounts,
  dates, reference numbers) stay first, over all passages. No sentence is cut in the middle, so an amount or a date
  is never half there;
- the whole workspace is only read when it fits in that budget; the neighbouring pieces are added as before and
  shortened with the passages (fit_workspace).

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
LARGE_WINDOW = 16384       # from this window on the old plan read up to 24 passages ...
LARGE_WINDOW_TOKENS = 3600  # ... and the document text gets twice the room (still far below the old 4600 to 10000)
KB_SHARE = 0.4             # of it for the knowledge base when both have passages
MAX_PASSAGES = 24          # per collection (retrieval_plan.MAX_LOCAL_PASSAGES): the tokens decide, not the number
HEADER_TOKENS = 12         # "[Document: name (Page n)]" in front of every passage (retrieval_plan.PIECE_HEADER_TOKENS)
MIN_PIECE_TOKENS = 60      # less room than this: the next passage is left out, not shortened to a stub
ENV = "STARKLLM_SMALL_CPU"  # "1": always, "0": never (test PCs and the tests)

_DIGITS = re.compile(r"\d+")
_WORD = re.compile(r"[^\W\d_]{3,}")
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


# The chat model stays loaded between questions (2.10, fix F3 of docs/design/speed-and-routing-2.10.md). Ollama unloads a
# model 5 minutes after its last request, and model_stay.py asks for more only while memory is not short, which on these
# PCs it mostly is. A cold load on the processor (no memory mapping there) and the prompt read again then came on top of
# every question after a pause. The hold is a wish, not a lock: Ollama still unloads the model when another one needs the
# memory.
CHAT_HOLD = "30m"


def hold(model: Optional[str]) -> dict:
    """{"keep_alive": CHAT_HOLD} for a request to a model the chats use, on a small PC, to the Ollama on this PC; else {}.
    Never raises."""
    try:
        from app.core import netguard
        from app.services import model_window
        from app.services.llm_service import llm_service, on_this_pc
        if (model and model_window.used_by_chats(model) and not netguard.is_cloud_model(model)
                and on_this_pc(llm_service.base_url) and active()):
            return {"keep_alive": CHAT_HOLD}
    except Exception as e:  # pragma: no cover - the hold must never cost the answer
        logger.debug(f"chat model not held: {type(e).__name__}")
    return {}


def passage_tokens(window: Optional[int] = None) -> int:
    """The tokens of document text for one answer in this window (PASSAGE_TOKENS when the window is unknown)."""
    return LARGE_WINDOW_TOKENS if (window or 0) >= LARGE_WINDOW else PASSAGE_TOKENS


def tokens(text) -> int:
    return context_budget.estimate_tokens(text)


def numbers(text) -> set:
    """The numbers of two and more digits in text, in Latin digits (Persian and Arabic-Indic digits are read too)."""
    return {str(int(n)) if len(n) < 15 else n for n in _DIGITS.findall(str(text or "")) if len(n) >= 2}


def _words(text) -> set:
    return {w.casefold() for w in _WORD.findall(str(text or ""))}


def _shares_word(asked: set, text) -> bool:
    """A word of text is a word of the question, or one begins with the other ("dog" and "dogs", in any language)."""
    own = _words(text)
    return bool(asked & own) or any(a.startswith(w) or w.startswith(a) for a in asked for w in own)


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
        return ((4 if asked_numbers & own else 0) + (2 if _shares_word(asked_words, sentence) else 0)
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


def _sentences(text: str) -> List[str]:
    return [p.strip() for p in _SENTENCE.split(str(text or "")) if p and p.strip()]


def _join(parts: List[str], keep: set) -> str:
    out, last = [], -1
    for i in sorted(keep):
        if out and i != last + 1:
            out.append("[...]")
        out.append(parts[i])
        last = i
    return "\n".join(out)


def fit(results: List[Dict], question: str, budget: int, limit: int = MAX_PASSAGES) -> List[Dict]:
    """The first `limit` passages within budget tokens, in the order they came in. When they fit, they are unchanged.
    Otherwise the passages that must stay (must_keep) are taken whole, and of the others the sentences are chosen
    sentence by sentence: with a number of the question, with a word of the question, with any number, then the rest.
    Every passage first gets the same share of the budget for its best sentences, then the better ranked passages
    get what is left. So a passage far down the list keeps its sentence about the question instead of being left out
    whole; no sentence is cut. The search's fields of a passage are kept."""
    results = list(results or [])[:limit]
    if sum(tokens(r.get("content")) + HEADER_TOKENS for r in results) <= budget:
        return results
    asked_numbers, asked_words = numbers(question), _words(question)
    whole, used = set(), 0
    for i, r in enumerate(results):
        cost = tokens(r.get("content")) + HEADER_TOKENS
        if must_keep(r, asked_numbers) and used + cost <= budget:
            whole.add(i)
            used += cost
    parts = {i: _sentences(r.get("content")) for i, r in enumerate(results) if i not in whole}

    # a word of the question that most passages hold (a filler word, the name of the sender in every letter) says
    # little about which sentence answers: it counts less the more passages have it
    def has(word: str, own: set) -> bool:
        return word in own or any(word.startswith(w) or w.startswith(word) for w in own)

    passage_words = {i: _words(results[i].get("content")) for i in parts}
    rare = {a: max(0.0, 1 - 2 * sum(has(a, w) for w in passage_words.values()) / max(1, len(parts))) for a in asked_words}

    def weight(sentence: str) -> float:
        own = _words(sentence)
        return ((4 if asked_numbers & numbers(sentence) else 0) + (1 if _DIGITS.search(sentence) else 0)
                + 2 * sum(r for a, r in rare.items() if r and has(a, own)))

    keep: Dict[int, set] = {}
    weights = {(i, j): weight(parts[i][j]) for i in parts for j in range(len(parts[i]))}

    def take(i: int, j: int, room: int) -> int:
        cost = tokens(parts[i][j]) + 1 + (0 if i in keep else HEADER_TOKENS)
        if j in keep.get(i, ()) or cost > room:
            return 0
        keep.setdefault(i, set()).add(j)
        return cost

    # every passage first gets its fair share, its best sentences first: one long or well ranked document does not
    # take the budget of the others. Then what is left, over all passages.
    share = (budget - used) // max(1, len(parts))
    for i in parts:
        mine = 0
        for j in sorted(range(len(parts[i])), key=lambda j: (-weights[(i, j)], j)):
            mine += take(i, j, min(share - mine, budget - used - mine))
        used += mine
    for i, j in sorted(weights, key=lambda ij: (-weights[ij], ij[0], ij[1])):
        used += take(i, j, budget - used)
    out = []
    for i, r in enumerate(results):
        if i in whole or (i in keep and len(keep[i]) == len(parts[i])):
            out.append(r)
        elif i in keep:
            text = r.get("content") or ""
            short = {**r, "content": _join(parts[i], keep[i]), "_raw_chars": r.get("_raw_chars", len(text))}
            if r.get("for_model"):
                short["for_model"] = shorten(r["for_model"], tokens(short["content"]), question) or short["content"]
            out.append(short)
    return out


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


def fit_workspace(ws: List[Dict], kb: List[Dict], question: str, budget: int = PASSAGE_TOKENS) -> List[Dict]:
    """The workspace passages, with their neighbouring pieces (chat.py), within what the knowledge base passages
    leave of the budget. Done after the neighbours were added: the answer is often in the piece next to the one the
    search found, and its sentence about the question stays (fit)."""
    return fit(without_repeats(ws), question, budget - used_tokens(kb))
