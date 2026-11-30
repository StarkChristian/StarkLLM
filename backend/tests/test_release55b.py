"""Release test section 55, second round (2.7.0 rc8, ar/fa/zh/ja): what was code and is fixed here.

1. "200\u4e07\u5143" (2,000,000 CNY) in zh/03 was shown as "200 CNY", "70\u4e07\u5186" in ja/03 as "70 JPY": the sign for ten thousand
   was not read, and the currency of the cell above ("\u5143\n200") was taken across the line break.
2. zh/04: the deadline for an objection, "within sixty days from receipt" with the day of receipt written in the
   sentence, was shown as that day (20 November) instead of 19 January 2027.
3. ar/01 (photo): the invoice date was a payment "12 days overdue": the label of the date had Markdown stars around
   it in the vision model's description ("**\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629:**"), so it was not seen.
6. An Arabic answer showed the internal marker "<<<BEGIN_DOCUMENT_DATA>>>".
"""
import os
from datetime import date

import fitz
import pytest

from app.services import untrusted
from app.services.answer_sanitizer import AnswerSanitizer, sanitize_answer
from app.services.dates_service import AMOUNT, amount_parts, cjk_number, find_dates, letter_date, plain_markup
from app.services.facts_service import document_facts

KIT = os.path.join(os.path.dirname(__file__), "fixtures", "scenario_kit_261")
ZH_INSURANCE = os.path.join(KIT, "zh_pdf", "03-anhe-baoxian-xubao-tongzhi.pdf")
ZH_TAX = os.path.join(KIT, "zh_pdf", "04-shili-shuiwuju-shuiwu-shixiang-tongzhishu.pdf")
JA_INSURANCE = os.path.join(KIT, "ja_pdf", "03-aoba-sonpo-jidosha-hoken-manki.pdf")
JA_TAX = os.path.join(KIT, "ja_pdf", "04-reino-shi-kokuho-zei-nozei-tsuchi.pdf")


def _pages(path):
    doc = fitz.open(path)
    try:
        return {i + 1: untrusted.pdf_page_text(page)[0] for i, page in enumerate(doc)}
    finally:
        doc.close()


def _amounts(text):
    return [amount_parts(a, text)[1:] for a in AMOUNT.finditer(text)]


# ---------------------------------------------------------------------------------------------------------------
# 1. ten thousands

@pytest.mark.parametrize("text, value, code, written", [
    ("\u4e00\u822c\u533b\u7597\u4fdd\u9669\u91d1\u989d 200\u4e07\u5143", "2000000.00", "CNY", "2,000,000"),
    ("\u514d\u8d54\u989d1\u4e07\u5143", "10000.00", "CNY", "10,000"),
    ("\u8eca\u4e21\u4fdd\u967a\uff08\u4e00\u822c\u578b\uff0970\u4e07\u5186", "700000.00", "JPY", "700,000"),
    ("\u8d44\u672c 1.5\u4ebf\u5143", "150000000.00", "CNY", "150,000,000"),
    ("\u4fdd\u8cbb815.00\u5143", "815.00", "CNY", "815.00"),
])
def test_an_amount_in_ten_thousands_has_its_full_value(text, value, code, written):
    a = AMOUNT.search(text)
    assert amount_parts(a, text) == (written, value, code)


def test_a_currency_at_the_end_of_one_line_is_not_the_currency_of_the_next():
    # the table of zh/03 as the PDF gives it: "\u5143" ends one cell, "200\u4e07\u5143" is the next
    text = "\u5e74\u7f34\u4fdd\u8d39\n680.00\u5143\n200\u4e07\u5143"
    assert _amounts(text) == [("680.00", "CNY"), ("2000000.00", "CNY")]
    assert _amounts("Total EUR\n12,00 EUR") == [("12.00", "EUR")]


def test_the_insurance_letters_list_the_cover_in_full():
    zh = [a["value"] for a in document_facts(_pages(ZH_INSURANCE), "03.pdf")["amounts"]]
    assert "2,000,000 CNY" in zh and "200 CNY" not in zh
    assert "815.00 CNY" in zh
    ja = [a["value"] for a in document_facts(_pages(JA_INSURANCE), "03.pdf")["amounts"]]
    assert "700,000 JPY" in ja and "800,000 JPY" in ja and "70 JPY" not in ja
    assert "58,960 JPY" in ja


# ---------------------------------------------------------------------------------------------------------------
# 2. a period from the day of receipt

@pytest.mark.parametrize("word, value", [("60", 60), ("\u516d\u5341", 60), ("\u5341\u4e94", 15), ("\u4e09", 3),
                                         ("\u4e00\u767e\u4e8c\u5341", 120), ("\u5341", 10), ("abc", None)])
def test_chinese_numbers(word, value):
    assert cjk_number(word) == value


def test_the_chinese_tax_notice_counts_sixty_days_from_receipt():
    found = find_dates("\n".join(_pages(ZH_TAX).values()))
    objection = [f for f in found if f.kind == "objection"]
    assert [f.date for f in objection] == ["2027-01-19"]
    assert objection[0].amount is None
    assert "2026-11-20" not in [f.date for f in found]
    assert any(f.date == "2026-12-31" and f.kind == "deadline" and f.amount == "1,284.00 CNY" for f in found)


def test_a_period_from_receipt_without_the_day_of_receipt_changes_nothing():
    # "\u5982\u5bf9\u672c\u901a\u77e5\u6709\u5f02\u8bae\uff0c\u53ef\u81ea\u6536\u5230\u672c\u901a\u77e5\u4e66\u4e4b\u65e5\u8d77\u516d\u5341\u65e5\u5185\u7533\u8bf7\u884c\u653f\u590d\u8bae\uff0c\u6700\u8fdf\u4e8e2027\u5e741\u670815\u65e5\u524d\u3002": the letter names the last day itself
    text = ("\u5982\u5bf9\u672c\u901a\u77e5\u6709\u5f02\u8bae\uff0c\u53ef\u81ea\u6536\u5230\u672c\u901a\u77e5\u4e66\u4e4b\u65e5\u8d77\u516d\u5341\u65e5\u5185\u7533\u8bf7\u884c\u653f\u590d\u8bae"
            "\uff0c\u6700\u8fdf\u4e8e2027\u5e741\u670815\u65e5\u524d\u3002")
    assert [(f.date, f.kind) for f in find_dates(text)] == [("2027-01-15", "objection")]


def test_the_japanese_tax_notice_has_its_appeal_date():
    # "\u3053\u306e\u51e6\u5206\u306b\u4e0d\u670d\u304c\u3042\u308b\u5834\u5408\u306f\u2026\u5be9\u67fb\u8acb\n\u6c42\u3092\u3059\u308b\u3053\u3068\u304c\u3067\u304d\u307e\u3059\uff082027\u5e742\u670820\u65e5\u9803\u307e\u3067\uff09": the word broken over two lines
    found = find_dates("\n".join(_pages(JA_TAX).values()))
    assert ("2027-02-20", "objection") in [(f.date, f.kind) for f in found]
    assert any(f.date == "2026-12-25" and f.kind == "deadline" for f in found)


# ---------------------------------------------------------------------------------------------------------------
# 3. the date of an invoice is no due date, also with Markdown around its label

AR_INVOICE = "\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629"
AR_DUE = "\u0622\u062e\u0631 \u0645\u0648\u0639\u062f \u0644\u0644\u0633\u062f\u0627\u062f"
AR_TOTAL = "\u0627\u0644\u0645\u0628\u0644\u063a \u0627\u0644\u0645\u0633\u062a\u062d\u0642"
AR_DEC = "\u062f\u064a\u0633\u0645\u0628\u0631"
DH = "\u062f\u0631\u0647\u0645"


@pytest.mark.parametrize("text", [
    f"{AR_INVOICE}: 18/11/2026\n{AR_TOTAL}: 275.03 {DH}\n{AR_DUE}: 14 {AR_DEC} 2026\n",
    f"- **{AR_INVOICE}:** 18/11/2026\n- **{AR_TOTAL}:** 275.03 {DH}\n- **{AR_DUE}:** 14 {AR_DEC} 2026\n",
    f"| {AR_INVOICE} | 18/11/2026 |\n|---|---|\n| {AR_TOTAL} | 275.03 {DH} |\n| {AR_DUE} | 14 {AR_DEC} 2026 |\n",
    f"**{AR_INVOICE}**: 18/11/2026\n**{AR_TOTAL}**: 275.03 {DH}\n",
])
def test_the_arabic_invoice_date_is_the_date_of_the_letter_not_a_payment(text):
    assert letter_date(text) == "2026-11-18"
    found = find_dates(text, reference=date(2026, 11, 30))
    assert "2026-11-18" not in [f.date for f in found]


def test_an_arabic_invoice_issued_on_a_day_is_no_payment():
    # "\u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629 \u0635\u0627\u062f\u0631\u0629 \u0628\u062a\u0627\u0631\u064a\u062e 18/11/2026 \u0628\u0645\u0628\u0644\u063a 275.03 \u062f\u0631\u0647\u0645." (the invoice was issued on ...)
    text = f"\u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629 \u0635\u0627\u062f\u0631\u0629 \u0628\u062a\u0627\u0631\u064a\u062e 18/11/2026 \u0628\u0645\u0628\u0644\u063a 275.03 {DH}.\n"
    assert find_dates(text, reference=date(2026, 11, 30)) == []


@pytest.mark.parametrize("label", [
    "\u062a\u0627\u0631\u06cc\u062e \u0635\u062f\u0648\u0631",  # fa
    "\u5f00\u7968\u65e5\u671f", "\u53d1\u7968\u65e5\u671f", "\u8d26\u5355\u65e5\u671f",  # zh
    "\u767a\u884c\u65e5", "\u8acb\u6c42\u65e5", "\u767a\u884c\u5e74\u6708\u65e5",  # ja
])
def test_the_date_of_issue_in_bold_is_no_payment_in_persian_chinese_and_japanese(label):
    text = f"- **{label}:** 2026/11/18\n"
    assert letter_date(text) == "2026-11-18"
    assert find_dates(text, reference=date(2026, 11, 30)) == []


def test_plain_markup_keeps_the_lines():
    text = "a\n| x | y |\n|:--|--:|\n**b:** c\n"
    out = plain_markup(text)
    assert out.split("\n") == ["a", "x: y", "", "b: c", ""]
    assert plain_markup("2 * 3 = 6") == "2 * 3 = 6"


# ---------------------------------------------------------------------------------------------------------------
# 6. internal markers

AR_ANSWER = "\u0627\u0644\u0645\u0628\u0644\u063a \u0627\u0644\u0645\u0633\u062a\u062d\u0642 \u0647\u0648 275.03 \u062f\u0631\u0647\u0645."


@pytest.mark.parametrize("answer", [
    f"<<<BEGIN_DOCUMENT_DATA>>>\n{AR_ANSWER}",
    f"{AR_ANSWER}\n<<<END_DOCUMENT_DATA>>>",
    f"<<< BEGIN_DOCUMENT_DATA >>> {AR_ANSWER}",
    f"BEGIN_DOCUMENT_DATA\n{AR_ANSWER}\n<<<END_WEB_DATA>>>",
])
def test_internal_markers_never_reach_the_answer(answer):
    out = sanitize_answer(answer)
    assert "DOCUMENT_DATA" not in out and "<<<" not in out and ">>>" not in out
    assert out == AR_ANSWER


def test_internal_markers_are_stripped_from_a_streamed_answer_split_anywhere():
    answer = f"<<<BEGIN_DOCUMENT_DATA>>>\n{AR_ANSWER}\n<<<END_DOCUMENT_DATA>>>"
    for size in (1, 3, 7, 11):
        s = AnswerSanitizer()
        out = "".join(s.feed(answer[i:i + size]) for i in range(0, len(answer), size)) + s.finish()
        assert out.strip() == AR_ANSWER, size


def test_strip_markers_leaves_other_text_alone():
    assert untrusted.strip_markers("a << b >> c, x_data") == "a << b >> c, x_data"
    assert untrusted.strip_markers("") == ""
