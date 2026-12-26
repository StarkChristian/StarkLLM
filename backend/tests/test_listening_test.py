"""The Persian and Arabic listening test kit (tools/listening_test.py, docs/design/live-voice.md section 6): the
sentences are there, the sheet sends nothing anywhere, the bar is applied as the plan says. No model, no network."""
import json
import re
import wave

from app.services import voice_service
from tools import listening_test as L

ARABIC_LETTERS = re.compile("[\u0600-\u06FF]")


def test_forty_persian_and_twenty_arabic_sentences_of_everyday_kinds():
    fa, ar = L.sentences("fa"), L.sentences("ar")
    assert len(fa) == 40 and len(ar) == 20
    for item in fa + ar:
        assert item["text"].strip() and ARABIC_LETTERS.search(item["text"]) and item["kind"]
    kinds = " ".join(i["kind"] for i in fa)
    for kind in ("date", "amount", "latin", "list", "question", "time", "phone", "percent"):
        assert kind in kinds, kind
    # the Persian sentences of the test are not Arabic ones: Persian letters (peh, tcheh, gaf, Persian yeh) are there
    assert sum(bool(re.search("[\u067e\u0686\u06af\u06cc]", i["text"])) for i in fa) >= 35


def test_wrong_words_are_counted_as_a_share():
    assert L.wrong_share("one two three four", "one two three four", "en") == 0
    assert L.wrong_share("one two three four", "one two tree four", "en") == 0.25
    assert L.wrong_share("", "", "en") == 0


def test_the_sheet_has_every_sentence_with_every_voice_and_sends_nothing():
    items = L.sentences("ar")[:3]
    page = L.sheet("ar", items, ["ar_JO-clartts-medium", "other"])
    assert page.count("<audio") == 6
    assert 'src="ar_JO-clartts-medium/01.wav"' in page and 'dir="rtl"' in page
    assert "connect-src 'none'" in page
    assert not re.search(r"https?://", page)
    assert "fetch(" not in page and "XMLHttpRequest" not in page


def _results(wrong=0.05):
    return {"voices": {"v": {"wrong": wrong, "sentences": [{"n": 1, "kind": "amount date"}, {"n": 2, "kind": "plain"}]}}}


def test_the_bar_of_the_plan():
    good = [{"ratings": {"v": {"1": {"understandable": 5, "pleasant": 4}, "2": {"understandable": 4, "pleasant": 3}}}}]
    assert L.score(_results(), good)["v"]["passes"] is True
    assert L.score(_results(0.2), good)["v"]["passes"] is False                 # too many wrong words
    poor = [{"ratings": {"v": {"1": {"understandable": 3}, "2": {"understandable": 4}}}}]
    assert L.score(_results(), poor)["v"]["understandable"] == 3.5
    assert L.score(_results(), poor)["v"]["passes"] is False
    a_date = [{"ratings": {"v": {"1": {"understandable": 5, "wrongly": "1405"}, "2": {"understandable": 5}}}}]
    assert L.score(_results(), a_date)["v"]["careful_read_wrongly"] == [1]
    assert L.score(_results(), a_date)["v"]["passes"] is False
    a_word = [{"ratings": {"v": {"1": {"understandable": 5}, "2": {"understandable": 5, "wrongly": "x"}}}}]
    assert L.score(_results(), a_word)["v"]["passes"] is True                  # not a date or an amount
    assert L.score(_results(), [])["v"]["passes"] is False                     # nobody listened yet


def test_the_kit_reads_writes_down_and_leaves_results_and_sheet(monkeypatch, tmp_path):
    said = {}

    def synthesize(text, path, voice=None):
        said[path] = text
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(b"\0\0" * 160)
    monkeypatch.setattr(voice_service.voice_service, "synthesize", synthesize)
    results = L.kit("ar", str(tmp_path), voices=["ar_JO-clartts-medium"], hear=lambda wav, code: said[wav])
    assert results["voices"]["ar_JO-clartts-medium"]["wrong"] == 0
    assert len(list((tmp_path / "ar" / "ar_JO-clartts-medium").glob("*.wav"))) == 20
    saved = json.loads((tmp_path / "ar" / "results.json").read_text(encoding="utf-8"))
    assert saved["voices"]["ar_JO-clartts-medium"]["sentences"][0]["kind"] == "amount date"
    assert (tmp_path / "ar" / "sheet.html").read_text(encoding="utf-8").count("<audio") == 20
