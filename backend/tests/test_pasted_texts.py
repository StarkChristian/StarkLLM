"""What a pasted text says stays apart from the facts the user gave (services/pasted_texts.py, summary_check.py)."""
from types import SimpleNamespace

import pytest

from app.services import chat_values as cv
from app.services import pasted_texts
from app.services import summary_check as sc
from app.services import summary_sections as sec
from tests.test_long_chat_bank import BANK, scenarios_of

# the languages of the label that the long-chat bank has scenarios in
LANGUAGES = [code for code in pasted_texts.LABELS if (BANK.parent / "scenarios" / f"{code}.txt").exists()]
DOCUMENTS = sc.DOCUMENTS


def rows(*pairs):
    return [SimpleNamespace(role=role, content=text, sources=None) for q, a in pairs for role, text in (("user", q), ("assistant", a))]


def turn(language, scenario, n):
    return next(s for s in scenarios_of(language, True) if s["id"] == scenario)["turns"][n - 1]["text"]


def rounds(written, pairs, n=3):
    """The summary after the messages, and after n more of a model that forgets everything."""
    texts = [p[0] for p in pairs]
    text = sc.checked(written, "", sc.turns(rows(*pairs)), 8192, told=texts)
    out = [sec.read(text)]
    for _ in range(n):
        text = sc.checked(f"{sec.FACTS}:\n- none", text, sc.turns(rows(("What is the weather like in spring?", "Mild."))), 8192, told=texts)
        out.append(sec.read(text))
    return out


def values(lines):
    return [v for ln in lines for v in cv.values(ln)]


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_pasted_text_message_is_never_a_fact_of_the_user(language):
    """The text message of L04: neither a line the model wrote under the facts nor one the check brings back."""
    message = turn(language, "L04", 9)
    body = pasted_texts.lines(message)
    amount = next(v for v in cv.values(" ".join(body)) if cv.worth_keeping(v))
    for written in (f"{sec.FACTS}:\n- none", f"{sec.STANDING}:\n- none\n{sec.FACTS}:\n- {body[0]}\n- SMS: {amount.text}"):
        for out in rounds(written, [(message, "It is another matter.")]):
            own = out.get(sec.FACTS, []) + out.get(sec.STANDING, [])
            assert not any(cv.find(amount, cv.values(ln)) or "http" in ln for ln in own), own
            said = [ln for ln in out[DOCUMENTS] if cv.find(amount, cv.values(ln))]
            assert said and all(pasted_texts.without_label(ln) for ln in said), out
            assert said[0].startswith(pasted_texts.LABELS[language])


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_figures_of_a_pasted_letter_stay_as_what_the_letter_says(language):
    letter, mine = turn(language, "L01", 4), turn(language, "L01", 2)
    pairs = [(mine, "Noted."), (letter, "The letter confirms the rent.")]
    want = [v for v in cv.values(" ".join(pasted_texts.lines(letter))) if v.kind in ("iban", "date") and cv.worth_keeping(v)]
    assert want
    for out in rounds(f"{sec.FACTS}:\n- none", pairs):
        everything = values([ln for lines in out.values() for ln in lines])
        assert all(cv.find(v, everything) for v in want), out
        given = values([mine])
        for ln in out[sec.FACTS]:
            assert any(cv.find(v, given) for v in cv.values(ln)), ln
        assert any(cv.find(v, values(out[sec.FACTS])) for v in given)


def test_what_the_user_confirms_is_a_fact():
    message = "I got this letter. What does it say?\nDear tenant, from June on the rent is 912 euros a month, to be paid on the first day."
    first = rounds(f"{sec.FACTS}:\n- Rent 912 euros a month", [(message, "The rent goes up.")], 0)[0]
    assert first[sec.FACTS] == [] and first[DOCUMENTS] == ["The pasted text says: Rent 912 euros a month"]
    again = rounds(f"{sec.FACTS}:\n- Rent 912 euros a month", [(message, "The rent goes up."), ("Yes, I pay 912 euros now.", "Good.")], 0)[0]
    assert "Rent 912 euros a month" in again[sec.FACTS]


def test_a_pasted_text_does_not_replace_what_the_user_said():
    pairs = [("My deposit is 1,305 euros.", "Noted."),
             ("This came today. What is it?\nYour deposit is not 1,305 euros but 1,900 euros. Please transfer the deposit by Friday of this week.", "A letter.")]
    out = rounds(f"{sec.FACTS}:\n- Deposit 1,305 euros", pairs)[-1]
    assert any("1,305" in ln for ln in out[sec.FACTS]) and not any("1,900" in ln for ln in out[sec.FACTS])


@pytest.mark.parametrize("message", [
    "My rent is 870 euros a month.\nThe deposit is 1,305 euros and I move in on 3 April 2027 with my sister.",
    "Our fixed costs each month:\nrent 1,120 euros\nelectricity 84 euros\ninternet and phone 39.90 euros\ncar insurance 52 euros",
    "What does that cost?", "One line: and nothing below it"])
def test_what_the_user_typed_is_the_users_own(message):
    assert pasted_texts.lines(message) == ()


def test_the_bank_tells_pasted_texts_the_same_way_in_every_language():
    found = {language: [(s["id"], i) for s in scenarios_of(language, True) for i, t in enumerate(s["turns"], 1) if pasted_texts.lines(t["text"])]
             for language in LANGUAGES}
    assert ("L04", 9) in found["en"] and all(f == found["en"] for f in found.values()), found


def test_a_label_is_written_once():
    for language, text in pasted_texts.LABELS.items():
        line = pasted_texts.label("x 12", language)
        assert line.startswith(text) and pasted_texts.without_label(line) == "x 12"
    assert pasted_texts.without_label("x 12") == ""


def test_portuguese_has_its_own_label():
    message = ("Recebi esta carta do meu senhorio. O que é importante nela?\n"
               "Prezada inquilina, a partir de 1º de março de 2027 o aluguel passa a ser de R$ 1.850,00 por mês.")
    body = pasted_texts.lines(message)
    assert body and pasted_texts.label(body[0], "pt").startswith("O texto colado diz:")
    assert pasted_texts.without_label(pasted_texts.label("x 12", "pt")) == "x 12"


def test_russian_has_its_own_label():
    message = ("Я получила это письмо от арендодателя. Что в нем важно?\n"
               "Уважаемая Анна Сергеевна, с 1 марта 2027 г. арендная плата составит 45 000 руб. в месяц.")
    body = pasted_texts.lines(message)
    assert body and pasted_texts.label(body[0], "ru").startswith("Во вставленном тексте сказано:")
    assert pasted_texts.without_label(pasted_texts.label("x 12", "ru")) == "x 12"


def test_hindi_has_its_own_label():
    message = ("मुझे मकान मालिक से यह पत्र मिला है। इसमें क्या ज़रूरी है?\n"
               "आदरणीय प्रिया जी, 1 मार्च 2027 से किराया ₹18,000 प्रति माह होगा।")
    body = pasted_texts.lines(message)
    assert body and pasted_texts.label(body[0], "hi").startswith("पेस्ट किए गए टेक्स्ट में लिखा है:")
    assert pasted_texts.without_label(pasted_texts.label("x 12", "hi")) == "x 12"
