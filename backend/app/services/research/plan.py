"""Step 1: the plan. The question split into a few sub-questions, each with short search phrases.

The model sees the question, today's date and the names of the documents (as data). A plan that is not usable is asked
for once more by the caller; after that the question itself is the only sub-question, so a run never fails here.
"""
from datetime import date
from typing import Iterable, List, Optional, Tuple

from app.services import untrusted
from app.services.research import forms

MAX_QUESTION = 300
MAX_PHRASE = 80
PHRASES = 2
MAX_NAMES = 40

EXAMPLE = ('{"sub_questions": [{"question": "What notice period does the rental contract set?", '
           '"search": ["notice period rental contract", "termination tenancy months"]}]}')


def schema(count: int) -> dict:
    item = {"type": "object", "properties": {
        "question": {"type": "string"},
        "search": {"type": "array", "items": {"type": "string"}, "maxItems": PHRASES}},
        "required": ["question", "search"]}
    return {"type": "object", "properties": {"sub_questions": {"type": "array", "items": item, "maxItems": count}},
            "required": ["sub_questions"]}


def messages(question: str, today: date, names: Iterable[str], language: Optional[str], count: int) -> list:
    task = (f"You plan a piece of research in the user's own documents. Split the user's question into at most {count} "
            f"short sub-questions that together answer it; a simple question needs only one. For each sub-question give "
            f"up to {PHRASES} short search phrases (a few keywords each) that would find the answer in the documents. "
            f"Write the sub-questions and the phrases in {forms.language(language)}. Today is {today.isoformat()}.")
    listed = [untrusted.safe_name(n, 120) for n in list(names)[:MAX_NAMES] if n]
    user = f"Question: {question.strip()}"
    if listed:
        user += "\n\nThe user's documents (names only):\n" + untrusted.data_block("\n".join(listed))
    return [{"role": "system", "content": forms.system(task, EXAMPLE)}, {"role": "user", "content": user}]


def parse(answer: str, count: int) -> Optional[List[Tuple[str, List[str]]]]:
    """[(sub-question, [phrases])], duplicates and empty entries removed; None when nothing usable came back."""
    items = forms.parse(answer, "sub_questions")
    if items is None:
        return None
    out: List[Tuple[str, List[str]]] = []
    seen = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        question = forms.text(item.get("question"), MAX_QUESTION)
        if not question or question.casefold() in seen:
            continue
        raw = item.get("search") if isinstance(item.get("search"), list) else []
        phrases = list(dict.fromkeys(p for p in (forms.text(r, MAX_PHRASE) for r in raw) if p))[:PHRASES]
        seen.add(question.casefold())
        out.append((question, phrases or [question]))
        if len(out) == count:
            break
    return out or None


def fallback(question: str) -> List[Tuple[str, List[str]]]:
    q = " ".join(question.split())[:MAX_QUESTION]
    return [(q, [q])]


# ------------------------------------------------------------------------------------------------ a second search
AGAIN_EXAMPLE = '{"search": ["end of lease notice", "terminate apartment contract"]}'


def again_schema() -> dict:
    return {"type": "object", "properties": {"search": {"type": "array", "items": {"type": "string"},
                                                        "maxItems": PHRASES}}, "required": ["search"]}


def again_messages(sub_question: str, tried: Iterable[str], language: Optional[str]) -> list:
    task = (f"A search in the user's documents found nothing for a sub-question. Give up to {PHRASES} other short search "
            f"phrases (other words, synonyms, the words a letter or contract would use), in {forms.language(language)}.")
    user = f"Sub-question: {sub_question}\nPhrases already tried: " + "; ".join(tried)
    return [{"role": "system", "content": forms.system(task, AGAIN_EXAMPLE)}, {"role": "user", "content": user}]


def parse_again(answer: str, tried: Iterable[str]) -> List[str]:
    items = forms.parse(answer, "search") or []
    old = {t.casefold() for t in tried}
    phrases = [p for p in (forms.text(i, MAX_PHRASE) for i in items) if p and p.casefold() not in old]
    return list(dict.fromkeys(phrases))[:PHRASES]
