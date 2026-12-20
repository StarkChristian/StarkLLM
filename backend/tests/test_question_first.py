"""What belongs to the question comes first in a full prompt: the passages of the user's letter, what was just said, what no
summary covers. Lines looked up in the chat (services/earlier_messages.py) take what is left, and only what they need.

A chat about a letter, one question after another, with a longer and longer summary: the end of the letter, where the
contact person stands, must not leave the prompt for lines the program looked up."""
from types import SimpleNamespace as N

import pytest

from app.services import chat_compaction, context_budget, earlier_messages, untrusted

LETTER = ["The tax office of Millbrook has checked your return. Please pay 1,305 pounds by 16 March 2027. " * 6,
          "Your contact is Ms Wendover, room 318, Sunday and Tuesday from 9:00 to 12:00."]
LAST = ("Sorry, I got it wrong: the receipt is from 29 May.", "Thank you, 29 May is noted.")
OLD = ["I have found the receipt for the desk, number 99120, from the shop in Elm Street.",
       "The language course was for my work with customers abroad, twice a week.",
       "Please never write in the letter that I was late last year."]
ASK = "Back to the letter for the desk, the course and the receipt: who deals with my case at work?"
FOUND = [(t, t) for t in OLD]


def prompt(summary_words: int) -> list:
    passages = "\n\n".join(f"[Document: tax_letter.txt (Chunk {i})]\n{p}" for i, p in enumerate(LETTER, 1))
    talk = [m for t in OLD for m in ({"role": "user", "content": t}, {"role": "assistant", "content": "All right. " * 60})]
    return [{"role": "system", "content": "You are StarkLLM. " + "Keep to the rules. " * 900 + untrusted.data_block(passages)},
            {"role": "system", "content": "Summary of the earlier messages: " + "word " * summary_words}, *talk,
            {"role": "user", "content": LAST[0]}, {"role": "assistant", "content": LAST[1]}, {"role": "user", "content": ASK}]


def fitted(words: int, found: list, summed: bool = True, fresh: int = 3) -> list:
    chat = N(id=0, _earlier=found, _whole_text="", _has_summary=summed, _fresh_messages=fresh)
    context_budget._calibration.clear()
    return chat_compaction.fit(prompt(words), "m", N(provider="ollama", base_url=None), {"num_ctx": 8192}, None, chat)


def text(messages: list) -> str:
    return "\n".join(m["content"] for m in messages)


@pytest.mark.parametrize("summed", [True, False])
def test_looked_up_lines_cost_the_question_nothing_whatever_the_length(summed):
    full, together = 0, 0
    for words in range(0, 2600, 40):
        without, out = text(fitted(words, [], summed)), text(fitted(words, FOUND, summed))
        for needed in (LETTER[1], *LAST):
            assert needed not in without or needed in out, (words, needed)
        full += LETTER[1] not in without
        together += earlier_messages.HEAD in out and LETTER[1] in out
    assert full and together       # both were seen: a prompt too full for the letter, and the letter beside looked-up lines


def test_what_no_summary_covers_stays_before_looked_up_lines():
    for words in range(0, 2600, 40):
        without, out = fitted(words, [], fresh=7), fitted(words, FOUND, fresh=7)
        kept = [m["content"] for m in without if m["role"] != "system"]
        assert all(t in text(out) for t in (kept[-7:] if len(kept) >= 7 else kept[-3:])), words


def test_lines_of_messages_that_do_not_fit_anyway_come_back():
    """The uncovered messages are too many: what was said in those that went is looked up, not given up for one more of them."""
    chat = prompt(0)
    long = [m for i in range(30) for m in ({"role": "user", "content": f"Question {i}."}, {"role": "assistant", "content": "word " * 250})]
    chat = [{"role": "system", "content": "You are StarkLLM."}, {"role": "user", "content": OLD[0]}, {"role": "assistant", "content": "Good."}, *long, chat[-1]]
    state = N(id=0, _earlier=[(OLD[0], OLD[0])], _whole_text="", _has_summary=True, _fresh_messages=len(chat) - 1)
    out = chat_compaction.fit(chat, "m", N(provider="ollama", base_url=None), {"num_ctx": 8192}, None, state)
    assert OLD[0] in text(out) and out[-1]["content"] == ASK


def test_the_note_takes_the_room_it_needs_and_no_more():
    short = [(OLD[0], OLD[0])]
    note = [m for m in earlier_messages.add([{"role": "user", "content": ASK}], short, 8192) if m["role"] == "system"]
    used = context_budget.estimate_messages(note)
    assert used <= earlier_messages.room(short, 8192) <= used + 20
    assert earlier_messages.room([], 8192) == 0


def test_a_passage_that_stands_there_twice_counts_once():
    block = untrusted.data_block("[Document: a.txt (Chunk 1)]\nOne.\n\n[Document: a.txt (Chunk 2)]\nTwo.\n\n[Document: a.txt (Chunk 1)]\nOne.")
    assert len(context_budget.passages([{"role": "system", "content": block}])) == 2
