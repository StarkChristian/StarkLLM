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

2.8.1-beta.2 (MSI, qwen3.8:27b), ja: after "When is the bill due?" and "What late fee applies?" the follow-up
「なぜ請求されるのですか」 ("Why would it be charged?") names nothing and points back with no pronoun (Japanese, like
Persian, Turkish, Spanish or Italian, drops the subject). It was not taken as a follow-up, was searched alone, and the
answer explained the bill itself (Q4 management fee) instead of the late fee. A short "why" question is now a follow-up
in all ten languages, and the prompt names the previous question as what an unnamed subject refers to (prompt_note).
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
    r"peki|ya|ve|bir de|o zaman)\b|"
    # Chinese and Japanese (no word boundaries); Arabic and Persian: and what / and how much / and when / and is /
    # but / then / so / also, and what about, now, by the way
    r"^\W*(?:那么|那|还有|另外|而且|那个|然后|それで|それでは|では|じゃあ|あと|それと|また|ところで)|"
    "^\\W*(?:\u0648\u0645\u0627\u0630\u0627|\u0648\u0643\u0645|\u0648\u0645\u062a\u0649|\u0648\u0647\u0644|\u0648\u0645\u0627|\u0648\u0623\u064a\u0646|\u0648\u0643\u064a\u0641|\u0648\u0644\u0643\u0646|\u0644\u0643\u0646|\u062b\u0645|\u0625\u0630\u0646|\u0623\u064a\u0636\u0627|\u0648\u0623\u064a\u0636\u0627|\u0648|\u067e\u0633|\u0627\u0645\u0627|\u0648\u0644\u06cc|\u062e\u0628|\u062d\u0627\u0644\u0627|\u0631\u0627\u0633\u062a\u06cc|\u0647\u0645\u0686\u0646\u06cc\u0646|"
    "\u062f\u0631 \u0645\u0648\u0631\u062f)(?![\u0600-\u06ff])",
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
    r"bu|bunu|onu|onun|bunun)\b|"
    r"它|它们|它們|这个|這個|那个|那個|这些|那些|それ|これ|あれ|その|この|あの|"
    # Arabic: this, that (masculine, feminine); Persian: that, this, the same
    "(?<![\u0600-\u06ff])(?:\u0647\u0630\u0627|\u0647\u0630\u0647|\u0630\u0644\u0643|\u062a\u0644\u0643|\u0622\u0646|\u0627\u06cc\u0646|\u0627\u0648\u0646|\u0627\u06cc\u0646\u0648|\u0647\u0645\u06cc\u0646|\u0647\u0645\u0627\u0646)(?![\u0600-\u06ff])",
    re.IGNORECASE,
)
# a short "why ...?" asks about what was said before ("Warum muss ich das zahlen?", 「なぜ請求されるのですか」, "Neden
# ödemem gerekiyor?"): the languages that drop the subject have no pronoun to point back with
_WHY = re.compile(
    r"^\W*(?:why|how come|warum|wieso|weshalb|weswegen|pourquoi|por ?qu[eé]|perch[eéè]|come mai|"
    r"neden|niye|niçin|ne için)\b|"
    r"^\W*(?:なぜ|何故|どうして|なんで|何で|为什么|為什麼|为何|為何|怎么会|怎麼會)|"
    # Arabic: why (and its dialect form); Persian: why, for what
    "^\\W*(?:\u0644\u0645\u0627\u0630\u0627|\u0644\u064a\u0634|\u0686\u0631\u0627|\u0628\u0631\u0627\u06cc \u0686\u0647)(?![\u0600-\u06ff])",
    re.IGNORECASE,
)
# Chinese and Japanese write no spaces: two of their characters count as one word
_CJK_CHAR = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")
SHORT_WORDS = 14     # a follow-up is a short question
POINTING_WORDS = 9   # one that only points back has to be shorter still


def _words(message: str) -> int:
    cjk = len(_CJK_CHAR.findall(message or ""))
    return len(re.findall(r"\w+", _CJK_CHAR.sub(" ", message or ""))) + (cjk + 1) // 2


def is_follow_up(message: str) -> bool:
    """A short question that continues the one before it (the ten languages of the app)."""
    count = _words(message)
    if not count or count > SHORT_WORDS:
        return False
    if _STARTS.search(message):
        return True
    return count <= POINTING_WORDS and bool(_POINTS_BACK.search(message) or _WHY.search(message))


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


NOTE_MAX_CHARS = 300   # the previous question as quoted in the prompt


NO_SUBJECT_WORDS = 5   # a question that points back in this few words names no subject of its own


def names_no_subject(message: str) -> bool:
    """A follow-up that does not say what it is about: a short "why" ("\u306a\u305c\u8acb\u6c42\u3055\u308c\u308b\u306e\u3067\u3059\u304b") or a
    few words that only point back ("And that one?"). "And how much is the rent in the contract?" names its own subject."""
    count = _words(message)
    return bool(count) and (count <= POINTING_WORDS and bool(_WHY.search(message))
                            or count <= NO_SUBJECT_WORDS and bool(_POINTS_BACK.search(message)))


def prompt_note(previous_question: Optional[str], message: Optional[str] = None) -> str:
    """The note behind a follow-up question in the prompt: what an unnamed subject ("Why?", 「なぜ…」,
    "\u0686\u0631\u0627…") refers to. In English, like the other notes of the prompt; the previous question is quoted as
    the user wrote it, so it names the subject in the user's own language."""
    question = " ".join((previous_question or "").split())
    if not question or (message is not None and not names_no_subject(message)):
        return ""   # a follow-up with a subject of its own is answered for that subject
    if len(question) > NOTE_MAX_CHARS:
        question = question[:NOTE_MAX_CHARS].rstrip() + "…"
    return (f"This question follows on from the user's previous question: \"{question}\". If it does not itself "
            "say what it is about (for example only \"why\", \"how much\" or \"when\", or only \"it\" or \"this\"), "
            "it is about the same thing as that previous question, not about something else in the documents: answer it "
            "for that.")
