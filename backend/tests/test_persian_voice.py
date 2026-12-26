"""Reading Persian aloud: the text as it is said (services/persian_text.py), the reader of the letters computed with
numpy (persian_reader.py) and the voice (speak_persian.py). No model: the reader gets a small made-up one; the real one is
compared with the maker's library in .github/workflows/voices.yml."""
import json
import re
import struct
import sys
import wave
from pathlib import Path

import numpy as np
import pytest

from app.services import persian_text as T, voice_service as V

sys.path.append(str(Path(T.__file__).parent))
import persian_reader as R        # noqa: E402  (as speak_persian.py finds it)
import speak_persian as S         # noqa: E402

W = T.WORDS
ANSWERS = json.loads((Path(__file__).parent / "fixtures" / "spoken_fa" / "answers.json").read_text(encoding="utf-8"))
AND = f" {W['and']} "
DEY, KASRA = W["solar_months"][9], "\u0650"
ARABIC_DIGITS = str.maketrans("0123456789", "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9")
SIGNS = {s: i for i, s in enumerate(["<bos>", "<eos>", "<sp>", *S.MARKS, *sorted(set(S.SOUNDS.values()))])}


@pytest.mark.parametrize("answer", ANSWERS, ids=range(1, len(ANSWERS) + 1))
def test_everyday_answers_are_said_as_a_person_says_them(answer):
    said = T.spoken(answer["text"])
    assert said == answer["spoken"]
    assert not re.search(r"[\d*#|`_@/%\u20ac\U0001f000-\U0001ffff]", said), "only words and marks are left"
    assert all(line[-1] in ".?!" for line in said.split("\n"))


def test_numbers():
    ones = W["ones"]
    assert T.number(0) == ones[0] and T.number(1000) == W["scales"][1]
    assert T.number(1405) == AND.join([W["scales"][1], W["hundreds"][4], ones[5]])
    assert T.number(2_000_021) == AND.join([f"{ones[2]} {W['scales'][2]}", W["tens"][2], ones[1]])
    assert T.ordinal(23) == AND.join([W["tens"][2], W["ordinals"][ones[3]]]) and T.ordinal(5) == ones[5] + "\u0645"


@pytest.mark.parametrize("written, whole, rest", [
    ("12.13", 12, "13"), ("1.250.000", 1250000, ""), ("1,250,000", 1250000, ""), ("1.234,56", 1234, "56"), ("1,234.56", 1234, "56"),
    ("12\u066b13", 12, "13"), ("1'250", 1250, ""), ("9,3", 9, "3"), ("0.125", 0, "125"), ("74,11", 74, "11")])
def test_the_sign_of_the_decimals(written, whole, rest):
    assert T.parse(written) == (whole, rest)


def test_the_date_and_the_amount_of_the_task():
    year = T.number(1405)
    want = f"{W['ones'][15]}{KASRA} {DEY}{KASRA} {year}."
    for written in (f"15 {DEY} 1405", "1405/10/15", "1405-10-15", "15.10.1405"):
        assert T.spoken(written) == want and T.spoken(written.translate(ARABIC_DIGITS)) == want, written
    euro, cent = W["currencies"]["\u20ac"]
    for written in (f"12.13 {euro}", f"12\u066b13 {euro}", "12,13 \u20ac", "\u20ac12.13", "12.13 EUR"):
        assert T.spoken(written) == f"{W['ones'][12]} {euro}{AND}{W['ones'][13]} {cent}.", written


def test_a_version_is_not_one_big_number():
    dot = f" {W['dot']} "
    assert T.spoken("2.8.3") == dot.join(W["ones"][n] for n in (2, 8, 3)) + "."


def test_what_is_no_date_and_no_time_stays_a_number():
    assert W["solar_months"][9] not in T.spoken("1405/13/40") and W["hour"] not in T.spoken("25:99")


def test_a_phone_number_and_an_iban_are_read_digit_by_digit():
    for written in ("09121234567", "+49 711 1234567", "DE41 6005 0000 0001 2345 67"):
        said = re.findall("|".join(sorted(W["ones"][:10], key=len, reverse=True)), T.spoken(written))
        assert [W["ones"].index(w) for w in said] == [int(d) for d in written if d.isdigit()], written


def test_a_hostile_or_empty_text_does_not_hang_or_fail():
    for text in ("", "```", "*" * 5000, "1" * 5000, "1.1" * 3000, "a@" * 3000, "a-" * 3000, "| " * 3000, "\u200f\u202e\ufeff", "-" * 5000):
        T.spoken(text)


def small_model(path):
    rng, tables = np.random.default_rng(1), {}
    for part in ("encoder", "decoder"):
        for n in (0, 1):
            layer = f"{part}.block.{n}.layer."
            for at in ("0.SelfAttention", "1.EncDecAttention")[:1 if part == "encoder" else 2]:
                for p in "qkv":
                    tables[f"{layer}{at}.{p}.weight"] = rng.normal(0, .1, (12, 8))
                tables[f"{layer}{at}.o.weight"] = rng.normal(0, .1, (8, 12))
            last = "1" if part == "encoder" else "2"
            for p in ("wi_0", "wi_1", "wo"):
                tables[f"{layer}{last}.DenseReluDense.{p}.weight"] = rng.normal(0, .1, (8, 8))
            for k in range(int(last) + 1):
                tables[f"{layer}{k}.layer_norm.weight"] = np.ones(8)
        tables[f"{part}.block.0.layer.0.SelfAttention.relative_attention_bias.weight"] = rng.normal(0, 1, (32, 6))
        tables[f"{part}.final_layer_norm.weight"] = np.ones(8)
    tables["shared.weight"], tables["lm_head.weight"] = rng.normal(0, 1, (384, 8)), rng.normal(0, 1, (384, 8))
    header, data = {"__metadata__": {"format": "pt"}}, b""
    for name, table in tables.items():
        raw = table.astype("<f4").tobytes()
        header[name] = {"dtype": "F32", "shape": list(table.shape), "data_offsets": [len(data), len(data) + len(raw)]}
        data += raw
    head = json.dumps(header).encode()
    path.write_bytes(struct.pack("<Q", len(head)) + head + data)


def test_the_reader_opens_the_file_and_stops_at_its_limit(tmp_path, monkeypatch):
    small_model(tmp_path / "m.safetensors")
    reader = R.Reader(str(tmp_path / "m.safetensors"))
    assert reader.w["shared.weight"].shape == (384, 8)
    monkeypatch.setattr(R, "MAX_SOUNDS", 20)
    assert isinstance(reader("ab" * 2000), str)
    scores = reader.scores([5, 6, 1])
    first = next(scores)
    assert first.shape == (384,) and not np.allclose(first, scores.send(int(first.argmax())))


def test_near_and_far_places_have_the_numbers_of_t5():
    both = R._buckets(np.array([-200, -3, 0, 3, 8, 16, 127, 200]), True)
    assert list(both) == [15, 3, 0, 19, 24, 26, 31, 31]
    assert list(R._buckets(np.array([0, -1, -15, -16, -500]), False)) == [0, 1, 15, 16, 31]


def test_words_of_numbers_have_fixed_sounds_and_keep_the_joining_e():
    words = T.spoken(f"1405/10/15 {W['currencies']['EUR'][0]}").rstrip(".").split()
    said = S.persian_sounds(words, lambda text: " ".join("x" for _ in text.split()))
    assert said == ["pAnzdah-e", "dey-e", "hezAr", "o", "CahArsad", "o", "panj", "yuro"]
    assert S.persian_sounds([DEY], lambda text: "di-e") == ["dey-e"], "also an -e only the reader heard"


def test_no_is_never_read_as_nine_and_a_nine_is_one():
    """Each "no" and "nine" of the sentences in order; the reader here always hears the other one."""
    path = Path(T.__file__).parents[2] / "tools" / "voice_samples" / "fa_nine.json"
    for sentence, expected in json.loads(path.read_text(encoding="utf-8")):
        said = []
        for line in T.spoken(sentence).split("\n"):
            for clause in S.clauses(line):
                if clause not in S.MARKS:
                    words = clause.split()
                    heard = S.persian_sounds(words, lambda text: " ".join("noh-e" if w == W["no"] else "x" for w in text.split()))
                    said += [h for w, h in zip(words, heard) if T.bare(w) in (W["no"], W["ones"][9])]
        assert [s.partition("-")[0] for s in said] == expected.split(), sentence


def test_set_phrases_keep_their_joining_e():
    for pair, said in W["joined_pairs"].items():
        assert T.spoken(pair) == said + "." and T.spoken(said) == said + "."
        assert said.split()[0][-1] in KASRA + T.HAMZA
        assert T.bare(said.split()[0]).rstrip(KASRA + T.HAMZA) == pair.split()[0]


def test_words_the_reader_says_wrongly_have_the_reading_of_the_dictionary():
    said = lambda word, heard: S.persian_sounds([word], lambda _: heard)
    assert said("\u0633\u0646\u062f", "sand") == ["sanad"] and said("\u0633\u0646\u062f", "sand-e") == ["sanad-e"]
    assert said("\u0634\u0631\u0648\u0639", "Soruye?ye") == ["Soru?-e"] and said("\u0645\u0646\u0648\u06cc", "manvi") == ["menu-ye"]
    assert said("\u067e\u0648\u0634\u0647", "pushe") == ["puSe"] and said("\u0648\u06cc\u0698\u0647", "vizhe") == ["viZe"]
    joined = S.persian_sounds(["\u0633\u0646\u062f", "\u0648", "\u062e\u0637\u0627"], lambda _: "sand va xata")
    assert joined == ["sanad", "va", "xatA"], "the o between numbers is not for other words"
    letters = set(S.SOUNDS)
    assert all(set(s) <= letters for s in T.KNOWN.values())


def test_stress_is_on_the_last_vowel_of_the_word_not_on_the_joining_e():
    assert S.persian_signs("ketAb-e")[-3:] == [("\u0251", 1), ("b", 0), ("e", 2)]
    assert S.persian_signs("?emruz")[0][0] == "e", "no stop before the first vowel"


def test_latin_words_inside_a_sentence_keep_their_place():
    asked = []
    pieces = S.sentence_signs("StarkLLM \u0633\u0644\u0627\u0645 Chris, \u0633\u0644\u0627\u0645.", lambda t: "salAm",
                              latin=lambda w: asked.append(w) or [[("z", 0)]])
    line = "".join(s for s, _ in pieces[0])
    assert asked == ["StarkLLM", "Chris"] and line == "z<sp>sal\u0251m<sp>z,sal\u0251m."


def test_latin_words_are_said_with_persian_sounds():
    said = lambda word: "".join(s for w in S.latin_signs(word) for s, _ in [*w, (" ", 0)]).split()
    assert said("StarkLLM") == said("starkllm") == ["est\u0251rk", "el", "el", "em"] and said("IBAN") == ["ib\u0251n"] and said("PDF") == ["pi", "di", "ef"]
    assert S.in_persian_sounds("st\u02c8\u0251\u02d0\u0279t") == "?estArt" and S.in_persian_sounds("\u0281\u02c8\u025bc\u0327n\u028a\u014b") == "reSnung"
    assert S.in_persian_sounds("kl\u02c8a\u028ad st\u02c8o\u028a\u0279") == "kelAod ?estor"


def test_a_very_long_sentence_is_cut_for_the_voice_and_loses_nothing():
    reader = lambda text: " ".join("salAm" for _ in text.split())
    for sentence in ("\u0633\u0644\u0627\u0645 " * 400, "\u0633\u0644\u0627\u0645, " * 400):
        pieces = S.sentence_signs(sentence, reader)
        assert all(len(p) <= S.TOO_MANY for p in pieces)
        assert sum(s == "m" for p in pieces for s, _ in p) == 400


def test_the_sound_is_written_piece_by_piece_with_the_arguments_of_piper(tmp_path, monkeypatch):
    class Voice:
        signs = SIGNS

        def __init__(self, model): pass

        def __call__(self, piece, speed):
            speeds.append(speed)
            return np.ones(2400, dtype="<i2")
    speeds = []
    monkeypatch.setattr(S, "Mana", Voice)
    monkeypatch.setattr(S, "Reader", lambda path: opened.append(path) or (lambda text: "salAm"))
    opened = []
    out = tmp_path / "a.wav"
    import io
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO("\u0633\u0644\u0627\u0645. \u0633\u0644\u0627\u0645!".encode("utf-8")), encoding="ascii"))
    monkeypatch.setattr(sys, "argv", ["x", "--model", "/v/fa_IR-mana-tinyava.onnx", "--output_file", str(out), "--length-scale", "0.8", "--noise-scale", "1"])
    S.main()
    assert opened == ["/v/fa_IR-mana-tinyava.reader.safetensors"] and speeds == [1.25, 1.25]
    with wave.open(str(out)) as w:
        assert w.getframerate() == 24000 and w.getnframes() == 2 * (2400 + int(24000 * 0.28 / 1.25))


def test_the_app_speaks_with_the_program_of_this_voice():
    assert V.speak_command("/x/fa_IR-mana-tinyava.onnx")[-1].endswith("speak_persian.py")
    assert V.speak_command("/x/fa_IR-other-medium.onnx") == V.piper_command()


def test_the_voice_is_as_loud_as_the_others_and_silence_stays_silence():
    import numpy as np
    quiet = np.array([0.0, 0.25, -0.5], dtype=np.float32)
    assert np.allclose(S.loud(quiet), [0, 0.495, -0.99])
    assert np.abs(S.loud(quiet / 100)).max() < 0.021 and not S.loud(np.zeros(5, dtype=np.float32)).any()
    assert np.abs(S.loud(quiet * 9)).max() <= 0.99
