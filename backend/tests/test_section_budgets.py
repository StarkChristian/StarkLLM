"""#560: token budgets per part of the prompt (documents, summaries, tool result, history), from the model's window;
the question is never cut."""
import json
from pathlib import Path

import pytest

from app.services import context_budget as cb, summaries, untrusted

# Persian text lives in a fixture file (scripts/check-languages.py: no Arabic script in code)
FA = json.loads((Path(__file__).parent / "fixtures" / "context_fa" / "section_budgets.json")
                .read_text(encoding="utf-8"))["contract_words"]
ZH = "租金每月支付"
TOOL_HEAD = "Result of the tool list_directory:\n\n"


def test_the_budgets_grow_with_the_window():
    small, large = cb.section_budgets(8192), cb.section_budgets(32768)
    assert 0 < small["summaries"] < large["summaries"] and 0 < small["tool_result"] < large["tool_result"]
    # at 16384 the summaries get what 20,000 English characters were before
    assert abs(cb.section_budgets(16384)["summaries"] - 20000 / cb.LATIN_CHARS_PER_TOKEN) < 400
    assert cb.room(16384) == 16384 - cb.ANSWER_TOKENS - cb.safety_margin(16384)


@pytest.mark.parametrize("text", [FA * 2000, ZH * 3000, "The rent is due on the first. " * 1500])
def test_cut_to_tokens_fits_and_keeps_both_ends(text):
    out = cb.cut_to_tokens(text, 1000)
    assert cb.estimate_tokens(out) <= 1000
    assert out.startswith(text[:200]) and out.endswith(text[-50:]) and "shortened" in out
    assert cb.cut_to_tokens("short", 1000) == "short"


def _summaries(text):
    part = {"pages": [1, 10], "titles": ["One", "Two"], "summary": text}
    return {"document": text, "sections": [{"pages": [1, 10], "title": "One", "summary": text}], "parts": [part] * 12}


def test_persian_summaries_are_measured_in_tokens_not_characters():
    data = _summaries(FA * 120)                                      # ~2,500 characters a block
    by_chars, _ = summaries.build_context([("book.pdf", data)], "summary of book.pdf")
    by_tokens, _ = summaries.build_context([("book.pdf", data)], "summary of book.pdf", 3000)
    assert len(by_chars) > 15000                                     # 20,000 characters: ~11,000 tokens of Persian
    assert cb.estimate_tokens(by_tokens) <= 3000 < cb.estimate_tokens(by_chars)
    assert by_tokens.startswith("[Summary of book.pdf, the whole document")


def test_a_large_tool_result_of_this_turn_is_cut_to_its_share():
    question = {"role": "user", "content": "Which files are in the folder?"}
    call = {"role": "assistant", "content": "```tool_call\n{\"name\": \"list_directory\"}\n```"}
    result = {"role": "user", "content": TOOL_HEAD + "[FILE] " + FA * 1500}
    msgs = [{"role": "system", "content": "rules"}, question, call, result]
    out = cb.fit_chat_messages(msgs, 8192)
    assert out[1] == question and out[2] == call
    assert out[3]["content"].startswith(TOOL_HEAD) and "shortened" in out[3]["content"]
    assert cb.estimate_tokens(out[3]["content"]) <= cb.section_budgets(8192)["tool_result"]
    # a small result stays whole
    small = dict(result, content=TOOL_HEAD + "[FILE] a.pdf")
    assert cb.fit_chat_messages(msgs[:3] + [small], 8192)[3] == small


@pytest.mark.parametrize("window", [4096, 8192, 16384])
@pytest.mark.parametrize("question_text", ["How much is the rent?", FA * 300, ZH * 400])
def test_the_question_is_never_cut(window, question_text):
    """Documents, a long history and a large question: the documents and the history give way, never the question."""
    passages = "\n\n".join(f"[Document: contract.pdf (Chunk {i})]\n" + FA * 60 for i in range(40))
    system = "rules\n" + untrusted.data_block(passages)
    history = []
    for i in range(30):
        history += [{"role": "user", "content": f"q{i} " + FA * 40}, {"role": "assistant", "content": f"a{i} " + FA * 40}]
    question = {"role": "user", "content": question_text}
    msgs = [{"role": "system", "content": system}] + history + [question, {"role": "system", "content": "reminder"}]
    out = cb.fit_chat_messages(msgs, window)
    assert out[-2] == question and out[-1]["content"] == "reminder"
    assert out[0]["content"].startswith("rules\n")
    if cb.estimate_tokens(question_text) + 600 < cb.room(window):
        assert cb.estimate_messages(out) <= window - cb.ANSWER_TOKENS
