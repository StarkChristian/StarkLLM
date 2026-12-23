"""#588: the "amount could not be read reliably" note names the amount it means.

MSI 2.8.1 baseline, tr Q05 and an overview answer: the note "Bu yanıttaki tutar güvenilir şekilde okunamadı" was right
(the answer said 4.467,40 TL, the payslips give 1.644,57 TL), but the reader could not tell which of the answer's
amounts it meant. Now the doubtful amounts (at most two) stand in brackets before the full stop of that sentence, as the
answer writes them; the amounts the documents explain are never named. The note is still taken out of the earlier
answers a model reads again. Everything is invented; no network and no real model. Arabic script in escapes (R2).
"""
import pytest

from app.services import payment_check as pc
from app.services import replaced_notice

LETTER = ("Deductions: tax 400.00 EUR, insurance 300.00 EUR. October deductions: tax 350.00 EUR, "
          "insurance 250.00 EUR.")
TR_SLIPS = "KASIM NET ÖDENEN 36.942,28 TL\nEKİM NET ÖDENEN 35.297,71 TL\n"


def test_the_wrong_amount_is_named_and_the_right_ones_are_not():
    answer = "In November 700.00 EUR were deducted, in October 600.00 EUR, so 137.00 EUR more."
    assert pc.doubtful_amounts(answer, LETTER) == ["137.00 EUR"]
    note = pc.check(answer, LETTER, "en")
    assert "in the document (137.00 EUR)." in note
    assert "700.00" not in note and "600.00" not in note


def test_turkish_q05():
    answer = "Kasım ayında Ekim ayına göre **4.467,40 TL** daha fazla net maaş aldınız (36.942,28 TL - 35.297,71 TL)."
    assert pc.doubtful_amounts(answer, TR_SLIPS) == ["4.467,40 TL"]
    note = pc.check(answer, TR_SLIPS, "tr")
    assert "belgede bu şekilde bulunamadı (4.467,40 TL)." in note
    assert pc.strip(answer + note) == answer


def test_a_currency_sign_before_the_number_is_kept():
    assert pc.doubtful_amounts("You must pay €999.99 now.", LETTER) == ["€999.99"]


def test_at_most_two_amounts_each_once():
    answer = "Pay 111.00 EUR, then 222.00 EUR, then 333.00 EUR; again 111.00 EUR."
    assert pc.doubtful_amounts(answer, LETTER) == ["111.00 EUR", "222.00 EUR"]


def test_no_amount_note_no_names():
    assert pc.doubtful_amounts("In November 700.00 EUR were deducted.", LETTER) == []
    assert pc.check("In November 700.00 EUR were deducted.", LETTER, "en") == ""
    assert pc.doubtful_amounts("", LETTER) == [] and pc.doubtful_amounts(None, None) == []


def test_persian_digits_are_named_as_written():
    letter = "\u0627\u062c\u0627\u0631\u0647 \u0645\u0627\u0647\u0627\u0646\u0647 \u06f1\u06f2\u066c\u06f5\u06f0\u06f0\u066c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646"
    wrong = "\u06f1\u06f2\u066c\u06f8\u06f0\u06f0\u066c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646"
    answer = "\u0627\u062c\u0627\u0631\u0647 \u0645\u0627\u0647\u0627\u0646\u0647 \u0634\u0645\u0627 " + wrong + " \u0627\u0633\u062a."
    assert pc.doubtful_amounts(answer, letter) == [wrong]
    note = pc.check(answer, letter, "fa")
    assert "(\u2068" + wrong + "\u2069)." in note  # isolated, so the bracket does not flip in RTL text
    assert pc.strip(answer + note) == answer


@pytest.mark.parametrize("code", sorted(pc.TEXTS))
def test_the_named_note_in_ten_languages_is_taken_out_of_earlier_answers(code):
    for kinds in (["amount_not_found"], list(pc.KINDS)):
        note = pc.line(code, kinds, ["4.467,40 TL", "€12.00"])
        assert "4.467,40 TL" in note and "€12.00" in note
        assert pc.strip("The answer." + note) == "The answer."
        assert replaced_notice.strip("The answer." + note) == "The answer."
    # without amounts the sentence stays as before
    assert pc.line(code, ["amount_not_found"], []) == pc.line(code, ["amount_not_found"])
    # an IBAN note alone names no amount
    assert "4.467,40" not in pc.line(code, ["iban_invalid"], ["4.467,40 TL"])


@pytest.mark.parametrize("code", ["zh", "ja"])
def test_chinese_and_japanese_use_full_width_brackets(code):
    note = pc.line(code, ["amount_not_found"], ["1,234元", "5,000円"])
    assert "\uff081,234元\u30015,000円\uff09\u3002" in note
