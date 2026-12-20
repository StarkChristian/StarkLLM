"""The numbers of a scan or photo: their order, the account number read once more, and the ones that were hard to read."""
import json

import pytest
from PIL import Image

from app.services import ocr_numbers as N, ocr_service as O, photo_check
from app.services.chat_pipeline.citations import _citation_evidence, _passage_text, _sources_used

PHONE = "\u0627\u0644\u0647\u0627\u062a\u0641"      # "the phone", Arabic
NUMBER = "\u0634\u0645\u0627\u0631\u0647"            # "number", Persian


def line(*words, conf=95.0, rtl=False):
    """Words as Tesseract lists them; in a right-to-left line the first one stands at the right edge."""
    out = []
    for i, w in enumerate(words):
        text, c = w if isinstance(w, tuple) else (w, conf)
        out.append(N.Word(text, c, 2000 - 100 * i if rtl else 100 + 100 * i, 10, 90, 40))
    return out


def page(*lines):
    return [((i, 1), words) for i, words in enumerate(lines)]


def native(text, zero):
    return "".join(chr(zero + int(c)) if c.isdigit() else c for c in text)


# ---------------------------------------------------------------- order

@pytest.mark.parametrize("printed, turned", [
    ("02 5550 1420", True), ("1420 5550 02", False),          # the area code says where a phone number begins
    ("020 7946 0731", True), ("0731 7946 020", False),
    ("+98 21 5550", True), ("0312 555 01 88", True),
    ("12 400 000", True), ("000 400 12", False),                # the short group of an amount is its first
    ("0170 0000 0012 3456 7890 12", True),                      # of an account number its last
    ("6037 9975 1234 5678", False), ("12 34", False),         # nothing says it: as Tesseract gave it
    ("05/02/2027 300.00", False), ("5550", False),
])
def test_where_a_number_in_groups_begins(printed, turned):
    for zero in (0x30, 0x660, 0x6F0):
        assert N.number_order(native(printed, zero).split()) is turned, zero


@pytest.mark.parametrize("zero", [0x30, 0x660, 0x6F0])
def test_a_phone_number_in_a_right_to_left_line_is_not_turned_round(zero):
    seen = line(PHONE, *native("1420 5550 02", zero).split(), PHONE, rtl=True)
    assert N.text_of(page(seen)) == f"{PHONE} {native('02 5550 1420', zero)} {PHONE}"


def test_the_label_in_brackets_stays_in_front_of_the_account_number():
    seen = line(NUMBER, ":(IBAN)", "8", "2631", "EG38", rtl=True)
    assert N.text_of(page(seen)) == NUMBER + " :(IBAN) EG38 2631 8"


# ---------------------------------------------------------------- account numbers

GOOD = "EG38 0019 0005 0000 0000 2631 8000 2"


def test_an_account_number_with_a_wrong_begin_is_read_once_more():
    asked = []

    def reread(box, languages, scale):
        asked.append((box, languages, scale))
        return page(line(*GOOD.split()))
    lines = page(line(NUMBER, "2", "8000", "2631", "0000", "0000", "0005", "0019", "\u06f4638", rtl=True))
    assert N.check(lines, reread) == []
    assert N.text_of(lines) == f"{NUMBER} {GOOD}"
    assert len(asked) == 1 and asked[0][1] == ["eng"]


def test_it_is_only_taken_when_its_check_digits_are_right():
    lines = page(line(NUMBER, "2", "8000", "2631", "0000", "0000", "0005", "0019", "\u06f4638", rtl=True))
    unsure = N.check(lines, lambda *a: page(line(*GOOD.replace("2631", "2681").split())))
    assert GOOD not in N.text_of(lines)
    assert unsure == ["\u06f4638 0019 0005 0000 0000 2631 8000 2"] and unsure[0] in N.text_of(lines)


def test_a_letter_that_looks_like_a_digit_needs_no_second_look():
    def never(*a):
        raise AssertionError("read again")
    lines = page(line("IBAN", "DE45", "37O4", "0044", "0000", "0123", "45"))
    assert N.check(lines, never) == []
    assert N.text_of(lines) == "IBAN DE45 3704 0044 0000 0123 45"


@pytest.mark.parametrize("right", ["DE45 3704 0044 0000 0123 45", "GB29 NWBK 6016 1331 9268 19"])
def test_a_right_account_number_is_left_alone(right):
    def never(*a):
        raise AssertionError("read again")
    lines = page(line("IBAN:", *right.split()))
    assert N.check(lines, never) == [] and N.text_of(lines) == "IBAN: " + right


def test_a_full_stop_read_as_the_first_digit_of_a_phone_number():
    lines = page(line(PHONE, "1420", "5550", ("102", 66), rtl=True))
    assert N.check(lines, lambda *a: page(line((".02", 67), "5550", "1420"))) == ["02 5550 1420"]
    assert N.text_of(lines) == PHONE + " 02 5550 1420"
    other = page(line(PHONE, "1420", "5550", ("102", 66), rtl=True))        # another reading of the rest: not taken
    N.check(other, lambda *a: page(line((".02", 67), "5556", "1420")))
    assert "102" in N.text_of(other)


def test_a_second_look_that_fails_stops_nothing():
    def broken(*a):
        raise RuntimeError("Tesseract process timeout")
    lines = page(line(NUMBER, "2", "8000", "2631", "0019", "\u06f4638", rtl=True))
    assert N.check(lines, broken) and "8000" in N.text_of(lines)


# ---------------------------------------------------------------- unsure numbers

def test_numbers_read_unsurely_are_named():
    lines = page(line("Betrag:", ("2.850,00", 71), "EUR"), line(("12", 40), "Tage", ("Zahlung", 30), "26.01.2027"))
    assert N.check(lines) == ["2.850,00"]


def test_a_number_that_cannot_be_right_is_named_whatever_its_confidence():
    assert N.check(page(line("am", "36.66.2027"))) == ["36.66.2027"]
    assert N.check(page(line("am", "31.12.2027", "12/31/2027", "2027-12-31"))) == []
    assert N.check(page(line(NUMBER, "\u06f27\u06f5", rtl=True))) == ["\u06f27\u06f5"]        # two kinds of digits in one


def test_arabic_digits_are_unsure_on_an_arabic_page_only():
    al = ["\u0627\u0644\u0645\u0628\u0644\u063a", "\u0627\u0644\u0633\u062f\u0627\u062f", "\u0642\u0628\u0644", "\u062a\u0627\u0631\u064a\u062e",
          "\u0627\u0644\u062d\u0633\u0627\u0628"]
    lines = page(line(*al, "\u06f1\u06f6\u06f5\u06f0", rtl=True))
    assert N.check(lines) == ["\u0661\u0666\u0665\u0660"] and "\u0661\u0666\u0665\u0660" in N.text_of(lines)  # and its own digits
    persian = ["\u0645\u0628\u0644\u063a", "\u0642\u0627\u0628\u0644", "\u067e\u0631\u062f\u0627\u062e\u062a", "\u062a\u0627\u0631\u06cc\u062e", NUMBER]
    lines = page(line(*persian, "\u06f1\u06f6\u06f5\u06f0", rtl=True))
    assert N.check(lines) == [] and "\u06f1\u06f6\u06f5\u06f0" in N.text_of(lines)


def test_the_picture_reader_hands_them_on(monkeypatch):
    class Tess:
        class Output:
            DICT = "dict"

        @staticmethod
        def image_to_data(img, lang, config, output_type, timeout=0):
            words = [("Sehr", 95), ("geehrte", 95), ("Damen", 95), ("und", 95), ("Herren,", 95), ("bitte", 95), ("zahlen", 95),
                     ("Sie", 95), ("den", 95), ("Betrag", 95), ("von", 95), ("2.850,00", 60), ("EUR", 95)]
            n = len(words)
            return {"text": [w for w, _ in words], "conf": [c for _, c in words], "block_num": [1] * n, "par_num": [1] * n,
                    "line_num": [1] * n, "left": [10 + 100 * i for i in range(n)], "top": [5] * n, "width": [90] * n, "height": [30] * n}

    monkeypatch.setattr(O, "_tesseract", lambda: Tess)
    svc = O.OcrService()
    monkeypatch.setattr(svc, "status", lambda: {"available": True, "languages": ["deu", "eng"], "installed": ["deu", "eng"]})
    got = svc._text_of_frame(Image.new("L", (1400, 400), 255), 0, "page 1")
    assert got.method == "ocr" and got.unsure == ["2.850,00"]


# ---------------------------------------------------------------- with the passage, to the model and the person

def test_a_passage_keeps_its_own_unsure_numbers():
    unsure = ["2.850,00", "EG38 0019"]
    assert N.meta(unsure, "Betrag 2.850,00 EUR") == {"unsure_numbers": "2.850,00"}
    assert N.meta(unsure, "Konto EG38\n0019") == {"unsure_numbers": "EG38 0019"}
    assert N.meta(unsure, "nichts") == {} and N.meta(None, "2.850,00") == {}


META = {"source": "/d/strom.jpg", "file_name": "strom.jpg", "type": "ocr", "locator": "Image (OCR)", "chunk": 1}
TEXT = "Stadtwerke Musterstadt, Betrag 2.850,00 EUR bis 26.01.2027"


def test_the_model_reads_which_numbers_were_hard_to_read():
    r = {"id": "x_ocr_0", "content": TEXT, "metadata": {**META, "unsure_numbers": "2.850,00"}}
    told = _passage_text(r, {})
    assert told.endswith(TEXT) and "HARD TO READ" in told and "2.850,00. If" in told
    assert _passage_text({**r, "metadata": META}, {}) == TEXT


@pytest.mark.parametrize("answer, named", [
    ("Stadtwerke Musterstadt: 2.850,00 EUR.", ["2.850,00"]),
    ("Stadtwerke Musterstadt: 2,850.00 EUR.", ["2.850,00"]),
    ("Stadtwerke Musterstadt, due 26 January 2027, EUR 2850.00.", ["2.850,00", "26.01.2027"]),
    ("Der Brief der Stadtwerke Musterstadt nennt die Nummer 4711.", []),
])
def test_the_answer_names_those_it_gives(answer, named):
    meta = {**META, "unsure_numbers": "2.850,00 | 26.01.2027"}
    evidence = _citation_evidence([{"id": "x_ocr_0", "content": TEXT, "metadata": meta}], "ws", {"/d/strom.jpg": 7})
    sources = json.dumps({"ws": [evidence[0]["ui"]], "kb": [], "evidence": evidence})
    saved = json.loads(_sources_used(sources, answer))
    assert (saved.get("photo_unsure") or []) == named, saved


def test_other_digits_and_spaces_in_the_answer():
    one = [{"file": "a.jpg", "unsure": ["\u06f1\u06f4\u06f0\u06f5/\u06f1\u06f1/\u06f0\u06f6", GOOD, "02 5550 1420"]}]
    assert photo_check.unsure("1405/11/06", one) == one[0]["unsure"][:1]
    assert photo_check.unsure("Pay to " + GOOD.replace(" ", ""), one) == [GOOD]
    assert photo_check.unsure("Call 02-5550-1420", one) == ["02 5550 1420"]
    assert photo_check.unsure("a.jpg", one) == [] == photo_check.unsure("1405/11/06", [{"file": "a.jpg"}])
