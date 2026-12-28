"""On a small PC the summary of a long chat is made before the answer when it is needed, never in the background after
it (services/chat_compaction.schedule). Elsewhere nothing changes."""
from app.services import chat_compaction as cc
from app.services import small_cpu

FULL = {"budget": 3000, "window": 8192, "fixed_tokens": 2800, "fresh_tokens": 3200, "has_summary": True}


class Tasks:
    def __init__(self):
        self.added = []

    def add_task(self, *a, **k):
        self.added.append(a)


def test_no_background_summary_on_a_small_pc(monkeypatch):
    monkeypatch.setenv(small_cpu.ENV, "1")
    assert cc.needs_summary(FULL)
    tasks = Tasks()
    assert cc.schedule(tasks, 901, dict(FULL), "gemma3:4b") is False
    assert tasks.added == []
    assert cc.last_report(901)["fresh_tokens"] == 3200     # the numbers are still kept for the chat's memory display


def test_other_pcs_and_other_providers_keep_it(monkeypatch):
    monkeypatch.setenv(small_cpu.ENV, "0")
    tasks = Tasks()
    assert cc.schedule(tasks, 902, dict(FULL), "gemma3:4b") is True
    assert len(tasks.added) == 1 and tasks.added[0][0] is cc.compact
    # on a small PC, a model on another server is not the PC's own processor
    monkeypatch.setenv(small_cpu.ENV, "1")
    tasks = Tasks()
    assert cc.schedule(tasks, 903, dict(FULL), "gpt-4o", "openai") is True
    assert len(tasks.added) == 1


def test_the_summary_before_the_answer_still_comes_on_a_small_pc(monkeypatch):
    """Older turns that no summary covers leave the prompt: in_time gets its work, as on every PC."""
    from types import SimpleNamespace
    monkeypatch.setenv(small_cpu.ENV, "1")
    chat = SimpleNamespace(id=904)
    numbers = {"before": 4, "fresh_messages": 2, "dropped": 6, "auto_summary": True}
    assert cc._catch_up_of([{"role": "user", "content": "x"}], numbers, "gemma3:4b", chat) is not None
