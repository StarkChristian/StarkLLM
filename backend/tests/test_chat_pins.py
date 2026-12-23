"""Pins (context step 3, proposal P6): pinned messages stay in their place when older and newer ones are left out,
their share of the window is capped, and the summary keeps the names of the files its part of the chat used."""
import json
from types import SimpleNamespace

from app.services import chat_pins, context_budget


def _msg(i, chars=2000):
    return {"role": "user" if i % 2 == 0 else "assistant", "content": f"[{i}] " + "x" * chars}


def test_fit_history_keeps_a_pinned_old_message_in_its_place():
    history = [_msg(i) for i in range(40)]
    budget = 6000
    plain, _ = context_budget.fit_history(history, budget)
    assert not any(m["content"].startswith("[2] ") for m in plain)
    kept, report = context_budget.fit_history(history, budget, keep={2})
    texts = [m["content"] for m in kept]
    assert texts[0].startswith("[2] ") and texts[0] == history[2]["content"]          # whole, and first (its place)
    assert texts[-1].startswith("[39] ")                                           # the newest stay
    assert context_budget.estimate_messages(kept) <= budget
    assert report["dropped"] == 40 - len(kept)


def test_pinned_messages_over_their_share_keep_beginning_and_end():
    history = [_msg(i, 9000) for i in range(12)]
    kept, _ = context_budget.fit_history(history, 8000, keep={0, 2}, keep_budget=2000)
    pinned = [m for m in kept if m["content"].startswith(("[0] ", "[2] "))]
    assert len(pinned) == 2
    assert context_budget.estimate_messages(pinned) < context_budget.estimate_messages([history[0], history[2]])


def test_kept_positions_only_when_the_prompt_matches_the_rows():
    chat = SimpleNamespace(pins=json.dumps({"messages": [11, 13], "documents": []}), _history_ids=[10, 11, 12, 13])
    assert chat_pins.kept_positions(chat, 4) == {1, 3}
    assert chat_pins.kept_positions(chat, 3) == set()          # e.g. compare mode dropped a message: keep nothing
    chat.pins = "not json"
    assert chat_pins.kept_positions(chat, 4) == set()


def test_the_summary_keeps_the_file_names_of_its_part():
    rows = [SimpleNamespace(role="assistant", sources=json.dumps({"ws": ["lease.pdf (Page 4)", "lease.pdf (Page 7)"],
                                                                  "kb": ["tax 2025.docx (Section: 'A', Chunk 1)"]})),
            SimpleNamespace(role="user", sources=None),
            SimpleNamespace(role="assistant", sources="broken")]
    files = chat_pins.files_of(rows)
    assert files == ["lease.pdf", "tax 2025.docx"]
    summary = "STANDING INSTRUCTIONS:\n- none\nDOCUMENTS AND FILES:\n- none\nOPEN QUESTIONS:\n- none"
    out = chat_pins.with_files(summary, files)
    assert out == ("STANDING INSTRUCTIONS:\n- none\nDOCUMENTS AND FILES:\n- lease.pdf\n- tax 2025.docx\n"
                   "OPEN QUESTIONS:\n- none")
    assert chat_pins.with_files(out, files) == out                   # nothing twice
    assert chat_pins.with_files("GOALS:\n- x", ["a.pdf"]).endswith("DOCUMENTS AND FILES:\n- a.pdf")
