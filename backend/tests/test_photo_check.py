"""The line "Read from a picture: please check amounts, dates and numbers": which answers get it."""
import json

import pytest

from app.services import photo_check
from app.services.chat_pipeline.citations import _citation_evidence, _sources_used


def _entry(label, text, doc=1, scope="ws"):
    return {"label": label, "ui": label, "file": label.split(" (")[0], "scope": scope, "document_id": doc, "passages": [text]}


SCAN = _entry("strom.jpg (Image (OCR))", "Stadtwerke Musterstadt, Betrag 142,37 EUR bis 24.12.2026")
MODEL = _entry("miete.pdf (Page 2 (Vision))", "Rent 900 EUR", 2)
TEXT = _entry("vertrag.pdf (Page 1)", "Die Frist ist 3 Monate, Miete 900,00 EUR", 3)


def of(answer, *evidence):
    return photo_check.of_documents(answer, list(evidence), [e["ui"] for e in evidence])


def test_a_figure_from_a_photo_or_a_scan():
    assert of("Bitte zahlen Sie 142,37 EUR.", SCAN) == ["ws:1"]
    assert of("The rent is 900 EUR.", MODEL) == ["ws:2"]
    assert of("The rent is 900 EUR and the bill 142,37.", MODEL, SCAN) == ["ws:2", "ws:1"]


@pytest.mark.parametrize("answer", ["\u0645\u0628\u0644\u063a \u06f1\u06f4\u06f2 \u0627\u0633\u062a.", "\u0627\u0644\u0645\u0628\u0644\u063a \u0661\u0664\u0662.", "金额为１４２元。"])
def test_figures_in_other_digits(answer):
    assert of(answer, SCAN) == ["ws:1"]


def test_a_figure_the_reader_and_the_answer_write_differently_counts():
    assert of("Betrag: 1.142,37 EUR", SCAN) == ["ws:1"]


def test_no_line_without_a_figure_or_without_a_picture():
    assert of("Der Brief kommt von den Stadtwerken.", SCAN) == []
    assert of("1. Stadtwerke\n2. Musterstadt", SCAN) == []                        # the numbers of a list
    assert of("Laut strom.jpg (Image (OCR)) von den Stadtwerken.", SCAN) == []
    assert of("Laut miete.pdf (Page 2 (Vision)) von der Verwaltung.", MODEL) == []  # the page of the source
    assert of("Die Miete ist 900,00 EUR.", TEXT) == []


def test_no_line_when_every_figure_stands_in_a_document_with_text():
    assert of("Die Frist ist 3 Monate, die Miete 900,00 EUR.", TEXT, SCAN) == []
    assert of("Die Frist ist 3 Monate, der Strom 142,37 EUR.", TEXT, SCAN) == ["ws:1"]


def test_the_summary_of_a_whole_scan_counts():
    label = "strom.jpg (summary of the whole document)"
    assert photo_check.of_documents("142,37 EUR", [], [label]) == ["ws:strom.jpg"]
    scan = _entry("akte.pdf (Page 4 (OCR))", "x", 5)
    assert photo_check.of_documents("142,37 EUR", [scan], ["akte.pdf (summary of the whole document)"]) == ["ws:akte.pdf"]
    assert photo_check.of_documents("142,37 EUR", [TEXT], ["vertrag.pdf (summary of the whole document)"]) == []


def test_an_image_is_known_by_its_contents():
    a, b = photo_check.of_image("84 EUR", "AAAA", "image.png"), photo_check.of_image("84 EUR", "BBBB", "image.png")
    assert a != b and a == photo_check.of_image("on 3 May", "AAAA", "other.png")
    assert photo_check.of_image("A cat on a sofa.", "AAAA") == []
    assert photo_check.of_image("Das Bild foto 12.png zeigt eine Katze.", "AAAA", "foto 12.png") == []


def test_the_saved_sources_of_an_answer_name_the_photo():
    meta = {"source": "/d/strom.jpg", "file_name": "strom.jpg", "type": "ocr", "locator": "Image (OCR)", "chunk": 1}
    evidence = _citation_evidence([{"id": "x_ocr_0", "content": SCAN["passages"][0], "metadata": meta}], "ws", {"/d/strom.jpg": 7})
    sources = json.dumps({"ws": [evidence[0]["ui"]], "kb": [], "evidence": evidence})
    saved = json.loads(_sources_used(sources, "Stadtwerke Musterstadt: 142,37 EUR bis 24.12.2026."))
    assert saved["ws"] == ["strom.jpg (Image (OCR))"] and saved["photo_check"] == ["ws:7"]
    # found, but not used by the answer: no line
    other = json.loads(_sources_used(sources, "Heute ist der 5. Mai."))
    assert other["ws"] == [] and "photo_check" not in other  # no empty list with every answer
