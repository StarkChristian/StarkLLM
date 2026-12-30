"""2.8.1: the account number and the amount of an answer, checked by rule (services/payment_check.py).

From a test run on scanned letters (qwen3:14b): a "BEZAHLT" stamp over the IBAN line gave DE89 ... 532013006 instead of
... 532013000 (one digit wrong, the check digits do not fit); a letter scanned 7 degrees slanted gave the IBAN cut short
(DE893704004405) and the amount 1.234,56 as "1,234.50". The answer is not checked by the model but after it: an IBAN that
is no valid IBAN, a valid one that is not in the text read, and an amount the text read does not hold get a note after
the answer, in its language: it could not be read reliably, check it on the paper letter before paying.

Negative controls (false alarms): the right IBAN in any spacing, an IBAN followed by its BIC, invoice numbers and VAT
numbers that look like an IBAN, amounts in every way of writing them, sums, rounding, shares and VAT worked out of the
letter's amounts, rial and toman, the question's own figures, a text read without any amounts. Everything is invented;
no network and no real model."""
import uuid

import pytest

import app.main  # noqa: F401  (creates the tables)
from app.services import payment_check as pc
from app.services import replaced_notice

IBAN = "DE89 3704 0044 0532 0130 00"
LETTER = ("Stadtwerke Musterstadt GmbH\nRechnung Nr. FF2026000000931 vom 12.11.2026\n"
          "Bitte überweisen Sie den Betrag von 1.234,56 EUR bis zum 15.12.2026.\n"
          f"IBAN: {IBAN}   BIC: COBADEFFXXX\nUSt-IdNr.: DE123456789\n")


def kinds(answer, read=LETTER):
    return pc.problems(answer, read)


# ---- the account number --------------------------------------------------------------------------------------------

def test_a_wrong_last_digit_is_no_valid_iban():
    assert kinds("Überweisen Sie 1.234,56 € an DE89 3704 0044 0532 0130 06.") == ["iban_invalid"]
    assert kinds("Pay to DE89370400440532013006.") == ["iban_invalid"]


def test_an_iban_cut_short_is_no_valid_iban():
    assert kinds("The IBAN is DE893704004405.") == ["iban_invalid"]
    assert kinds("The IBAN is DE89 3704 0044 05, the amount 1.234,56 EUR.") == ["iban_invalid"]


@pytest.mark.parametrize("written", [IBAN, IBAN.replace(" ", ""), "DE89 3704 0044 0532 0130 00 (BIC COBADEFFXXX)",
                                     "DE89\u00a03704\u00a00044\u00a00532\u00a00130\u00a000"])
def test_the_right_iban_gets_no_note(written):
    assert kinds(f"Please transfer 1,234.56 EUR to {written} by 15 December 2026.") == []


def test_a_valid_iban_that_is_not_in_the_document():
    assert kinds("Pay to GB82 WEST 1234 5698 7654 32.") == ["iban_not_found"]


def test_an_iban_of_the_question_or_an_earlier_answer_is_known():
    read = LETTER + "\nuser: Is GB82 WEST 1234 5698 7654 32 my landlord's account?"
    assert kinds("Yes, GB82 WEST 1234 5698 7654 32 is in your question, not in the letter.", read) == []


@pytest.mark.parametrize("answer", [
    "There is no account number in the letter.",
    "Rechnung FF2026000000931 vom 12.11.2026.",            # an invoice number of a country without IBAN
    "Die USt-IdNr. ist DE123456789.",                      # a VAT number: too few groups for an IBAN
    "Die Kundennummer ist DE12 AB.",
    "",
])
def test_no_iban_in_the_answer_no_note(answer):
    assert kinds(answer) == []


# ---- amounts -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("amount", ["1.234,56 €", "1.234,56 EUR", "€1,234.56", "EUR 1,234.56", "1234.56 EUR",
                                    "1234,56 Euro", "1 234,56 €", "1'234.56 EUR", "€ 1.234,56"])
def test_the_amount_in_every_way_of_writing_it(amount):
    assert kinds(f"Sie müssen {amount} zahlen.") == []


def test_an_amount_read_wrong_from_a_slanted_scan():
    assert kinds("You have to pay 1,234.50 EUR to DE89 3704 0044 0532 0130 00.") == ["amount_not_found"]
    assert kinds("Zu zahlen: 1.243,56 €.") == ["amount_not_found"]


def test_the_slanted_scan_answer_gets_both():
    assert kinds("Pay 1,234.50 EUR to DE893704004405.") == ["iban_invalid", "amount_not_found"]


BILL = ("Rechnung\nPosition 1: Grundgebühr 120,00 EUR\nPosition 2: Arbeitspreis 80,50 EUR\nNetto 200,50 EUR\n"
        "zzgl. 19 % MwSt. 38,10 EUR\nGesamt 238,60 EUR\nMonatlicher Abschlag 45,00 EUR\n")


@pytest.mark.parametrize("answer", [
    "The total is 238.60 EUR.",
    "Both items together are 200.50 €.",                 # in the letter
    "Without the base fee it is 118,60 €.",              # a difference of two
    "The two positions add up to 200,50 EUR.",
    "About 239 euros.",                                  # rounded
    "The VAT is 38,10 € (19 % of 200,50 €).",
    "That makes 540,00 EUR a year.",                      # 12 monthly payments
    "Half of the base fee is 60,00 €.",
    "You owe 0,00 € after paying.",
    "The fee rose by 19 % to 142,80 EUR.",                # 120 + 19 %
    "Rufen Sie 0800 123456 an; der Betrag ist 238,60 EUR.",
])
def test_figures_worked_out_of_the_letter_get_no_note(answer):
    assert pc.problems(answer, BILL) == []


def test_no_amounts_in_the_text_read_nothing_to_compare_with():
    assert pc.problems("A passport costs about 70 EUR.", "The appointment is on 3 March at the town hall.") == []


def test_numbers_without_a_currency_are_not_amounts():
    assert pc.problems("Your customer number is 4711 and the meter reads 12345.", BILL) == []


def test_an_amount_that_is_not_in_the_letter():
    assert pc.problems("You have to pay 312,40 EUR.", BILL) == ["amount_not_found"]


# Persian: digits, marks and currency words as people write them
FA_LETTER = "\u0627\u062c\u0627\u0631\u0647 \u0645\u0627\u0647\u0627\u0646\u0647 \u06f1\u06f2\u066c\u06f5\u06f0\u06f0\u066c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646 \u0627\u0633\u062a. \u0634\u0645\u0627\u0631\u0647 \u062d\u0633\u0627\u0628: DE89 3704 0044 0532 0130 00"


def test_persian_amounts_in_rial_and_toman():
    assert pc.problems("\u0627\u062c\u0627\u0631\u0647 \u0645\u0627\u0647\u0627\u0646\u0647 \u0634\u0645\u0627 \u06f1\u06f2\u066c\u06f5\u06f0\u06f0\u066c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646 \u0627\u0633\u062a.", FA_LETTER) == []
    assert pc.problems("\u0627\u062c\u0627\u0631\u0647 \u0645\u0627\u0647\u0627\u0646\u0647 \u0634\u0645\u0627 \u06f1\u06f2\u06f5\u066c\u06f0\u06f0\u06f0\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644 \u0627\u0633\u062a.", FA_LETTER) == []   # ten rial are a toman
    assert pc.problems("\u0627\u062c\u0627\u0631\u0647 \u0645\u0627\u0647\u0627\u0646\u0647 \u0634\u0645\u0627 \u06f1\u06f2\u066c\u06f5\u06f0\u06f0 \u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0627\u0646 \u0627\u0633\u062a.", FA_LETTER) == []
    assert pc.problems("\u0627\u062c\u0627\u0631\u0647 \u0645\u0627\u0647\u0627\u0646\u0647 \u0634\u0645\u0627 \u06f1\u06f2\u066c\u06f8\u06f0\u06f0\u066c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646 \u0627\u0633\u062a.", FA_LETTER) == ["amount_not_found"]


def test_persian_iban():
    assert pc.problems("\u0628\u0647 \u0634\u0628\u0627\u06cc DE89 3704 0044 0532 0130 00 \u0648\u0627\u0631\u06cc\u0632 \u06a9\u0646\u06cc\u062f.", FA_LETTER) == []
    assert pc.problems("\u0628\u0647 \u0634\u0628\u0627\u06cc DE89 3704 0044 0532 0130 07 \u0648\u0627\u0631\u06cc\u0632 \u06a9\u0646\u06cc\u062f.", FA_LETTER) == ["iban_invalid"]
    assert pc.problems("\u0628\u0647 \u0634\u0628\u0627\u06cc DE89 3704 0044 0532 \u0648\u0627\u0631\u06cc\u0632 \u06a9\u0646\u06cc\u062f.", FA_LETTER) == ["iban_invalid"]


def test_the_check_never_raises():
    assert pc.problems(None, None) == []
    assert pc.check("x" * 100000 + " 1,00 €", "", "de") == ""


# ---- the note ------------------------------------------------------------------------------------------------------

def test_the_note_exists_in_the_ten_languages_and_is_taken_out_of_earlier_answers():
    from app.services import scam_alert
    assert set(pc.TEXTS) == set(scam_alert.TEXTS)
    for code in pc.TEXTS:
        for found in (["iban_invalid"], ["iban_not_found"], ["amount_not_found"], list(pc.KINDS)):
            note = pc.line(code, found)
            assert note.startswith("\n\n**") and len(note) > 40
            assert pc.strip("The answer." + note) == "The answer."
            assert replaced_notice.strip("The answer." + note) == "The answer."
    assert pc.line("de", []) == "" and pc.line("xx", ["iban_invalid"]) == pc.line("en", ["iban_invalid"])
    # the model's own words are left as they are
    assert pc.strip("Check before paying: the due date.") == "Check before paying: the due date."


@pytest.mark.parametrize("code,words", [
    ("en", ["could not be read reliably", "paper letter", "before you pay", "not a valid IBAN"]),
    ("de", ["nicht sicher gelesen", "Papierbrief", "bevor Sie zahlen", "keine gültige IBAN"]),
    ("pt", ["não pôde ser lido com segurança", "carta em papel", "antes de pagar", "não é um IBAN válido"]),
    ("ru", ["не удалось надежно прочитать", "бумажным письмом", "Перед оплатой", "недействительный IBAN"]),
    ("uk", ["не вдалося надійно прочитати", "паперовим листом", "Перед оплатою", "недійсний IBAN"]),
    ("hi", ["ठीक से पढ़ा नहीं जा सका", "काग़ज़ वाले पत्र", "भुगतान से पहले", "मान्य IBAN नहीं"]),
    ("id", ["tidak terbaca dengan pasti", "surat kertasnya", "sebelum membayar", "bukan IBAN yang valid"]),
    ("fa", ["\u062e\u0648\u0627\u0646\u062f\u0647 \u0646\u0634\u062f", "\u0646\u0627\u0645\u0647 \u06a9\u0627\u063a\u0630\u06cc", "\u067e\u06cc\u0634 \u0627\u0632 \u067e\u0631\u062f\u0627\u062e\u062a", "IBAN"]),
])
def test_the_note_says_unreliable_and_check_on_paper(code, words):
    note = pc.line(code, ["iban_invalid"])
    assert all(w in note for w in words)
    assert "so nicht im Dokument" in pc.line("de", ["iban_not_found"])
    assert "not found like this in the document" in pc.line("en", ["amount_not_found"])


# ---- through the chat ----------------------------------------------------------------------------------------------

@pytest.fixture
def chat_env(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    name = f"pay_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Letters", user_id=u.id)
        db.add(ws)
        db.commit()
        user_id, ws_id = u.id, ws.id
        db.add(models.Document(workspace_id=ws_id, filename="rechnung.pdf", filepath=str(tmp_path / "rechnung.pdf"),
                               file_type="pdf", status=models.DocStatus.INDEXED))
        db.commit()
    finally:
        db.close()
    state = {"found": [], "reply": "OK."}
    prompts = []
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(chat_module, "_with_neighbours", lambda results, *a, **k: results)
    monkeypatch.setattr(chat_module, "_mark_replaced", lambda results, *a, **k: results)
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([dict(r) for r in state["found"]], []))
    monkeypatch.setattr(rag_service, "bridge_query", lambda *a, **k: None, raising=False)

    def model(model_name, messages, *a, stream=False, **k):
        prompts.append(messages)
        text = state["reply"]
        if stream:
            return iter([text[i:i + 7] for i in range(0, len(text), 7)])
        return {"message": {"content": text}}
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    col = rag_service.get_or_create_collection(ws_id, user_id)
    col.add(ids=["rechnung.pdf"], documents=[LETTER], embeddings=[[1.0, 0.0]],
            metadatas=[{"source": "/uploads/rechnung.pdf", "file_name": "rechnung.pdf"}])
    state["found"] = [{"id": "rechnung", "content": LETTER, "_vector_sim": 0.62,
                       "metadata": {"source": "/uploads/rechnung.pdf", "file_name": "rechnung.pdf"}}]

    def ask(message, stream=False, language="de", chat_id=None):
        r = client.post("/api/v1/chat/", headers=headers, json={
            "workspace_id": ws_id, "chat_id": chat_id, "message": message, "stream": stream, "model": "m",
            "language": language, "temperature": 0, "today": "2026-12-07"})
        assert r.status_code == 200, r.text
        shown = r.text if stream else r.json()["response"]
        return shown, int(r.headers["X-Chat-ID"]) if r.headers.get("X-Chat-ID") else r.json().get("chat_id")
    yield state, prompts, ask
    rag_service.chroma_client.delete_collection(f"user_{user_id}_workspace_{ws_id}")


@pytest.mark.parametrize("stream", [False, True])
def test_the_stamped_iban_through_the_chat_gets_the_note_after_the_answer(chat_env, stream):
    state, prompts, ask = chat_env
    state["reply"] = "Bitte überweisen Sie 1.234,56 EUR an DE89 3704 0044 0532 0130 06."
    shown, chat_id = ask("An welche IBAN muss ich die Rechnung zahlen?", stream=stream)
    assert shown.startswith(state["reply"])
    assert shown.endswith(pc.line("de", ["iban_invalid"]))
    # the next question: the model reads the earlier answer without the note
    state["reply"] = "Der Betrag ist 1.234,56 EUR."
    shown, _ = ask("Und wie viel?", chat_id=chat_id, stream=stream)
    assert shown.strip() == state["reply"]
    earlier = [m["content"] for m in prompts[-1] if m["role"] == "assistant"]
    assert earlier and not any("Vor dem Zahlen" in c for c in earlier)


@pytest.mark.parametrize("stream", [False, True])
def test_the_right_answer_through_the_chat_gets_no_note(chat_env, stream):
    state, prompts, ask = chat_env
    state["reply"] = "Please transfer 1,234.56 EUR to DE89 3704 0044 0532 0130 00 by 15 December 2026."
    shown, _ = ask("Which IBAN and how much?", stream=stream, language="en")
    assert shown.strip() == state["reply"]


@pytest.mark.parametrize("stream", [False, True])
def test_a_persian_answer_through_the_chat(chat_env, stream):
    state, prompts, ask = chat_env
    state["reply"] = "\u0645\u0628\u0644\u063a \u06f1\u066c\u06f2\u06f3\u06f4\u066b\u06f5\u06f0 \u06cc\u0648\u0631\u0648 \u0631\u0627 \u0628\u0647 DE89 3704 0044 05 \u0648\u0627\u0631\u06cc\u0632 \u06a9\u0646\u06cc\u062f."
    shown, _ = ask("\u0645\u0628\u0644\u063a \u0648 \u0634\u0645\u0627\u0631\u0647 \u062d\u0633\u0627\u0628 \u0627\u06cc\u0646 \u0642\u0628\u0636 \u0686\u06cc\u0633\u062a\u061f", stream=stream, language="fa")
    # the doubtful amount is named as the answer writes it (#588)
    assert shown.endswith(pc.line("fa", ["iban_invalid", "amount_not_found"],
                                  ["\u06f1\u066c\u06f2\u06f3\u06f4\u066b\u06f5\u06f0 \u06cc\u0648\u0631\u0648"]))


# ---- 2.8.1 second layer: an account number the reader of a scan got wrong, recorded at import ----------------------
# Two models given the same OCR text gave the same wrong IBAN (Topol): the digit was lost by the reader, not the model.
from app.services import document_checks as dc  # noqa: E402

SCAN_STAMPED = "Stadtwerke Musterstadt\nBetrag: 1.234,56 EUR\nIBAN: DE89 3704 0044 0532 0130 06\n"
SCAN_SLANTED = "Stadtwerke Musterstadt\nBetrag: 1.234,5b EUR\nIBAN: DE89 3704 0044 05\n"


@pytest.mark.parametrize("text,bad", [
    (SCAN_STAMPED, ["DE89370400440532013006"]),
    (SCAN_SLANTED, ["DE89370400440532013006"[:14]]),
    ("IBAN DE893704004405 BIC COBADEFFXXX", ["DE893704004405"]),
    ("IBAN DE89 37O4 0044 0532 0130 00", ["DE8937O400440532013000"]),  # O for 0
    (LETTER, []),                                                       # right IBAN, VAT number, invoice number
    ("IBAN: DE89 3704 0044\n0532 0130 00\nDatum 12.11.2026", []),        # over a line break
    ("Seite 1", []),
    ("", []),
])
def test_unreadable_ibans_of_a_scan(text, bad):
    assert dc.unreadable_ibans(text) == bad


def test_the_finding_and_its_note():
    found = dc.findings([{"file": "scan.png", "text": SCAN_SLANTED, "unreadable": ["DE893704004405"]},
                         {"file": "scan.png", "text": "page 2", "unreadable": ["DE893704004405"]}])
    assert found == [{"kind": "unreadable_account", "file": "scan.png", "ibans": ["DE89 3704 0044 05"]}]
    assert "could not be read reliably" in dc.note(found[0]) and "paper letter" in dc.note(found[0])
    assert dc.findings([{"file": "a.pdf", "text": LETTER}]) == []


class _Page:
    def __init__(self, text, method="ocr"):
        self.text, self.method, self.page, self.confidence, self.script = text, method, 0, 88.0, None


@pytest.mark.parametrize("method", ["ocr", "vision"])
def test_recorded_at_import_with_the_passages_of_a_scan(monkeypatch, method):
    from app.services.rag_service import rag_service
    monkeypatch.setattr(rag_service, "_semantic_chunk_text", lambda text: [text])
    chunks, metas, ids = [], [], []
    rag_service._add_picture_text(chunks, metas, ids, _Page(SCAN_STAMPED, method), "/uploads/scan.png", "s", "Image")
    assert metas and all(m["unreadable_accounts"] == "DE89370400440532013006" for m in metas)
    chunks, metas, ids = [], [], []
    rag_service._add_picture_text(chunks, metas, ids, _Page(LETTER, method), "/uploads/ok.png", "o", "Image")
    assert metas and not any("unreadable_accounts" in m for m in metas)


def test_a_failing_check_never_stops_the_import(monkeypatch):
    from app.services.rag_service import rag_service
    monkeypatch.setattr(rag_service, "_semantic_chunk_text", lambda text: [text])
    monkeypatch.setattr(dc, "unreadable_ibans", lambda text: 1 / 0)
    chunks, metas, ids = [], [], []
    assert rag_service._add_picture_text(chunks, metas, ids, _Page(SCAN_STAMPED), "/uploads/scan.png", "s", "Image") == 1


def test_the_note_fires_for_a_recorded_unreadable_iban_without_one_in_the_answer():
    assert pc.problems("Der Betrag ist 1.234,56 EUR.", SCAN_STAMPED.replace("06", "00"), unreadable=True) == ["iban_unreadable"]
    # the answer gives the bad IBAN itself: one sentence about it, not two
    assert pc.problems("IBAN DE89 3704 0044 05", SCAN_SLANTED, unreadable=True) == ["iban_invalid"]
    assert pc.problems("Der Betrag ist 1.234,56 EUR.", LETTER, unreadable=False) == []
    assert "aus dem Scan nicht sicher gelesen" in pc.line("de", ["iban_unreadable"])


@pytest.mark.parametrize("stream", [False, True])
def test_a_scan_with_an_unreadable_iban_through_the_chat(chat_env, stream):
    state, prompts, ask = chat_env
    state["found"] = [{"id": "scan_ocr_0", "content": SCAN_SLANTED.replace("5b", "56"), "_vector_sim": 0.62,
                       "metadata": {"source": "/uploads/rechnung.pdf", "file_name": "rechnung.pdf", "type": "ocr",
                                    "unreadable_accounts": "DE893704004405"}}]
    state["reply"] = "Der Betrag ist 1.234,56 EUR."
    shown, _ = ask("Wie viel muss ich für die Rechnung zahlen?", stream=stream)
    assert shown.startswith(state["reply"])
    assert shown.endswith(pc.line("de", ["iban_unreadable"]))


def test_indian_amounts_are_read():
    assert list(pc._money("कुल राशि ₹1,25,000.50 है")) == list(pc._money("Total: INR 125,000.50")) == [(12500050, True, True)]
    assert list(pc._money("Rs. 1,500")) == list(pc._money("1,500 रुपये")) == [(150000, True, False)]
    assert 20000000 in [cents for cents, _, _ in pc._money("2 लाख रुपये")]
    assert pc.strip("जवाब।" + pc.line("hi", ["iban_invalid"])) == "जवाब।"
