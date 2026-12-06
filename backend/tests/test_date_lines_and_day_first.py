"""A line with a date and its label is never the sender; slash dates are read day first in letters of languages that write them so,
and stay two readings to choose from where the letter does not say."""
import pytest

from app.services.facts_service import document_facts


def facts(text):
    return document_facts({1: text}, "a.pdf", "2026-12-01")


def sender(text):
    return (facts(text)["sender"] or {}).get("value")


SENDERS = [("Date: 25 November 2026\nAshdown Dental Clinic\nDear Ms Crane,\nplease come on 3 December 2026 at 10:00.", "Ashdown Dental Clinic"),
           ("Datum: 25. November 2026\nZahnarztpraxis am Markt\nIhr Termin ist am 3.12.2026 um 10:00 Uhr.", "Zahnarztpraxis am Markt"),
           ("Fecha: 25/11/2026\nClínica Sol\nSu cita es el 3 de diciembre de 2026 a las 10:00.", "Clínica Sol"),
           ("Date : 25 novembre 2026\nClinique du Parc\nVotre rendez-vous est le 3 décembre 2026 à 10h00.", "Clinique du Parc"),
           ("Tarih: 25 Kasım 2026\nGöz Kliniği\nRandevunuz 3 Aralık 2026 saat 10:00.", "Göz Kliniği"),
           ("日付：2026年11月25日\nあかり眼科\n予約は2026年12月3日10時です。", "あかり眼科"),
           ("Casa Pierosa S.p.A. Data: 20 novembre 2026\nGentile signora Ferri,\nla fattura è allegata.", "Casa Pierosa S.p.A."),
           ("Date: 25 November 2026\nDear Ms Crane,\nplease come on 3 December 2026 at 10:00.", None),
           ("Thursday, 25 November 2026\nMs Ada Crane\nplease come on 3 December 2026 at 10:00.", None)]


@pytest.mark.parametrize("text,want", SENDERS)
def test_a_date_line_is_no_sender(text, want):
    assert sender(text) == want


@pytest.mark.parametrize("text,want", [("Stadtwerke Muster GmbH\nDatum: 25.11.2026\nRechnung", "Stadtwerke Muster GmbH"),
                                       ("Update Verlag GmbH\nDatum: 25.11.2026\nRechnung", "Update Verlag GmbH"),
                                       ("what is due by the date: what is due in the next 14 days (today is 10.11.2026)", None),
                                       ("Dateline Media Ltd\nDate: 25 November 2026\nInvoice", "Dateline Media Ltd")])
def test_other_senders_are_unchanged(text, want):
    assert sender(text) == want


DAYS = [("Deniz Su A.Ş.\nTarih: 25 Kasım 2026\nLütfen 250,00 TL tutarı 03/04/2027 tarihine kadar ödeyiniz.", "2027-04-03"),
        ("Deniz Su A.Ş.\nTarih: 25 Kasım 2026\nLütfen 250,00 TL tutarı 03-04-2027 tarihine kadar ödeyiniz.", "2027-04-03"),
        ("Deniz Su A.Ş.\nTarih: 25 Kasım 2026\nLütfen 250,00 TL tutarı 6 Oca. 2027 tarihine kadar ödeyiniz.", "2027-01-06"),
        ("\u0634\u0631\u0643\u0629 \u0627\u0644\u0645\u064a\u0627\u0647\n\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 25 \u0633\u0628\u062a\u0645\u0628\u0631 2026\n\u064a\u0631\u062c\u0649 \u0633\u062f\u0627\u062f 250 \u062f\u0631\u0647\u0645 \u0642\u0628\u0644 11/10/2026.", "2026-10-11"),
        ("Stadtwerke Muster\nDatum: 25. November 2026\nBitte zahlen Sie den Betrag von 80,00 EUR bis zum 03/04/2027.", "2027-04-03")]


@pytest.mark.parametrize("text,day", DAYS)
def test_day_first_by_the_language(text, day):
    assert [(d["value"], d.get("ambiguous")) for d in facts(text)["dates"]] == [(day, None)]


@pytest.mark.parametrize("text", ["Maple Water\nDate: 25 November 2026\nPlease pay the amount by 03/04/2027.",
                                  "Compañía de Agua\nFecha: 25 de noviembre de 2026\nPor favor pague los $80.00 antes del 03/04/2027."])
def test_never_a_silent_choice(text):
    (d,) = facts(text)["dates"]
    assert d["ambiguous"] and set(d["readings"].values()) == {"2027-04-03", "2027-03-04"}


@pytest.mark.parametrize("text", ["Cette facture annule et remplace la facture n° ZM-2026-1187 du 12/11/2026.",
                                  "Garderie Les Pinsons\nFacture établie le 03/11/2026\nNuméro : PM-1126\nVotre facture vous est envoyée comme chaque mois.",
                                  "Talleres Olmo\nNuestra factura 881 de 04/11/2026 ya no es válida y se anula por completo."])
def test_a_payment_that_is_no_deadline_stays_open(text):
    assert all(d.get("ambiguous") for d in facts(text)["dates"])


def test_another_date_of_the_letter_comes_first():
    (d,) = facts("Maple Water\nDate: 11/25/2026\nPlease pay the amount by 03/04/2027.")["dates"]
    assert d["value"] == "2027-03-04" and not d.get("ambiguous")
