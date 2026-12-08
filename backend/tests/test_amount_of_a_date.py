"""Which amount of a letter belongs to a due day: not last year's, not a part in brackets, not the total above a plan."""
import pytest

from app.services.facts_service import document_facts

HEAD = {"en": "Date: 1 December 2026\n", "de": "Datum: 01.12.2026\n", "fr": "Paris, le 1er décembre 2026\n",
        "es": "Madrid, 1 de diciembre de 2026\n", "it": "Roma, 1 dicembre 2026\n", "tr": "Tarih: 1 Aralık 2026\n",
        "ar": "\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 1 \u062f\u064a\u0633\u0645\u0628\u0631 2026\n", "fa": "\u062a\u0627\u0631\u06cc\u062e: \u06f1\u06f0 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5\n", "zh": "日期：2026年12月1日\n", "ja": "日付：2026年12月1日\n"}


def facts(text):
    return document_facts({1: text}, "a.pdf", "2026-12-01")


def items(text):
    return [(d["value"], d["kind"], d["amount"]) for d in facts(text)["dates"]]


# the amount of last year, or a part in brackets, is never what is due
OLD = [("en", "Your fee is £60.00 (last year £55.00), payable by 5 January 2027.", "60.00 GBP"),
       ("en", "Last year's fee: £55.00\nThis year's fee: £60.00\nPayable by 5 January 2027.", "60.00 GBP"),
       ("de", "Der Beitrag von 60,00 EUR (Vorjahr: 55,00 EUR) wird am 05.01.2027 abgebucht.", "60,00 EUR"),
       ("fr", "La cotisation de 60,00 € (l'an dernier 55,00 €) est à payer avant le 5 janvier 2027.", "60,00 EUR"),
       ("es", "La cuota de 60,00 € (el año pasado 55,00 €) se pagará antes del 5 de enero de 2027.", "60,00 EUR"),
       ("it", "La quota di € 60,00 (anno scorso € 55,00) è da pagare entro il 5 gennaio 2027.", "60,00 EUR"),
       ("tr", "60,00 TL aidatı (geçen yıl 55,00 TL) 5 Ocak 2027 tarihine kadar ödeyiniz.", "60,00 TRY"),
       ("ar", "\u0627\u0644\u0631\u0633\u0648\u0645 60 \u062f\u0631\u0647\u0645 (\u0627\u0644\u0639\u0627\u0645 \u0627\u0644\u0645\u0627\u0636\u064a 55 \u062f\u0631\u0647\u0645) \u062a\u062f\u0641\u0639 \u0642\u0628\u0644 5 \u064a\u0646\u0627\u064a\u0631 2027.", "60 AED"),
       ("fa", "\u0634\u0647\u0631\u06cc\u0647 \u06f6\u06f0\u066c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646 (\u067e\u0627\u0631\u0633\u0627\u0644 \u06f5\u06f5\u066c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646) \u0631\u0627 \u062a\u0627 \u06f1\u06f5 \u062f\u06cc \u06f1\u06f4\u06f0\u06f5 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f.", "60,000 IRT"),
       ("zh", "会费60元（去年55元），请于2027年1月5日前缴纳。", "60 CNY"),
       ("ja", "会費600円（昨年550円）を2027年1月5日までにお支払いください。", "600 JPY"),
       ("en", "Please pay £60.00 (including £5.00 late charge) by 5 January 2027.", "60.00 GBP"),
       ("de", "Bitte zahlen Sie 60,00 EUR (davon 5,00 EUR Verzugszinsen) bis zum 05.01.2027.", "60,00 EUR"),
       ("it", "Paghi € 60,00 (di cui € 5,00 di mora) entro il 5 gennaio 2027.", "60,00 EUR")]


@pytest.mark.parametrize("lang,text,amount", OLD)
def test_old_or_bracketed_amount_is_not_due(lang, text, amount):
    assert [(d, a) for d, _, a in items(HEAD[lang] + text)] == [("2027-01-05", amount)]


# rows of a plan: each day has the amount written behind it, not the total above
PLAN = [("fr", "Facture, échéancier de paiement (total 900,00 €) :\n15/12/2026 : 300,00 €", "300,00 EUR"),
        ("zh", "总额900元，分三期支付：\n第一期 2026年12月15日 300元", "300 CNY"),
        ("fa", "\u0645\u0628\u0644\u063a \u06a9\u0644 \u06f9\u06f0\u06f0\u066c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646 \u062f\u0631 \u0633\u0647 \u0642\u0633\u0637:\n\u0642\u0633\u0637 \u0627\u0648\u0644 \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f2\u06f4 \u06f3\u06f0\u06f0\u066c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646", "300,000 IRT"),
        ("it", "Importo complessivo € 900,00, rate da pagare:\nprima rata 15/12/2026 € 300,00", "300,00 EUR")]


@pytest.mark.parametrize("lang,text,amount", PLAN)
def test_row_of_a_plan(lang, text, amount):
    assert [(d, a) for d, _, a in items(HEAD[lang] + text)] == [("2026-12-15", amount)]


def test_a_bill_in_the_sentence_before_in_japanese():
    assert items(HEAD["ja"] + "ご利用料金は12,340円です。2026年12月15日までにお振り込みください。") == [("2026-12-15", "deadline", "12,340 JPY")]


# what must not change
@pytest.mark.parametrize("lang,text,want", [
    ("de", "Bitte zahlen Sie den Betrag (80,00 EUR) bis zum 15.12.2026.", "80,00 EUR"),
    ("de", "Zahlbar bis\n15.12.2026\nBetrag 80,00 EUR", "80,00 EUR"),
    ("de", "Die Mahngebühr von 5,00 EUR und die Rechnung (80,00 EUR) zahlen Sie bitte bis zum 15.12.2026.", "80,00 EUR"),
    ("en", "Please pay £80.00 by 15 December 2026, £90.00 after that day.", "80.00 GBP")])
def test_unchanged(lang, text, want):
    assert [(d, a) for d, _, a in items(HEAD[lang] + text)] == [("2026-12-15", want)]
