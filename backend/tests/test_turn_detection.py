"""Where speech starts and a turn ends (services/turn_detection.py, J10): a cough is not speech, a short dip inside a
word does not end the turn, a pause does; an end-of-turn model may end it sooner, never later; the Silero VAD that
faster-whisper brings is used when it is there, the loudness otherwise. Detectors here are scripted unless marked."""
from pathlib import Path

import numpy as np
import pytest

from app.services import live_dictation as L, turn_detection as T

F = T.FRAME


class Scripted:
    """The probability of speech for each frame, in order; 0 after the end of the script."""

    def __init__(self, probabilities):
        self.p = list(probabilities)
        self.seen = 0

    def __call__(self, frame):
        assert len(frame) == F
        self.seen += 1
        return self.p.pop(0) if self.p else 0.0


def frames(n):
    return np.zeros(n * F, dtype=np.float32)


def at(n):
    return round(n * F / T.RATE, 3)


def test_speech_starts_after_a_quarter_second_and_the_turn_ends_after_a_pause():
    script = [0.0] * 10 + [0.9] * 40 + [0.1] * 40     # 40 frames: 1.28 s, past the 1.2 s long pause
    tracker = T.TurnTracker(Scripted(script))
    events = tracker.feed(frames(len(script)))
    assert events == [{"type": "speech", "state": "start", "at": at(10)},
                      {"type": "speech", "state": "end", "at": at(50)}]
    assert not tracker.speaking


def test_a_cough_is_not_speech_and_a_dip_inside_a_word_does_not_end_the_turn():
    cough = [0.9] * 5 + [0.0] * 20
    dip = [0.9] * 10 + [0.4] * 40 + [0.9] * 5      # 0.4: under the threshold, above the release
    tracker = T.TurnTracker(Scripted(cough + dip))
    events = tracker.feed(frames(len(cough + dip)))
    assert [e["state"] for e in events] == ["start"] and tracker.speaking


def test_sound_in_any_pieces_gives_the_same_events():
    script = [0.0] * 3 + [0.9] * 12 + [0.0] * 40
    whole = T.TurnTracker(Scripted(script)).feed(frames(len(script)))
    tracker = T.TurnTracker(Scripted(script))
    sound, pieces = frames(len(script)), []
    for start in range(0, len(sound), 1600):       # 100 ms messages, as the page sends them
        pieces += tracker.feed(sound[start:start + 1600])
    assert pieces == whole and len(whole) == 2


def test_an_end_of_turn_model_may_end_the_turn_sooner_and_is_asked_once_per_pause():
    asked = []

    def ender(audio):
        asked.append(len(audio))
        return 0.9
    script = [0.9] * 20 + [0.0] * 30
    events = T.TurnTracker(Scripted(script), ender).feed(frames(len(script)))
    short = round(T.SHORT_PAUSE * T.RATE / F)
    assert events[-1] == {"type": "speech", "state": "end", "at": at(20)}
    assert len(asked) == 1 and asked[0] == (20 + short) * F, "it reads the sound up to the pause"


def test_an_unsure_or_broken_end_of_turn_model_only_waits_for_the_long_pause():
    script = [0.9] * 20 + [0.0] * 40
    for ender in (lambda audio: 0.2, lambda audio: 1 / 0):
        tracker = T.TurnTracker(Scripted(script), ender)
        events = tracker.feed(frames(len(script)))
        assert [e["state"] for e in events] == ["start", "end"] and events[-1]["at"] == at(20)
    assert tracker.ender is None, "a failing model is not asked again"


def test_the_end_of_turn_model_reads_at_most_the_last_seconds():
    lengths = []
    script = [0.9] * 400 + [0.0] * 30
    T.TurnTracker(Scripted(script), lambda audio: lengths.append(len(audio)) or 0.0).feed(frames(len(script)))
    assert lengths == [int(T.ENDER_SECONDS * T.RATE / F) * F]


def test_loudness_alone_finds_a_voice_over_a_steady_room():
    rng = np.random.default_rng(1)
    detect = T.EnergyDetector()
    room = [detect(rng.normal(0, 0.004, F).astype(np.float32)) for _ in range(50)]
    t = np.arange(F) / T.RATE
    voice = [detect((0.2 * np.sin(2 * np.pi * 200 * t)).astype(np.float32)) for _ in range(10)]
    assert max(room[5:]) < T.RELEASE and min(voice) > T.THRESHOLD
    assert detect(np.zeros(0, dtype=np.float32)) == 0.0


def test_without_silero_or_when_it_cannot_load_the_loudness_is_used(monkeypatch, tmp_path):
    monkeypatch.setattr(T, "silero_path", lambda: None)
    assert isinstance(T.make_detector(), T.EnergyDetector)
    broken = tmp_path / "silero_vad_v6.onnx"
    broken.write_bytes(b"not a model")
    monkeypatch.setattr(T, "silero_path", lambda: str(broken))
    assert isinstance(T.make_detector(), T.EnergyDetector)


def test_silero_is_found_without_loading_faster_whisper_and_nothing_is_fetched():
    source = Path(T.__file__).read_text(encoding="utf-8")
    assert "import faster_whisper" not in source and "from faster_whisper" not in source
    for word in ("urllib", "requests", "download", "hf_hub"):
        assert word not in source.split('"""', 2)[2], word


@pytest.mark.skipif(T.silero_path() is None, reason="faster-whisper is installed in the engine image")
def test_the_real_silero_runs_frame_by_frame_and_hears_no_speech_in_silence():
    detect = T.SileroDetector(T.silero_path())
    quiet = [detect(np.zeros(F, dtype=np.float32)) for _ in range(20)]
    assert all(0.0 <= p < 0.2 for p in quiet)
    assert isinstance(T.make_detector(), T.SileroDetector)


def test_a_live_session_passes_the_events_on_only_when_asked():
    pcm = (np.full(T.RATE, 0.5) * 32767).astype("<i2").tobytes()
    plain = L.LiveSession(object(), ["de"], speech=lambda audio: [])
    assert plain.feed(pcm) == []
    tracker = T.TurnTracker(lambda frame: float(np.abs(frame).max() > 0.1))
    asked = L.LiveSession(object(), ["de"], speech=lambda audio: [], turns=tracker)
    assert asked.feed(pcm) == [{"type": "speech", "state": "start", "at": 0.0}]
    assert asked.feed(np.zeros(T.RATE, dtype="<i2").tobytes()) == [], "1 s of quiet: not over yet"
    assert asked.feed(np.zeros(T.RATE // 2, dtype="<i2").tobytes())[0]["state"] == "end"
    assert asked.kept_seconds() == 2.5, "the sound is kept for the text as before"
