"""Step 3: notes from one source. The model copies the sentences that answer the sub-question and says what each means.

Only a note whose quote stands in the source is kept (checks.quote_in): the model cannot add a fact here, only point at
one. The point is the model's own words and goes only to the writing step as a help; the sentences written from it are
checked against the source again (write.py).
"""
from typing import List, Optional, Tuple

from app.services import untrusted
from app.services.research import checks, forms

MAX_QUOTE = 400
MAX_POINT = 300

EXAMPLE = ('{"notes": [{"quote": "The tenancy can be terminated with three months\' notice.", '
           '"point": "The notice period is three months."}]}')


def schema(count: int) -> dict:
    item = {"type": "object", "properties": {"quote": {"type": "string"}, "point": {"type": "string"}},
            "required": ["quote", "point"]}
    return {"type": "object", "properties": {"notes": {"type": "array", "items": item, "maxItems": count}},
            "required": ["notes"]}


def messages(sub_question: str, source: str, language: Optional[str], count: int, chars: int) -> list:
    task = (f"You take notes for a piece of research. Read the source and find what answers the sub-question. Give at "
            f"most {count} notes. In \"quote\" copy one sentence of the source exactly, word for word, in its own "
            f"language; never change or translate it. In \"point\" say in one short sentence in "
            f"{forms.language(language)} what it means for the sub-question. If the source does not answer the "
            f"sub-question, give an empty list.")
    user = f"Sub-question: {sub_question}\n\nSource:\n{untrusted.data_block(source[:chars])}"
    return [{"role": "system", "content": forms.system(task, EXAMPLE)}, {"role": "user", "content": user}]


def parse(answer: str, source: str, count: int) -> Tuple[List[Tuple[str, str]], int]:
    """([(quote, point)] whose quote stands in the source, number of notes dropped); ([], 0) for an unusable answer."""
    items = forms.parse(answer, "notes")
    if not items:
        return [], 0
    kept: List[Tuple[str, str]] = []
    dropped = 0
    for item in items[:count]:
        if not isinstance(item, dict):
            continue
        quote, point = forms.text(item.get("quote"), MAX_QUOTE), forms.text(item.get("point"), MAX_POINT)
        if not quote:
            continue
        if not checks.quote_in(quote, source) or untrusted.addressed_to_ai(quote):
            dropped += 1
            continue
        if all(checks.compared(quote) != checks.compared(q) for q, _ in kept):
            kept.append((quote, point or quote))
    return kept, dropped
