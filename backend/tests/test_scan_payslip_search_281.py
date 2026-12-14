"""The October payslip scan of the everyday-v1 kit is found for "November or October?" (MSI, 2.8.1-beta.3, de/es Q05).

"Wie viel mehr netto habe ich im November bekommen als im Oktober?" was answered with "die Gehaltsabrechnung für
Oktober 2026 liegt nur als unlesbarer Scan vor ... keine finanziellen Daten": of the scan, only its last piece
("gescannt am 02.11.2026") reached the 24 pieces. The Spanish answer said the October payslip was missing. Nothing in
the app marks such a text as unreadable (readable_text, garbled_ocr and the prompt leave it alone); the search did not
find it:

* the scan's words have digits for letters ("0ktober", "NETT0VERDIENST", "Peri0do de 1iquidaci0n") and capital I read
  as a small l ("lNDlVlDUAL", "N0MlNA"): no word of the question matched, and the embedding was far off.
  ocr_words.readable spells them with letters for the embedding and the keyword search; the passage keeps its text.
* the Spanish and French scans name the month only as dates ("01/10/2026 a 31/10/2026"): date_words gives the question
  and each piece a word per month ("@m10"), so "octubre" finds them.

The search here is the keyword half alone (the harness and these tests have no embedding model).
"""
import os
import sys
import uuid

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services import date_words, ocr_words
from app.services.rag_service import rag_service

KIT = os.path.join(os.path.dirname(__file__), "fixtures", "everyday281")
QUESTIONS = {
    "de": "Wie viel mehr netto habe ich im November bekommen als im Oktober, und warum?",
    "es": "¿Cuánto más cobré neto en noviembre que en octubre, y por qué?",
    "fr": "Combien ai-je touché de plus en net en novembre qu'en octobre, et pourquoi ?",
}
FILES = ("01_employment_contract.txt", "02_payslip_2026-11.txt", "14_payslip_2026-10_scan.txt")


@pytest.fixture()
def collection():
    name = f"test_{uuid.uuid4().hex[:12]}"
    col = rag_service.chroma_client.get_or_create_collection(name)
    yield col
    rag_service.chroma_client.delete_collection(name)


def _add_kit(col, lang):
    ids, docs, metas = [], [], []
    for name in FILES:
        with open(os.path.join(KIT, lang, name), encoding="utf-8") as f:
            pieces = rag_service._chunk_text_recursive(f.read())
        for n, piece in enumerate(pieces, 1):
            ids.append(f"{name}_c{n}")
            docs.append(piece)
            metas.append({"source": f"/docs/{name}", "file_name": name, "chunk": n})
    col.add(ids=ids, documents=docs, metadatas=metas, embeddings=[[0.1] * 8 for _ in docs])


@pytest.mark.parametrize("lang", ["de", "es", "fr"])
def test_the_scan_is_found_for_its_month(collection, lang):
    _add_kit(collection, lang)
    res = rag_service._keyword_query(collection, QUESTIONS[lang], 6)
    files = [r["metadata"]["file_name"] for r in res[:3]]
    assert "14_payslip_2026-10_scan.txt" in files, files
    assert "02_payslip_2026-11.txt" in files, files


@pytest.mark.parametrize("lang", ["de", "es", "fr"])
def test_the_passage_keeps_the_scanned_text(collection, lang):
    _add_kit(collection, lang)
    res = rag_service._keyword_query(collection, QUESTIONS[lang], 20)
    with open(os.path.join(KIT, lang, "14_payslip_2026-10_scan.txt"), encoding="utf-8") as f:
        scan = f.read()
    for r in res:
        if r["metadata"]["file_name"] == "14_payslip_2026-10_scan.txt":
            assert r["content"] in scan  # as read, digits for letters included


@pytest.mark.parametrize("raw, read", [
    ("0ktober 2026", "Oktober 2026"),
    ("NETT0VERDIENST / AUSZAHLUNGSBETRAG", "NETTOVERDIENST / AUSZAHLUNGSBETRAG"),
    ("Geha1t", "Gehalt"),
    ("Ju1ia Neumann, Persona1-Nr.: 00417", "Julia Neumann, Personal-Nr.: 00417"),
    ("REClB0 lNDlVlDUAL DE SALARl0S (N0MlNA)", "RECIBO INDIVIDUAL DE SALARIOS (NOMINA)"),
    ("Peri0do de 1iquidaci0n", "Periodo de liquidacion"),
    ("BULLETlN DE PAlE, Sa1ariée", "BULLETIN DE PAIE, Salariée"),
])
def test_ocr_words_are_spelled_with_letters(raw, read):
    assert ocr_words.readable(raw) == read


@pytest.mark.parametrize("text", [
    "Lohnsteuer 323,O8 EUR", "Krankenversicherung 29O,70 EUR", "RE-718820", "DE89 3704 0044 0532 0130 00",
    "H20261", "ZK-4103", "01/10/2026", "1405/08/26", "Kundennummer BW-778120", "abc10", "Ex0", "McDonald", "Total",
    "IBAN: TR27 0001 2345 6789 0000 0000 01",
])
def test_numbers_codes_and_words_stay(text):
    assert ocr_words.readable(text) == text


@pytest.mark.parametrize("text, months", [
    ("Wie viel mehr netto im November als im Oktober?", ["@m11", "@m10"]),
    ("¿Cuánto más en noviembre que en octubre?", ["@m11", "@m10"]),
    ("Combien en novembre qu'en octobre ?", ["@m11", "@m10"]),
    ("Kas\u0131m ve ekim bordrosu", ["@m11", "@m10"]),
    ("10月和11月", ["@m10", "@m11"]),
    ("Periodo de liquidación: 01/10/2026 a 31/10/2026", ["@m10"]),
    ("Auszahlung: 30.10.2026", ["@m10"]),
    ("Statement 2026-10-31", ["@m10"]),
    ("\u06f1\u06f4\u06f0\u06f5/\u06f0\u06f7/\u06f3\u06f0", ["@j7"]),
    ("\u0645\u0647\u0631 \u06f1\u06f4\u06f0\u06f5", ["@j7"]),  # Mehr, not the Persian name of May inside it
    ("May I pay in March?", []),
])
def test_month_words(text, months):
    assert date_words.tokens(text) == months
