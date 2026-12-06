"""An earlier or cancelled paper, and the date under the title of a letter, are no days to pay."""
import pytest

from app.services.facts_service import document_facts

HEAD = {"en": "Date: 1 December 2026\n", "de": "Datum: 01.12.2026\n", "fr": "Paris, le 1er décembre 2026\n",
        "es": "Madrid, 1 de diciembre de 2026\n", "it": "Roma, 1 dicembre 2026\n", "tr": "Tarih: 1 Aralık 2026\n",
        "ar": "\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 1 \u062f\u064a\u0633\u0645\u0628\u0631 2026\n", "fa": "\u062a\u0627\u0631\u06cc\u062e: \u06f1\u06f0 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5\n", "zh": "日期：2026年12月1日\n", "ja": "日付：2026年12月1日\n"}


def facts(text):
    return document_facts({1: text}, "a.pdf", "2026-12-01")


def items(text):
    return [(d["value"], d["kind"], d["amount"]) for d in facts(text)["dates"]]


# a paper of the past, a cancelled invoice: nothing to pay on its day
VOID = [("en", "Our invoice of 2 November 2026 for £80.00 is cancelled. Please do not pay it."),
        ("tr", "2 Kasım 2026 tarihli 80,00 TL tutarındaki faturamız iptal edilmiştir."),
        ("ja", "2026年11月2日付の請求書（800円）は取り消しました。"), ("zh", "2026年11月2日的账单80元已作废，无需付款。"),
        ("ar", "\u062a\u0645 \u0625\u0644\u063a\u0627\u0621 \u0641\u0627\u062a\u0648\u0631\u0629 2 \u0646\u0648\u0641\u0645\u0628\u0631 2026 \u0628\u0645\u0628\u0644\u063a 80 \u062f\u0631\u0647\u0645."), ("de", "Unsere Rechnung vom 02.11.2026 über 80,00 EUR ist hinfällig.")]


@pytest.mark.parametrize("lang,text", VOID)
def test_an_earlier_paper_is_no_day_to_pay(lang, text):
    assert items(HEAD[lang] + text) == []


# the title of the letter above its date is no label
@pytest.mark.parametrize("text", ["Muster Verein\nZahlungserinnerung\n24.11.2026\nBitte zahlen Sie 60,00 EUR auf unser Konto.",
                                  "Muster Club\nPayment reminder\n24 November 2026\nPlease send £60.00 to our account.",
                                  "Club Ejemplo\nAviso de vencimiento\n24 de noviembre de 2026\nLe enviaremos el recibo por 60,00 € a su domicilio en los próximos días.",
                                  "Mutuelle Exemple\nAvis d'échéance\n24 novembre 2026\nVotre cotisation est de 60,00 €."])
def test_the_date_under_the_title_is_no_due_day(text):
    assert items(text) == []


# what must not change
@pytest.mark.parametrize("lang,text", [("de", "Die Rechnung war am 15.11.2026 fällig: 80,00 EUR."), ("en", "Your payment of £80.00 was due on 15 November 2026."),
                                       ("en", "Due date\n15 November 2026\nAmount £80.00")])
def test_a_day_that_was_due_stays(lang, text):
    assert [d for d, _, _ in items(HEAD[lang] + text)] == ["2026-11-15"]


@pytest.mark.parametrize("text", ["Scadenza\n15/12/2026\nImporto € 80,00", "Zahlbar bis\n15.12.2026\nBetrag 80,00 EUR", "Son Ödeme Tarihi\n15 Aralık 2026\nTutar 80,00 TL",
                                  "Payment due\n15 December 2026\nAmount £80.00", "Fecha de vencimiento\n15/12/2026\nImporte 80,00 €"])
def test_the_label_of_a_day_stays(text):
    assert [d for d, _, _ in items(text)] == ["2026-12-15"]
