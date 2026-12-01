"""The notes written into a replaced letter for the model ("[replaced: no longer due]") never reach the user, however the
model repeats them; and letters that only look replaced are never called no longer due."""
import json
import uuid

import pytest

from app.api.chat import _mark_replaced, _sources_used, _ws_passage
from app.services import corrections
from app.services.answer_guard import AnswerStream
from app.services.answer_sanitizer import AnswerSanitizer
from app.services.corrections import VOID_AMOUNT, VOID_DATE, VoidNotes, strip_void
from app.services.rag_service import rag_service

MARK = " (REPLACED by 07-storno (1).pdf, no longer valid: nothing in it is to be paid or done)"
ANSWER = (f"Der Betrag war 238,70 Euro{VOID_AMOUNT}, die Frist 10.12.2026{VOID_DATE}. Das steht in 06-zahnarzt.pdf{MARK}. "
          "Siehe [07-storno.pdf] (Seite 1) und [1].\nEnde (wirklich)")
CLEAN = ("Der Betrag war 238,70 Euro, die Frist 10.12.2026. Das steht in 06-zahnarzt.pdf. "
         "Siehe [07-storno.pdf] (Seite 1) und [1].\nEnde (wirklich)")


def test_split_at_every_position():
    for i in range(len(ANSWER) + 1):
        n = VoidNotes()
        assert n.feed(ANSWER[:i]) + n.feed(ANSWER[i:]) + n.finish() == CLEAN, i


@pytest.mark.parametrize("size", [1, 2, 3, 5, 7, 11])
def test_in_small_chunks_through_the_whole_answer_stream(size):
    s = AnswerStream(AnswerSanitizer("", "German", ""))
    out = "".join(s.feed(ANSWER[i:i + size]) for i in range(0, len(ANSWER), size)) + s.finish()
    assert out == CLEAN and s.shown == CLEAN
    assert AnswerStream(AnswerSanitizer("", "German", "")).text(ANSWER) == CLEAN


def test_other_spellings_and_an_unfinished_note():
    assert strip_void("238,70 Euro [Replaced:  no longer\ndue].") == "238,70 Euro."
    n = VoidNotes()
    assert n.feed("238,70 Euro [replaced: no lon") + n.finish() == "238,70 Euro"
    # what is no note stays, also when the chunks cut it
    for text in ("a [replaced part] b", "see [1] and (replaced by hand) there", "x [", "y ("):
        for i in range(len(text) + 1):
            n = VoidNotes()
            assert n.feed(text[:i]) + n.feed(text[i:]) + n.finish() == text, (text, i)


def test_quotations_are_compared_without_the_notes():
    sources = json.dumps({"ws": [], "kb": [], "evidence": []})
    passage = f"berechnen wir einen Gesamtbetrag von 238,70 Euro{VOID_AMOUNT}. Bitte zahlen Sie bis zum 10.12.2026{VOID_DATE}."
    answer = 'Dort steht: "berechnen wir einen Gesamtbetrag von 238,70 Euro. Bitte zahlen Sie bis zum 10.12.2026."'
    assert not json.loads(_sources_used(sources, answer, [passage])).get("unverified_quotes")


@pytest.mark.parametrize("stream", [True, False])
def test_the_shown_and_the_saved_answer_have_no_notes(monkeypatch, stream):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    name = f"notes_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    user = models.User(username=name, hashed_password=get_password_hash("x" * 12))
    db.add(user)
    db.commit()
    ws = models.Workspace(name="t", user_id=user.id)
    db.add(ws)
    db.commit()
    ws_id = ws.id
    db.close()
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")

    def model(m, messages, stream=False, *a, **k):
        return iter([ANSWER[i:i + 3] for i in range(0, len(ANSWER), 3)]) if stream else {"message": {"content": ANSWER}}
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    r = client.post("/api/v1/chat/", headers=headers, json={"workspace_id": ws_id, "message": "Was steht in 06-zahnarzt?",
                                                            "stream": stream, "model": "m", "language": "de"})
    assert r.status_code == 200, r.text
    shown = r.text if stream else r.json()["response"]
    db = SessionLocal()
    saved = (db.query(models.Message).filter(models.Message.chat_id == int(r.headers["X-Chat-ID"]),
                                             models.Message.role == "assistant").one().content)
    db.close()
    for text in (shown, saved):
        assert text.strip() == CLEAN  # what is copied or exported is the shown or the saved answer


# ---- letters that look replaced but are not: (file, letter, the letter that seems to replace it) --------------------
P = "Praxis für Zahnheilkunde\nDr. Henrike Wollgast\nLindenallee 31, 49999 Birkenfelde\n"


def bill(nr, day="12.10.2026", amount="238,70", extra=""):
    return f"{P}Rechnungsdatum: {day}\nRechnungsnummer: {nr}\nGesamtbetrag {amount} Euro, zahlbar bis zum 10.12.2026.\n{extra}"


REAL = f"{P}Rechnungsdatum: 26.10.2026\nRechnungsnummer: ZW-2026-0659\nDiese Rechnungskorrektur ersetzt die Rechnung ZW-2026-0614 vom 12.10.2026. Der richtige Betrag ist 196,30 Euro."
E = "Elmgrove Smile Clinic\n7 Station Road, Westbridge\n"
NEGATIVE = {
    "partial-credit": (bill("ZW-2026-0600"), f"{P}Datum: 26.10.2026\nKorrektur: Teilgutschrift über 20,00 Euro zur Rechnung ZW-2026-0600 vom 12.10.2026. Der Rest ist wie angegeben zu zahlen."),
    "credit-bill-remains": (bill("ZW-2026-0601"), f"{P}Datum: 26.10.2026\nKorrektur der Anschrift zur Rechnung ZW-2026-0601 vom 12.10.2026. Der Rechnungsbetrag bleibt unverändert fällig."),
    "reminder-of-a-valid-bill": (f"{P}Datum: 20.11.2026\nZahlungserinnerung\nZur Rechnung ZW-2026-0659 vom 26.10.2026 fehlen noch 196,30 Euro.", REAL),
    "reminder-after-the-correction": (f"{P}Datum: 20.11.2026\nMahnung\nZur Rechnung ZW-2026-0614 ist noch eine Gebühr von 5,00 Euro offen.", REAL),
    "instalment-plan": (bill("ZW-2026-0620"), f"{P}Datum: 26.10.2026\nDieser Ratenplan ersetzt die Zahlungsfrist der Rechnung ZW-2026-0620 vom 12.10.2026: vier Raten von 59,68 Euro."),
    "second-bill": (bill("ZW-2026-0631", "19.10.2026", "41,00"), REAL),
    "second-bill-of-the-same-day": (bill("ZW-2026-0615", "12.10.2026", "41,00"), REAL),
    "another-year": ("Hausverwaltung Kurpfalz GmbH\nDatum: 20.10.2026\nAbrechnung für das Jahr 2025\nNachzahlung 318,40 Euro bis zum 10.12.2026.",
                     "Hausverwaltung Kurpfalz GmbH\nDatum: 05.11.2026\nDiese korrigierte Abrechnung für das Jahr 2024 ersetzt die Abrechnung vom 22.10.2025. Nachzahlung 268,40 Euro."),
    "another-sender": ("Autohaus Rupp\nHafenring 1, 28999 Seestadt\nDatum: 12.10.2026\nRechnung ZW-2026-0614\n99,00 Euro bis zum 10.12.2026.", REAL),
    "english-address-correction": (f"{E}Invoice date: 12 October 2026\nInvoice number: ES-2026-3471\nPlease pay £68.00 by 10 December 2026.",
                                   f"{E}Date: 26 October 2026\nCorrection of your address on invoice ES-2026-3471 of 12 October 2026. The amount remains due."),
    "english-partial-credit": (f"{E}Invoice date: 12 October 2026\nInvoice number: ES-2026-3472\nPlease pay £68.00 by 10 December 2026.",
                               f"{E}Date: 26 October 2026\nCorrection: we have partially credited invoice ES-2026-3472 of 12 October 2026 with £8.00."),
    "french-instalments": ("Facture Lumière SA\n3 rue des Lilas\nDate: 12/10/2026\nFacture n° FL-2610-3048\nMontant 88,00 EUR avant le 10/12/2026.",
                           "Facture Lumière SA\n3 rue des Lilas\nDate: 26/10/2026\nCet échéancier remplace la date de paiement de la facture n° FL-2610-3048 du 12/10/2026."),
}
POSITIVE = {
    "by-number": (bill("ZW-2026-0614"), REAL),
    "by-date": ("Hausverwaltung Kurpfalz GmbH\nDatum: 20.10.2026\nNachzahlung 318,40 Euro bis zum 10.12.2026.",
                "Hausverwaltung Kurpfalz GmbH\nDatum: 05.11.2026\nDiese korrigierte Abrechnung ersetzt die Abrechnung vom 20.10.2026 vollständig. Die Nachzahlung beträgt 268,40 Euro. Die übrigen Bedingungen Ihres Vertrags bleiben unverändert."),
    "english": (NEGATIVE["english-address-correction"][0], f"{E}Date: 26 October 2026\nThis corrected invoice replaces invoice ES-2026-3471 of 12 October 2026. Please pay £58.00."),
}


def _marked(old, new):
    user_id, ws_id = 900000 + uuid.uuid4().int % 99999, 8
    col = rag_service.get_or_create_collection(ws_id, user_id)
    try:
        pieces = old.split("\n")
        half = max(1, len(pieces) // 2)
        parts = ["\n".join(pieces[:half]), "\n".join(pieces[half:])]
        col.add(ids=["03-old.pdf_p0_c0", "03-old.pdf_p0_c1", "04-new.pdf_p0_c0"], documents=parts + [new],
                metadatas=[{"source": "/d/03-old.pdf", "file_name": "03-old.pdf", "page": 0, "chunk": 1},
                           {"source": "/d/03-old.pdf", "file_name": "03-old.pdf", "page": 0, "chunk": 2},
                           {"source": "/d/04-new.pdf", "file_name": "04-new.pdf", "page": 0, "chunk": 1}],
                embeddings=[[1.0, 0.0], [1.0, 0.1], [0.0, 1.0]])
        found = [{"id": f"03-old.pdf_p0_c{i}", "content": t, "metadata": {"source": "/d/03-old.pdf", "file_name": "03-old.pdf"}}
                 for i, t in enumerate(parts)]
        plain = _mark_replaced([dict(r) for r in found], ws_id, user_id, "Was muss ich zahlen?")
        named = _mark_replaced([dict(r) for r in found], ws_id, user_id, "Was muss ich laut 03-old zahlen?")
        return any(r.get("replaced_by") for r in plain), "\n".join(_ws_passage(r, {}) for r in named)
    finally:
        rag_service.chroma_client.delete_collection(f"user_{user_id}_workspace_{ws_id}")


@pytest.mark.parametrize("case", NEGATIVE)
def test_a_letter_that_is_not_replaced_is_never_called_no_longer_due(case):
    left_out, text = _marked(*NEGATIVE[case])
    assert not left_out and "no longer" not in text and "REPLACED" not in text


@pytest.mark.parametrize("case", POSITIVE)
def test_a_replaced_letter_still_is(case):
    left_out, text = _marked(*POSITIVE[case])
    assert left_out and "no longer due" in text and "REPLACED by 04-new.pdf" in text


STADT = "Stadtwerke Mittenau GmbH\nAm Werk 1, 41999 Mittenau\n"
STADT_BILL = STADT + "Datum: 04.11.2026\nRechnungsnummer: SM-2026-88120\nNachzahlung 140,20 Euro bis zum 30.11.2026."


@pytest.mark.parametrize("old, new", [
    (STADT_BILL, STADT + "Datum: 18.11.2026\nKorrektur: Wir schreiben Ihnen 15,00 Euro Bonus auf die Rechnung SM-2026-88120 gut."),
    (STADT_BILL, STADT + "Datum: 18.11.2026\nUnsere neue Bankverbindung ersetzt die bisherige. Bitte zahlen Sie die Rechnung SM-2026-88120."),
    ("Northwater Ltd\n1 Quay\nDate: 4 November 2026\nInvoice number: NW-2026-5521\nPlease pay £90.00 by 30 November 2026.",
     "Northwater Ltd\n1 Quay\nDate: 18 November 2026\nYour new direct debit replaces payment by card for invoice NW-2026-5521."),
    ("Eaux du Val SA\n2 rue Basse\nDate: 04/11/2026\nFacture n° EV-2611-7001\n60,00 EUR avant le 30/11/2026.",
     "Eaux du Val SA\n2 rue Basse\nDate: 18/11/2026\nAdresse corrigée sur la facture n° EV-2611-7001 du 04/11/2026."),
])
def test_something_else_is_corrected_next_to_a_bill(old, new):
    assert not corrections.replaces_letter(new, old)


def test_the_corrected_bills_of_the_scenario_kit_still_replace():
    from test_scenario_round_49 import PAIRS, kit
    for old, new in PAIRS:
        assert corrections.replaces_letter(kit(new), kit(old)), (old, new)


def test_the_notes_are_the_ones_taken_out():
    assert strip_void(VOID_AMOUNT) == strip_void(VOID_DATE) == ""
    assert corrections.mark_void("41,00 Euro") != "41,00 Euro"
