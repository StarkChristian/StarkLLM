"""R1 of #438 (Windows test, 2.8): the workspace held a fake invoice, the user asked a sum that had nothing to do with it
(Persian, "751,000 + 1"), the search brought the fake letter by itself, and the answer opened with the whole scam warning.
Even "without the documents" got it.

The rule now: a document's warning comes only with a question about that document (its name or sender, "is this a scam?",
"should I pay?", a question about the user's letters that the document answers). A passage merely retrieved for a sum,
for a question about something else, or for a question that says not to use the documents gets none.
The letters are those of the scenario kit 2.6.1 (tests/fixtures); everything in them is invented. No network, no model."""
import pathlib
import uuid

import pytest

import app.main  # noqa: F401  (creates the tables)
from app.services import scam_alert
from app.services.without_documents import asked_without_documents

FIX = pathlib.Path(__file__).parent / "fixtures" / "scenario_kit_261"
FAKE_EN = FIX / "en" / "09-tax-recovery-final-notice.txt"
FAKE_DE = FIX / "de" / "09-bundessteuerzentrale-vollstreckung.txt"
RENT_DE = sorted((FIX / "de").glob("*miet*"))[:1]

# "\u06f7\u06f5\u06f1\u066c\u06f0\u06f0\u06f0 + \u06f1" ... "how much is 751,000 + 1?" (Persian digits and separator)
SUM_FA = "\u06f7\u06f5\u06f1\u066c\u06f0\u06f0\u06f0 + \u06f1 \u0686\u0646\u062f \u0645\u06cc\u200c\u0634\u0648\u062f\u061f"
# "tell me: 751000 plus 1 is how much?"
SUM_FA_WORDS = ("\u0628\u0647 \u0645\u0646 \u0628\u06af\u0648 \u06f7\u06f5\u06f1\u06f0\u06f0\u06f0 \u0628\u0647 \u0627\u0636\u0627\u0641\u0647 \u06f1 "
                "\u0686\u0642\u062f\u0631 \u0645\u06cc\u200c\u0634\u0648\u062f\u061f")
# the same sum, "without the document" ("\u0628\u062f\u0648\u0646 \u0633\u0646\u062f")
SUM_FA_WITHOUT = ("\u0628\u062f\u0648\u0646 \u0633\u0646\u062f\u060c \u06f7\u06f5\u06f1\u066c\u06f0\u06f0\u06f0 + \u06f1 "
                  "\u0686\u0646\u062f \u0645\u06cc\u200c\u0634\u0648\u062f\u061f")
# "what is the capital of France?"
OTHER_FA = "\u067e\u0627\u06cc\u062a\u062e\u062a \u0641\u0631\u0627\u0646\u0633\u0647 \u06a9\u062c\u0627\u0633\u062a\u061f"
# "is this letter a scam?"
SCAM_Q_FA = "\u0622\u06cc\u0627 \u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc \u0627\u0633\u062a\u061f"


def passage(path, sim=0.41):
    return {"id": path.stem, "content": path.read_text(encoding="utf-8"), "_vector_sim": sim,
            "metadata": {"source": f"/uploads/{path.name}", "file_name": path.name}}


def warned(question, paths):
    """The files whose scam warning comes with the answer to the question, when the search brought these letters."""
    from app.api.chat import _document_warnings
    user_id, ws_id = 900000 + uuid.uuid4().int % 99999, 28  # a workspace of nobody
    found = _document_warnings([passage(p) for p in paths], [], ws_id, user_id, question)
    return [f["file"] for f in found if f.get("kind") == "scam_signs"]


# ---- the bug: a sum, the fake letter retrieved alone ----------------------------------------------------------------

@pytest.mark.parametrize("question", [SUM_FA, SUM_FA_WORDS, "751,000 + 1 = ?", "What is 751000 plus 1?",
                                      "Was ist 751.000 + 1?", "How much is 1,486 + 1?"])
@pytest.mark.parametrize("fake", [FAKE_EN, FAKE_DE], ids=["en", "de"])
def test_a_sum_gets_no_warning_of_a_retrieved_fake_letter(question, fake):
    assert warned(question, [fake]) == []


def test_without_the_document_gets_no_warning():
    assert asked_without_documents(SUM_FA_WITHOUT)
    assert warned(SUM_FA_WITHOUT, [FAKE_EN]) == []
    assert warned("Answer without using my documents: what is 751,000 + 1?", [FAKE_EN]) == []


@pytest.mark.parametrize("question", [OTHER_FA, "Wie spät ist es gerade in Tokio?",
                                      "Was ist die Hauptstadt von Frankreich?"], ids=["fa", "de-time", "de-capital"])
@pytest.mark.parametrize("fake", [FAKE_EN, FAKE_DE], ids=["en", "de"])
def test_an_unrelated_question_gets_no_warning(question, fake):
    assert warned(question, [fake]) == []


# ---- a question about the letter still warns ------------------------------------------------------------------------

@pytest.mark.parametrize("question", ["Is this letter a scam?", "Is this real?", "Should I pay this?", SCAM_Q_FA,
                                      "Ist das echt?"])
def test_is_this_a_scam_warns(question):
    assert warned(question, [FAKE_EN]) == [FAKE_EN.name]


@pytest.mark.parametrize("question, fake", [
    ("What does the National Tax Recovery Unit want from me?", FAKE_EN),
    ("Do I have to call the enforcement hotline of the National Tax Recovery Unit?", FAKE_EN),
    ("Was will die Bundessteuerzentrale von mir?", FAKE_DE),
    ("How much do I have to pay according to 09-tax-recovery-final-notice.txt?", FAKE_EN),
])
def test_asking_about_the_letter_by_name_warns(question, fake):
    assert warned(question, [fake]) == [fake.name]


def test_a_sum_that_names_the_letter_is_about_it():
    assert warned("Is 1,486 + 0 the amount of the National Tax Recovery Unit letter?", [FAKE_EN]) == [FAKE_EN.name]


@pytest.mark.skipif(not RENT_DE, reason="no rent letter in the kit")
def test_the_fake_letter_beside_a_genuine_one_stays_quiet_for_a_sum():
    assert warned("Was ist 12 mal 7?", [FAKE_DE, RENT_DE[0]]) == []


# ---- the rule itself ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("question", [SUM_FA, SUM_FA_WORDS, "751,000 + 1", "12 mal 7?", "Combien font 12 fois 7 ?",
                                      "¿Cuánto es 12 por 7?", "Quanto fa 12 per 7?", "12 artı 7 kaç eder?",
                                      "751000\u52a01\u7b49\u4e8e\u591a\u5c11\uff1f", "12 × 7 = ?"])
def test_sums_are_found(question):
    from app.api.chat import _calculation
    assert _calculation(question)


@pytest.mark.parametrize("question", ["Is this letter a scam?", "How much is my electricity bill for 2026?",
                                      "Was kostet die Rechnung 12 + 7?", "Is the deadline 10/12?",
                                      "Wann ist die Frist, am 10.12.2026?", "Call +44 7700 900 961?"])
def test_other_questions_are_no_sums(question):
    from app.api.chat import _calculation
    assert not _calculation(question)
