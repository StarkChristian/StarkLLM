"""How numbers and currencies are written: full-width figures and marks, numbers a scan cut, Persian, Japanese and Chinese
ways to write money. A number is read whole or not at all; a part of it is never shown."""
import re

import pytest

from app.services.facts_service import document_facts

def facts(text):
    return document_facts({1: text}, "a.pdf", "2026-12-01")


# numbers a scan or a full-width font writes
@pytest.mark.parametrize("text,number", [("合計 ￥１２，３４０", "12340.00"), ("合計 １２，３４０円", "12340.00"), ("合计：１，２８０．５０元", "1280.50"),
                                         ("Total £ 88.5O due", None), ("Total £1,O88.50", None), ("Total £ 101.O1", None)])
def test_a_number_is_read_whole_or_not_at_all(text, number):
    assert [a["number"] for a in facts(text)["amounts"]] == ([number] if number else [])

# how people write money in Persian, Japanese and Chinese: read whole, or not at all
FORMS = [("\u06f1\u066c\u06f2\u06f5\u06f0\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644", "1250000.00 IRR"), ("\u06f1\u06f2\u06f5\u060c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646", "125000.00 IRT"), ("\u06f1\u06f2\u06f5/\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646", "125000.00 IRT"), ("\u06f1\u06f2\u06f5\u066c\u06f0\u06f0\u06f0\u200c\u062a\u0648\u0645\u0627\u0646", "125000.00 IRT"),
         ("\u06f1\u06f2\u06f5 \u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0627\u0646", "125000.00 IRT"), ("\u06f2 \u0645\u06cc\u0644\u06cc\u0648\u0646 \u0648 \u06f5\u06f0\u06f0 \u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0627\u0646", "2500000.00 IRT"), ("\u06f2\u066b\u06f5 \u0645\u06cc\u0644\u06cc\u0648\u0646 \u062a\u0648\u0645\u0627\u0646", "2500000.00 IRT"), ("\u06f8\u06f4\u066b\u06f2\u06f0 \u06cc\u0648\u0631\u0648", "84.20 EUR"),
         ("\u06f8\u06f4/\u06f2\u06f0 \u06cc\u0648\u0631\u0648", "84.20 EUR"), ("\u06f5\u06f0 \u062f\u0644\u0627\u0631", "50.00 USD"), ("\u06f5\u06f0 \u062f\u0644\u0627\u0631 \u06a9\u0627\u0646\u0627\u062f\u0627", "50.00 CAD"), ("\u06f7\u06f5 \u0631\u06cc\u0627\u0644 \u0642\u0637\u0631", "75.00 QAR"),
         ("\u067e\u0627\u0646\u0635\u062f \u0648 \u06f2\u06f0 \u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0627\u0646", None), ("\u06cc\u06a9 \u0645\u06cc\u0644\u06cc\u0648\u0646 \u0648 \u06f5\u06f0\u06f0 \u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0627\u0646", None), ("\u06f2 \u0645\u06cc\u0644\u06cc\u0648\u0646 \u0648 \u067e\u0627\u0646\u0635\u062f \u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0627\u0646", None),
         ("12,340円", "12340.00 JPY"), ("３万円", "30000.00 JPY"), ("3万5千円", "35000.00 JPY"), ("1万2,340円", "12340.00 JPY"), ("3千万円", "30000000.00 JPY"), ("5千円", "5000.00 JPY"),
         ("84.20ユーロ", "84.20 EUR"), ("50ドル", "50.00 USD"), ("50香港ドル", "50.00 HKD"), ("12、340円", None), ("二万5千円", None),
         ("3万5千元", "35000.00 CNY"), ("84.20欧元", "84.20 EUR"), ("50美元", "50.00 USD"), ("1，250，000元", "1250000.00 CNY"), ("共3，200元", None)]


# measured on a second PC with 2.7.0: nothing found, or a part of the number
FORMS += [("\u0642\u0628\u0636 FA-702 \u0628\u0647 \u0645\u0628\u0644\u063a \u06f1\u06f8 \u06cc\u0648\u0631\u0648 \u067e\u0631\u062f\u0627\u062e\u062a \u0646\u0634\u062f\u0647 \u0627\u0633\u062a.", "18.00 EUR"), ("\u0642\u0628\u0636 FA-702 \u0628\u0647 \u0645\u0628\u0644\u063a \u06f1\u06f8\u066b\u06f5\u06f0 \u06cc\u0648\u0631\u0648 \u067e\u0631\u062f\u0627\u062e\u062a \u0646\u0634\u062f\u0647 \u0627\u0633\u062a.", "18.50 EUR"),
          ("\u0642\u0628\u0636 FA-702 \u0628\u0647 \u0645\u0628\u0644\u063a 18 \u06cc\u0648\u0631\u0648 \u067e\u0631\u062f\u0627\u062e\u062a \u0646\u0634\u062f\u0647 \u0627\u0633\u062a.", "18.00 EUR"), ("\u0645\u0628\u0644\u063a \u06f1\u06f2\u06f5\u200c\u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0627\u0646", "125000.00 IRT"), ("\u0645\u0628\u0644\u063a \u06f1\u06f2\u06f5 \u0647\u0632\u0627\u0631\u200c\u062a\u0648\u0645\u0627\u0646", "125000.00 IRT"),
          ("ご請求額は18ユーロです。", "18.00 EUR"), ("ご請求額は１８ユーロです。", "18.00 EUR"), ("ご請求額は18.50ユーロです。", "18.50 EUR"),
          ("ご請求額は81万8,100円です。", "818100.00 JPY"), ("ご請求額は106万500円です。", "1060500.00 JPY"), ("ご請求額は130万2,900円です。", "1302900.00 JPY"),
          ("ご請求額は８１万８，１００円です。", "818100.00 JPY")]


@pytest.mark.parametrize("text,want", FORMS)
def test_money_forms(text, want):
    found = [f"{a['number']} {a['currency']}" for a in facts("\u0646\u0627\u0645\u0647 " + text if re.search("[\u0600-\u06ff]", text) else text)["amounts"]]
    assert found == ([want] if want else [])


def test_rial_with_the_arabic_yeh_in_a_persian_letter_only():
    assert [a["currency"] for a in facts("\u0634\u0631\u06a9\u062a \u06af\u0627\u0632 \u067e\u0627\u0631\u0633\n\u0645\u0628\u0644\u063a \u0686\u06a9 \u06f1\u066c\u06f2\u06f5\u06f0\u066c\u06f0\u06f0\u06f0 \u0631\u064a\u0627\u0644")["amounts"]] == ["IRR"]
    assert facts("\u0634\u0631\u0643\u0629 \u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0621 \u0627\u0644\u0639\u0627\u0645\u0629\n\u0627\u0644\u0645\u0628\u0644\u063a \u0627\u0644\u0645\u0633\u062a\u062d\u0642 \u06f2\u06f5\u06f0 \u0631\u064a\u0627\u0644 \u0641\u064a \u0627\u0644\u0645\u062f\u064a\u0646\u0629")["amounts"] == []  # of which country, the letter does not say


def test_the_amount_of_a_date_is_the_same_as_in_the_list():
    f = facts("\u0634\u0631\u06a9\u062a \u0646\u0645\u0648\u0646\u0647\n\u062a\u0627\u0631\u06cc\u062e: \u06f1\u06f0 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5\n\u0644\u0637\u0641\u0627\u064b \u0645\u0628\u0644\u063a \u06f8\u06f4\u066b\u06f2\u06f0 \u06cc\u0648\u0631\u0648 \u0631\u0627 \u062a\u0627 \u06f2\u06f4 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f.")
    assert [(d["value"], d["amount"]) for d in f["dates"]] == [("2026-12-15", "84.20 EUR")]
    f = facts("例株式会社\n発行日：2026年12月1日\n2026年12月15日までに1万2,340円をお支払いください。")
    assert [(d["value"], d["amount"]) for d in f["dates"]] == [("2026-12-15", "12,340 JPY")]


# what must not change
@pytest.mark.parametrize("text,want", [("Total £1,088.50 and CHF 12.50, 3 items", ["1,088.50 GBP", "12.50 CHF"]), ("Rechnung 12/2026 50,00 EUR", ["50,00 EUR"]),
                                       ("€1.2m", ["1,200,000 EUR"]), ("200万元", ["2,000,000 CNY"]), ("70万円", ["700,000 JPY"]), ("保费815.00元，共2期", ["815.00 CNY"]),
                                       ("2026年12月15日、12,340円", ["12,340 JPY"]), ("0,00 EUR", ["0,00 EUR"])])
def test_unchanged(text, want):
    assert [a["value"] for a in facts(text)["amounts"]] == want
