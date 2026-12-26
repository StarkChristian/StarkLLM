"""Live text (services/live_dictation.py, services/live_engines.py): a word is written down only when two passes agree
or the speaker pauses, written words never change, silence is never decoded, the language is chosen once on two
seconds of speech, the sound kept stays within the window, and the sound goes when the session ends. The engine is
scripted: no speech model is loaded."""
from types import SimpleNamespace

import numpy as np

from app.services import live_dictation as L
from app.services import live_engines as E

RATE = L.RATE


def W(text, t0, t1, p=0.9):
    return L.Word(text, t0, t1, p)


class Script:
    """A speech engine that answers each pass with the next scripted list of words."""

    def __init__(self, passes=(), choice=None):
        self.passes = list(passes)
        self.calls = []
        self.choices = []
        self.choice = choice or {"language": "fa", "uncertain": False, "alternatives": ["de"], "outside": False}

    def words(self, audio, language, prompt="", names=""):
        self.calls.append({"seconds": len(audio) / RATE, "language": language, "prompt": prompt})
        return self.passes.pop(0) if self.passes else []

    def language(self, audio, languages, recent=None, seconds=0.0):
        self.choices.append(seconds)
        return self.choice


def talking(audio):
    return [(0, len(audio))]


def paused(audio):
    return [(0, max(0, len(audio) - int(0.8 * RATE)))]


def silent(audio):
    return []


def sound(seconds):
    return np.full(int(seconds * RATE), 1000, dtype="<i2").tobytes()


def of(events, kind):
    return [e for e in events if e["type"] == kind]


def test_two_passes_must_agree_before_a_word_is_written_down():
    s = L.LiveSession(Script([
        [W(" hello", 0.0, 0.4), W(" wor", 0.4, 0.8)],
        [W(" hello", 0.0, 0.4), W(" world", 0.4, 0.9), W(" how", 1.0, 1.3)],
        [W(" hello", 0.0, 0.4), W(" world", 0.4, 0.9), W(" how", 1.0, 1.3), W(" are", 1.4, 1.7)],
    ]), ["en"], speech=talking)
    s.feed(sound(1))
    first = s.tick()
    assert not of(first, "commit") and of(first, "partial") == [{"type": "partial", "seg": 0, "text": "hello wor", "lang": "en"}]
    s.feed(sound(1))
    second = s.tick()
    assert [(c["seg"], c["text"]) for c in of(second, "commit")] == [(0, "hello")]
    assert of(second, "partial")[0]["seg"] == 1 and of(second, "partial")[0]["text"] == "world how"
    s.feed(sound(1))
    third = s.tick()
    assert [(c["seg"], c["text"]) for c in of(third, "commit")] == [(1, "world how")]
    assert of(third, "partial")[0]["text"] == "are"
    word = of(second, "commit")[0]["words"][0]
    assert word == {"w": "hello", "t0": 0.0, "t1": 0.4, "p": 0.9} and of(second, "commit")[0]["space"] is True


def test_a_written_word_never_changes_even_when_a_later_pass_hears_it_differently():
    s = L.LiveSession(Script([
        [W(" Montag", 0.0, 0.5), W(" um", 0.6, 0.8)],
        [W(" Montag", 0.0, 0.5), W(" um", 0.6, 0.8), W(" zehn", 0.9, 1.2)],
        [W(" Dienstag", 0.0, 0.5), W(" um", 0.6, 0.8), W(" zehn", 0.9, 1.2), W(" Uhr", 1.3, 1.6)],
    ]), ["de"], speech=talking)
    events = []
    for _ in range(3):
        s.feed(sound(1))
        events += s.tick()
    commits = of(events, "commit")
    assert [c["text"] for c in commits] == ["Montag um", "zehn"]
    assert [c["seg"] for c in commits] == [0, 1]                 # every piece once, in order
    assert "Dienstag" not in " ".join(c["text"] for c in commits)


def test_a_repeated_start_of_a_pass_is_not_written_twice():
    s = L.LiveSession(Script([
        [W(" one", 0.0, 0.4), W(" two", 0.5, 0.9)],
        [W(" one", 0.0, 0.4), W(" two", 0.5, 0.9), W(" three", 1.0, 1.3)],
        [W(" two", 0.95, 1.0), W(" three", 1.0, 1.3), W(" four", 1.4, 1.8)],
    ]), ["en"], speech=talking)
    events = []
    for _ in range(3):
        s.feed(sound(1))
        events += s.tick()
    assert " ".join(c["text"] for c in of(events, "commit")) == "one two three"


def test_a_pause_writes_down_the_rest_without_waiting_for_a_second_pass():
    s = L.LiveSession(Script([[W(" Danke", 0.0, 0.5), W(" schön.", 0.5, 1.0)]]), ["de"], speech=paused)
    s.feed(sound(2))
    events = s.tick()
    assert [c["text"] for c in of(events, "commit")] == ["Danke schön."]
    assert of(events, "partial")[0] == {"type": "partial", "seg": 1, "text": "", "lang": "de"}


def test_silence_is_never_decoded_and_only_a_second_of_it_is_kept():
    engine = Script([[W(" Thank you for watching", 0.0, 1.0)]])
    s = L.LiveSession(engine, ["en"], speech=silent)
    for _ in range(5):
        s.feed(sound(1))
        assert s.tick() == []
    assert engine.calls == [] and s.kept_seconds() <= L.MAX_SILENCE_KEPT + 0.01


def test_the_language_is_chosen_once_on_two_seconds_of_speech():
    engine = Script([[W(" salam", 0.0, 0.5)], [W(" salam", 0.0, 0.5), W(" khubi", 0.6, 1.0)]])
    s = L.LiveSession(engine, ["de", "fa"], recent={"de": 3}, speech=talking)
    s.feed(sound(1))
    assert s.tick() == [] and engine.calls == [] and engine.choices == []    # too little speech to choose
    s.feed(sound(1.5))
    events = s.tick()
    assert of(events, "language") == [{"type": "language", "language": "fa", "uncertain": False, "alternatives": ["de"]}]
    s.feed(sound(1))
    s.tick()
    assert engine.choices == [2.5] and [c["language"] for c in engine.calls] == ["fa", "fa"]


def test_a_language_chosen_by_the_user_or_the_only_one_needs_no_choice():
    for languages, fixed in ((["de", "fa"], "de"), (["tr"], None)):
        engine = Script([[W(" merhaba", 0.0, 0.5)]])
        s = L.LiveSession(engine, languages, fixed=fixed, speech=talking)
        s.feed(sound(0.5))
        events = s.tick()
        assert not of(events, "language") and engine.choices == [] and engine.calls[0]["language"] == (fixed or "tr")


def test_falling_behind_is_told_and_the_partial_text_waits():
    s = L.LiveSession(Script([[W(" a", 0.0, 0.3)]]), ["en"], speech=talking)
    s.feed(sound(L.LAG_SECONDS + 0.5))
    events = s.tick()
    assert events[0] == {"type": "lagging"} and not of(events, "partial")


def test_the_sound_kept_stays_within_the_window_and_the_prompt_is_short():
    long_sentence = [W(f" word{i}", i * 0.5, i * 0.5 + 0.4) for i in range(38)] + [W(" end.", 19.0, 19.4)]
    engine = Script([long_sentence, [W(" next", 0.2, 0.5)]])
    s = L.LiveSession(engine, ["en"], speech=paused)
    s.feed(sound(20))
    s.tick()
    assert s.kept_seconds() < 1.0                   # cut at the end of the committed sentence
    s.feed(sound(1))
    s.tick()
    assert len(engine.calls[-1]["prompt"]) <= L.PROMPT_CHARS and engine.calls[-1]["prompt"].endswith("word37 end.")


def test_without_any_agreement_the_window_still_does_not_grow():
    passes = [[W(f" x{n}", 0.0, 0.5)] for n in range(40)]          # every pass hears something else
    s = L.LiveSession(Script(passes), ["en"], speech=talking)
    events = []
    for _ in range(35):
        s.feed(sound(1))
        events += s.tick()
        assert s.kept_seconds() <= L.WINDOW_SECONDS
    assert of(events, "commit")                    # what was heard is kept as text


def test_the_end_writes_down_the_rest_and_lets_the_sound_go():
    s = L.LiveSession(Script([[W(" bis", 0.0, 0.4)], [W(" bis", 0.0, 0.4), W(" morgen", 0.5, 0.9)]]), ["de"], speech=talking)
    s.feed(sound(1))
    s.tick()
    s.feed(sound(1))
    events = s.finish()
    assert [c["text"] for c in of(events, "commit")] == ["bis morgen"] and s.kept_seconds() == 0


def test_no_pass_starts_after_the_session_ended():
    engine = Script([[W(" hello", 0.0, 0.4)]])
    s = L.LiveSession(engine, ["en"], speech=talking)
    s.feed(sound(1))
    s.close()
    s.feed(sound(1))                        # a message that arrives late
    assert s.kept_seconds() == 0 and not s.has_new() and s.tick() == [] and s.finish() == []
    assert engine.calls == [] and engine.choices == []


def test_a_page_that_leaves_while_the_language_is_chosen_gets_no_words_decoded():
    class Leaving(Script):
        def language(self, audio, languages, recent=None, seconds=0.0):
            session.close()                 # the page leaves while this pass runs in its thread
            return super().language(audio, languages, recent, seconds)

    engine = Leaving([[W(" salam", 0.0, 0.4)]])
    session = L.LiveSession(engine, ["fa", "de"], speech=talking)
    session.feed(sound(3))
    session.tick()
    assert engine.choices and engine.calls == []
    assert session.kept_seconds() == 0 and session.tick() == []


def test_the_name_of_the_app_is_written_as_it_is_spelled():
    s = L.LiveSession(Script([[W(" Stark", 0.0, 0.4), W(" L.L.M.", 0.4, 0.9)]]), ["en"], speech=paused)
    s.feed(sound(2))
    assert of(s.tick(), "commit")[0]["text"] == "StarkLLM."


def test_chinese_words_keep_the_models_spacing():
    s = L.LiveSession(Script([[W("\u4f60", 0.0, 0.2), W("\u597d", 0.2, 0.4)]]), ["zh"], speech=paused)
    s.feed(sound(2))
    commit = of(s.tick(), "commit")[0]
    assert commit["text"] == "\u4f60\u597d" and commit["space"] is False


# --- the Whisper engine -------------------------------------------------------------------------------------------

class FakeWhisper:
    def __init__(self):
        self.options = None

    def transcribe(self, audio, **options):
        self.options = options
        word = lambda w, a, b: SimpleNamespace(word=w, start=a, end=b, probability=0.8)
        return iter([
            SimpleNamespace(text=" Hallo zusammen", no_speech_prob=0.1, avg_logprob=-0.2, compression_ratio=1.1,
                            words=[word(" Hallo", 0.0, 0.4), word(" zusammen", 0.4, 0.9)]),
            SimpleNamespace(text=" Untertitel im Auftrag des ZDF", no_speech_prob=0.5, avg_logprob=-0.5, compression_ratio=1.0,
                            words=[word(" Untertitel", 1.0, 1.5)]),
        ]), None


def test_whisper_window_gives_words_and_drops_what_the_model_invents(monkeypatch):
    model = FakeWhisper()
    engine = E.WhisperWindow("small")
    monkeypatch.setattr(engine, "model", lambda: model)
    words = engine.words(np.zeros(RATE, dtype=np.float32), "de", prompt="Guten Morgen.", names="Mahshid, Topol")
    assert [w.w for w in words] == [" Hallo", " zusammen"] and words[1].t1 == 0.9 and words[0].p == 0.8
    assert model.options["word_timestamps"] is True and model.options["vad_filter"] is False
    assert model.options["initial_prompt"] == "Guten Morgen." and model.options["hotwords"] == "Mahshid, Topol"
    assert model.options["language"] == "de" and model.options["condition_on_previous_text"] is False


def test_live_text_never_uses_the_large_model(monkeypatch):
    monkeypatch.setattr(E.speech_models, "here", lambda name: name == "small")
    assert E.live_model("large") == "small" and E.live_model("base") == "base" and E.live_model("small") == "small"
    monkeypatch.setattr(E.speech_models, "here", lambda name: False)
    assert E.live_model("large") == "base"
