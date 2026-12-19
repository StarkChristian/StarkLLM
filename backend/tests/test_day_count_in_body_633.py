"""#633: a miscounted number of days left is put right in the answer itself (fa Q08: 25 days instead of 24). Ten
languages; Arabic and Persian in escapes (R2)."""
import json
from datetime import date
from pathlib import Path

import pytest

from app.services import day_count_fix, weekday_fix

TODAY = date(2026, 12, 15)  # 24 days before 8 January 2027
FIXTURES = Path(__file__).parent / "fixtures"
Q08 = {code: q["Q08"] for code, q in json.loads(
    (FIXTURES / "fake_reminder" / "questions.json").read_text(encoding="utf-8")).items()}
ANSWERS = {  # {n}: the count the answer gives
    "en": "The amount is collected on **8 January 2027**. That is in **{n} days**.",
    "de": "Der Betrag wird am 8. Januar 2027 abgebucht, also in {n} Tagen.",
    "es": "Se cobra el 8 de enero de 2027. Quedan {n} días.",
    "fr": "Le prélèvement aura lieu le 8 janvier 2027, dans {n} jours.",
    "it": "L'addebito avviene l'8 gennaio 2027: mancano {n} giorni.",
    "tr": "Tutar 8 Ocak 2027 tarihinde çekilecek. {n} gün kaldı.",
    "zh": "款项将在2027年1月8日扣款，还有{n}天。",
    "ja": "2027年1月8日に引き落とされます。あと{n}日です。",
    "ar": "\u064a\u062a\u0645 \u0627\u0644\u062e\u0635\u0645 \u0641\u064a 8 \u064a\u0646\u0627\u064a\u0631 2027\u060c \u0623\u064a \u0628\u0639\u062f {n} \u064a\u0648\u0645\u0627.",
    "fa": "\u0627\u06cc\u0646 \u0645\u0628\u0644\u063a \u062f\u0631 \u06f1\u06f8 \u062f\u06cc \u06f1\u06f4\u06f0\u06f5 \u0628\u0631\u062f\u0627\u0634\u062a \u0645\u06cc\u200c\u0634\u0648\u062f\u060c \u06cc\u0639\u0646\u06cc {n} \u0631\u0648\u0632 \u062f\u06cc\u06af\u0631.",
}
LOCAL = {"fa": str.maketrans("0123456789", "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9")}


def _answer(code, n):
    return ANSWERS[code].format(n=str(n).translate(LOCAL.get(code, {})))


@pytest.mark.parametrize("code", sorted(ANSWERS))
def test_a_miscount_is_replaced_and_the_right_count_stays(code):
    for wrong in (23, 25):
        assert weekday_fix.fix(_answer(code, wrong), TODAY, code, Q08[code]) == _answer(code, 24)
    assert weekday_fix.fix(_answer(code, 24), TODAY, code, Q08[code]) == _answer(code, 24)


@pytest.mark.parametrize("code", sorted(ANSWERS))
def test_as_it_streams(code):
    class Plain:
        def feed(self, chunk):
            return chunk

        def finish(self):
            return ""
    stream = weekday_fix.wrap(Plain(), TODAY, code, Q08[code])
    text = _answer(code, 25)
    assert "".join(stream.feed(c) for c in text) + stream.finish() == _answer(code, 24)


@pytest.mark.parametrize("answer", [
    "It is collected on 8 January 2027, in 25 days including today.",          # counted another way, and it says so
    "It is collected on 8 January 2027, that is 17 working days.",
    "It is collected on 8 January 2027, 14 days after the letter.",            # a usual period
    "It is collected on 8 January 2027. Your contract began 400 days ago.",    # far off: another count
    "Either 8 January 2027 or 9 January 2027, in 25 days.",                    # two dates ahead
    "It is collected on 8 January 2027. The letter arrived 25 days ago.",      # days that are over
    "Der Betrag wird am 8. Januar 2027 abgebucht. Der Brief kam vor 25 Tagen.",
    "Se cobra el 8 de enero de 2027. La carta llegó hace 25 días.",
    "Le prélèvement aura lieu le 8 janvier 2027. La lettre est arrivée il y a 25 jours.",
    "L'addebito avviene l'8 gennaio 2027. La lettera è arrivata 25 giorni fa.",
    "Tutar 8 Ocak 2027 tarihinde çekilecek. Mektup 25 gün önce geldi.",
    "款项将在2027年1月8日扣款。信是25天前收到的。",
    "2027年1月8日に引き落とされます。手紙は25日前に届きました。",
    "\u064a\u062a\u0645 \u0627\u0644\u062e\u0635\u0645 \u0641\u064a 8 \u064a\u0646\u0627\u064a\u0631 2027. \u0648\u0635\u0644\u062a \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0642\u0628\u0644 25 \u064a\u0648\u0645\u0627.",
    "It is collected in 25 days.",                                             # no date
])
def test_other_numbers_stay(answer):
    assert day_count_fix.fix(answer, TODAY, Q08["en"]) == answer


def test_only_for_a_question_how_many_days_are_left():
    text = _answer("en", 25)
    assert day_count_fix.fix(text, TODAY, "How many days of holiday do I have left?") == text
    assert day_count_fix.fix(text, TODAY, "When is the bill collected?") == text
