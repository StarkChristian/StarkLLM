"""The numbers of a scan or photo: their order, and the ones that were hard to read."""
import json
import random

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


# ---------------------------------------------------------------- beside other numbers: nothing disappears or joins

GOOD = "EG38 0019 0005 0000 0000 2631 8000 2"
DE = "DE89 3704 0044 0532 0130 00"
DE2 = "DE44 5001 0517 5407 3249 31"
IR = "IR05 0170 0000 0012 3456 7890 12"


def placed(text, rtl=False, gap=10, conf=95.0, confs=()):
    """A line as it is printed, from the left edge; " | " is the wide gap between two columns. rtl: as Tesseract lists it."""
    out, x = [], 100
    for word in text.split():
        if word == "|":
            x += 300
            continue
        width = 12 * len(word)
        out.append(N.Word(word, dict(confs).get(word, conf), x, 50, width, 20))
        x += width + gap
    return out[::-1] if rtl else out


def read(words):
    """(text, unsure numbers); nothing is read once more here."""
    lines = [((1, 1), words)]
    unsure = N.check(lines, lambda *a: [])
    text = N.text_of(lines)
    assert all(N.meta([n], text) for n in unsure), (text, unsure)      # every mark finds its number in the text
    return text, unsure


@pytest.mark.parametrize("printed", [
    f"{DE} 500 EUR", f"{DE}, 500 EUR", f"2 {DE}", f"4711 {DE}", f"{DE} 12.50", f"{DE} 15.01.", DE, f"IBAN: {DE}",
    f"{DE} | {DE2}", "GB29 NWBK 6016 1331 9268 19 250", "IBAN:DE89 3704 0044 0532 0130 00 250",
    "DE47 6043\u00b00060 0817 3649 52",      # a speck between two groups
])
def test_what_stands_beside_a_right_account_number_stays_and_nothing_is_doubted(printed):
    assert read(placed(printed)) == (printed.replace(" |", ""), [])


def test_two_account_numbers_side_by_side():
    assert read(placed(f"{DE} {DE2}", gap=30)) == (f"{DE} {DE2}", [])


@pytest.mark.parametrize("printed, text", [
    (f"{IR} {PHONE}", f"{PHONE} {IR}"),
    (f"4711 {IR} {PHONE}", f"{PHONE} {IR} 4711"),
    (f"500 | {IR} {PHONE}", f"{PHONE} {IR} 500"),
    (f"{IR} 500 {PHONE}", f"{PHONE} {IR} 500"),
])
def test_the_same_in_a_right_to_left_line(printed, text):
    assert read(placed(printed, rtl=True)) == (text, [])


@pytest.mark.parametrize("printed, named", [
    ("DE89 3704 0044 0532 0130 01", "DE89 3704 0044 0532 0130 01"),
    ("DE89 37O4 0044 0532 0130 00 500 EUR", "DE89 37O4 0044 0532 0130 00"),      # also a letter that looks like a digit
    ("7 DE89 3704 0044 0532 013 00 500", "DE89 3704 0044 0532 013 00"),
    ("GB54 LOYD 8381 1248 4684 32", "GB54 LOYD 8381 1248 4684 32"),
    ("DE89370400440532013001", "DE89370400440532013001"),
    ("Konto DEBo 5455 0010 0072 8391 64", "DEBo 5455 0010 0072 8391 64"), ("SA52 0500 OOGS 2018 3947 6520", "SA52 0500 OOGS 2018 3947 6520"),
    ("DE47 6043\u00b00060 0817 3649 57", "DE47 6043\u00b00060 0817 3649 57"),
    (f"{DE} DE44 5001 0517 5407 3249 37", "DE44 5001 0517 5407 3249 37"),
])
def test_a_wrong_account_number_stays_as_it_was_read_and_is_named(printed, named):
    def another(*a):        # what a second look would say is never asked for or taken
        raise AssertionError("read again")
    lines = [((1, 1), placed(printed))]
    assert N.check(lines, another) == [named] and N.text_of(lines) == printed


def test_an_account_number_whose_country_was_not_read():
    text, unsure = read(line(NUMBER, "2", "8000", "2631", "0000", "0000", "0005", "0019", "\u06f4638", rtl=True))
    assert unsure == ["\u06f4638 0019 0005 0000 0000 2631 8000 2"] and text == f"{NUMBER} {unsure[0]}"
    assert read(placed("IBAN 0689 3704 2044 1532 1130 12"))[1] == ["0689 3704 2044 1532 1130 12"]
    assert read(placed("6520 3947 0068:2018 0500 5852"))[1] == ["6520 3947 0068:2018 0500 5852"]
    assert read(placed("0010 0000 0987 65"))[1] == ["0010 0000 0987 65"]      # its begin under a stain


@pytest.mark.parametrize("printed, text", [
    ("2 | 250", "250 2"), ("2 | 350 | 700", "700 350 2"), ("\u06f2 | \u06f3\u06f5\u06f0 | \u06f7\u06f0\u06f0", "\u06f7\u06f0\u06f0 \u06f3\u06f5\u06f0 \u06f2"),
    ("12 | 400 | 000", "000 400 12"), ("1200 | 1300 | 1450 | 12", "12 1450 1300 1200"), ("0123456 | 2024", "2024 0123456"),
    ("2021 | 2022 | 2023 | 98", "98 2023 2022 2021"), ("25 | 0912 345 6789", "0912 345 6789 25"), ("0912 345 6789 | 25", "25 0912 345 6789"),
    ("Nokia | 2 | 250", "Nokia 2 250"),         # a table with Latin names: as before
    ("2 | Nokia | 250", "250 Nokia 2"), ("6789 345 0912", "0912 345 6789"), ("12 400 000", "12 400 000"),
])
def test_columns_never_join_or_change_places(printed, text):
    assert read(placed(f"{printed} {PHONE}", rtl=True)) == (f"{PHONE} {text}", [])


def test_an_order_that_loses_a_word_is_not_taken(monkeypatch):
    words = placed(f"500 {IR} {PHONE}", rtl=True)
    given = " ".join(w.text for w in words)
    monkeypatch.setattr(N, "_ordered", lambda seen: seen[:-1])
    text, unsure = read(words)
    assert text == given and "500" in unsure and "0170" in unsure


def test_any_line_keeps_its_letters_and_every_mark_finds_its_number():
    rng = random.Random(840)
    some = ["0912", "345", "6789", "12", "|", "000", "M1", "IBAN", "2024-01-12", "12.50", PHONE, "(BIC)", "IR05", "0170", "1234", "DE89",
            "\u06f3\u06f5\u06f0", "+49", "\u200e250", IR, DE]
    for _ in range(3000):
        rtl = rng.random() < 0.6
        words = placed(" ".join(w for w in rng.choices(some, k=7) if rtl or w != PHONE), rtl=rtl, conf=rng.choice([60, 95]))
        before = sorted("".join(w.text for w in words))
        assert sorted("".join(read(words)[0].split())) == before


@pytest.mark.parametrize("printed", ["1200 1300 1450 1980 1100", "100 1200 1300 1400", "12 2021 2022 2023", "1200 1300 1450 1980 1100 12",
                                     "2021 2022 2023 2024 2025 2026", "6037 9975 1234 5678"])
def test_a_sharp_list_of_numbers_is_not_doubted(printed):
    assert read(placed(printed)) == (printed, []) == read(placed(printed, gap=25))


def test_of_a_list_only_the_number_that_was_hard_to_read_is_named():
    assert read(placed("1200 1300 1450 1980 1100", confs={"1450": 50}))[1] == ["1450"]
    assert read(placed("0170 123 45 67", confs={"45": 50}))[1] == ["0170 123 45 67"]      # of a phone number all of it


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
    assert N.meta(["123"], "Betrag 51234 EUR, 5.123,00 oder 123,50") == {} and N.meta(["123"], "Nr. (123).") == {"unsure_numbers": "123"}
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


@pytest.mark.parametrize("number, answer", [
    ("1.200,00", "Sie zahlen 1200 \u20ac."), ("1.200,00", "You pay \u20ac1,200."), ("1 200,00", "1200.00"), ("12.50", "12,5 EUR"),
    ("\u06f1\u066c\u06f2\u06f0\u06f0", "1.200 EUR"), ("1200", "1 200,00 EUR"), ("12 400 000", "12.400.000"),
    ("+49 170 1234567", "Rufen Sie 0170 1234567 an."), ("0170 1234567", "Call +49 (0)170 123 45 67."), ("0170 1234567", "0049 170 1234567"),
    ("+98 21 5550 1420", "021-5550-1420"), ("+49 170 1234567", "+491701234567"),
    ("26.01.2027", "am 26. Januar 2027"), ("26.01.2027", "January 26, 2027"), ("26.01.2027", "2027\u5e741\u670826\u65e5"), ("26.01.2027", "bis 26.1."),
    (DE, "IBAN " + DE.replace(" ", "")), ("GB54 LOYD 8381 1248 4684 32", "GB54LOYD83811248468432"), ("RE-2024-0815", "Rechnung RE-2024-0815"),
    ("0019 0005 0000 0000 2631 500", "Konto 0005 0000 0000 2631"), ("6037 9975 1234 5678", "the card ending in 5678"),
])
def test_an_answer_gives_the_number_in_another_form(number, answer):
    assert photo_check.unsure(answer, [{"file": "a.jpg", "unsure": [number]}]) == [number]


@pytest.mark.parametrize("number, answer", [
    ("123", "Im Jahr 2024: 5 123 St\u00fcck, 51234 und 5.123,00 EUR"), ("12.36.2024", "Im Jahr 2024 sind es 12 Monate."), ("1.200,00", "1.200,50 oder 11200"),
    ("0170 1234567", "0171 1234567 oder 90170 12345678"), ("+49 170 1234567", "5170 12345679"), ("26.01.2027", "26.01.2026"), (DE, DE2),
    ("1200", "1. 200 EUR"),
])
def test_not_a_number_that_only_has_it_inside(number, answer):
    assert photo_check.unsure(answer, [{"file": "a.jpg", "unsure": [number]}]) == []
