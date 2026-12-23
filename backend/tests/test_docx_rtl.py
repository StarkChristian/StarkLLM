"""S06 (MSI, 2.7.1-t1): the Word export of Persian and Arabic answers was left to right (no w:bidi, no w:rtl)."""
import io

import pytest
from docx import Document
from docx.oxml.ns import qn

from app.services.docx_export import chat_to_docx

FA = "\u0628\u0627\u063a StarkLLM \u0633\u0631\u0633\u0628\u0632 \u0627\u0633\u062a \u0648 \u06af\u0644\u200c\u0647\u0627 \u062f\u0631 \u0622\u0646 \u0634\u06a9\u0648\u0641\u0647 \u062f\u0627\u062f\u0647\u200c\u0627\u0646\u062f."
AR = "\u0627\u0644\u062d\u062f\u064a\u0642\u0629 \u062e\u0636\u0631\u0627\u0621 \u0648\u0627\u0644\u0623\u0632\u0647\u0627\u0631 \u0645\u062a\u0641\u062a\u062d\u0629."
QUESTION = "\u06cc\u06a9 \u062c\u0645\u0644\u0647 \u062f\u0631\u0628\u0627\u0631\u0647\u0654 \u0628\u0627\u063a \u0628\u0646\u0648\u06cc\u0633."


def _doc(content, role="assistant", **kw):
    return Document(io.BytesIO(chat_to_docx("Garden", [{"role": "user", "content": QUESTION}, {"role": role, "content": content}], **kw)))


def _bidi(p):
    return p._p.pPr is not None and p._p.pPr.find(qn("w:bidi")) is not None


def _find(doc, text):
    return next(p for p in doc.paragraphs if text in p.text)


@pytest.mark.parametrize("text", [FA, AR])
def test_a_right_to_left_paragraph_is_one(text):
    p = _find(_doc(text), text[:12])
    assert _bidi(p)
    assert all(r._r.rPr is not None and r._r.rPr.find(qn("w:rtl")) is not None for r in p.runs)


def test_the_question_and_every_kind_of_block():
    md = f"## {FA}\n\n- **{AR}** {FA}\n- {AR}\n\n1. {FA}\n\n> {AR}\n\n{FA}"
    doc = _doc(md)
    assert _bidi(_find(doc, QUESTION))
    rtl = [p for p in doc.paragraphs if FA[:6] in p.text or AR[:6] in p.text]
    assert len(rtl) == 6 and all(_bidi(p) for p in rtl)
    bold = next(r for p in rtl for r in p.runs if r.bold)
    assert bold._r.rPr.find(qn("w:bCs")) is not None
    small = next(p for p in rtl if p.style.name.startswith("Heading"))
    assert _bidi(small)


def test_a_left_to_right_answer_stays_one():
    doc = _doc("The garden is green.\n\nThe word \u0628\u0627\u063a means garden.\n\n```\nlet a = 1;\n```")
    for text in ("The garden", "The word", "let a"):
        assert not _bidi(_find(doc, text))
        assert all(r._r.rPr is None or r._r.rPr.find(qn("w:rtl")) is None for r in _find(doc, text).runs)


def test_mixed_answers_have_a_direction_per_paragraph():
    doc = _doc(FA + "\n\nThe garden is green.\n\n" + AR)
    assert [_bidi(_find(doc, t)) for t in (FA[:6], "The garden", AR[:6])] == [True, False, True]


def test_a_right_to_left_table_begins_at_the_right():
    doc = _doc(f"| {FA} | {AR} |\n| --- | --- |\n| {AR} | 120 EUR |")
    table = doc.tables[0]
    assert table._tbl.tblPr.find(qn("w:bidiVisual")) is not None
    assert all(_bidi(p) for row in table.rows for c in row.cells for p in c.paragraphs)
    run = next(r for row in table.rows for c in row.cells for r in c.paragraphs[0].runs if "120 EUR" in r.text)
    assert run._r.rPr is None or run._r.rPr.find(qn("w:rtl")) is None      # not "EUR 120"
    assert _doc("| a | b |\n| --- | --- |\n| c | d |").tables[0]._tbl.tblPr.find(qn("w:bidiVisual")) is None


@pytest.mark.parametrize("letter", [True, False])
def test_the_order_of_the_elements_is_the_one_word_reads(letter):
    """Word refuses a file whose w:pPr or w:rPr children are in another order."""
    doc = _doc(f"1. **{FA}**\n\n- {AR}\n\n## {FA}\n\n{FA}", letter=letter, lang="fa")
    ppr = ["pStyle", "numPr", "shd", "bidi", "spacing", "ind", "jc", "outlineLvl", "rPr"]
    rpr = ["rStyle", "rFonts", "b", "bCs", "i", "iCs", "color", "sz", "szCs", "u", "rtl", "lang"]
    local = lambda e: e.tag.split("}")[1]
    for p in doc.paragraphs:
        for names, parent in [(ppr, p._p.pPr)] + [(rpr, r._r.rPr) for r in p.runs]:
            if parent is not None:
                at = [names.index(local(c)) for c in parent if local(c) in names]
                assert at == sorted(at), [local(c) for c in parent]


def test_a_persian_letter():
    doc = Document(io.BytesIO(chat_to_docx("x", [{"role": "assistant", "content": FA + "\n\n" + AR}], letter=True, lang="fa")))
    assert all(_bidi(p) for p in doc.paragraphs if p.text.strip())
