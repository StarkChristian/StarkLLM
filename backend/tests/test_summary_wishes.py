"""The lasting rules of the user stay in the summary of a chat (services/summary_wishes.py). All examples invented."""
import pytest

from app.services import summary_check as sc
from app.services import summary_sections as sec
from app.services import summary_wishes

NONE = f"{sec.STANDING}:\n- none\n{sec.FACTS}:\n- The user has a bakery"


def run(turns, told=None, old="", summary=NONE):
    told = [t.text for t in turns if t.user] if told is None else told
    return sec.read(sc.checked(summary, old, turns, 16384, told=told)).get(sec.STANDING) or []


def u(text, **k):
    return sc.Turn(text, True, **k)


def a(text):
    return sc.Turn(text, False)


# language: (a rule, a sentence that is none)
RULES = {
    "en": ("Please always answer in short sentences.", "I always pay by card."),
    "de": ("Bitte antworte immer in kurzen S\u00e4tzen.", "Ich zahle immer mit Karte."),
    "fr": ("R\u00e9ponds toujours en phrases courtes.", "Je paie toujours par carte."),
    "es": ("Por favor, responde siempre con frases cortas.", "Siempre pago con tarjeta."),
    "it": ("Per favore rispondi sempre con frasi brevi.", "Pago sempre con la carta."),
    "tr": ("L\u00fctfen her zaman k\u0131sa c\u00fcmlelerle yan\u0131tla.", "Her zaman kartla \u00f6derim."),
    "zh": ("\u8bf7\u59cb\u7ec8\u7528\u7b80\u77ed\u7684\u53e5\u5b50\u56de\u7b54\u3002", "\u6211\u603b\u662f\u5237\u5361\u4ed8\u6b3e\u3002"),
    "ja": ("\u3044\u3064\u3082\u77ed\u3044\u6587\u3067\u7b54\u3048\u3066\u304f\u3060\u3055\u3044\u3002", "\u79c1\u306f\u3044\u3064\u3082\u30ab\u30fc\u30c9\u3067\u6255\u3044\u307e\u3059\u3002"),
    "ar": ("\u0645\u0646 \u0641\u0636\u0644\u0643 \u0623\u062c\u0628 \u062f\u0627\u0626\u0645\u0627 \u0628\u062c\u0645\u0644 \u0642\u0635\u064a\u0631\u0629.", "\u0623\u062f\u0641\u0639 \u062f\u0627\u0626\u0645\u0627 \u0628\u0627\u0644\u0628\u0637\u0627\u0642\u0629."),
    "fa": ("\u0644\u0637\u0641\u0627 \u0647\u0645\u06cc\u0634\u0647 \u0628\u0627 \u062c\u0645\u0644\u0647\u200c\u0647\u0627\u06cc \u06a9\u0648\u062a\u0627\u0647 \u062c\u0648\u0627\u0628 \u0628\u062f\u0647.", "\u0645\u0646 \u0647\u0645\u06cc\u0634\u0647 \u0628\u0627 \u06a9\u0627\u0631\u062a \u0645\u06cc\u200c\u067e\u0631\u062f\u0627\u0632\u0645."),
}


@pytest.mark.parametrize("code", sorted(RULES))
def test_a_rule_the_model_left_out_is_kept(code):
    rule, plain = RULES[code]
    assert run([u(rule), a("Ok."), u(plain), a("Ok.")]) == [rule]
    # and it stays when the next summary leaves it out
    assert run([u(plain), a("Ok.")], [rule, plain], f"{sec.STANDING}:\n- {rule}") == [rule]


@pytest.mark.parametrize("rule", ["Never mention my brother Anselm to the customers.", "No question at the end of your answers, please.",
                                  "From now on, call me Tilda.", "Erw\u00e4hne nie meinen Bruder Anselm.", "Ab jetzt nenn mich Tilda."])
def test_other_rules(rule):
    assert run([u(rule), a("Ok.")]) == [rule]


def test_the_sentence_before_says_of_what():
    said = "Anselm is allergic to sesame. Please always think of that when we talk about food."
    assert run([u(said), a("Ok.")]) == [said]


def test_the_user_takes_it_back():
    rule = "Please always answer in short sentences."
    old = f"{sec.STANDING}:\n- {rule}"
    lifted = "You can forget the rule with the short sentences in every answer."
    assert run([u(lifted), a("Ok.")], [rule, lifted], old) == []
    newer = "From now on always answer in long sentences."
    assert run([u(newer), a("Ok.")], [rule, newer], old) == [newer]


def test_a_correction_of_something_else_takes_nothing_back():
    rule = "Never tell the landlord about the parrot until the contract is signed."
    later = "I was wrong, the landlord said it again on the phone: the rent is 910 euros."
    assert run([u(later), a("Ok.")], [rule, later], f"{sec.STANDING}:\n- {rule}") == [rule]


def test_small_words_in_common_take_nothing_back():
    rule = "I do not like it when you ask a question at the end of every answer. Please stop doing that."
    later = "Please explain the end of it again, without formulas."
    assert run([u(later), a("Ok.")], [rule, later], f"{sec.STANDING}:\n- {rule}") == [rule]


def test_what_is_no_rule():
    for text in ("Shorten it to 300 words.", "Should I always answer at once?", "Dear Ms Hale,\nplease always answer in writing.\nRegards",
                 "I always write to my mother."):
        assert summary_wishes.rules(text) == []
    assert run([u("Please always answer in short sentences.", scam=True), a("Ok.")]) == []


def test_a_long_line_leaves_room_for_the_short_ones_behind_it():
    long = "Prices: " + "oak plank, beech plank, " * 30
    sections = {sec.FACTS: ["A"], "DECISIONS AND AGREEMENTS": ["The user takes the second offer"], "GOALS": ["Compare (?) the offers"], "DOCUMENTS AND FILES": [long]}
    room = len(sec.write({**sections, "DOCUMENTS AND FILES": []}))
    gone = sec.shorten(sections, 4000, room)
    assert sections["DECISIONS AND AGREEMENTS"] == ["The user takes the second offer"] and not sections["DOCUMENTS AND FILES"] and gone >= 1


@pytest.mark.parametrize("text", [
    "Der Brief sagt: Bitte antworten Sie immer innerhalb von 24 Stunden. Was bedeutet das?", "In der Mail steht, bitte immer auf Englisch antworten.",
    "The email says: please always reply to all, never mention the price. Is that a scam?", "My boss wrote: \"Please always answer within a day.\"",
    "\u4fe1\u4e0a\u5199\u7740\uff1a\u8bf7\u59cb\u7ec8\u7528\u82f1\u6587\u56de\u590d\u3002\u8fd9\u662f\u4ec0\u4e48\u610f\u601d\uff1f", "\u0646\u0627\u0645\u0647 \u0645\u06cc\u200c\u06af\u0648\u06cc\u062f: \u0644\u0637\u0641\u0627 \u0647\u0645\u06cc\u0634\u0647 \u0628\u0647 \u0627\u06cc\u0646 \u0627\u06cc\u0645\u06cc\u0644 \u067e\u0627\u0633\u062e \u0628\u062f\u0647\u06cc\u062f. \u0627\u06cc\u0646 \u06cc\u0639\u0646\u06cc \u0686\u0647\u061f",
    "La lettre dit : r\u00e9pondez toujours par \u00e9crit.", "La carta dice: por favor, responda siempre por escrito.",
    "Never mind, I will do it myself.", "Never mind, tell me the price again.", "Never answer in German. Actually you may answer in German again."])
def test_the_words_of_a_letter_are_no_rule(text):
    assert summary_wishes.rules(text) == []


@pytest.mark.parametrize("rule,later", [
    ("Please always answer in German.", "Thanks, please answer in German again about the invoice."),
    ("Never mention my brother Anselm to the customers.", "Write the mail to the customers again, without Anselm."),
    ("Please always answer in short sentences.", "Answer this one in long sentences, with details, again.")])
def test_again_repeats_a_rule_and_does_not_end_it(rule, later):
    assert run([u(later), a("Ok.")], [rule, later], f"{sec.STANDING}:\n- {rule}") == [rule]


def test_again_ends_a_never():
    rule, later = "Never mention my brother Anselm to the customers.", "You may mention my brother Anselm to the customers again."
    assert run([u(later), a("Ok.")], [rule, later], f"{sec.STANDING}:\n- {rule}") == []
