"""Arms of the eval "which letter, by score": what the answer gets of the workspace passages, for one eval job only
(eval branch; main stays as it is). Rewrites backend/app/services/retrieval_plan.py of an engine checkout.

  main    main as it is
  cutoff  only the letters whose best passage scores within CUT of the best letter (cosine of the search), at least
          MIN_LETTERS; the passages keep their order
  group   the passages letter by letter, the letter with the best passage first, at most CAP letters
  keep    cutoff, and no letter the question needs is cut: every letter with a passage among the first KEEP_TOP places
          of the search keeps its best passage, and the letter the question points at (meant_letter.scores over the
          beginnings of the letters, the best one with at least meant_letter.MIN_SCORE) keeps all its passages

A letter is the file of a passage. Passages without a score (not found by the search) belong to their letter; a letter
with no scored passage at all is kept (cutoff, keep) or put last (group, not counted in CAP). Nothing changes when a
passage carries an exact code of the question or fewer than two letters have a score. A question that names letters
(mode "named") is never changed.

Step 3 (run 52658090037) showed why "keep": the cutoff alone dropped the question's own letter when its cosine was more
than CUT below the best letter (fa Q085 at place 6 of the search, fa Q086 at place 14).

Usage: python3 eval/arms/letter_cut.py <arm> backend/app/services/retrieval_plan.py
"""
import sys

CUT = 0.05
MIN_LETTERS = 2
CAP = 5
KEEP_TOP = 10
ARMS = ("cutoff", "group", "keep")

CODE = '''

def _eval_pointed(ws: List[Dict], question: str) -> set:
    """eval/arms/letter_cut.py: the letter(s) the question points at, judged on the beginning of each letter."""
    from app.services import meant_letter
    parts: Dict[str, List[Dict]] = {}
    for r in ws:
        parts.setdefault(_file(r.get("metadata") or {}), []).append(r)
    heads = {f: "\\n".join((r.get("content") or "") for r in sorted(rs, key=order_key)) for f, rs in parts.items()}
    if len(heads) < 2 or not question:
        return set()
    score = meant_letter.scores(question, heads)
    top = max(score.values())
    return {f for f, v in score.items() if v == top} if top >= meant_letter.MIN_SCORE else set()


def _eval_letter_arm(ws: List[Dict], arm: str, ranked: List[str], question: str) -> List[Dict]:
    """eval/arms/letter_cut.py: arm "cutoff", "keep" or "group" over the workspace passages. ranked: the letter of
    each passage in the order of the search."""
    if not ws or any(r.get("_exact_code") for r in ws):
        return ws
    best: Dict[str, float] = {}
    for r in ws:
        s = r.get("_vector_sim")
        f = _file(r.get("metadata") or {})
        if isinstance(s, (int, float)) and not isinstance(s, bool):
            best[f] = max(best.get(f, -2.0), float(s))
    if len(best) < 2:
        return ws
    letters = sorted(best, key=lambda f: -best[f])
    note = ""
    if arm in ("cutoff", "keep"):
        top = best[letters[0]]
        keep = set(letters[:__MIN__]) | {f for f in letters if best[f] >= top - __CUT__}
        one: Dict[str, int] = {}
        if arm == "keep":
            pointed = _eval_pointed(ws, question) - keep
            keep |= pointed
            for f in dict.fromkeys(ranked[:__TOP__]):
                if f in best and f not in keep:
                    one[f] = max((i for i, r in enumerate(ws) if _file(r.get("metadata") or {}) == f),
                                 key=lambda i: ws[i].get("_vector_sim") if isinstance(ws[i].get("_vector_sim"), (int, float)) else -2.0)
            note = f", pointed at {sorted(pointed)}, best passage of {sorted(one)}"
        out = [r for i, r in enumerate(ws) if _file(r.get("metadata") or {}) not in best
               or _file(r.get("metadata") or {}) in keep or one.get(_file(r.get("metadata") or {})) == i]
    else:
        keep = letters[:__CAP__]
        rank = {f: i for i, f in enumerate(keep)}
        last = len(keep)
        out = [r for r in ws if _file(r.get("metadata") or {}) in rank or _file(r.get("metadata") or {}) not in best]
        out = sorted(out, key=lambda r: rank.get(_file(r.get("metadata") or {}), last))  # stable: order inside a letter
    logger.info(f"eval arm {arm}: {len(best)} letters with a score, {len(ws)} passages -> {len(out)}{note}")
    return out
'''.replace("__MIN__", str(MIN_LETTERS)).replace("__CUT__", repr(CUT)).replace("__CAP__", str(CAP)) \
   .replace("__TOP__", str(KEEP_TOP))

RANK_AT = "    ws, kb = rag.query_merged(n_results=n, max_ws_chars=chars, **search)\n"
RANK = "    _eval_ranked = [_file(r.get(\"metadata\") or {}) for r in ws]  # eval arm: the order of the search\n"
CALL_AT = "    if small:\n        question = search.get(\"query_text\") or \"\"\n"
CALL = ("    if mode in (\"whole\", \"best\", \"few\"):  # not for named letters\n"
        "        ws = _eval_letter_arm(ws, %r, _eval_ranked, search.get(\"query_text\") or \"\")\n")
DEF_AT = "\n\ndef in_document_order("


def apply(arm, s):
    """retrieval_plan.py's text with the arm."""
    if arm == "main":
        return s
    if arm not in ARMS:
        raise SystemExit("arm must be main or one of " + ", ".join(ARMS))
    assert s.count(CALL_AT) == 1 and s.count(DEF_AT) == 1 and s.count(RANK_AT) == 1 and "def _file(meta: dict)" in s \
        and "def order_key(" in s and "logger = " in s, "retrieval_plan.py is not the one this eval was written for"
    s = s.replace(DEF_AT, CODE.rstrip("\n") + "\n" + DEF_AT, 1)
    s = s.replace(RANK_AT, RANK_AT + RANK, 1)
    return s.replace(CALL_AT, CALL % arm + CALL_AT, 1)


def main(arm, path):
    s = open(path, encoding="utf-8").read()
    out = apply(arm, s)
    if out == s:
        print("arm %s: %s unchanged" % (arm, path))
        return
    open(path, "w", encoding="utf-8").write(out)
    print("arm %s applied to %s" % (arm, path))


if __name__ == "__main__":
    main(*sys.argv[1:3])
