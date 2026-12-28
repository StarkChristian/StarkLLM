"""The search's own order where the answer's pieces are in another one.

Topol, 2.9.0 (D64, 27 Dec 2026): a workspace small enough to go to the model whole (retrieval_plan.py, "whole") gets every
piece in document order, file by file by name. What came after treated the first piece as the search's best match: the
warning check (letter_checks: "the best match counts as relevant"), the file a leading scam question is about
(scam_premise.top_file) and the first source. In the Persian test workspace that was the lease, alphabetically first,
for a question about the gas bill: the bill's note about text addressed to AI assistants was left out as not relevant,
and both answers (CPU and GPU) were written from the lease. retrieval_plan.in_document_order now marks every piece the
search found with its place in the search ("_rank"); the order of the pieces in the prompt stays as it is.
"""
from typing import Dict, List, Optional

RANK = "_rank"


def best_first(results) -> List[Dict]:
    """The results the search ranked, in its order, then the others in their own order. Without any rank (every mode
    but "whole"): the results as they are."""
    results = [r for r in (results or []) if isinstance(r, dict)]
    ranked = sorted((r for r in results if isinstance(r.get(RANK), int)), key=lambda r: r[RANK])
    if not ranked:
        return results
    return ranked + [r for r in results if not isinstance(r.get(RANK), int)]


def best(results) -> Optional[Dict]:
    """The search's best match among the results, else None."""
    return (best_first(results) or [None])[0]
