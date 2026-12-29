"""The eval build: steady answers for before/after measurements, and the passages each answer was given.

A measurement of a change asks the same questions before and after it. With the model's own sampling (Ollama's
default temperature of the model, about 1.0 for gemma3) the same engine gave other answers from run to run, so a small
fix could not be judged. When the engine runs as the eval build (the environment variable STARKLLM_EVAL_BUILD=1, set
only by the eval workflows that start the engine in a container):

* every call of a language model is made with temperature 0 and a fixed seed (model_options);
* the JSON answer of the chat carries the passages the answer was given, in their order, with their scores, in the
  header X-Eval-Retrieved (headers), so a measurement tells a changed search from a changed answer.

Off by default. It is read from the environment of the engine's process only: no setting, no field of a request and no
part of the app's window can turn it on, and the desktop app starts its engine with the variable empty
(desktop/native-engine.js). Nothing else changes in the eval build.
"""
import json
import os
import urllib.parse
from typing import Dict, Iterable, Optional

ENV = "STARKLLM_EVAL_BUILD"
SEED = 20261229
HEADER = "X-Eval-Retrieved"
MOST = 40  # passages in the header at most


def on() -> bool:
    return os.environ.get(ENV, "") == "1"


def model_options(options: Optional[dict]) -> Optional[dict]:
    """The options of a model call: unchanged, or in the eval build with temperature 0 and the fixed seed."""
    if not on():
        return options
    return {**(options or {}), "temperature": 0, "seed": SEED}


def _number(v) -> Optional[float]:
    return round(float(v), 4) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _passage(r: dict) -> dict:
    """source, id, locator and the scores of one passage: rerank (the cross-encoder, 0..1) and vector (cosine
    similarity to the question; none for a passage found by its words only), as the search left them on the passage;
    score is the first of rerank, vector and a plain score or distance that the passage has."""
    meta = r.get("metadata") or {}
    rerank, vector = _number(r.get("_rerank_score")), _number(r.get("_vector_sim"))
    score = next((v for v in (rerank, vector, _number(r.get("score")), _number(r.get("distance"))) if v is not None), None)
    return {"source": meta.get("source") or meta.get("filename") or "", "id": r.get("id") or "",
            "locator": meta.get("locator") or "", "score": score, "rerank": rerank, "vector": vector}


def headers(results: Iterable[dict]) -> Dict[str, str]:
    """{HEADER: the passages, as JSON} in the eval build, {} otherwise. Never raises."""
    if not on():
        return {}
    try:
        shown = [_passage(r) for r in list(results or [])[:MOST]]
        return {HEADER: urllib.parse.quote(json.dumps(shown, ensure_ascii=False))}
    except Exception:  # a trace of its own may never cost the answer
        return {HEADER: urllib.parse.quote("[]")}
