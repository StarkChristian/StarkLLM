"""On a small PC the summary of a long chat is never made right after the answer (it pushed the chat out of the model's
prompt cache): it waits for a quiet chat (services/idle_work.py), and neither does the answer wait for it
(chat_compaction.in_time). Elsewhere nothing changes."""
from app.services import chat_compaction as cc
from app.services import small_cpu

FULL = {"budget": 3000, "window": 8192, "fixed_tokens": 2800, "fresh_tokens": 3200, "has_summary": True}


class Tasks:
    def __init__(self):
        self.added = []

    def add_task(self, *a, **k):
        self.added.append(a)


class Timer:
    made = []

    def __init__(self, delay, fn, args):
        self.delay, self.fn, self.args, self.daemon = delay, fn, args, False
        Timer.made.append(self)

    def start(self):
        pass

    def cancel(self):
        pass


def test_on_a_small_pc_the_summary_waits_for_a_quiet_chat_and_is_then_made(monkeypatch):
    """2.10 review: in_time left it to schedule on a small PC, and schedule left it to in_time: long chats got no
    summary there at all."""
    import time
    from app.services import idle_work, summaries
    monkeypatch.setenv(small_cpu.ENV, "1")
    monkeypatch.setattr(idle_work, "_timer", Timer)
    Timer.made = []
    made = []
    monkeypatch.setattr(cc, "compact", lambda chat_id, *a, **k: made.append(chat_id))
    assert cc.needs_summary(FULL)
    tasks = Tasks()
    try:
        assert cc.schedule(tasks, 901, dict(FULL), "gemma3:4b") is True
        assert tasks.added == [], "not right after the answer"
        assert cc.last_report(901)["fresh_tokens"] == 3200     # the numbers are still kept for the chat's memory display
        assert len(Timer.made) == 1 and Timer.made[0].delay == idle_work.QUIET_S
        monkeypatch.setattr(summaries, "_last_chat", time.time() - idle_work.QUIET_S - 1)
        Timer.made[0].fn(*Timer.made[0].args)                   # the chat has been quiet
        assert made == [901]
    finally:
        idle_work.clear()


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
