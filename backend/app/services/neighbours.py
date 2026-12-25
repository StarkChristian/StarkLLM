"""Neighbouring pieces: the piece before and after a found piece, so a clause cut in half is read whole (moved out of
api/chat.py, 12 Dec 2026)."""
import logging
import re

from app.services.rag_service import rag_service

logger = logging.getLogger(__name__)

# <prefix>_p<page>_c<n> (PDF pages) and <prefix>_c<n> (text, Markdown, Word ...: no page). Until 2.8.1 only the first
# matched, so a Markdown or text file never got its neighbouring pieces (same_lang eval: the SMS file of the MSI case).
CHUNK_ID = re.compile(r"^(?P<prefix>.+_c)(?P<n>\d+)$")


NEIGHBOUR_BUDGET = 7000  # characters of document text in the prompt, with the neighbouring pieces added
# Since 2.8.1 a local model gets up to 24 pieces (#495), often more than 7,000 characters, so the neighbours were never
# added (MSI, 12 Dec 2026: an SMS file of three pieces, the third with SMS 4 and 5 never reached the prompt). The
# neighbours now get this much beyond the pieces found.
NEIGHBOUR_EXTRA = 3000
SMALL_DOC_PIECES = 4  # a document of at most this many pieces, found with any piece, is completed first


def _complete_small_docs(results, col, have, used, budget):
    """A small document (at most SMALL_DOC_PIECES pieces in all) of which any piece was found is read whole: its
    missing pieces are added before other neighbours, in the order of its best-ranked hit, within the budget. Until
    2.8.1 this needed two found pieces, and a two-piece payslip found with one piece at a low rank lost its second half
    (beta.4 eval, 13 Dec 2026). Each missing piece goes after the found piece just before it (or before the first found
    piece), so the text stays in order. Returns the characters used."""
    by_prefix = {}
    for r in results:
        m = CHUNK_ID.match(str(r.get("id") or ""))
        if m:
            by_prefix.setdefault(m.group("prefix"), []).append((int(m.group("n")), r))
    for prefix, found in by_prefix.items():
        source = (found[0][1].get("metadata") or {}).get("source")
        if not source:
            continue
        try:
            ids = [str(i) for i in (col.get(where={"source": source}, include=[]).get("ids") or [])]
        except Exception:
            continue
        if not ids or len(ids) > SMALL_DOC_PIECES:  # the whole file, not only this page, must be small
            continue
        mine = sorted((int(m.group("n")), i) for i in ids if (m := CHUNK_ID.match(i)) and m.group("prefix") == prefix)
        want = [i for _, i in mine if i not in have]
        if not want:
            continue
        got = col.get(ids=want, include=["documents"])
        parts = dict(zip(got.get("ids") or [], got.get("documents") or []))
        found.sort(key=lambda x: x[0])
        front = []  # pieces before the first found piece, in their order
        for n, piece_id in mine:
            piece = parts.get(piece_id)
            if piece_id in have or not piece or used + len(piece) > budget:
                continue
            before = [r for fn, r in found if fn < n]
            if before:
                before[-1]["content"] = before[-1]["content"] + "\n" + piece
            else:
                front.append(piece)
            used += len(piece)
            have.add(piece_id)
        if front:
            found[0][1]["content"] = "\n".join(front) + "\n" + found[0][1]["content"]
    return used


def with_neighbours(results, workspace_id: int, user_id: int, budget: int = None):
    """Documents are cut into pieces of about 700 characters, and a clause can be cut in half ("Frist von drei Monaten"
    in one piece, "spätestens am dritten Werktag" in the next). For the best results, the piece before and after on
    the same page is added, so the model reads the whole passage. Stays within the budget: NEIGHBOUR_BUDGET, or
    NEIGHBOUR_EXTRA beyond the pieces found when they are longer. A small document found with any piece is
    completed first (_complete_small_docs), so its missing pieces are not crowded out."""
    if not results:
        return results
    try:
        col = rag_service.get_or_create_collection(workspace_id, user_id)
        have = {r.get("id") for r in results}
        used = sum(len(r.get("content") or "") for r in results)
        if budget is None:
            budget = max(NEIGHBOUR_BUDGET, used + NEIGHBOUR_EXTRA)
        used = _complete_small_docs(results, col, have, used, budget)
        for r in results:
            m = CHUNK_ID.match(str(r.get("id") or ""))
            if not m:
                continue
            n = int(m.group("n"))
            prev_id = f"{m.group('prefix')}{n - 1}" if n > 0 else None
            next_id = f"{m.group('prefix')}{n + 1}"
            want = [i for i in (prev_id, next_id) if i and i not in have]
            if not want:
                continue
            got = col.get(ids=want, include=["documents"])
            parts = dict(zip(got.get("ids") or [], got.get("documents") or []))
            for piece_id, where in ((prev_id, "before"), (next_id, "after")):
                piece = parts.get(piece_id) if piece_id in want else None
                if not piece or used + len(piece) > budget:
                    continue
                r["content"] = (piece + "\n" + r["content"]) if where == "before" else (r["content"] + "\n" + piece)
                used += len(piece)
                have.add(piece_id)
        return results
    except Exception as e:  # never block an answer
        logger.warning(f"neighbouring passages skipped: {e}")
        return results
