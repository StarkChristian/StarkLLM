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
SMALL_DOC_PIECES = 4  # a document of at most this many pieces, found with two or more, is completed first


def _small_doc_first(results, col):
    """The results, those of a small document of which two or more pieces were found first (in their order), then the
    rest: such a document is what the question is about, and its missing piece is read before other neighbours."""
    by_prefix = {}
    for r in results:
        m = CHUNK_ID.match(str(r.get("id") or ""))
        if m:
            by_prefix.setdefault(m.group("prefix"), []).append(r)
    first = set()
    for prefix, rs in by_prefix.items():
        source = (rs[0].get("metadata") or {}).get("source")
        if len(rs) < 2 or not source:
            continue
        try:
            ids = col.get(where={"source": source}, include=[]).get("ids") or []
        except Exception:
            continue
        if len([i for i in ids if str(i).startswith(prefix)]) <= SMALL_DOC_PIECES:
            first.update(id(r) for r in rs)
    return [r for r in results if id(r) in first] + [r for r in results if id(r) not in first]


def with_neighbours(results, workspace_id: int, user_id: int, budget: int = None):
    """Documents are cut into pieces of about 700 characters, and a clause can be cut in half ("Frist von drei Monaten"
    in one piece, "spätestens am dritten Werktag" in the next). For the best results, the piece before and after on
    the same page is added, so the model reads the whole passage. Stays within the budget: NEIGHBOUR_BUDGET, or
    NEIGHBOUR_EXTRA beyond the pieces found when they are longer. A small document found with two or more pieces
    comes first, so its missing piece is not crowded out."""
    if not results:
        return results
    try:
        col = rag_service.get_or_create_collection(workspace_id, user_id)
        have = {r.get("id") for r in results}
        used = sum(len(r.get("content") or "") for r in results)
        if budget is None:
            budget = max(NEIGHBOUR_BUDGET, used + NEIGHBOUR_EXTRA)
        for r in _small_doc_first(results, col):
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
