"""Totals from before a correction of the user (services/summary_totals.py). MSI, 20 December 2026: an old total was kept
as valid and named twenty messages later. All examples invented: 6 hours at 480 and 1,200 of material, 19 % tax."""
import pytest

from app.services import summary_check as sc
from app.services import summary_sections as sec

DOCS = "DOCUMENTS AND FILES"
GIVEN = "One hour costs 480. The gate takes 6 hours and 1,200 of material. Tax is 19 percent."


def run(summary, turns, told, old=""):
    return sec.read(sc.checked(summary, old, turns, 16384, told=told))


def u(text):
    return sc.Turn(text, True)


def a(text):
    return sc.Turn(text, False, alone=True)


# "not 6 hours but 8" in ten languages
FIXES = {
    "en": "Sorry, the gate takes not 6 hours but 8 hours.", "de": "Das Tor braucht nicht 6 Stunden, sondern 8 Stunden.",
    "fr": "Le portail ne prend pas 6 heures mais 8 heures.", "es": "La puerta no lleva 6 horas sino 8 horas.",
    "it": "Il cancello non richiede 6 ore ma 8 ore.", "tr": "Kap\u0131 6 saat de\u011fil, 8 saat s\u00fcr\u00fcyor.",
    "zh": "\u5927\u95e8\u4e0d\u662f6\u5c0f\u65f6\uff0c\u800c\u662f8\u5c0f\u65f6\u3002", "ja": "\u9580\u306f6\u6642\u9593\u3067\u306f\u306a\u304f8\u6642\u9593\u3067\u3059\u3002",
    "ar": "\u0627\u0644\u0628\u0648\u0627\u0628\u0629 \u0644\u0627 \u062a\u062d\u062a\u0627\u062c 6 \u0633\u0627\u0639\u0627\u062a \u0628\u0644 8 \u0633\u0627\u0639\u0627\u062a.",
    "fa": "\u062f\u0631\u0648\u0627\u0632\u0647 \u06f6 \u0633\u0627\u0639\u062a \u0646\u06cc\u0633\u062a\u060c \u06f8 \u0633\u0627\u0639\u062a \u0627\u0633\u062a.",
}


@pytest.mark.parametrize("code", sorted(FIXES))
def test_the_new_total_takes_the_place_of_the_old_one(code):
    turns = [u(GIVEN), a("Before tax 4,080, with tax 4,855.20."), u(FIXES[code]), a("Before tax 5,040, with tax 5,997.60.")]
    out = str(run(f"{DOCS}:\n- Gate before tax: 4,080\n- Total with tax: 4,855.20", turns, [GIVEN, FIXES[code]])[DOCS])
    assert "5,040" in out and "5,997.60" in out
    assert "4,080" not in out and "4,855.20" not in out


def test_without_a_new_answer_the_old_amount_is_marked():
    turns = [u(GIVEN), a("The work is 2,880, so 4,080."), u(FIXES["en"]), a("I have noted 8 hours.")]
    out = run(f"{DOCS}:\n- Work on the gate: 2,880\n- Gate before tax: 4,080", turns, [GIVEN, FIXES["en"]])[DOCS]
    assert out == ["Work on the gate: 2,880 (?)", "Gate before tax: 4,080 (?)"]


def test_a_sum_with_the_old_amount_is_marked_too():
    said = GIVEN + " The fence takes 9 hours and 2,500 of material."
    turns = [u(said), a("Gate 4,080, fence 6,820, together 10,900, with tax 12,971."), u(FIXES["en"]), a("I have noted 8 hours.")]
    out = run(f"{DOCS}:\n- Gate: 4,080\n- Fence: 6,820\n- Total with tax: 12,971", turns, [said, FIXES["en"]])[DOCS]
    assert out == ["Gate: 4,080 (?)", "Fence: 6,820", "Total with tax: 12,971 (?)"]


def test_the_total_of_the_summary_before_is_not_brought_back():
    old = f"{DOCS}:\n- Draft of the bill for the gate, total 4,855.20"
    turns = [u(FIXES["en"]), a("Before tax 5,040, with tax 5,997.60.")]
    out = str(run(f"{DOCS}:\n- Draft of the bill for the gate, total 5,997.60", turns, [GIVEN, FIXES["en"]], old))
    assert "4,855.20" not in out and out.count("5,997.60") == 1


def test_what_the_user_or_a_document_gave_is_never_touched():
    said = GIVEN + " Last year the fence was 4,080."
    turns = [u(said), a("Before tax 4,080."), u(FIXES["en"]), a("Before tax 5,040.")]
    assert "4,080" in str(run(f"{DOCS}:\n- Fence last year: 4,080", turns, [said, FIXES["en"]])[DOCS])


def test_other_amounts_and_chats_without_a_correction_stay():
    turns = [u(GIVEN), a("Before tax 4,080. A lock would be 310 more."), u(FIXES["en"]), a("Before tax 5,040.")]
    assert run(f"{DOCS}:\n- A lock: 310 more", turns, [GIVEN, FIXES["en"]])[DOCS] == ["A lock: 310 more"]
    calm = [u(GIVEN), a("Before tax 4,080."), u("Thank you."), a("With pleasure, 5,040 would be 8 hours.")]
    assert "4,080" in str(run(f"{DOCS}:\n- Gate before tax: 4,080", calm, [GIVEN, "Thank you."])[DOCS])


def test_a_right_amount_is_not_taken_for_an_old_one():
    """Both 5,900 - shelf 3,500 = 2,400 = the two hours more times the day rate of the fence (review, 20 December 2026)."""
    said, fix = "Shelf: 5 hours at 500 per hour. Fence: 2 days at 1,200 per day.", "Not 5 hours but 7."
    turns = [u(said), a("Shelf 2,500; fence 2,400."), u(fix), a("Shelf 3,500; fence still 2,400. Both 5,900.")]
    old = f"{DOCS}:\n- Shelf 2,500\n- Fence 2,400\n- Both 4,900"
    out = run(f"{DOCS}:\n- Shelf 3,500\n- Fence 2,400\n- Both 5,900", turns, [said, fix], old)[DOCS]
    assert out[:3] == ["Shelf 3,500", "Fence 2,400", "Both 5,900"] and "4,900" not in str(out).replace("4,900 (?)", "")
    assert run(f"{DOCS}:\n- Shelf 2,500\n- Fence 2,400", turns, [said, fix])[DOCS] == ["Shelf 3,500", "Fence 2,400"]
