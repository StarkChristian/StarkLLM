"""The documents a question is about get the places for pieces (2.8.1).

A local model gets 24 pieces (retrieval_plan.MAX_LOCAL_PASSAGES), and more would make a laptop too hot. Until 2.8.1
they were simply the 24 best of the search, from every document. The MSI test of 12 Dec 2026 (qwen3:8b, the
model-compare pack: contract, law summary, letter, SMS) showed what that costs:

* "Does the contract contradict itself?": the annex far down the contract (German "Anlage B", Persian piece 18) ranked
  27th and 38th, while pieces of the letter and the SMS, which the question is not about, took places among the 24.
* "Is this clause allowed?": the pieces of the law summary that answer it ranked 25th to 35th; the model then made up a
  paragraph of the law.

The k places the search fills show which documents the question is about: each piece there gives its document a
weight, more for a better place (1 / (10 + place), as the fusion in rag_service). A document with at least a quarter of
the weight of the best one is a document of the question, and keeps all its pieces. Every other document keeps its two
best pieces (the answer still sees what it holds, and a piece with an exact code of the question always stays), and
the places it gives up go to the next pieces of the documents of the question. When those run out, the places are
filled from the rest in their order, as before.

Measured with the same-language eval in ten languages and its cross-language cases (eval/retrieval/same_lang.py,
README there), with nomic-embed-text, bge-m3 and qwen3-embedding: more questions get every needed piece, and no language
and no cross-language case loses one. Judging by the first half of the places only, or leaving other documents one
piece, won a few more questions in the same language but lost cross-language ones (a law summary found by the
translated question only from place 14 on).

No model call, no new search: only the order of what the search found.
"""
from typing import Callable, Dict, List

HEAD_SHARE = 1.0     # the documents are judged by the k places
PLACE_WEIGHT = 10    # 1 / (PLACE_WEIGHT + place), as rag_service's fusion
LEAD_SHARE = 0.25    # at least this share of the best document's weight: a document of the question
OTHER_PIECES = 2     # every other document keeps its two best pieces


def weights(ranked: List[Dict], k: int, file_of: Callable[[Dict], str]) -> Dict[str, float]:
    """The weight of each document in the first k places."""
    out: Dict[str, float] = {}
    for place, r in enumerate(ranked[:max(1, int(k * HEAD_SHARE))]):
        f = file_of(r)
        out[f] = out.get(f, 0.0) + 1.0 / (PLACE_WEIGHT + place)
    return out


def focus(ranked: List[Dict], k: int, file_of: Callable[[Dict], str]) -> List[Dict]:
    """The ranked pieces, in their order, without the lower pieces of documents the question is not about, as long
    as k pieces remain."""
    w = weights(ranked, k, file_of)
    if len(w) < 2:
        return list(ranked)
    best = max(w.values())
    lead = {f for f, v in w.items() if v >= LEAD_SHARE * best}
    keep, kept_of = set(), {}
    for i, r in enumerate(ranked):
        f = file_of(r)
        if f in lead or r.get("_exact_code") or kept_of.get(f, 0) < OTHER_PIECES:
            keep.add(i)
            if f not in lead:
                kept_of[f] = kept_of.get(f, 0) + 1
    for i in range(len(ranked)):  # too few pieces of the documents of the question: the rest in their order
        if len(keep) >= k:
            break
        keep.add(i)
    return [ranked[i] for i in sorted(keep)]
