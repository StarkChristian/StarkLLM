"""Follow-up questions keep the documents of the answer before them.

Realistic test round §49 (2.6.1, 28 Nov 2026), de-04: after "Bis wann kann ich die Hausratversicherung spätestens
kündigen?" (answered from the Lindwurm letter, with its source chip) the follow-up "Und wie viel mehr kostet sie dann als
bisher?" names no insurance at all. The search with only these words found no good passage, the "no good source" check
left the passages out, and the model answered from the chat history alone: "kostet genau so viel wie bisher … 142,10 €",
with no source chip (expected 148,75 € -> 168,39 €).

A follow-up ("And how much more ...?", "Und ...?", "Et combien ...?", "E quanto ...?", "¿Y cuánto ...?", "Peki ...?", or
a short question that points back with "it" or "sie") is searched together with the question before it, and the
documents the previous answer used are preferred sources, so the earlier letter stays in the retrieval and among the
sources of the answer.
"""
import json
import re
from typing import Iterable, List, Optional, Tuple

# a question that starts with "and", "but", "so", "what about" ... in the six app languages
_STARTS = re.compile(
    r"^\W*(?:and|but|so|also|then|what about|how about|"
    r"und|aber|also|dann|und was|"
    r"et|mais|alors|donc|"
    r"y|pero|entonces|e|ma|quindi|allora|invece|"
    r"peki|ya|ve|bir de|o zaman)\b",
    re.IGNORECASE,
)
# a short question that points back at something named before ("How much does it cost?", "Wann muss ich sie zahlen?")
_POINTS_BACK = re.compile(
    # pronouns only, no articles: "la", "il", "das" start many questions that name their subject
    r"\b(?:it|its|that|this|they|them|those|"
    r"dies\w*|dafür|davon|daran|darauf|"
    r"cela|ça|celle-ci|celui-ci|"
    r"eso|esto|ello|"
    r"questo|questa|quello|quella|esso|essa|"
    r"bu|bunu|onu|onun|bunun)\b",
    re.IGNORECASE,
)
SHORT_WORDS = 14     # a follow-up is a short question
POINTING_WORDS = 9   # one that only points back has to be shorter still


def is_follow_up(message: str) -> bool:
    """A short question that continues the one before it (en, de, es, fr, it, tr)."""
    words = re.findall(r"\w+", message or "")
    if not words or len(words) > SHORT_WORDS:
        return False
    return bool(_STARTS.search(message)) or (len(words) <= POINTING_WORDS and bool(_POINTS_BACK.search(message)))


def previous_turn(history: Iterable[Tuple[str, str, Optional[str]]]) -> Tuple[Optional[str], List[Tuple[str, int]]]:
    """(the previous question, the documents its answer used as [(scope, document id)]) from the chat's messages
    (role, content, sources JSON), oldest first, without the question being answered now. The documents are those the
    answer cited (its "ws"/"kb" labels); when it cited none, every document it was given."""
    messages = list(history)
    answer_index = next((i for i in range(len(messages) - 1, -1, -1) if messages[i][0] == "assistant"), None)
    if answer_index is None:
        return None, []
    question = next((messages[i][1] for i in range(answer_index - 1, -1, -1) if messages[i][0] == "user"), None)
    try:
        data = json.loads(messages[answer_index][2] or "{}")
    except (TypeError, ValueError):
        data = {}
    evidence = [e for e in (data.get("evidence") or []) if isinstance(e, dict) and e.get("document_id") is not None]
    cited = set((data.get("ws") or []) + (data.get("kb") or []))
    chosen = [e for e in evidence if (e.get("ui") or e.get("label")) in cited] or evidence
    docs = []
    for e in chosen:
        key = (e.get("scope") or "ws", e["document_id"])
        if key not in docs:
            docs.append(key)
    return question, docs


def search_text(message: str, previous_question: Optional[str]) -> str:
    """What a follow-up is searched with: the question before it and the follow-up itself."""
    return f"{previous_question.strip()}\n{message}" if previous_question else message
