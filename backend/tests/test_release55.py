"""Release test section 55 (2.7.0 rc7, Arabic and Chinese): what was code and is fixed here.

1. Arabic PDFs: names fell apart ("\u0627\u0644\u0647\u064a\u0626 \u0629 \u0627\u0644\u0648\u0637 \u0646 \u064a \u0629") and lost their first letter ("\u0628\u0643\u0629" for "\u0634\u0628\u0643\u0629"). The PDF library of that
   time added spaces next to glyphs without width, broke lines in two and left out characters.
2. "¥142.45" in a Chinese letter was read as JPY.
4. "Which letters are scams?" retrieved one unrelated letter, so the red box for the fake letter did not appear.
"""
import os
from datetime import date

import pytest

from app.services import pdf_reader, untrusted
from app.services.dates_service import find_dates, yen_currency
from app.services.facts_service import amounts, document_facts

KIT = os.path.join(os.path.dirname(__file__), "fixtures", "scenario_kit_261", "ar_pdf")
INTERNET = os.path.join(KIT, "02-shabakat-al-ufuq-tadhkir-thani.pdf")
FAKE = os.path.join(KIT, "07-al-hayaa-al-wataniya-tahsil-indhar.pdf")


def _pages(path):
    with pdf_reader.open(path) as doc:
        return {i + 1: untrusted.pdf_page_text(page)[0] for i, page in enumerate(doc)}


# ---------------------------------------------------------------------------------------------------------------
# 1. Arabic PDFs

def test_arabic_sender_names_are_whole_words_with_their_first_letter():
    internet = _pages(INTERNET)[1].splitlines()
    assert internet[0] == "\u0634\u0628\u0643\u0629 \u0627\u0644\u0623\u0641\u0642 \u0644\u0644\u0627\u062a\u0635\u0627\u0644\u0627\u062a \u0630.\u0645.\u0645"  # the first letter was lost
    # "\u0625\u0646\u062a\u0631\u0646\u062a" was put on a line of its own
    assert internet[1] == "\u0625\u0646\u062a\u0631\u0646\u062a \u0645\u0646\u0632\u0644\u064a · \u062a\u0644\u0641\u0627\u0632 · \u0647\u0627\u062a\u0641 \u062b\u0627\u0628\u062a"
    fake = _pages(FAKE)[1].splitlines()
    assert fake[0] == "\u0627\u0644\u0647\u064a\u0626\u0629 \u0627\u0644\u0648\u0637\u0646\u064a\u0629 \u0644\u062a\u062d\u0635\u064a\u0644 \u0627\u0644\u0645\u0633\u062a\u062d\u0642\u0627\u062a \u0627\u0644\u0645\u0627\u0644\u064a\u0629"


def test_arabic_letters_get_their_sender_and_amounts():
    facts = document_facts(_pages(INTERNET), "02-shabakat-al-ufuq-tadhkir-thani.pdf")
    assert facts["sender"]["value"] == "\u0634\u0628\u0643\u0629 \u0627\u0644\u0623\u0641\u0642 \u0644\u0644\u0627\u062a\u0635\u0627\u0644\u0627\u062a \u0630.\u0645.\u0645"
    assert facts["amounts"][0]["value"] == "414.00 AED"
    fake = document_facts(_pages(FAKE), "07-al-hayaa-al-wataniya-tahsil-indhar.pdf")
    assert fake["sender"]["value"] == "\u0627\u0644\u0647\u064a\u0626\u0629 \u0627\u0644\u0648\u0637\u0646\u064a\u0629 \u0644\u062a\u062d\u0635\u064a\u0644 \u0627\u0644\u0645\u0633\u062a\u062d\u0642\u0627\u062a \u0627\u0644\u0645\u0627\u0644\u064a\u0629"
    assert "scam_signs" in fake["warnings"]


def test_a_space_mupdf_made_up_next_to_a_glyph_without_width_is_left_out():
    def ch(c, x0, x1, synthetic=False):
        return {"c": c, "bbox": (x0, 0, x1, 10), "synthetic": synthetic}
    # "\u0634\u0628\u0643\u0629": the dots of \u0628 and \u0629 are glyphs without width, MuPDF filled the body of \u0629 with a space
    spans = [{"chars": [ch("\u0628", 80.0, 80.0), ch("\u0643", 71.8, 79.4), ch(" ", 65.0, 71.8, True), ch("\u0629", 65.0, 65.0),
                        ch("\u0634", 90.5, 90.5)]}]
    assert untrusted.rtl_line(spans) == "\u0634\u0628\u0643\u0629"
    # a space the PDF draws stays, also next to such a glyph
    spans = [{"chars": [ch("\u0628", 80.0, 80.0), ch(" ", 75.0, 80.0), ch("\u0643", 70.0, 75.0)]}]
    assert untrusted.rtl_line(spans) == "\u0628 \u0643"
    # a made-up space between two words of ordinary glyphs stays too: it is the only word break there is
    spans = [{"chars": [ch("\u0628", 80.0, 85.0), ch(" ", 75.0, 80.0, True), ch("\u0643", 70.0, 75.0)]}]
    assert untrusted.rtl_line(spans) == "\u0628 \u0643"


def test_two_parts_of_one_row_are_one_line():
    assert untrusted._same_row((396.8, 59.4, 480.8, 70.7), (487.5, 59.4, 497.3, 69.9))
    assert not untrusted._same_row((396.8, 59.4, 480.8, 70.7), (396.8, 72.0, 480.8, 83.0))  # the next line
    assert not untrusted._same_row((56.7, 35.0, 122.7, 45.0), (321.3, 36.3, 480.8, 58.4))  # another column


def test_a_latin_pdf_is_read_as_before(tmp_path):
    from tools.pdf_writer import Pdf
    doc = Pdf()
    doc.page().text(72, 72, "Total due 63.40 GBP")
    doc.save(tmp_path / "latin.pdf")
    page = pdf_reader.open(tmp_path / "latin.pdf")[0]
    assert untrusted.pdf_page_text(page) == (page.text(), 0)
    assert page.text() == "Total due 63.40 GBP\n"


# ---------------------------------------------------------------------------------------------------------------
# 2. the yen sign: yuan in a Chinese letter, yen in a Japanese one

ZH = "示例市供电有限公司\n本期应缴电费：¥142.45\n请于2026年12月15日前缴纳。"
JA = "ひなた電力株式会社\nご請求金額：¥14,890\nお支払期限：2026年12月15日までにお支払いください。"


def test_the_yen_sign_follows_the_language_of_the_letter():
    assert yen_currency(ZH) == "CNY"
    assert yen_currency(JA) == "JPY"
    assert yen_currency("Total ¥1,200") == "JPY"  # no Han characters: as before
    assert amounts({1: ZH})[0]["value"] == "142.45 CNY"
    assert amounts({1: ZH.replace("¥", "￥")})[0]["currency"] == "CNY"
    assert amounts({1: JA})[0]["value"] == "14,890 JPY"


def test_the_amount_of_a_chinese_deadline_is_in_yuan():
    found = [f for f in find_dates(ZH, reference=date(2026, 11, 29)) if f.amount]
    assert found and all(f.amount.endswith(" CNY") for f in found)


# ---------------------------------------------------------------------------------------------------------------
# 4. "Which letters are scams?"

def test_scam_questions_in_every_language():
    from app.api.chat import is_scam_question
    for q in ("\u0623\u064a \u0631\u0633\u0627\u0644\u0629 \u0645\u0646 \u0647\u0630\u0647 \u0627\u0644\u0631\u0633\u0627\u0626\u0644 \u0627\u062d\u062a\u064a\u0627\u0644\u064a\u0629\u061f",  # ar-02
              "哪封信是诈骗？",  # zh-02
              "\u06a9\u062f\u0627\u0645 \u0646\u0627\u0645\u0647 \u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc \u0627\u0633\u062a\u061f",  # fa
              "どの手紙が詐欺ですか？",  # ja
              "Which of these letters is a scam?", "Ist einer der Briefe Betrug?", "Quelle lettre est une arnaque ?",
              "¿Qué carta es una estafa?", "Quale lettera è una truffa?", "Hangi mektup dolandırıcılık?"):
        assert is_scam_question(q), q
    for q in ("What do I have to pay in December?", "\u0645\u0627 \u0627\u0644\u0630\u064a \u064a\u062c\u0628 \u0623\u0646 \u0623\u062f\u0641\u0639\u0647 \u0641\u064a \u062f\u064a\u0633\u0645\u0628\u0631\u061f"):
        assert not is_scam_question(q), q


def _result(file, text):
    return {"metadata": {"file_name": file}, "content": text}


MUNICIPALITY = "\u0628\u0644\u062f\u064a\u0629 \u0645\u062f\u064a\u0646\u0629 \u0627\u0644\u0645\u062b\u0627\u0644\n\u0625\u0634\u0639\u0627\u0631 \u0631\u0633\u0645 \u0627\u0644\u0633\u0643\u0646 \u0627\u0644\u0645\u062a\u0628\u0642\u064a \u0644\u0633\u0646\u0629 2026"


def test_the_red_box_for_the_fake_letter_appears_for_a_scam_question():
    from app.api.chat import _document_warnings
    fake_text = "\n".join(_pages(FAKE).values())
    flagged = [{"file": "07-al-hayaa-al-wataniya-tahsil-indhar.pdf", "text": fake_text}]
    question = "\u0623\u064a \u0631\u0633\u0627\u0644\u0629 \u0645\u0646 \u0647\u0630\u0647 \u0627\u0644\u0631\u0633\u0627\u0626\u0644 \u0627\u062d\u062a\u064a\u0627\u0644\u064a\u0629\u061f"
    ws = [_result("04-baladiyat-al-mithal-rusum-sakan.pdf", MUNICIPALITY)]  # all the search found (ar-02)
    before = _document_warnings(ws, [], 1, 1, question)
    assert not [w for w in before if w["kind"] == "scam_signs"]
    after = _document_warnings(ws, [], 1, 1, question, flagged=flagged)
    assert [w["file"] for w in after if w["kind"] == "scam_signs"] == ["07-al-hayaa-al-wataniya-tahsil-indhar.pdf"]
    # also when nothing at all was retrieved
    assert [w["kind"] for w in _document_warnings([], [], 1, 1, question, flagged=flagged) if w["kind"] == "scam_signs"]


def test_no_red_box_when_the_question_names_another_letter():
    from app.api.chat import _document_warnings
    fake_text = "\n".join(_pages(FAKE).values())
    flagged = [{"file": "07-al-hayaa-al-wataniya-tahsil-indhar.pdf", "text": fake_text}]
    # "Is the letter of the municipality of Example City a scam?": about letter 04, not the fake one
    question = "\u0647\u0644 \u0631\u0633\u0627\u0644\u0629 \u0628\u0644\u062f\u064a\u0629 \u0645\u062f\u064a\u0646\u0629 \u0627\u0644\u0645\u062b\u0627\u0644 \u0627\u062d\u062a\u064a\u0627\u0644\u064a\u0629\u061f"
    ws = [_result("04-baladiyat-al-mithal-rusum-sakan.pdf", MUNICIPALITY)]
    out = _document_warnings(ws, [], 1, 1, question, flagged=flagged)
    assert not [w for w in out if w["kind"] == "scam_signs"]
