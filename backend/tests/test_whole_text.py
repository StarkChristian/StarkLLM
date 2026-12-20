"""A text the chat has been writing comes back whole and word for word (services/whole_text.py)."""
from types import SimpleNamespace as N

import pytest

from app.services import chat_compaction, whole_text

ASK = "Show me the whole speech as it is now."
FIRST = ("Good evening, dear guests. Rosalind drove the bus through our town for 31 years, in snow, in heat and on every holiday. "
         "Once she turned around because a child had left a doll on the last seat, and she was late for the first time in her life. "
         "Her colleagues bet that she would give up the night line within a month; she stayed for nineteen years. "
         "Her neighbour gets ginger biscuits every December, although he has never once said hello to her. Please raise your glasses to Rosalind!")
SECOND = FIRST.replace("31 years", "33 years")
TALK = "Give a speech slowly and breathe before you begin, look at the people you know best and take a sip of water in between. " * 5


def rows(*pairs):
    return [N(role=role, content=text) for q, a in pairs for role, text in (("user", q), ("assistant", a))]


CHAT = [("Write a first version of the speech.", FIRST), ("33 years, not 31.", SECOND), ("How do I stay calm?", TALK),
        ("Add one sentence for her dog.", 'You can add this to the speech: "And of course Pepper, the truest judge of every day she had."'),
        ("What time is it there?", "Half past six.")]


@pytest.mark.parametrize("question", [
    "Show me the whole speech as it is now.",
    "Read me the final version of the letter.",
    "Zeig mir die ganze Rede, wie sie jetzt ist.",
    "Montre-moi tout le discours tel qu'il est maintenant.",
    "Muéstrame el discurso completo tal como está ahora.",
    "Mostrami tutto il discorso com'è adesso.",
    "Konuşmanın tamamını şu anki haliyle göster.",
    "把整篇演讲现在的样子给我看看。",
    "今のスピーチの全文を見せてください。",
    "\u0623\u0631\u0646\u064a \u0627\u0644\u062e\u0637\u0627\u0628 \u0643\u0627\u0645\u0644\u0627\u064b \u0643\u0645\u0627 \u0647\u0648 \u0627\u0644\u0622\u0646.",
    "\u06a9\u0644 \u0633\u062e\u0646\u0631\u0627\u0646\u06cc \u0631\u0627 \u0647\u0645\u0627\u0646\u200c\u0637\u0648\u0631 \u06a9\u0647 \u0627\u0644\u0627\u0646 \u0647\u0633\u062a \u0646\u0634\u0627\u0646\u0645 \u0628\u062f\u0647."])
def test_the_question_for_the_whole_text_in_ten_languages(question):
    assert whole_text.asked(question)


@pytest.mark.parametrize("question", ["What did the letter say?", "Write a short letter to Mr Tully.", "Is the whole letter a scam?",
                                      "Show me how to make a full backup.", "How long is the whole speech?"])
def test_other_questions_ask_for_no_whole_text(question):
    assert not whole_text.asked(question)


def test_the_newest_full_version_comes_word_for_word_with_the_later_changes():
    note = whole_text.look_up(rows(*CHAT), ASK)
    assert note.startswith(SECOND) and "31 years" not in note and "sip of water" not in note
    assert "Add one sentence for her dog." in note and "the truest judge of every day" in note


def test_a_text_written_anew_counts_not_the_older_one_with_more_versions():
    new = FIRST.upper().replace(" ", " so ")
    chat = CHAT + [("Write the speech anew.", new), ("Put the dog in.", new + " PEPPER TOO.")]
    assert whole_text.look_up(rows(*chat), ASK).startswith(new + " PEPPER TOO.")


def test_without_versions_of_a_text_there_is_no_note():
    assert whole_text.look_up(rows(("How do I stay calm?", TALK), ("And the meal?", "After it.")), ASK) == ""


def test_a_text_is_never_cut_and_not_shown_twice():
    note, ask = whole_text.look_up(rows(*CHAT), ASK), [{"role": "user", "content": ASK}]
    assert whole_text.add(ask, note, 500) == ask and whole_text.room(note, 500) == 0
    shown = [{"role": "assistant", "content": SECOND}] + ask
    assert whole_text.add(shown, note, 8192) == shown


def test_the_prompt_has_the_text_when_the_turn_has_left_it():
    chat = N(id=0, _whole_text=whole_text.look_up(rows(*CHAT), ASK), _earlier=[], _has_summary=True, _fresh_messages=2)
    old = [m for q, a in CHAT + [("Something else?", "A long answer about the weather. " * 300)] * 6 for m in
           ({"role": "user", "content": q}, {"role": "assistant", "content": a})]
    out = chat_compaction.fit([{"role": "system", "content": "You are StarkLLM."}, *old, {"role": "user", "content": ASK}], "m",
                              N(provider="ollama", base_url=None), {"num_ctx": 8192}, None, chat)
    assert out[-1]["content"] == ASK and SECOND in out[-2]["content"]
    assert chat_compaction.context_budget.estimate_tokens("".join(m["content"] for m in out)) < 8192


def test_a_text_that_still_stands_in_the_prompt_takes_no_room():
    ask, report = {"role": "user", "content": ASK}, []
    chats = [N(id=0, _whole_text=note, _earlier=[], _has_summary=True, _fresh_messages=4) for note in ("", whole_text.look_up(rows(*CHAT), ASK))]
    talk = [m for q, a in CHAT for m in ({"role": "user", "content": q}, {"role": "assistant", "content": a})]
    for chat in chats:
        report.append(chat_compaction.fit([{"role": "system", "content": "You are StarkLLM."}, *talk, ask], "m", N(provider="ollama", base_url=None),
                                          {"num_ctx": 8192}, None, chat))
    assert report[0] == report[1]
