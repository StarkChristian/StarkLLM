"""digit_notes: numbers in Arabic-Indic and Persian digits carry their Latin form in the copy the model reads
(Topol, 12 Dec 2026: qwen3:14b read the Arabic rent 1200 as 1300 though the right piece was sent)."""
from app.services import digit_notes

# Arabic: "the monthly rent 1200 dinars"
RENT = "\u0627\u0644\u0623\u062c\u0631\u0629 \u0627\u0644\u0634\u0647\u0631\u064a\u0629 \u0661\u0662\u0660\u0660 \u062f\u064a\u0646\u0627\u0631"
# Persian: "751,000 rial on 1405/09/22" and "25/000/000 toman"
PERSIAN = "\u06f7\u06f5\u06f1\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644 \u062f\u0631 \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f2\u06f2"
TOMAN = "\u06f2\u06f5/\u06f0\u06f0\u06f0/\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646"


def test_a_number_in_arabic_indic_digits_gets_its_latin_form():
    assert digit_notes.annotate(RENT) == RENT.replace("\u0661\u0662\u0660\u0660", "\u0661\u0662\u0660\u0660 (1200)")


def test_persian_marks_and_slashes_as_the_facts_read_them():
    out = digit_notes.annotate(PERSIAN)
    assert "(751,000)" in out and "(1405/09/22)" in out
    assert "(25,000,000)" in digit_notes.annotate(TOMAN)
    assert "(1.5)" in digit_notes.annotate("\u0661\u066b\u0665")


def test_latin_text_stays_and_the_notes_can_be_taken_out_again():
    assert digit_notes.annotate("Rent 1200 EUR (12)") == "Rent 1200 EUR (12)"
    assert digit_notes.annotate("") == ""
    for text in (RENT, PERSIAN, TOMAN + " (12)"):
        assert digit_notes.strip(digit_notes.annotate(text)) == text


def test_a_date_with_hyphens_and_a_time_get_one_note_each():
    date = "\u0662\u0660\u0662\u0666-\u0661\u0662-\u0661\u0662"
    time = "\u0661\u0660:\u0663\u0660"
    out = digit_notes.annotate(f"{date} {time}.")
    assert out == f"{date} (2026-12-12) {time} (10:30)."
    assert digit_notes.strip(out) == f"{date} {time}."


def test_a_mark_at_the_end_of_a_number_stays_outside_the_note():
    assert digit_notes.annotate("\u0661\u0662\u0660\u0660.") == "\u0661\u0662\u0660\u0660 (1200)."
    assert digit_notes.annotate("\u0661\u0662\u0660\u0660-") == "\u0661\u0662\u0660\u0660 (1200)-"


def test_a_solar_hijri_date_keeps_its_gregorian_note_and_both_can_be_taken_out():
    from app.services import solar_hijri
    text = "\u062a\u0627\u0631\u06cc\u062e \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f2\u06f2"
    out = digit_notes.annotate(solar_hijri.annotate(text))
    assert "(1405/09/22)" in out
    assert digit_notes.strip(solar_hijri.strip(out)) == text
