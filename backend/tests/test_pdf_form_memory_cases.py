"""The StarkEval form-memory cases (de, en, fa) as plain tests, without a model: what an earlier form offers to
remember, and what the next form proposes from memory. The cases come from the eval kit (form_memory_cases.jsonl);
cases of the eval's hidden split are not in this repository."""
import json
from pathlib import Path

import pytest

from app.services import pdf_form_fill

CASES = [json.loads(line) for line in (Path(__file__).parent / "form_memory_cases.jsonl").read_text("utf-8").splitlines()
         if line.strip()]


@pytest.mark.parametrize("case", CASES, ids=[f"{c['lang']}-{c['id']}" for c in CASES])
def test_form_memory_case(case):
    memories = [{"id": f"m{i}", "content": s} for i, s in enumerate(case.get("memories") or [])]
    earlier = case.get("earlier")
    if earlier:
        lines = pdf_form_fill.proposals(earlier["fields"], [])
        offered = pdf_form_fill.remember_lines(earlier["fields"], earlier["typed"], lines)
        ids = {o["id"] for o in offered}
        assert set(earlier["remember_offer"]) <= ids, case["note"]
        assert not ids & set(earlier["remember_never"]), case["note"]
        memories += [{"id": f"r{i}", "content": o["text"]} for i, o in enumerate(offered)]
    got = {p["id"]: p for p in pdf_form_fill.proposals(case["fields"], memories)}
    for box, value in case["offer"].items():
        assert (got[box]["value"], got[box]["check"]) == (value, False), (box, case["note"])
    check_only = case["check_only"] or {}
    for box in check_only:   # a list of boxes, or {box: value}
        assert got[box]["value"] and got[box]["check"], (box, case["note"])
        if isinstance(check_only, dict):
            assert got[box]["value"] == check_only[box], (box, case["note"])
    for box in case["never"] + case["not_drawable"]:
        assert got[box]["value"] is None, (box, case["note"])
