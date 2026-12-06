"""The word of a deadline with a weekday or an article between it and the date, days to answer or to object, appointments
that do not take place, and due days that are not the date of the letter."""
import pytest

from app.services.facts_service import document_facts

HEAD = {"en": "Date: 1 December 2026\n", "de": "Datum: 01.12.2026\n", "fr": "Paris, le 1er décembre 2026\n",
        "es": "Madrid, 1 de diciembre de 2026\n", "it": "Roma, 1 dicembre 2026\n", "tr": "Tarih: 1 Aralık 2026\n",
        "ar": "\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 1 \u062f\u064a\u0633\u0645\u0628\u0631 2026\n", "fa": "\u062a\u0627\u0631\u06cc\u062e: \u06f1\u06f0 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5\n", "zh": "日期：2026年12月1日\n", "ja": "日付：2026年12月1日\n"}


def facts(text):
    return document_facts({1: text}, "a.pdf", "2026-12-01")


def items(text):
    return [(d["value"], d["kind"], d["amount"]) for d in facts(text)["dates"]]


# a word between "by" and the date
BY = [("en", "Send the form back by Friday, 11 December 2026."), ("de", "Bitte geben Sie das Formular bis Freitag, den 11.12.2026 zurück."),
      ("fr", "Retournez le formulaire avant le vendredi 11 décembre 2026."), ("es", "Devuelva el formulario antes del viernes 11 de diciembre de 2026."),
      ("it", "Restituisca il modulo entro venerdì 11 dicembre 2026."), ("it", "Restituisca il modulo entro l'11 dicembre 2026."),
      ("tr", "Formu 11 Aralık 2026 Cuma gününe kadar geri veriniz."), ("tr", "Formu 11 Aralık 2026'ya kadar geri veriniz."),
      ("ar", "\u064a\u0631\u062c\u0649 \u0625\u0639\u0627\u062f\u0629 \u0627\u0644\u0627\u0633\u062a\u0645\u0627\u0631\u0629 \u0642\u0628\u0644 \u064a\u0648\u0645 \u0627\u0644\u062c\u0645\u0639\u0629 11 \u062f\u064a\u0633\u0645\u0628\u0631 2026."), ("fa", "\u0641\u0631\u0645 \u0631\u0627 \u062a\u0627 \u062c\u0645\u0639\u0647 \u06f2\u06f0 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0628\u0631\u06af\u0631\u062f\u0627\u0646\u06cc\u062f."),
      ("zh", "请最迟于2026年12月11日交回表格。"), ("ja", "2026年12月11日（金）までにご返送ください。"), ("ja", "2026年12月11日（金曜日）必着でご返送ください。")]


@pytest.mark.parametrize("lang,text", BY)
def test_deadline_with_a_weekday_or_an_article(lang, text):
    assert items(HEAD[lang] + text) == [("2026-12-11", "deadline", None)]


def test_with_two_dates_the_marked_one_is_the_deadline():
    assert items(HEAD["en"] + "Unless we receive £80.00 by Friday, 11 December 2026, the line will be disconnected on 14 December 2026.") \
        == [("2026-12-11", "deadline", "80.00 GBP")]


def test_the_day_to_pay_is_not_the_date_of_the_letter():
    assert facts("Bitte zahlen Sie 50,00 EUR bis Freitag, 11.12.2026")["date"] is None


# appointments
OFF = [("de", "Ihr Termin am 08.12.2026 um 10:00 Uhr kann leider nicht stattfinden."), ("de", "Ihr Termin am 08.12.2026 um 10:00 Uhr muss ausfallen."),
       ("es", "Su cita del 8 de diciembre de 2026 a las 10:00 queda anulada.")]


@pytest.mark.parametrize("lang,text", OFF)
def test_cancelled_appointment(lang, text):
    assert items(HEAD[lang] + text) == []


def test_moved_to_a_weekday():
    text = "Your appointment on 8 December 2026 at 10:00 has been moved to Tuesday 15 December 2026 at 9:00."
    assert items(HEAD["en"] + text) == [("2026-12-15", "appointment", None)]


@pytest.mark.parametrize("lang,text", [("de", "Bitte bestätigen Sie Ihren Termin bis 11.12.2026."),
                                       ("en", "Please confirm your appointment before 11 December 2026.")])
def test_confirm_by_is_no_appointment(lang, text):
    assert items(HEAD[lang] + text) == [("2026-12-11", "deadline", None)]


@pytest.mark.parametrize("lang,text", [("de", "Nachzahlung 80,00 EUR.\nEinwendungen müssen Sie bis 01.03.2027 mitteilen."),
                                       ("en", "Amount due £80.00.\nYou may dispute this bill until 1 March 2027.")])
def test_objection_has_no_amount(lang, text):
    assert items(HEAD[lang] + text) == [("2027-03-01", "objection", None)]


@pytest.mark.parametrize("text", ["Date limite de paiement : 10 décembre 2026\nMontant 80,00 €", "Data di scadenza: 10/12/2026\nImporto € 80,00",
                                  "Fecha de vencimiento: 10/12/2026\nImporte 80,00 €", "Bitte zahlen Sie 80,00 EUR bis Donnerstag, 10.12.2026"])
def test_a_due_day_is_never_the_date_of_the_letter(text):
    assert facts(text)["date"] is None


# what must not change
def test_a_period_is_no_deadline():
    assert items(HEAD["de"] + "Wir fahren von Mittwoch, dem 21. bis Freitag, dem 23. April 2027 in die Jugendherberge. Die Fahrt kostet 145,00 EUR.") == []


def test_the_date_of_the_letter_is_still_read():
    for text, day in (("Musterverein\nBad Beispiel, 01.12.2026\nHallo", "2026-12-01"), ("Comune di Borgo\nBorgo, lì 1.12.2026\nGentile signora", "2026-12-01"),
                      ("Date: 1 December 2026\nHello", "2026-12-01"), ("Date : Paris, le 1er décembre 2026", "2026-12-01")):
        assert facts(text)["date"]["value"] == day


def test_an_appointment_is_still_one():
    assert items(HEAD["en"] + "Please come to your appointment on 11 December 2026 at 10:00.") == [("2026-12-11", "appointment", None)]
