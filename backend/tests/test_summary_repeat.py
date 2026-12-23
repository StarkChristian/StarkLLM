"""A model that writes the chat's summary again and again is stopped, and a line cut off by the length limit is not stored."""
import pytest

from app.services import chat_compaction as cc
from app.services import llm_service as llm
from app.services import summary_sections as sec

BLOCK = ("STANDING INSTRUCTIONS: - none\nWARNINGS: - none\nFACTS THE USER GAVE: - the balcony faces south-west\n- a new chain costs 64 euros\n"
         "GOALS: - to learn about stars\nDECISIONS AND AGREEMENTS: - none\nDOCUMENTS AND FILES: - none\nOPEN QUESTIONS: - none\n")
MORE = "FACTS THE USER GAVE: - the order number is F-33904\nGOALS: - to find the pole star\n"


def ask(monkeypatch, text, tokens=0):
    """(what _ask_model gives back, how many pieces of the answer it read)."""
    read = []

    def model(*a, **k):
        for i in range(0, len(text), 7):
            read.append(i)
            yield text[i:i + 7]
        llm._stream_stats.value = {"tokens": tokens or k["options"]["num_predict"] if tokens is not None else 1, "seconds": 1.0}
    monkeypatch.setattr(llm.llm_service, "generate_chat", model)
    return cc._ask_model("m", "ollama", None, None, "", ["User: hi"], 1e12), len(read)


def test_the_first_heading_a_second_time_ends_the_request(monkeypatch):
    out, read = ask(monkeypatch, BLOCK * 6, None)
    assert out == BLOCK and read < len(BLOCK * 2) / 7


def test_a_second_block_with_new_lines_counts_and_a_third_does_not(monkeypatch):
    out, read = ask(monkeypatch, BLOCK + MORE * 5, None)
    assert out == BLOCK + MORE and read < len(BLOCK + MORE * 3) / 7
    assert sec.read(out)[sec.FACTS] == ["the balcony faces south-west", "a new chain costs 64 euros", "the order number is F-33904"]


@pytest.mark.parametrize("end, left", [
    ("GOALS: - to learn\n- a new chain costs 6", "GOALS: - to learn"),
    ("GOALS: - to learn about the stars - a new chain costs 6", "GOALS: - to learn about the stars"),
    ("GOALS: - to learn\n", "GOALS: - to learn\n"),
])
def test_the_item_cut_off_by_the_length_limit_goes(monkeypatch, end, left):
    assert ask(monkeypatch, end)[0] == left
    assert ask(monkeypatch, end, None)[0] == end            # not at the limit: nothing is taken away


def test_an_ordinary_summary_stays_as_it_is(monkeypatch):
    for text in (BLOCK, BLOCK.rstrip("\n"), "no headings at all"):
        assert ask(monkeypatch, text, None)[0] == text
