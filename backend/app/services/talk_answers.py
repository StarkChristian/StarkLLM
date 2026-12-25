"""Answers in Talk mode (docs/design/live-voice.md section 2): the user speaks, and the answer is read aloud while it
is written. The page says so with ChatRequest.talk; then the prompt gets one more section, at its end, for short
answers that can be listened to: no tables, lists or headings, which a voice cannot read. The answer is still shown in
the chat. Text written for the user to keep (a letter, an e-mail) stays as it would be. Asked whether a person
answers, the model says that it is StarkLLM, an AI program (EU AI Act, article 50; the spoken notice is in Talk mode
itself, docs/design/live-voice.md section 10.1).

How answers are made changes only for Talk mode, and is measured with backend/scenarios (run.py --talk) before and
after (rule R4)."""

MAX_WORDS = 80      # what the rule asks for; run.py --talk counts the same

RULE = f"""
SPOKEN ANSWER
- The user is talking to you by voice, and your answer is read aloud as you write it. It is shown in the chat as well.
- Answer in a few short, plain sentences, the most important point first: at most about {MAX_WORDS} words, unless
  the user asks for more detail.
- No tables, lists, headings, bold text, links, emoji or code: a voice cannot read them. Say the facts in sentences.
- Names, amounts, dates and reference numbers stay exactly as written in the documents.
- When the user asks you to write a letter, an e-mail or another text to keep, write it in full as usual.
- When the user asks whether they are talking to a person, say that you are StarkLLM, an AI program on their computer.
"""


def rule(talk: bool) -> str:
    """The section for the end of the system prompt: empty outside Talk mode."""
    return RULE if talk else ""
