"""The rule about the user's own information in this chat (prompt_cache.OWN_WORDS_RULE) belongs to the lasting part of
the system prompt. Right after a summary the prompt can hold the summary but no earlier answer; the rule must stay
then, so the start of the prompt is the same in the turn of the summary and the turn after it, and Ollama does not
read the whole prompt again (Line K, long Arabic chats on a small PC: about 6,000 tokens once per summary)."""
from app.services import prompt_cache
from app.services.chat_compaction import PROMPT_HEAD

SYSTEM = {"role": "system", "content": "You are StarkLLM.\nLASTING RULES\n" + prompt_cache.TURN_PART + "Today is Monday.\n"}
SUMMARY = {"role": "system", "content": PROMPT_HEAD + "\n<data>- the rent is 4,350</data>"}


def _first(messages):
    return prompt_cache.arrange(messages, chat_key=7)[0]["content"]


def test_a_summary_alone_keeps_the_rule():
    after_summary = _first([SYSTEM, SUMMARY, {"role": "user", "content": "What is the rent?"}])
    assert "THIS CHAT:" in after_summary


def test_the_start_stays_the_same_from_the_turn_of_the_summary_to_the_next():
    turn_of_summary = _first([SYSTEM, SUMMARY, {"role": "user", "content": "What is the rent?"}])
    next_turn = _first([SYSTEM, SUMMARY, {"role": "user", "content": "What is the rent?"},
                        {"role": "assistant", "content": "4,350."}, {"role": "user", "content": "And the deposit?"}])
    assert turn_of_summary.partition("Today is")[0] == next_turn.partition("Today is")[0]


def test_a_first_question_has_no_rule():
    assert "THIS CHAT:" not in _first([SYSTEM, {"role": "user", "content": "Hello"}])
