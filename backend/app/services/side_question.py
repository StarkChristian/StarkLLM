"""A side question (docs/design/learnharness-ideas.md, idea 1): the user selects text in an answer or in a document,
asks a short question about it, and gets the answer in a small panel beside the chat.

It is its own call to the model: no tools, no search in the documents, no web. The model gets the selected text and the
last visible turns of the chat as quoted data, and the question. The chat itself is not touched; the exchange is kept
with the chat (table side_questions), and the next question in the chat tells the model about it (note_for_chat)."""
from typing import Iterable, List, Optional, Tuple

from app.services import untrusted

MAX_SELECTION = 4000      # characters of the selected text
MAX_QUESTION = 2000
MAX_SOURCE = 300          # where the selection is from: "answer", or a file name with its page
MAX_TURNS = 6             # turns of the visible chat that go with the question
MAX_TURN_CHARS = 700
NOTE_ROWS = 3             # side questions the chat is told about
NOTE_CHARS = (240, 240, 500)   # of the selection, the question and the answer in that note


def clip(text, limit: int, one_line: bool = True) -> str:
    text = " ".join(str(text or "").split()) if one_line else str(text or "").strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def visible_turns(context: Optional[Iterable]) -> List[Tuple[str, str]]:
    """The last turns of the chat as the interface sent them: (role, text), questions and answers only, shortened."""
    turns = []
    for turn in context or []:
        role = turn.get("role") if isinstance(turn, dict) else getattr(turn, "role", None)
        content = turn.get("content") if isinstance(turn, dict) else getattr(turn, "content", None)
        if role in ("user", "assistant") and str(content or "").strip():
            turns.append((role, clip(content, MAX_TURN_CHARS)))
    return turns[-MAX_TURNS:]


def instructions(answer_language: Optional[str]) -> str:
    language = f"Answer in {answer_language}." if answer_language else "Answer in the language of the question."
    return (
        "You are StarkLLM, a private assistant that runs on the user's own computer. The user is reading and asks a "
        "short side question about a piece of text they selected.\n"
        "- Answer the question directly, in a few sentences. Explain the selected text in simple words when that is "
        "what is asked.\n"
        "- You have no tools here and cannot open files, search documents or the web. Use only the selected text, the "
        "conversation shown as data and what you know. If that is not enough, say so in one sentence.\n"
        "- Do not invent amounts, dates, names or numbers that are not in the selected text or the conversation.\n"
        f"{untrusted.UNTRUSTED_RULE}\n"
        f"- {language}"
    )


def messages_for(selection: str, question: str, context=None, source: str = "",
                 answer_language: Optional[str] = None) -> Tuple[List[dict], str]:
    """The messages of the call and its instruction text (what the answer must not repeat)."""
    rules = instructions(answer_language)
    parts = []
    turns = visible_turns(context)
    if turns:
        said = "\n".join(f"{'User' if role == 'user' else 'Assistant'}: {text}" for role, text in turns)
        parts.append(f"The conversation the user has on screen (for reference only):\n{untrusted.data_block(said)}")
    selection = clip(selection, MAX_SELECTION, one_line=False)
    if selection:
        where = untrusted.safe_label(source, MAX_SOURCE) if source else ""
        parts.append(f"The text the user selected{f' (from: {where})' if where else ''}:\n{untrusted.data_block(selection)}")
    parts.append(f"The user's side question: {clip(question, MAX_QUESTION)}")
    return [{"role": "system", "content": rules}, {"role": "user", "content": "\n\n".join(parts)}], rules


def note_for_chat(rows) -> str:
    """What the chat is told about the side questions asked since its last turns: (selection, question, answer) each,
    oldest first. Empty when there is none."""
    rows = [r for r in rows if str(r[1] or "").strip() and str(r[2] or "").strip()][-NOTE_ROWS:]
    if not rows:
        return ""
    lines = []
    for selection, question, answer in rows:
        about = clip(selection, NOTE_CHARS[0])
        lines.append((f"About \"{about}\": " if about else "") + f"the user asked \"{clip(question, NOTE_CHARS[1])}\" and was "
                     f"answered \"{clip(answer, NOTE_CHARS[2])}\"")
    return ("While reading, the user asked side questions in a separate panel. They are not part of this conversation's "
            "messages; they are listed here so that you know what the user already asked and was told. Do not repeat "
            "them unless the user comes back to them.\n" + untrusted.data_block("\n".join(lines)))
