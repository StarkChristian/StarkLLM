"""Step 5: one section of the report, written from the notes of one sub-question.

Every sentence the model gives names its sources by number. The program keeps a sentence only when
* it names at least one source, and only sources whose notes it was given;
* every date, amount, number and link in it stands in those sources (checks.unsupported);
* it is not an instruction addressed to an assistant copied from a document.
A sentence that fails is left out and counted, never repaired.
"""
from typing import Dict, List, Optional, Sequence, Tuple

from app.services import untrusted
from app.services.research import checks, forms
from app.services.research.outline import Note, Sentence

MAX_SENTENCES = 5
MAX_SENTENCE = 500

EXAMPLE = ('{"sentences": [{"text": "The rental contract can be ended with three months\' notice.", "sources": [2]}]}')


def schema() -> dict:
    item = {"type": "object", "properties": {
        "text": {"type": "string"},
        "sources": {"type": "array", "items": {"type": "integer"}, "maxItems": 4}},
        "required": ["text", "sources"]}
    return {"type": "object", "properties": {"sentences": {"type": "array", "items": item, "maxItems": MAX_SENTENCES}},
            "required": ["sentences"]}


def messages(sub_question: str, notes: Sequence[Note], language: Optional[str]) -> list:
    task = (f"You write one section of a research report in {forms.language(language)}. Answer the sub-question in 1 to "
            f"{MAX_SENTENCES} short sentences, using only the notes. Every sentence must list in \"sources\" the numbers "
            f"of the notes it is based on. Copy dates, amounts and numbers exactly as the notes give them. Do not add "
            f"anything the notes do not say. If the notes do not answer the sub-question, give an empty list.")
    lines = "\n".join(f"[{n.source}] quote: {n.quote}\n    meaning: {n.point}" for n in notes)
    user = f"Sub-question: {sub_question}\n\nNotes:\n{untrusted.data_block(lines)}"
    return [{"role": "system", "content": forms.system(task, EXAMPLE)}, {"role": "user", "content": user}]


def check(answer: str, source_texts: Dict[int, str]) -> Tuple[List[Sentence], int]:
    """(the sentences that pass, the number left out). source_texts: the sources this section may name, by number."""
    items = forms.parse(answer, "sentences")
    if not items:
        return [], 0
    kept: List[Sentence] = []
    dropped = 0
    for item in items[:MAX_SENTENCES]:
        if not isinstance(item, dict):
            continue
        text = forms.text(checks.without_citations(item.get("text") if isinstance(item.get("text"), str) else ""),
                          MAX_SENTENCE).lstrip("#*->• ").strip()
        if not text:
            continue
        raw = item.get("sources") if isinstance(item.get("sources"), list) else []
        named = list(dict.fromkeys(n for n in raw if isinstance(n, int) and not isinstance(n, bool)))
        if (not named or any(n not in source_texts for n in named) or untrusted.addressed_to_ai(text)
                or checks.unsupported(text, [source_texts[n] for n in named])):
            dropped += 1
            continue
        kept.append(Sentence(text=text, sources=named))
    return kept, dropped
