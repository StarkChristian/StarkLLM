"""A replaced letter is judged as a whole (services/corrections.py, chat._mark_replaced): left out completely, or, when
the question names it, given completely and marked as no longer valid."""
import uuid

import pytest

from app.api.chat import _mark_replaced, _ws_passage
from app.services.corrections import lists_several
from app.services.rag_service import rag_service

HEAD = "Praxis für Zahnheilkunde\nDr. Henrike Wollgast\nLindenallee 31, 49999 Birkenfelde\n"
OLD = [HEAD + "Anschrift der Abrechnungsstelle: Postfach 2210.",
       "Rechnungsdatum: 12.10.2026\nRechnungsnummer: ZW-2026-0614\nGesamtbetrag 238,70 Euro, zahlbar bis zum 11.11.2026.",
       "Bankverbindung: Ärztebank Seestadt. Kontoinhaber ist die Praxis."]
NEW = [HEAD + "Rechnungsdatum: 26.10.2026\nRechnungsnummer: ZW-2026-0659\n"
       "Diese Rechnungskorrektur ersetzt die Rechnung ZW-2026-0614 vom 12.10.2026. Der richtige Betrag ist 196,30 Euro."]
STATEMENT = [HEAD + "Datum: 20.10.2026\nOffene Posten",
             "Rechnung ZW-2026-0614 238,70 Euro\nRechnung ZW-2026-0588 41,00 Euro"]
AFTER = [HEAD + "Datum: 05.11.2026\nAntwort auf Ihre Frage", "Zur Rechnung ZW-2026-0614 haben wir Ihnen geschrieben."]


@pytest.fixture
def index():
    user_id, ws_id = 900000 + uuid.uuid4().int % 99999, 6
    col = rag_service.get_or_create_collection(ws_id, user_id)

    def add(**letters):
        for name, pages in letters.items():
            name = name.replace("_", "-") + ".pdf"
            col.add(ids=[f"{name}_p0_c{i}" for i in range(len(pages))], documents=pages,
                    metadatas=[{"source": f"/data/{name}", "file_name": name, "page": 0, "chunk": i + 1} for i in range(len(pages))],
                    embeddings=[[1.0, float(i)] for i in range(len(pages))])

    def mark(*found, message=""):
        got = col.get(ids=list(found), include=["documents", "metadatas"])
        by_id = {i: {"id": i, "content": t, "metadata": m} for i, t, m in zip(got["ids"], got["documents"], got["metadatas"])}
        return _mark_replaced([by_id[i] for i in found], ws_id, user_id, message)
    yield add, mark
    rag_service.chroma_client.delete_collection(f"user_{user_id}_workspace_{ws_id}")


def test_every_passage_of_a_replaced_letter_is_left_out_not_only_the_one_with_the_number(index):
    add, mark = index
    add(n06_zahnarzt=OLD, n07_storno=NEW)
    out = mark("n06-zahnarzt.pdf_p0_c0", "n06-zahnarzt.pdf_p0_c2")  # address and bank account only
    assert [(r["id"], r.get("replaced_by")) for r in out] == [
        (out[0]["id"], None),
        ("n06-zahnarzt.pdf_p0_c0", "n07-storno.pdf"), ("n06-zahnarzt.pdf_p0_c2", "n07-storno.pdf")]
    assert out[0]["metadata"]["file_name"] == "n07-storno.pdf"


def test_a_replaced_letter_the_question_names_stays_complete_and_marked(index):
    add, mark = index
    add(n06_zahnarzt=OLD, n07_storno=NEW)
    out = mark("n06-zahnarzt.pdf_p0_c0", "n06-zahnarzt.pdf_p0_c1", message="Was steht in n06-zahnarzt: Betrag und Datum?")
    assert not any(r.get("replaced_by") for r in out)
    old = [r for r in out if r["metadata"]["file_name"] == "n06-zahnarzt.pdf"]
    assert [r["content"] for r in old] == OLD and all(r["replaced_named"] == "n07-storno.pdf" for r in old)
    text = "\n".join(_ws_passage(r, {}) for r in out)
    assert "238,70" in text and "196,30" in text and text.count("REPLACED by n07-storno.pdf, no longer valid") == 3


def test_amounts_and_deadlines_of_the_named_replaced_letter_carry_a_note():
    from app.services.corrections import mark_void, strip_void, void_facts
    whole = "\n".join(OLD)
    marked = mark_void(OLD[1], whole)
    assert "238,70 Euro [replaced: no longer due]" in marked and "11.11.2026 [replaced: no longer applies]" in marked
    assert "Rechnungsdatum: 12.10.2026\n" in marked  # the day it was written stays as it is
    assert strip_void(marked) == OLD[1]
    assert void_facts(whole) == (["238,70 Euro"], ["11.11.2026"])
    english = "Invoice date: 12 October 2026\nPlease pay £41.75 by 20 November 2026."
    assert mark_void(english).endswith("£41.75 [replaced: no longer due] by 20 November 2026 [replaced: no longer applies].")


def test_a_statement_of_several_bills_and_a_later_letter_are_kept(index):
    add, mark = index
    add(n05_auszug=STATEMENT, n06_zahnarzt=OLD, n07_storno=NEW, n08_antwort=AFTER)
    out = mark("n05-auszug.pdf_p0_c0", "n08-antwort.pdf_p0_c0", "n08-antwort.pdf_p0_c1")
    flagged = {r["id"] for r in out if r.get("replaced_by")}
    assert "n05-auszug.pdf_p0_c0" not in flagged and not any(i.startswith("n08") and i.endswith("c0") for i in flagged)
    assert lists_several("\n".join(STATEMENT), NEW[0]) and not lists_several("\n".join(OLD), NEW[0])


def test_the_correction_itself_is_never_left_out(index):
    add, mark = index
    add(n06_zahnarzt=OLD, n07_storno=NEW)
    out = mark("n07-storno.pdf_p0_c0", "n06-zahnarzt.pdf_p0_c1", message="Was steht in n07-storno?")
    assert out[0].get("replaced_by") is None and out[1]["replaced_by"] == "n07-storno.pdf"


def test_a_question_in_another_script_gets_the_note_without_the_old_amounts(index):
    add, mark = index
    add(n06_zahnarzt=OLD, n07_storno=NEW)
    out = mark("n06-zahnarzt.pdf_p0_c0", "n06-zahnarzt.pdf_p0_c1",
               message="\u062f\u0631 n06-zahnarzt \u0686\u0647 \u0622\u0645\u062f\u0647\u061f")
    old = [r for r in out if r["metadata"]["file_name"] == "n06-zahnarzt.pdf"]
    assert old and all(r["replaced_by"] == "n07-storno.pdf" and r["asked_for"] and not r.get("replaced_named") for r in old)
    assert any(r["metadata"]["file_name"] == "n07-storno.pdf" and not r.get("replaced_by") for r in out)
