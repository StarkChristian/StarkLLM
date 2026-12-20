"""Summaries whose model wrote a whole section in one line: every item counts on its own and none is cut away."""
from app.services import summary_sections as sec

FACTS = ["The two travel for one week in September and have 1,400 euros without food.",
         "Nora must not eat nuts, she has a severe allergy; please mind that whenever food comes up in this chat.",
         "First stop: two nights at the Silver Thistle, booking code SD-7741, 212 euros together.",
         "Second stop: the mountain lodge, confirmation 30-5528-M, from 15 to 18 September, three nights with breakfast.",
         "A room there costs 96 euros a night, 288 euros together; a deposit of 60 euros is paid and the rest is due on arrival.",
         "Third stop: Lakeside from 18 to 20 September, a suite at 81 euros a night, the two have not booked it yet."]


def _facts(line: str) -> dict:
    return sec.read(f"FACTS THE USER GAVE: {line}\nGOALS: none")


def test_items_in_one_line_count_one_by_one():
    s = _facts(" - ".join(FACTS))
    assert s[sec.FACTS] == FACTS
    assert sec.shorten(s, 3000, 6000) == 0 and s[sec.FACTS] == FACTS


def test_items_without_a_full_stop_are_told_apart_in_a_long_line():
    parts = ["the balcony faces southwest and there is a street light ten metres away", "the new chain costs 64 euros and the brakes 28 euros"]
    assert _facts("- " + " - ".join(parts))[sec.FACTS] == parts


def test_a_dash_inside_an_item_stays():
    for line in ("Train Berlin - Hamburg on 4 March", "Open 9:00 - 17:00 on all working days of the week, also in the summer holidays, and "
                 "closed between Christmas and New Year as every year", "Meier - Schulze - Partner",
                 'Letter: "Care service centre - last reminder", it demands 90 euros in gift cards within 24 hours and threatens with '
                 'the police', "Letter: \u201eCare service centre - last reminder\u201c, it demands 90 euros in gift cards within 24 hours "
                 "and threatens with the police"):
        assert _facts(line)[sec.FACTS] == [line]
        assert sec.read(f"FACTS THE USER GAVE:\n- {line}")[sec.FACTS] == [line]


def test_a_dash_in_a_line_of_a_proper_list_stays():
    line = "Offer of the joinery Timber and Sons - valid until 16 April, 27 millimetres thick, delivered within five working days after the order"
    assert sec.read(f"FACTS THE USER GAVE:\n- {line}\n- second")[sec.FACTS] == [line, "second"]


def test_a_long_line_is_parted_at_its_sentences_and_keeps_every_word():
    text = " ".join(f"Sentence number {n} names the amount of {n * 111} euros for the trip." for n in range(1, 20))
    s = {sec.FACTS: [text]}
    assert sec.shorten(s, 3000, 6000) == 0
    assert " ".join(s[sec.FACTS]) == text and all(len(x) <= sec.LINE_MAX_CHARS for x in s[sec.FACTS])


def test_one_sentence_that_is_too_long_is_still_cut():
    s = {sec.FACTS: ["word " * 400]}
    sec.shorten(s, 3000, 6000)
    assert len(s[sec.FACTS][0]) <= sec.LINE_MAX_CHARS + 2 and s[sec.FACTS][0].endswith("\u2026")
