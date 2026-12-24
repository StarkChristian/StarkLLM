"""The list of answer checks (services/guard_registry.py, harness idea E): order, switches, locked checks and the line of
what ran and changed, with made-up checks (the real list: tests/test_answer_checks.py)."""
import logging
from types import SimpleNamespace

import pytest

from app.services import guard_registry as gr


@pytest.fixture
def fresh(monkeypatch):
    """An empty list for the test; the real one comes back after it."""
    monkeypatch.setattr(gr, "_guards", {})
    monkeypatch.setattr(gr, "_forced", set())
    monkeypatch.setattr(gr, "_warned", set())
    monkeypatch.delenv(gr.ENV, raising=False)
    monkeypatch.setenv(gr.EVAL_ENV, "1")
    return gr


class Upper:
    """A stream layer that writes its inner's words in capitals."""

    def __init__(self, inner):
        self.inner = inner

    def __getattr__(self, name):
        return getattr(self.__dict__["inner"], name)

    def feed(self, chunk):
        return self.inner.feed(chunk).upper()

    def finish(self):
        return self.inner.finish().upper()


class Plain:
    copied = False

    def feed(self, chunk):
        return chunk

    def finish(self):
        return ""


class Tag:
    """A stream layer that adds a mark at the end."""

    def __init__(self, inner, mark):
        self.inner, self.mark = inner, mark

    def __getattr__(self, name):
        return getattr(self.__dict__["inner"], name)

    def feed(self, chunk):
        return self.inner.feed(chunk)

    def finish(self):
        return self.inner.finish() + self.mark


def _streamed(stream, text="ab cd"):
    return "".join(stream.feed(c) for c in text) + stream.finish()


def test_order_and_own_place_in_a_stage(fresh):
    gr.register("b", 20, "", text=lambda ct, t: t + "b", after=lambda ct, c, n: n, at={"after": 5})
    gr.register("a", 10, "", text=lambda ct, t: t + "a", after=lambda ct, c, n: n)
    gr.register("c", 10, "", text=lambda ct, t: t + "c")
    assert [g.name for g in gr.listed("text")] == ["a", "c", "b"]   # equal order: as registered
    assert [g.name for g in gr.listed("after")] == ["b", "a"]
    assert gr.text(SimpleNamespace(), "") == "acb"


def test_a_name_once_and_a_stage_at_least(fresh):
    gr.register("a", 1, "", gate=True)
    with pytest.raises(ValueError):
        gr.register("a", 2, "", gate=True)
    with pytest.raises(ValueError):
        gr.register("b", 2, "")
    for bad in ("all", "Not-a-name", ""):
        with pytest.raises(ValueError):
            gr.register(bad, 2, "", gate=True)
    with pytest.raises(ValueError):
        gr.register("c", 2, "", gate=True, at={"later": 1})


def test_switched_off_by_env_and_in_process(fresh, monkeypatch):
    gr.register("a", 10, "", text=lambda ct, t: t + "a")
    gr.register("b", 20, "", text=lambda ct, t: t + "b")
    assert gr.text(SimpleNamespace(), "") == "ab"
    monkeypatch.setenv(gr.ENV, " B ;x")
    assert gr.text(SimpleNamespace(), "") == "a" and gr.off() == {"b"}
    monkeypatch.setenv(gr.ENV, "all")
    assert gr.text(SimpleNamespace(), "") == ""
    monkeypatch.delenv(gr.ENV)
    with gr.switched_off("a"):
        assert gr.text(SimpleNamespace(), "") == "b"
    assert gr.text(SimpleNamespace(), "") == "ab"
    with pytest.raises(ValueError):
        with gr.switched_off("nope"):
            pass


def test_a_locked_check_always_runs(fresh, monkeypatch):
    gr.register("safe", 10, "", text=lambda ct, t: t + "s", locked=True)
    gr.register("q", 20, "", text=lambda ct, t: t + "q")
    monkeypatch.setenv(gr.ENV, "all,safe")
    assert gr.text(SimpleNamespace(), "") == "s" and gr.on("safe") and not gr.on("q")
    with pytest.raises(ValueError):
        with gr.switched_off("safe"):
            pass
    monkeypatch.delenv(gr.ENV)
    with gr.switched_off("all"):
        assert gr.text(SimpleNamespace(), "") == "s"


def test_stream_layers_in_order_and_what_changed(fresh, caplog):
    gr.register("upper", 10, "", stream=lambda ct, s, again: Upper(s))
    gr.register("same", 20, "", stream=lambda ct, s, again: s)          # nothing to do in this turn
    gr.register("tag", 30, "", stream=lambda ct, s, again: Tag(s, "" if again else "!"))
    ct = SimpleNamespace()
    out = gr.stream(ct, Plain())
    assert _streamed(out) == "AB CD!"
    assert out.copied is False   # the attributes of the sanitizer pass through
    again = gr.stream(ct, Plain(), again=True)
    assert _streamed(again) == "AB CD"
    with caplog.at_level(logging.INFO, logger=gr.__name__):
        summary = gr.finish(ct)
    assert summary == {"ran": {"upper": 2, "tag": 2}, "changed": {"upper": 2, "tag": 1}, "off": []}
    assert "ran upper tag; changed upper=2 tag=1; off -" in caplog.text
    assert gr.finish(ct) is summary   # one line per answer


def test_stream_off_is_skipped(fresh, monkeypatch):
    gr.register("upper", 10, "", stream=lambda ct, s, again: Upper(s))
    monkeypatch.setenv(gr.ENV, "upper")
    ct = SimpleNamespace()
    assert _streamed(gr.stream(ct, Plain())) == "ab cd"
    assert gr.finish(ct) == {"ran": {}, "changed": {}, "off": ["upper"]}


def test_after_notes_in_order_and_what_changed(fresh):
    gr.register("first", 10, "", after=lambda ct, code, notes: lambda a: notes(a) + "[1]")
    gr.register("none", 20, "", after=lambda ct, code, notes: notes)
    gr.register("quiet", 30, "", after=lambda ct, code, notes: lambda a: notes(a))
    gr.register("hush", 40, "", after=lambda ct, code, notes: lambda a: "" if "hush" in a else notes(a))
    ct = SimpleNamespace()
    notes = gr.after_notes(ct, "en", "read")
    assert ct._pay_read == "read"
    assert notes("answer") == "[1]"
    assert notes("hush") == ""
    assert gr.finish(ct) == {"ran": {"first": 1, "quiet": 1, "hush": 1}, "changed": {"first": 1, "hush": 1}, "off": []}


def test_gates(fresh, monkeypatch):
    gr.register("check", 1, "", gate=True)
    gr.register("again", 2, "", gate=True)
    ct = SimpleNamespace()
    assert gr.gate(ct, "check") and gr.fired(ct, "again")
    gr.changed(ct, "check")
    monkeypatch.setenv(gr.ENV, "check,again")
    assert not gr.gate(ct, "check") and not gr.fired(ct, "again")
    assert gr.finish(ct) == {"ran": {"check": 1, "again": 1}, "changed": {"check": 1, "again": 1}, "off": ["again", "check"]}


def test_nothing_ran_no_line(fresh):
    assert gr.finish(SimpleNamespace()) is None


@pytest.mark.parametrize("why", ["no eval flag", "no source tree"])
def test_outside_an_eval_build_the_switches_do_nothing(fresh, monkeypatch, caplog, tmp_path, why):
    """A package for users: STARKLLM_GUARDS_OFF and switched_off() are ignored, with one warning."""
    if why == "no eval flag":
        monkeypatch.delenv(gr.EVAL_ENV)
    else:
        monkeypatch.setattr(gr, "SOURCE_MARK", tmp_path / "tests" / "conftest.py")
    gr.register("a", 10, "", text=lambda ct, t: t + "a")
    gr.register("b", 20, "", text=lambda ct, t: t + "b", gate=True)
    assert not gr.eval_build()
    monkeypatch.setenv(gr.ENV, "all")
    with caplog.at_level(logging.WARNING, logger=gr.__name__):
        assert gr.text(SimpleNamespace(), "") == "ab" and gr.gate(SimpleNamespace(), "b")
        assert gr.text(SimpleNamespace(), "") == "ab" and gr.off() == frozenset()
    assert caplog.text.count("only in an eval build") == 1
    monkeypatch.delenv(gr.ENV)
    with gr.switched_off("a"):
        assert gr.text(SimpleNamespace(), "") == "ab"


def test_one_variable_for_both_lists(fresh, monkeypatch, caplog):
    """STARKLLM_GUARDS_OFF also names the harness stages (services/harness_switches.py): such a name is no warning;
    a locked check named there is one, and it still runs."""
    gr.register("a", 10, "", text=lambda ct, t: t + "a")
    gr.register("safe", 20, "", text=lambda ct, t: t + "s", locked=True)
    monkeypatch.setenv(gr.ENV, "answer_values a safe")
    with caplog.at_level(logging.WARNING, logger=gr.__name__):
        assert gr.off() == {"a"} and gr.text(SimpleNamespace(), "") == "s"
    assert "safe" in caplog.text and "answer_values" not in caplog.text


def test_the_source_tree_mark_is_the_tests_folder():
    assert gr.SOURCE_MARK.parts[-2:] == ("tests", "conftest.py") and gr.SOURCE_MARK.parent.parent.joinpath("app").is_dir()
