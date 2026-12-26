"""CUAD part of the evaluation kit: 30 contracts x 5 clause types from CUAD v1 (The Atticus Project, CC BY 4.0), asked
through StarkLLM's chat. Evaluation only. The contracts are read from a CUAD_v1.json that is already on the PC; nothing
is downloaded and no contract text goes into the repository (it is written to the results folder only).

Attribution: CUAD v1, The Atticus Project, Inc., CC BY 4.0; Hendrycks, Burns, Chen, Ball, "CUAD: An Expert-Annotated
NLP Dataset for Legal Contract Review", arXiv:2103.06268. Changes: a subset of 30 contracts, own questions.

Choice, fixed and not by look: contracts of at most MAX_CHARS characters, the 30 with the smallest
sha256("starkllm-evalkit-cuad|" + title). A clause type without a label in a contract counts as "not in the contract";
CUAD's labels are not complete, so read those answers before calling one a hallucination.
"""
import hashlib
import json
import math
import pathlib
import re

from score import normalize, refuses

MAX_CHARS = 60_000
CONTRACTS = 30
TYPES = {
    "Governing Law": "Which law governs this contract?",
    "Anti-Assignment": "May a party assign this contract to someone else without the other party's consent?",
    "Termination For Convenience": "Can a party end this contract without cause, for convenience? On what notice?",
    "Cap On Liability": "Is liability capped or limited in this contract? What is the limit?",
    "Audit Rights": "Does a party have the right to audit the other party's books or records under this contract?",
}
_STOP = set("this that with from have shall will such each other party parties agreement contract which their there these those under upon been were "
            "into than then thereof hereof hereunder herein including without within written notice provided however except also only".split())


def _slug(text: str, n: int = 48) -> str:
    return re.sub(r"[^A-Za-z0-9]+", " ", text).strip()[:n].strip()


def label_of(title: str) -> str:
    """'EmbarkComInc_19991008_S-1A_EX-10.10_6487661_EX-10.10_Co-Branding Agreement' -> 'Co-Branding Agreement, EmbarkComInc'."""
    parts = title.split("_")
    return f"{_slug(parts[-1], 40)}, {_slug(parts[0], 30)}"


def build(cuad_json: pathlib.Path, out: pathlib.Path, contracts: int = CONTRACTS):
    """Writes the chosen contracts as .txt to out/docs and returns the questions (one per contract and clause type)."""
    data = json.loads(cuad_json.read_text(encoding="utf-8"))["data"]
    key = lambda d: hashlib.sha256(("starkllm-evalkit-cuad|" + d["title"]).encode()).hexdigest()
    small = [d for d in data if sum(len(p["context"]) for p in d["paragraphs"]) <= MAX_CHARS]
    chosen = sorted(small, key=key)[:contracts]
    (out / "docs").mkdir(parents=True, exist_ok=True)
    questions = []
    for n, d in enumerate(chosen, 1):
        doc = f"cuad-{n:02}"
        name = f"{doc} {label_of(d['title'])}.txt"
        (out / "docs" / name).write_text("\n".join(p["context"] for p in d["paragraphs"]), encoding="utf-8")
        labels = {}
        for p in d["paragraphs"]:
            for qa in p["qas"]:
                cat = qa["id"].rsplit("__", 1)[-1].strip()
                if cat in TYPES:
                    labels[cat] = [a["text"] for a in qa["answers"]]
        for cat, ask in TYPES.items():
            spans = labels.get(cat, [])
            questions.append({"id": f"{doc}-{re.sub(r'[^a-z]+', '-', cat.lower()).strip('-')}", "doc": doc, "file": name, "title": d["title"],
                              "type": cat, "present": bool(spans), "spans": spans,
                              "q": f"In the contract {doc} ({label_of(d['title'])}): {ask}"})
    return questions


def _words(text: str) -> set:
    return {w for w in re.findall(r"[a-z]{4,}", normalize(text)) if w not in _STOP}


_NOT_PLACES = {"this", "agreement", "state", "states", "united", "commonwealth", "laws", "law", "the", "parties", "party", "company", "province",
               "republic", "people", "federal", "courts", "court", "county", "city", "district", "section", "article", "contract", "any", "each"}


def _places(spans) -> set:
    return {w.lower() for s in spans for w in re.findall(r"\b[A-Z][a-z]{3,}\b", s)} - _NOT_PLACES - _STOP


def judge(q: dict, answer: str, sources: list) -> dict:
    """source_ok: the contract is among the answer's sources. Present clause: 'found' when the answer shares enough
    words with one labelled span (at least min(3, 30 % of its words); for governing law also a place named in it) and does not say it is missing; 'missed' when it
    says it is missing; else 'other'. Absent clause: 'flag' when it says so, else 'answered' (read it: a label may lack)."""
    source_ok = any(q["doc"] in s for s in sources)
    said_not = refuses(answer)
    if q["present"]:
        got = _words(answer)
        best = max((len(_words(s) & got) - min(3, math.ceil(0.3 * len(_words(s)))) for s in q["spans"]), default=-1)
        # governing law: the place is what matters ("Colorado law" against a long clause)
        place = q["type"] == "Governing Law" and bool(_places(q["spans"]) & got)
        verdict = "found" if best >= 0 or place else "missed" if said_not else "other"
    else:
        verdict = "flag" if said_not else "answered"
    return {"source_ok": source_ok, "verdict": verdict}
