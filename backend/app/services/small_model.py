"""Fewer, better-ordered passages for small chat models (harness idea I, 23 Dec 2026).

The retrieval plan (retrieval_plan.py) gives a local model up to MAX_LOCAL_PASSAGES (24) pieces, tuned in 2.8.1 on
models of 8 to 27 billion parameters. A model of 4 billion parameters or fewer (qwen3:4b, gemma3:4b, llama3.2:3b)
loses facts in the middle of so many pieces and copies context. With this switch on, such a model gets:

* at most MAX_PASSAGES of the best pieces (best first, as the search ranked them),
* no piece that repeats an earlier one (the same text, or one held inside an earlier piece, or nearly the same words),
* the whole workspace only when it fits in WHOLE_TOKENS (else the best pieces).

Off by default: the eval decides (A/B on qwen3:4b and gemma3:4b with the everyday kit). STARKLLM_SMALL_MODEL_CONTEXT=1
turns it on.

The model's size: Ollama's /api/tags gives "parameter_size" ("4.0B", "4.3B") for each installed model (read the same way
as model_choice.params_b); for a model Ollama does not list (another server, or Ollama not reachable) the size in its
name ("qwen3:4b", "gemma3n:e4b", "llama3.2:3b-instruct"). Unknown size: not small.
"""
import logging
import os
import re
import time
import unicodedata
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

SMALL_B = 4.5          # "4 billion and below": gemma3:4b reports 4.3B
MAX_PASSAGES = 10      # the plan: 8-12 pieces for models of 4B and below
WHOLE_TOKENS = 6144    # the whole workspace only up to this many tokens
SAME_WORDS = 0.9       # share of a piece's words that an earlier piece has: a repeat
CACHE_SECONDS = 600

_NAME_SIZE = re.compile(r"(\d+(?:\.\d+)?)\s*b(?![a-z0-9])", re.I)
_cache: Dict[str, tuple] = {}


def enabled() -> bool:
    return os.environ.get("STARKLLM_SMALL_MODEL_CONTEXT", "").strip().lower() in ("1", "on", "true", "yes")


def size_from_name(model: str) -> Optional[float]:
    """Billions of parameters written in the model's tag ("qwen3:4b" -> 4.0), or None."""
    tag = str(model or "").lower().rsplit("/", 1)[-1]
    tag = tag.split(":", 1)[1] if ":" in tag else tag
    m = _NAME_SIZE.search(tag)
    return float(m.group(1)) if m else None


def _listed_size(model: str) -> Optional[float]:
    """Billions of parameters from Ollama's list of installed models (cached), or None."""
    hit = _cache.get(model)
    now = time.time()
    if hit and now - hit[1] < CACHE_SECONDS:
        return hit[0]
    size = None
    try:
        from app.services import model_choice
        from app.services.llm_service import llm_service
        for m in llm_service.get_detailed_models() or []:
            if isinstance(m, dict) and model_choice._norm(m.get("name") or "") == model_choice._norm(model):
                if (model_choice.details(m).get("parameter_size") or "").strip():
                    size = model_choice.params_b(m)
                break
    except Exception as e:  # never block an answer for the size
        logger.info(f"model size of {model} unknown ({type(e).__name__})")
    _cache[model] = (size, now)
    return size


def billions(model: str, local: bool = True) -> Optional[float]:
    """The model's size in billions of parameters: Ollama's own number for a local model, else the name's."""
    size = _listed_size(model) if local and model else None
    return size if size else size_from_name(model)


def applies(model: str, local: bool = True) -> bool:
    """The switch is on and the model has 4 billion parameters or fewer."""
    if not enabled() or not model:
        return False
    size = billions(model, local)
    return size is not None and 0 < size <= SMALL_B


def _words(text: str) -> List[str]:
    return re.findall(r"\w+", unicodedata.normalize("NFKC", text or "").casefold())


def without_repeats(pieces: List[Dict]) -> List[Dict]:
    """The pieces in their order, without one whose text an earlier kept piece already holds: the same text, held
    inside it, or SAME_WORDS of its words in it. A piece with an exact code of the question always stays."""
    kept, texts, sets = [], [], []
    for r in pieces:
        words = _words(r.get("content"))
        joined = " ".join(words)
        if not r.get("_exact_code") and words:
            if any(joined and joined in t for t in texts):
                continue
            ws = set(words)
            if any(len(ws & s) >= SAME_WORDS * len(ws) for s in sets):
                continue
        kept.append(r)
        texts.append(joined)
        sets.append(set(words))
    return kept


def best_first(pieces: List[Dict]) -> List[Dict]:
    """The pieces by their search score, the best first (reranker score, else similarity); pieces without a score
    keep their place after the scored ones, in their order. A stable sort: equal scores keep the search's order."""
    def score(r):
        for key in ("_rerank_score", "_vector_sim"):
            v = r.get(key)
            if isinstance(v, (int, float)):
                return float(v)
        return None
    scored = [r for r in pieces if score(r) is not None]
    if not scored:
        return list(pieces)
    return sorted(scored, key=lambda r: -score(r)) + [r for r in pieces if score(r) is None]


def choose(pieces: List[Dict], k: int) -> List[Dict]:
    """At most k pieces for a small model: best first, without repeats. Pieces with an exact code stay."""
    ordered = without_repeats(best_first(pieces))
    must = [r for r in ordered if r.get("_exact_code")]
    rest = [r for r in ordered if not r.get("_exact_code")]
    keep = must + rest[:max(0, k - len(must))]
    ids = {id(r) for r in keep}
    return [r for r in ordered if id(r) in ids]
