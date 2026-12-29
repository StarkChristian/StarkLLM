"""Arms of the eval "which letter, by score": what the answer gets of the workspace passages, for one eval job only
(eval branch; main stays as it is). Rewrites backend/app/services/retrieval_plan.py of an engine checkout.

  main    main as it is
  cutoff  only the letters whose best passage scores within CUT of the best letter (cosine of the search), at least
          MIN_LETTERS; the passages keep their order
  group   the passages letter by letter, the letter with the best passage first, at most CAP letters

A letter is the file of a passage. Passages without a score (not found by the search) belong to their letter; a letter
with no scored passage at all is kept (cutoff) or put last (group, not counted in CAP). Nothing changes when a passage
carries an exact code of the question or fewer than two letters have a score.

Usage: python3 eval/arms/letter_cut.py <arm> backend/app/services/retrieval_plan.py
"""
import sys

CUT = 0.05
MIN_LETTERS = 2
CAP = 5

CODE = '''

def _eval_letter_arm(ws: List[Dict], arm: str) -> List[Dict]:
    """eval/arms/letter_cut.py: arm "cutoff" or "group" over the workspace passages."""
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
    if arm == "cutoff":
        top = best[letters[0]]
        keep = set(letters[:%(MIN)d]) | {f for f in letters if best[f] >= top - %(CUT)r}
        out = [r for r in ws if _file(r.get("metadata") or {}) not in best or _file(r.get("metadata") or {}) in keep]
    else:
        keep = letters[:%(CAP)d]
        rank = {f: i for i, f in enumerate(keep)}
        last = len(keep)
        out = [r for r in ws if _file(r.get("metadata") or {}) in rank or _file(r.get("metadata") or {}) not in best]
        out = sorted(out, key=lambda r: rank.get(_file(r.get("metadata") or {}), last))  # stable: order inside a letter
    logger.info(f"eval arm {arm}: {len(best)} letters with a score, {len(ws)} passages -> {len(out)}")
    return out
''' % {"MIN": MIN_LETTERS, "CUT": CUT, "CAP": CAP}

CALL_AT = "    if small:\n        question = search.get(\"query_text\") or \"\"\n"
CALL = "    if mode in (\"whole\", \"best\", \"few\"):  # not for named letters\n        ws = _eval_letter_arm(ws, %r)\n"
DEF_AT = "\n\ndef in_document_order("


def main(arm, path):
    s = open(path, encoding="utf-8").read()
    if arm == "main":
        print("arm main: %s unchanged" % path)
        return
    if arm not in ("cutoff", "group"):
        raise SystemExit("arm must be main, cutoff or group")
    assert s.count(CALL_AT) == 1 and s.count(DEF_AT) == 1 and "def _file(meta: dict)" in s and "logger = " in s, \
        "retrieval_plan.py is not the one this eval was written for"
    s = s.replace(DEF_AT, CODE.rstrip("\n") + "\n" + DEF_AT, 1)
    s = s.replace(CALL_AT, CALL % arm + CALL_AT, 1)
    open(path, "w", encoding="utf-8").write(s)
    print("arm %s applied to %s" % (arm, path))


if __name__ == "__main__":
    main(*sys.argv[1:3])
