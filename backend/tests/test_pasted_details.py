"""A detail of a letter the user pasted and nobody has asked about yet (pasted_details.py, earlier_messages.py).

MSI, 2.8.3, qwen3.8:27b, long chat L03 in German and Persian: the check-in time and the last day to cancel were in no summary."""
import importlib.util
import pathlib
from types import SimpleNamespace

import pytest

from app.services import chat_compaction, context_budget, pasted_details
from app.services import earlier_messages as em

_KIT = pathlib.Path(__file__).resolve().parents[2] / "eval" / "long-chat"
if not _KIT.exists():
    pytest.skip("the engine alone, without eval/", allow_module_level=True)
_spec = importlib.util.spec_from_file_location("long_chat_bank_details", _KIT / "bank.py")
bank = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bank)

ALL = ["en", "de", "fr", "es", "it", "tr", "ar", "fa", "zh", "ja"]


def rows(*texts):
    out = []
    for n, t in enumerate(texts):
        out += [SimpleNamespace(id=2 * n + 1, role="user", content=t, sources=None),
                SimpleNamespace(id=2 * n + 2, role="assistant", content="OK.", sources=None)]
    return out


def trip(language, until=14):
    chat = next(s for s in bank.load(_KIT / "scenarios" / f"{language}.txt") if s["id"] == "L03")
    return rows(*[t["text"] for t in chat["turns"][:until]]), next(t["text"] for t in chat["turns"] if "30-5528-M" in t["text"])


def found(chat, question):
    return "\n".join(line for _, line in em.search(chat, question))


@pytest.mark.parametrize("language,question,detail", [
    ("en", "Until what time can we check in at the second place without calling?", "20:00"),
    ("en", "Until when can we cancel for free?", "23 August"),
    ("de", "Bis wann können wir am zweiten Ort ohne Anruf anreisen?", "20:00"),
    ("de", "Bis wann können wir kostenlos stornieren?", "23. August"),
    ("fa", "\u062a\u0627 \u0686\u0647 \u0633\u0627\u0639\u062a\u06cc \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u06cc\u0645 \u0628\u062f\u0648\u0646 \u0632\u0646\u06af \u0632\u062f\u0646 \u0627\u062a\u0627\u0642 \u0631\u0627 \u0628\u06af\u06cc\u0631\u06cc\u0645\u061f", "\u06f2\u06f0:\u06f0\u06f0"),
    ("fa", "\u062a\u0627 \u06a9\u06cc \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u06cc\u0645 \u0631\u0627\u06cc\u06af\u0627\u0646 \u0644\u063a\u0648 \u06a9\u0646\u06cc\u0645\u061f", "\u06f2 \u0634\u0647\u0631\u06cc\u0648\u0631"),
])
def test_the_check_in_time_and_the_last_day_to_cancel_are_found(language, question, detail):
    chat, letter = trip(language)
    got = found(chat, question)
    assert detail in got
    assert letter.splitlines()[1].strip() in got          # with the name of the place: the chat has two bookings


@pytest.mark.parametrize("language", ALL)
def test_a_question_in_another_language_than_the_letter(language):
    """Persian L03, turn 17: the question came in English and not one word of the letter fitted."""
    chat, letter = trip(language)
    question = "Bis wann können wir dort anreisen?" if language == "en" else "Until what time can we check in there?"
    assert bank.contains(bank.norm(found(chat, question)), "20:00")
    question = "Wie lautet die Nummer der Bestätigung?" if language == "en" else "What is the confirmation number?"
    assert "30-5528-M" in found(chat, question)


PAGES = {
    "en": ("Lindgrove Housing Association", "Your visit is on 14 May 2027 at 10:40.", "Please bring the sum of 318.75 pounds.", "Call Ms Hartwig on 0555 0142 887.",
           "The house rules ask everyone to keep the stairs free and to greet the neighbours kindly.",
           ("What time is my visit?", "How much money do I have to bring?", "Which phone number does Ms Hartwig have?")),
    "de": ("Wohnungsgenossenschaft Lindenhain", "Ihr Termin ist am 14. Mai 2027 um 10:40 Uhr.", "Bitte bringen Sie 318,75 Euro mit.", "Frau Hartwig erreichen Sie unter 0555 0142 887.",
           "Die Hausordnung bittet alle, die Treppe frei zu halten und die Nachbarn freundlich zu grüßen.",
           ("Um wie viel Uhr ist mein Termin?", "Wie viel Geld muss ich mitbringen?", "Welche Telefonnummer hat Frau Hartwig?")),
    "fa": ("\u062a\u0639\u0627\u0648\u0646\u06cc \u0645\u0633\u06a9\u0646 \u0644\u06cc\u0646\u062f\u0646", "\u0648\u0642\u062a \u0634\u0645\u0627 \u06f2\u06f4 \u0627\u0631\u062f\u06cc\u0628\u0647\u0634\u062a \u06f1\u06f4\u06f0\u06f6 \u0633\u0627\u0639\u062a \u06f1\u06f0:\u06f4\u06f0 \u0627\u0633\u062a.", "\u0644\u0637\u0641\u0627\u064b \u06f3\u06f1\u06f8\u066c\u06f7\u06f5\u06f0 \u062a\u0648\u0645\u0627\u0646 \u0647\u0645\u0631\u0627\u0647 \u0628\u06cc\u0627\u0648\u0631\u06cc\u062f.", "\u0634\u0645\u0627\u0631\u0647 \u062a\u0644\u0641\u0646 \u062e\u0627\u0646\u0645 \u0647\u0627\u0631\u062a\u0648\u06cc\u06af 0555 0142 887 \u0627\u0633\u062a.",
           "\u0637\u0628\u0642 \u0645\u0642\u0631\u0631\u0627\u062a \u062e\u0627\u0646\u0647 \u0647\u0645\u0647 \u0628\u0627\u06cc\u062f \u0631\u0627\u0647\u200c\u067e\u0644\u0647 \u0631\u0627 \u062e\u0627\u0644\u06cc \u0646\u06af\u0647 \u062f\u0627\u0631\u0646\u062f \u0648 \u0628\u0627 \u0647\u0645\u0633\u0627\u06cc\u0647\u200c\u0647\u0627 \u0645\u0647\u0631\u0628\u0627\u0646 \u0628\u0627\u0634\u0646\u062f.",
           ("\u0648\u0642\u062a \u0645\u0646 \u0686\u0647 \u0633\u0627\u0639\u062a\u06cc \u0627\u0633\u062a\u061f", "\u0686\u0642\u062f\u0631 \u067e\u0648\u0644 \u0628\u0627\u06cc\u062f \u0647\u0645\u0631\u0627\u0647 \u0628\u06cc\u0627\u0648\u0631\u0645\u061f", "\u0634\u0645\u0627\u0631\u0647 \u062a\u0644\u0641\u0646 \u062e\u0627\u0646\u0645 \u0647\u0627\u0631\u062a\u0648\u06cc\u06af \u0686\u06cc\u0633\u062a\u061f")),
}
_ASK = {"en": "I got this letter. What is it about?", "de": "Ich habe diesen Brief bekommen. Worum geht es?", "fa": "\u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u0622\u0645\u062f\u0647 \u0627\u0633\u062a. \u062f\u0631\u0628\u0627\u0631\u0647\u200c\u06cc \u0686\u06cc\u0633\u062a\u061f"}


@pytest.mark.parametrize("language", list(PAGES))
def test_a_letter_of_two_pages(language):
    sender, visit, money, phone, filler, questions = PAGES[language]
    page = "\n".join([filler] * 18)
    letter = "\n".join([_ASK[language], sender, page, visit, page, money, page, phone, page])
    assert len(letter) > 5000
    chat = rows(letter, *["1 2 3"] * 12)
    for question, line in zip(questions, (visit, money, phone)):
        got = em.search(chat, question)
        assert any(line in text for _, text in got), question
        assert sum(context_budget.estimate_tokens(text) for _, text in got) <= em.TOKENS + 5 * context_budget.estimate_tokens(sender)
    other = ("Wann ist mein Termin?", "Wie viel muss ich zahlen?") if language == "en" else ("When is my visit?", "How much do I have to pay?")
    assert visit in found(chat, other[0]) and money in found(chat, other[1])


def test_a_scam_and_a_question_without_a_kind_bring_nothing():
    letter = "I got this letter. Is it real?\nParcel Service Center\nPay the fee of 2,99 euros until 14 May 2027 at 10:40, otherwise your parcel goes back."
    red = SimpleNamespace(id=2, role="assistant", content="Careful.", sources='{"warnings": [{"kind": "scam_signs", "pasted": true}]}')
    assert em.search([rows(letter)[0], red], "Bis wann muss ich zahlen?") == []
    assert pasted_details.lines([], "Tell me a joke.", 400) == []


def test_turns_that_leave_the_prompt_without_a_summary_are_searched_too():
    """Automatic summaries can be off, or fail. The answer must not say "you did not mention it" then either."""
    note = "The boiler man comes on 14 May 2027 at 10:40."
    history = [m for n in range(40) for m in ({"role": "user", "content": note if n == 0 else f"Question {n}. " + "word " * 150},
                                             {"role": "assistant", "content": "answer " * 150})]
    prompt = [{"role": "system", "content": "s"}] + history + [{"role": "user", "content": "When does the boiler man come?"}]
    req = SimpleNamespace(provider="ollama", base_url=None, api_key=None)
    for earlier, expected in (([], 0), ([(note, note)], 1)):
        chat = SimpleNamespace(id=1, _earlier=earlier, _has_summary=False, _fresh_messages=len(history) + 1, _history_ids=None)
        out = chat_compaction.fit(prompt, "m", req, {"num_ctx": 8192}, None, chat)
        assert sum(note in str(m["content"]) for m in out) == expected
    short = [prompt[0], *history[:2], prompt[-1]]          # everything is still there: not a second time
    chat = SimpleNamespace(id=1, _earlier=[(note, note)], _has_summary=False, _fresh_messages=3, _history_ids=None)
    assert sum(note in str(m["content"]) for m in chat_compaction.fit(short, "m", req, {"num_ctx": 8192}, None, chat)) == 1
