"""Does the sentence look finished? (services/turn_text.py, J10): the live text may end a turn after the short pause
when it ends like a sentence and its last word does not lead on; Persian waits longer for the long pause; no turn ends
before the short pause, whatever the text says. No model, nothing fetched."""
import numpy as np

from app.services import live_dictation as L, turn_detection as T, turn_text as X

F = T.FRAME
FRAMES = lambda seconds: max(1, round(seconds * T.RATE / F))

# per language: a finished sentence, and the same with a word that leads on at its end
SAMPLES = {
    "de": ("Ich komme morgen.", "Ich komme morgen, aber."),
    "en": ("I will come tomorrow.", "I will come tomorrow and."),
    "fr": ("Je viens demain.", "Je viens demain, mais."),
    "es": ("Vengo ma\u00f1ana.", "Vengo ma\u00f1ana, pero."),
    "it": ("Vengo domani.", "Vengo domani, ma."),
    "pt": ("Venho amanh\u00e3.", "Venho amanh\u00e3, mas."),
    "tr": ("Yar\u0131n geliyorum.", "Yar\u0131n geliyorum ama."),
    "fa": ("\u0641\u0631\u062f\u0627 \u0645\u06cc\u200c\u0622\u06cc\u0645.",
           "\u0641\u0631\u062f\u0627 \u0645\u06cc\u200c\u0622\u06cc\u0645 \u0648\u0644\u06cc."),
    "ar": ("\u0633\u0622\u062a\u064a \u063a\u062f\u0627\u061f",
           "\u0633\u0622\u062a\u064a \u063a\u062f\u0627 \u0644\u0643\u0646."),
    "ja": ("\u660e\u65e5\u884c\u304d\u307e\u3059\u3002", "\u660e\u65e5\u884c\u304d\u307e\u3059\u3051\u3069\u3002"),
    "zh": ("\u6211\u660e\u5929\u53bb\u3002", "\u6211\u660e\u5929\u53bb\uff0c\u4f46\u662f\u3002"),
}


def test_every_language_has_its_words_that_lead_on():
    assert set(X.LEAD_ON) | set(X.LEAD_ON_ENDINGS) == set(SAMPLES)
    for code, (done, leads_on) in SAMPLES.items():
        assert X.finished(done, code) == 1.0, code
        assert X.finished(leads_on, code) == 0.0, code
        assert X.finished(done.rstrip(X.ENDS), code) == 0.0, f"{code}: no sentence mark, not sure"


def test_every_word_that_leads_on_keeps_the_turn_open_in_its_language():
    for code, words in X.LEAD_ON.items():
        assert len(set(words)) == len(words) and all(w == w.lower() for w in words), code
        for word in words:
            assert X.finished(f"{SAMPLES[code][0][:-1]} {word}.", code) == 0.0, (code, word)
            assert X.finished(f"{SAMPLES[code][0][:-1]} {word.capitalize()}?", code) == 0.0, (code, word)
    for code, endings in X.LEAD_ON_ENDINGS.items():
        for ending in endings:
            assert X.finished(f"{SAMPLES[code][0][:-1]}{ending}\u3002", code) == 0.0, (code, ending)


def test_quotes_after_the_mark_and_regional_codes_count_the_same():
    assert X.finished('Sie sagte: "Ja."', "de") == 1.0
    assert X.finished("Ich komme morgen.", "de-AT") == 1.0
    assert X.finished("", "de") == 0.0 and X.finished("...", "en") == 0.0
    assert X.finished("I will come.", None) == 1.0, "a language not known yet: the mark alone"


def test_every_language_waits_1_2_seconds_for_the_long_pause_and_none_goes_below_the_short_one():
    assert T.END_PAUSE == 1.2
    for code in ("fa", "fa-IR", "de", "en", "ar", "tr", None):
        assert X.end_pause(code) == 1.2, code
    assert all(X.end_pause(code) >= T.SHORT_PAUSE for code in list(SAMPLES) + [None])


def _end_frame(tracker, speech=20, pause=60):
    """Feeds speech then pause one frame at a time; returns the number of pause frames when the turn ended."""
    for n in range(speech + pause):
        events = tracker.feed(np.zeros(F, dtype=np.float32))
        if events and events[-1]["state"] == "end":
            return n + 1 - speech
    return None


def _scripted(speech=20):
    seen = [0]

    def detector(frame):
        seen[0] += 1
        return 0.9 if seen[0] <= speech else 0.0
    return detector


def test_a_turn_never_ends_before_the_short_pause_even_when_the_text_is_sure():
    sure = T.TurnTracker(_scripted(), ender=lambda audio: 1.0)
    assert _end_frame(sure) == FRAMES(T.SHORT_PAUSE)
    tiny = T.TurnTracker(_scripted(), end_pause=0.05)
    assert _end_frame(tiny) == FRAMES(T.SHORT_PAUSE), "a long pause set too short is raised to the short one"


def _session(text, language):
    tracker = T.TurnTracker(_scripted())
    talk = L.LiveSession(object(), [language], speech=lambda audio: [], turns=tracker)
    talk.text = text
    talk.feed(b"")           # the language is known: its long pause is set
    return tracker


def test_a_turn_ends_after_1_2_seconds_of_quiet_also_when_the_text_looks_finished():
    """"Send when I stop speaking" (owner, 31 Dec 2026): the text check no longer ends a turn early."""
    for code in SAMPLES:
        for text in SAMPLES[code]:       # a finished sentence and one that leads on
            assert _end_frame(_session(text, code), pause=80) == FRAMES(1.2), (code, text)


def test_a_thinking_pause_of_0_8_seconds_does_not_send_and_1_2_seconds_does():
    def pauses(*seconds):
        """Speech, then each pause followed by more speech: the turn ends heard."""
        script = [0.9] * 20
        for s in seconds:
            script += [0.0] * FRAMES(s) + [0.9] * 20
        tracker, ends = _session("Ich komme morgen.", "de"), []
        tracker.detector = lambda frame, it=iter(script): next(it, 0.0)
        for _ in script:
            ends += [e for e in tracker.feed(np.zeros(F, dtype=np.float32)) if e["state"] == "end"]
        return ends
    assert pauses(0.3, 0.8, 1.1) == [], "pauses shorter than 1.2 s never end the turn, whatever was said"
    assert len(pauses(0.8, 1.2)) == 1
    assert len(pauses(1.2, 1.2)) == 2


def test_the_live_session_reads_the_committed_and_the_partial_words():
    talk = L.LiveSession(object(), ["de"], speech=lambda audio: [], turns=T.TurnTracker(_scripted()))
    talk.text = "Ich komme"
    talk.agreement.previous = [L.Word(" morgen.", 0.0, 0.5)]
    assert talk.heard_text() == "Ich komme morgen."
    assert talk.turns.ender is None, "the live text does not end a turn"
    model = lambda audio: 0.2
    kept = L.LiveSession(object(), ["de"], speech=lambda audio: [], turns=T.TurnTracker(_scripted(), model))
    assert kept.turns.ender is model, "an end-of-turn model, once there, is kept"


def test_words_that_often_end_a_real_sentence_do_not_keep_the_turn_open():
    """Line D's review: these end real sentences, so they are not in the lists; articles and particles are."""
    wait_ja = "\u3061\u3087\u3063\u3068\u5f85\u3063\u3066\u3002"      # "wait a moment."
    for text, code in [("What then?", "en"), ("I like that.", "en"), ("Wo ist er denn?", "de"), ("E ent\u00e3o?", "pt"),
                       ("Gel ya.", "tr"), ("Bilmem ki.", "tr"), (wait_ja, "ja"), ("\u662f\u6211\u7684\u3002", "zh")]:
        assert X.finished(text, code) == 1.0, (code, text)
    for text, code in [("Give it to the.", "en"), ("Ich gehe mit der.", "de"),
                       ("\u0627\u06cc\u0646 \u0631\u0627.", "fa"), ("\u6587\u66f8\u3092\u3002", "ja")]:
        assert X.finished(text, code) == 0.0, (code, text)
