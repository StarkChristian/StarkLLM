"""The end of a discount is not the end of the contract (roadmap, Deadlines: "a discount's end is not the contract's end").

"Minimum term: 12 months. The discount ends on 31.03.2027." gave the CONTRACT END FACTS line "the minimum term ends on
31 March 2027": the date of the line that its words call an end was taken, whatever ended there (contract_terms.py).
Now a date whose own sentence names a discount, an offer price, a trial or a bonus after the minimum term is no end of
the term, in the eleven languages of the app; the end of the term on the same line is still read.
"""
from datetime import date

import pytest

from app.services import contract_end, contract_terms

TODAY = date(2026, 12, 23)
DISCOUNT_END = date(2027, 3, 31)
TERM_END = date(2027, 6, 30)

ONLY_THE_DISCOUNT = [
    "Minimum term: 12 months. The discount ends on 31.03.2027.",
    "Minimum term: 12 months. Promotional price valid until 31.03.2027.",
    "Mindestlaufzeit 12 Monate. Rabatt gilt bis 31.03.2027.",
    "Dur\u00e9e d'engagement : 12 mois. La remise prend fin le 31.03.2027.",
    "Permanencia m\u00ednima: 12 meses. El descuento termina el 31.03.2027.",
    "Durata minima: 12 mesi. Lo sconto scade il 31.03.2027.",
    "Fidelidade: 12 meses. O desconto termina em 31.03.2027.",
    "Taahh\u00fct s\u00fcresi: 12 ay. \u0130ndirim 31.03.2027 tarihinde sona erer.",
    "\u0645\u062f\u0629 \u0627\u0644\u0627\u0644\u062a\u0632\u0627\u0645: 12 \u0634\u0647\u0631\u0627. \u064a\u0646\u062a\u0647\u064a \u0627\u0644\u062e\u0635\u0645 \u0641\u064a 31.03.2027.",
    "\u062d\u062f\u0627\u0642\u0644 \u0645\u062f\u062a: 12 \u0645\u0627\u0647. \u062a\u062e\u0641\u06cc\u0641 \u062a\u0627 31.03.2027.",
    "\u6700\u4f4e\u4f7f\u7528\u671f12\u4e2a\u6708\u3002\u4f18\u60e0\u81f32027\u5e743\u670831\u65e5\u7ed3\u675f\u3002",
    "\u6700\u4f4e\u5229\u7528\u671f\u959312\u304b\u6708\u3002\u5272\u5f15\u306f2027\u5e743\u670831\u65e5\u307e\u3067\u3002",
]

BOTH = [
    "Minimum term: 12 months until 30.06.2027, discount until 31.12.2027.",
    "Minimum term 12 months (ends 30.06.2027). Promotional price valid until 31.12.2027.",
    "Mindestlaufzeit: 12 Monate bis 30.06.2027, Aktionspreis bis 31.12.2027.",
    "Taahh\u00fct s\u00fcresi: 12 ay, 30.06.2027 tarihine kadar; indirim 31.12.2027 tarihinde sona erer.",
]


@pytest.mark.parametrize("line", ONLY_THE_DISCOUNT)
def test_the_end_of_a_discount_is_no_end_of_the_term(line):
    assert DISCOUNT_END not in contract_terms.ends_in(line)
    assert contract_end.terms(line) == []
    assert "2027" not in contract_end.section(TODAY, "When can I cancel at the earliest?", line)


@pytest.mark.parametrize("line", BOTH)
def test_the_end_of_the_term_beside_it_is_still_read(line):
    assert contract_end.terms(line) == [("", TERM_END)]


def test_a_term_that_ends_on_that_day_is_still_an_end():
    assert contract_end.terms("Minimum term: 12 months until 31.03.2027.") == [("", DISCOUNT_END)]
