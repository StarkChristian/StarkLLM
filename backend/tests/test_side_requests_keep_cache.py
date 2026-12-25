"""Side requests no longer push the chat out of Ollama's cache (docs/design/speed-and-routing-2.10.md, F1): the summary
follows the chat's lasting system part, and on a small PC the memory suggestions, the earlier-chats index and the
catch-up summary wait for a quiet chat."""
from types import SimpleNamespace

import pytest

from app.services import chat_compaction as cc
from app.services import idle_work, prompt_cache, summaries, summary_prefix

LASTING = {"role": "system", "content": "You are StarkLLM. " * 50}
DOCS = {"role": "system", "content": prompt_cache.DOCS_HEAD + "passage " * 200}
SUMMARY = {"role": "system", "content": cc.PROMPT_HEAD + "\nold summary"}
CHAT = [LASTING, DOCS, SUMMARY, {"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"},
        {"role": "user", "content": "and now?"}]


@pytest.fixture(autouse=True)
def _shared(monkeypatch):
    monkeypatch.setattr(summary_prefix, "SHARE", True)


class OneSlotOllama:
    """Ollama with one cached prompt per model: counts the characters read anew per request."""

    def __init__(self):
        self.cached, self.read = "", []

    def __call__(self, model, messages, stream=False, **k):
        text = "".join(f"<{m['role']}>{m['content']}" for m in messages)
        same = 0
        while same < min(len(text), len(self.cached)) and text[same] == self.cached[same]:
            same += 1
        self.read.append(len(text) - same)
        self.cached = text
        return iter(["STANDING INSTRUCTIONS:\n- none\n", "FACTS THE USER GAVE:\n- hi"])


@pytest.fixture
def ollama(monkeypatch):
    from app.services.llm_service import llm_service
    fake = OneSlotOllama()
    monkeypatch.setattr(llm_service, "generate_chat", fake)
    monkeypatch.setattr(summaries, "_last_chat", 0.0)
    return fake


def summarise(chat_id=7, model="qwen3:4b-instruct", provider="ollama", window=16384):
    return cc._ask_model(model, provider, None, None, "", ["User: hi", "Assistant: hello"], 1.0, window, None, chat_id)


def test_the_summary_follows_the_chats_system_part_and_the_next_answer_reads_only_its_new_part(ollama):
    summary_prefix.remember(7, "qwen3:4b-instruct", CHAT)
    ollama("qwen3:4b-instruct", CHAT)                      # the answer before: its prompt is cached
    assert summarise().startswith("STANDING INSTRUCTIONS")
    lasting = len(f"<system>{LASTING['content']}<system>{DOCS['content']}")
    assert ollama.read[1] < sum(len(m["content"]) for m in CHAT) - lasting + 2000   # the system part was not read again
    ollama("qwen3:4b-instruct", CHAT)                      # the next answer
    assert ollama.read[2] < len(str(CHAT)) - lasting       # the system part and the documents are still cached


def test_without_the_change_the_next_answer_read_everything_again(ollama):
    ollama("qwen3:4b-instruct", CHAT)
    summarise(chat_id=8)                                   # nothing remembered for this chat: the summary's own prompt
    ollama("qwen3:4b-instruct", CHAT)
    assert ollama.read[2] >= len(LASTING["content"]) + len(DOCS["content"])


def test_the_shared_system_part_is_background_and_the_request_and_the_data_stay_as_they_were(ollama):
    summary_prefix.remember(7, "qwen3:4b-instruct", CHAT)
    msgs = summary_prefix.messages(7, "qwen3:4b-instruct", "ollama", "REQUEST", "BODY", 16384, 500)
    assert msgs[:2] == [LASTING, DOCS] and msgs[2]["content"] == summary_prefix.NOTE + "REQUEST"
    assert msgs[3] == {"role": "user", "content": "BODY"} and SUMMARY not in msgs


@pytest.mark.parametrize("model, provider, window", [("gemma3:4b", "ollama", 16384), ("qwen3:4b-instruct", "openai", 16384),
                                                     ("qwen3:4b-instruct", "ollama", 1024)])
def test_another_model_a_cloud_provider_or_a_window_too_small_keep_the_summarys_own_prompt(model, provider, window):
    summary_prefix.remember(7, "qwen3:4b-instruct", CHAT)
    assert summary_prefix.messages(7, model, provider, "REQUEST", "BODY", window, 500) == [
        {"role": "system", "content": "REQUEST"}, {"role": "user", "content": "BODY"}]


class FakeTimer:
    made = []

    def __init__(self, delay, fn, args):
        self.delay, self.fn, self.args, self.cancelled = delay, fn, args, False
        FakeTimer.made.append(self)

    def start(self):
        pass

    def cancel(self):
        self.cancelled = True

    def fire(self):
        self.fn(*self.args)


@pytest.fixture
def small_pc(monkeypatch):
    monkeypatch.setenv("STARKLLM_SMALL_CPU", "1")
    FakeTimer.made = []
    monkeypatch.setattr(idle_work, "_timer", FakeTimer)
    return FakeTimer


def test_elsewhere_the_work_runs_after_the_answer_as_before():
    ran = []
    tasks = SimpleNamespace(add_task=lambda fn, *a, **k: ran.append((fn, a, k)))
    idle_work.add(tasks, ("suggest", 1), print, "x", owner=1)
    assert ran == [(print, ("x",), {"owner": 1})] and idle_work.waiting() == []


def test_on_a_small_pc_it_waits_for_a_quiet_chat_and_a_question_meanwhile_makes_it_wait_again(small_pc, monkeypatch):
    import time
    ran = []
    tasks = SimpleNamespace(add_task=lambda *a, **k: ran.append("at once"))
    monkeypatch.setattr(summaries, "_last_chat", time.time())
    idle_work.add(tasks, ("suggest", 1), ran.append, "first")
    idle_work.add(tasks, ("suggest", 1), ran.append, "newer")         # replaces the one still waiting
    assert small_pc.made[0].cancelled and small_pc.made[1].delay == idle_work.QUIET_S
    small_pc.made[0].fire()                                           # a replaced timer does nothing
    small_pc.made[1].fire()                                           # the user asked 0 s ago: wait again
    assert ran == [] and len(small_pc.made) == 3 and small_pc.made[2].delay > idle_work.QUIET_S - 5
    monkeypatch.setattr(summaries, "_last_chat", time.time() - idle_work.QUIET_S - 1)
    small_pc.made[2].fire()
    assert ran == ["newer"] and idle_work.waiting() == []


def test_on_a_small_pc_the_answer_does_not_wait_for_the_catch_up_summary(small_pc, monkeypatch):
    monkeypatch.setattr(cc, "compact", lambda *a, **k: pytest.fail("the summary was made before the answer"))
    chat = SimpleNamespace(_catch_up=(CHAT, {"window": 4096}, "m", SimpleNamespace(id=7)))
    ct = SimpleNamespace(chat_obj=chat, messages=CHAT, req=SimpleNamespace(provider="ollama", base_url=None))
    assert cc.in_time(ct) is CHAT and chat._catch_up is None


def test_on_a_small_pc_the_earlier_chats_index_waits_for_a_quiet_chat(small_pc, monkeypatch):
    from app.services import chat_recall
    started = []
    monkeypatch.setattr("app.db.session.SessionLocal", lambda: SimpleNamespace(get=lambda *a: None, close=lambda: None))
    monkeypatch.setattr(chat_recall, "settings_for", lambda user, ws: {"memory": False, "recall": True, "hint_shown": True})
    monkeypatch.setattr(chat_recall, "find", lambda *a: [])
    monkeypatch.setattr(chat_recall, "budget_for", lambda *a: 1000)
    monkeypatch.setattr(chat_recall, "start_sync", lambda *a: started.append(a))
    chat_recall.for_answer("what did I say?", 2, "scope", 1, 5)
    assert started == [] and idle_work.waiting() == [("recall", 1, 2)]
    monkeypatch.setenv("STARKLLM_SMALL_CPU", "0")
    chat_recall.for_answer("what did I say?", 2, "scope", 1, 5)
    assert started == [(1, 2)]
