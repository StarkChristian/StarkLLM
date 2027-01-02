""""How many days are left to ...?" in a workspace of several letters: the count goes to the date the question is about.

Topol, 2.10.0-rc3 (2 Jan 2027, qwen3:8b and qwen3:14b): eight Turkish letters, the question how many days are left to
apply for the restructuring. DATE FACTS counted the days only to the two nearest dates of other letters (4 and 6
January), none to the date next to the restructuring (26 February), and both answers counted 25 days instead of 55.
"""
from datetime import date

from app.services import date_facts, date_tool

TODAY = date(2027, 1, 2)
OTHERS = ("Dis hekimi randevunuz 04.01.2027 saat 09:00'dadir.\n\n"
          "Su faturasi: son odeme tarihi 06.01.2027, tutar 312,40 TL.\n\n")
OFFER = ("Borc yapilandirma: 26 Subat 2027 tarihine kadar basvurursaniz gecikme tutari dusurulur ve borc 12 taksitte "
         "odenebilir.\n\n")
OFFER_TR = OFFER.replace("yapilandirma", "yap\u0131land\u0131rma").replace("Subat", "\u015eubat")
OFFER_TR = OFFER_TR.replace("basvurursaniz", "ba\u015fvurursan\u0131z")
ASK_TR = "Yap\u0131land\u0131rmaya ba\u015fvurmak i\u00e7in bug\u00fcnden itibaren ka\u00e7 g\u00fcn\u00fcm kald\u0131?"


def counts(facts):
    return [line for line in facts.splitlines() if line.startswith(date_tool.BETWEEN)]


def test_the_count_goes_to_the_date_next_to_the_words_of_the_question():
    lines = counts(date_facts.section(TODAY, ASK_TR, OTHERS + OFFER_TR))
    assert any("2027-02-26" in line and ": 55 days" in line for line in lines), lines


def test_the_asked_date_comes_first_in_any_order_of_the_letters():
    lines = counts(date_facts.section(TODAY, ASK_TR, OFFER_TR + OTHERS))
    assert "2027-02-26" in lines[0] and ": 55 days" in lines[0]


def test_german_the_deadline_of_the_objection_not_the_next_appointment():
    letters = ("Termin beim Zahnarzt am 05.01.2027 um 10 Uhr.\n\n"
               "Stromrechnung: der Abschlag wird am 08.01.2027 abgebucht.\n\n"
               "Bescheid vom 20.12.2026: Gegen diesen Bescheid kann bis zum 22.02.2027 Einspruch eingelegt werden.\n")
    lines = counts(date_facts.section(TODAY, "Wie viele Tage habe ich noch f\u00fcr den Einspruch?", letters))
    assert "2027-02-22" in lines[0] and ": 51 days" in lines[0], lines


def test_without_words_of_the_question_near_a_date_the_nearest_dates_stay():
    lines = counts(date_facts.section(TODAY, "How many days are left?", OTHERS + OFFER))
    assert len(lines) == 2 and "2027-01-04" in lines[0] and "2027-01-06" in lines[1]


def test_asked_first_orders_by_words_then_by_date():
    order = date_facts.asked_first(TODAY, ASK_TR, OTHERS + OFFER_TR)
    assert order == [date(2027, 2, 26), date(2027, 1, 4), date(2027, 1, 6)]
    assert date_facts.asked_first(TODAY, "", OTHERS) == [date(2027, 1, 4), date(2027, 1, 6)]
