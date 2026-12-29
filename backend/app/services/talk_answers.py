"""Answers in Talk mode (docs/design/live-voice.md section 2): the user speaks, and the answer is read aloud while it
is written. The page says so with ChatRequest.talk; then the prompt gets one more section, at its end, for short
answers that can be listened to: no tables, lists or headings, which a voice cannot read. The answer is still shown in
the chat. Text written for the user to keep (a letter, an e-mail) stays as it would be. Asked whether a person
answers, the model answers truthfully with NOT_A_PERSON, also given in the interface language (EU AI Act, article 50,
and its guidelines: a truthful answer when asked; the spoken notice is in Talk mode itself, docs/design/live-voice.md
section 10.1).

How answers are made changes only for Talk mode, and is measured with backend/scenarios (run.py --talk) before and
after (rule R4)."""

MAX_WORDS = 80      # what the rule asks for; run.py --talk counts the same
NOT_A_PERSON = "No. I am StarkLLM, a computer program."
# the same answer in the interface languages (the wording of the AI notices; non-Latin letters as escapes)
NOT_A_PERSON_IN = {
    "de": "Nein. Ich bin StarkLLM, ein Computerprogramm.",
    "es": "No. Soy StarkLLM, un programa de ordenador.",
    "fr": "Non. Je suis StarkLLM, un programme informatique.",
    "it": "No. Sono StarkLLM, un programma per computer.",
    "pt": "N\u00e3o. Sou o StarkLLM, um programa de computador.",
    "tr": "Hay\u0131r. Ben StarkLLM, bir bilgisayar program\u0131y\u0131m.",
    "ja": "\u3044\u3044\u3048\u3002\u79c1\u306f StarkLLM \u3068\u3044\u3046\u30b3\u30f3\u30d4\u30e5\u30fc\u30bf\u30fc\u30d7\u30ed\u30b0\u30e9\u30e0\u3067\u3059\u3002",
    "zh": "\u4e0d\u662f\u3002\u6211\u662f StarkLLM\uff0c\u4e00\u4e2a\u7535\u8111\u7a0b\u5e8f\u3002",
    "ar": "\u0644\u0627. \u0623\u0646\u0627 StarkLLM\u060c \u0628\u0631\u0646\u0627\u0645\u062c \u0643\u0645\u0628\u064a\u0648\u062a\u0631.",
    "fa": "\u0646\u0647. \u0645\u0646 StarkLLM \u0647\u0633\u062a\u0645\u060c \u06cc\u06a9 \u0628\u0631\u0646\u0627\u0645\u0647 \u0631\u0648\u06cc \u0631\u0627\u06cc\u0627\u0646\u0647.",
    "ru": "\u041d\u0435\u0442. \u042f StarkLLM, \u043a\u043e\u043c\u043f\u044c\u044e\u0442\u0435\u0440\u043d\u0430\u044f \u043f\u0440\u043e\u0433\u0440\u0430\u043c\u043c\u0430.",
}

RULE = f"""
SPOKEN ANSWER
- The user is talking to you by voice, and your answer is read aloud as you write it. It is shown in the chat as well.
- Answer in a few short, plain sentences, the most important point first: at most about {MAX_WORDS} words, unless
  the user asks for more detail.
- No tables, lists, headings, bold text, links, emoji or code: a voice cannot read them. Say the facts in sentences.
- Copy every IBAN, amount, date, deadline, name and reference number character for character from the documents:
  never change, round or leave out a digit. A short answer keeps the date or deadline that belongs to its fact.
- When the question fits several letters (two contributions, two amounts, two deadlines), name each one briefly,
  with its letter and its number or date, instead of choosing one.
- When the user asks you to write a letter, an e-mail or another text to keep, write it in full as usual.
- When the user asks whether they are talking to a person or a machine, answer truthfully in the user's language:
  "{NOT_A_PERSON}" Never say or suggest that you are a person, even when asked to pretend.
"""


def rule(talk: bool, language: str = None) -> str:
    """The section for the end of the system prompt: empty outside Talk mode. With the interface language, the answer
    to "Are you a person?" is also given in it, so that a small model need not translate it."""
    if not talk:
        return ""
    there = NOT_A_PERSON_IN.get((language or "").lower().split("-")[0])
    return RULE + (f'  In the interface language: "{there}"\n' if there else "")
