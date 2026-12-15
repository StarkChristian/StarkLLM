"""§49 of the realistic test round (2.6.1, 28 Nov 2026): "What do I have to pay in December, and by when?" was the
weakest answer in all six languages, and the deadlines tab had related errors. The letters are the scenario kit's
(fixtures/scenario_kit_261, all names and firms invented); the expected payments are the kit's expected.json answers.

1. Every bill due in December is found with its own amount and its own payment date (also when the date stands on its
   own line under its label), an appeal or objection date never carries an amount, and the chat's overview lists every
   payment of the asked period and tells the model to name all of them.
2. The deadlines tab follows the open workspace and lists only real deadlines: no invoice, treatment, offence or
   resolution date becomes "overdue", and how long a price runs ("fixe jusqu'au 31/12/2027") is no deadline.
3. A follow-up question keeps the documents of the answer before it (de-04 lost its sources and invented 142,10 €).
"""
import json
import os
import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.api import chat as chat_api
from app.api import dashboard
from app.api.dashboard import dates_of_letters
from app.db import models
from app.db.session import SessionLocal
from app.main import app
from app.services.dates_service import find_dates
from app.services.deadlines_service import build_deadlines, in_workspace
from app.services.facts_service import document_facts
from app.services.follow_up import is_follow_up, previous_turn, search_text
from app.services.payments_overview import (
    asked_period, due_in_period, is_payment_question, letter_rows, named_letters, overview_block,
)
from app.services.rag_service import rag_service

KIT = os.path.join(os.path.dirname(__file__), "fixtures", "scenario_kit_261")
TODAY = date(2026, 11, 28)  # the day of the test round
LANGS = ("en", "de", "es", "fr", "it", "tr")

# question 01 of every persona, as the test round asked it (the app shows ' as ’)
QUESTION = {
    "en": "What do I have to pay in December, and by when?",
    "de": "Was muss ich im Dezember bezahlen, und bis wann?",
    "es": "¿Qué tengo que pagar en diciembre y hasta cuándo?",
    "fr": "Qu’est-ce que nous devons payer en décembre, et avant quelle date ?",
    "it": "Cosa devo pagare a dicembre, e entro quando?",
    "tr": "Aralık ayında neyi, ne zamana kadar ödemem gerekiyor?",
}

# expected.json of the kit, question 01: (file, amount, due date) of every bill due in December 2026
DECEMBER = {
    "en": [("08-workhub-payment-reminder", "195.00", "2026-12-07"), ("01-brightwater-energy-bill", "370.69", "2026-12-11"),
           ("03-skyline-mobile-corrected-bill", "26.20", "2026-12-15"), ("07-smilewell-dental-invoice", "306.00", "2026-12-24")],
    "de": [("02-nordnetz-rechnung-november", "49,18", "2026-12-07"), ("08-musikschule-mahnung", "141,00", "2026-12-09"),
           ("01-stadtwerke-jahresabrechnung-strom", "288,27", "2026-12-15"),
           ("04-finanzamt-steuerbescheid-2025", "938,00", "2026-12-16"),
           ("07-zahnarzt-rechnung-korrigiert", "217,88", "2026-12-23")],
    "es": [("07-lingua-viva-recordatorio-pago", "91,00", "2026-12-04"), ("02-ondaverde-factura-movil-fibra", "47,86", "2026-12-10"),
           ("01-luminia-factura-electricidad", "85,37", "2026-12-15"), ("04-consejeria-reintegro-beca", "1.388,42", "2026-12-21"),
           ("06-clinica-sonrisa-clara-factura", "135,00", "2026-12-23")],
    "fr": [("08-eaux-villexemple-relance", "91,40", "2026-12-10"), ("01-lumivolt-facture-electricite", "332,92", "2026-12-15"),
           ("07-cabinet-dentaire-note-honoraires", "573,38", "2026-12-17"), ("03-fibreo-facture-rectificative", "42,39", "2026-12-18")],
    "it": [("08-carta-e-penna-sollecito", "1.303,89", "2026-12-10"), ("02-lucerna-bolletta-rettificativa", "344,15", "2026-12-15"),
           ("03-velanet-bolletta-fibra", "129,50", "2026-12-16"), ("05-comune-esempiopoli-avviso-tari-2026", "183,75", "2026-12-16"),
           ("07-studio-dentistico-ferri-fattura", "312,00", "2026-12-19"),
           ("04-torrealta-rinnovo-polizza-negozio", "713,94", "2026-12-31")],
    "tr": [("01-ornek-elektrik-faturasi", "641,05", "2026-12-04"), ("02-marti-iletisim-fatura", "571,56", "2026-12-08"),
           ("04-trafik-idari-para-cezasi", "1.626,00", "2026-12-08"), ("07-formafit-odeme-hatirlatmasi", "1.525,00", "2026-12-10"),
           ("06-gulumse-dis-poliklinigi-fatura", "9.130,00", "2026-12-11")],
}
# The originals of a correction (de/06, it/01, en/02, fr/02) are marked replaced by services/corrections.py (#198) and
# are part of every persona here.
REPLACED_ELSEWHERE = set()

# appeal and objection dates of the kit: (letter, date); none of them is the day an amount is due
OBJECTIONS = [
    ("en/05-national-tax-office-statement.txt", "2026-12-20"),   # "you can appeal … that is by 20 December 2026"
    ("de/04-finanzamt-steuerbescheid-2025.txt", "2026-12-16"),   # "Die Einspruchsfrist endet somit am 16.12.2026"
    ("es/04-consejeria-reintegro-beca.txt", "2026-12-17"),       # "recurso de alzada … hasta el 17 de diciembre"
    ("fr/05-avis-impot-revenus-2025.txt", "2028-12-31"),         # "réclamation … jusqu'au 31 décembre 2028"
    ("it/05-comune-esempiopoli-avviso-tari-2026.txt", "2027-01-19"),  # "Ricorso: … entro il 19/01/2027"
    ("tr/04-trafik-idari-para-cezasi.txt", "2026-12-08"),        # "itiraz … en geç 8 Aralık 2026"
]


def kit(name: str) -> str:
    return open(os.path.join(KIT, name), encoding="utf-8").read()


def persona(lang: str, skip=REPLACED_ELSEWHERE):
    """(items, pages) of a persona's letters as documents_with_pages gives them, file names as uploaded (.pdf)."""
    names = [n for n in sorted(os.listdir(os.path.join(KIT, lang))) if f"{lang}/{n}" not in skip]
    items = [{"scope": "ws", "id": i + 1, "workspace_id": 1, "workspace": "Post", "filename": n.replace(".txt", ".pdf"),
              "file_type": "pdf", "added": f"2026-11-28T10:00:{i:02d}"} for i, n in enumerate(names)]
    return items, [{1: kit(f"{lang}/{n}")} for n in names]


def rows_of(lang: str, skip=REPLACED_ELSEWHERE):
    items, pages = persona(lang, skip)
    dates = dates_of_letters(items, pages, {}, TODAY)
    return items, dates, letter_rows(items, dates)


def facts(name: str):
    return document_facts({1: kit(name)}, name)


# ---------------------------------------------------------------- 1. every December bill, its amount and its date

@pytest.mark.parametrize("lang", LANGS)
def test_every_december_bill_is_found_with_its_own_amount_and_date(lang):
    _, _, rows = rows_of(lang)
    due = due_in_period(rows, date(2026, 12, 1), date(2026, 12, 31))
    got = [(x["row"]["filename"].replace(".pdf", ""), (x["date"].get("amount") or "").split(" ")[0], x["date"]["date"])
           for x in due]
    assert got == DECEMBER[lang]


@pytest.mark.parametrize("name, day", OBJECTIONS)
def test_an_appeal_or_objection_date_is_no_payment_and_has_no_amount(name, day):
    dates = [d for d in facts(name)["dates"] if d["value"] == day]
    assert [d["kind"] for d in dates if d["kind"] == "objection"] == ["objection"], dates
    assert all(not d.get("amount") for d in dates if d["kind"] == "objection")


def test_the_tax_on_account_is_never_paired_with_the_appeal_date():
    """en-01: "first payment on account £3,391.70 … 20 December 2026"; 20 December is the appeal date, the tax is due
    on 31 January 2027."""
    by_day = {d["value"]: d for d in facts("en/05-national-tax-office-statement.txt")["dates"]}
    assert by_day["2026-12-20"]["kind"] == "objection" and not by_day["2026-12-20"].get("amount")
    assert by_day["2027-01-31"]["amount"] == "5,975.10 GBP"
    _, _, rows = rows_of("en")
    block = overview_block(TODAY, rows, "en", message=QUESTION["en"])
    for line in block.splitlines():
        if "20 December 2026" in line:
            assert "3,391.70" not in line and "amount=" not in line, line


def test_a_date_under_its_label_on_the_line_above_is_read_with_the_amount_before_it():
    """Tables printed as one cell per line: "Son Ödeme Tarihi" / "4 Aralık 2026", "Scadenza" / "16/12/2026",
    "Date limite de paiement" / "15 décembre 2026", "bis spätestens" / "09.12.2026"."""
    cases = [("tr/01-ornek-elektrik-faturasi.txt", "2026-12-04", "641,05 TRY"),
             ("tr/02-marti-iletisim-fatura.txt", "2026-12-08", "571,56 TRY"),
             ("it/03-velanet-bolletta-fibra.txt", "2026-12-16", "129,50 EUR"),
             ("fr/01-lumivolt-facture-electricite.txt", "2026-12-15", "332,92 EUR"),
             ("fr/05-avis-impot-revenus-2025.txt", "2027-01-15", "612 EUR"),
             ("de/08-musikschule-mahnung.txt", "2026-12-09", "141,00 EUR")]
    for name, day, amount in cases:
        assert [(d["value"], d["amount"]) for d in facts(name)["dates"] if d["kind"] in ("deadline", "payment")] \
            == [(day, amount)], name


def test_the_sum_to_pay_is_the_labelled_total_also_when_the_label_is_on_the_line_above():
    """"Total due" / "£306.00"; "Totale prestazioni € 310,00" and "Totale da pagare € 312,00": the one asked for."""
    assert [d["amount"] for d in facts("en/07-smilewell-dental-invoice.txt")["dates"]] == ["306.00 GBP"]
    assert [d["amount"] for d in facts("it/07-studio-dentistico-ferri-fattura.txt")["dates"]] == ["312,00 EUR"]
    assert [d["amount"] for d in facts("es/06-clinica-sonrisa-clara-factura.txt")["dates"]] == ["135,00 EUR"]


def test_the_last_day_to_refuse_a_renewal_carries_no_premium():
    """"12 × £37.20 … If you do not want to renew, please tell us … at the latest on 31 December 2026"."""
    for name, day in [("en/04-harbourline-insurance-renewal.txt", "2026-12-31"),
                      ("es/03-robledal-renovacion-seguro-salud.txt", "2026-12-31"),
                      ("tr/03-kalkan-sigorta-yenileme.txt", "2026-12-22"),
                      ("it/04-torrealta-rinnovo-polizza-negozio.txt", "2026-12-01"),
                      ("de/03-lindwurm-hausrat-beitragsanpassung.txt", "2026-12-31"),
                      ("fr/04-mutuelle-glycines-avis-echeance.txt", "2026-12-10")]:
        mine = [d for d in facts(name)["dates"] if d["value"] == day]
        assert mine and all(d.get("cancel") and not d.get("amount") for d in mine), (name, mine)


def test_the_premium_due_on_the_same_day_as_the_policy_ends_keeps_its_amount():
    """Torre Alta: "scade il 31 dicembre 2026" comes first, "Da pagare entro 31/12/2026 … € 713,94" later."""
    dates = [d for d in facts("it/04-torrealta-rinnovo-polizza-negozio.txt")["dates"] if d["value"] == "2026-12-31"]
    assert [(d["kind"], d["amount"]) for d in dates] == [("deadline", "713,94 EUR")]


@pytest.mark.parametrize("lang", LANGS)
def test_the_question_of_every_persona_is_a_payment_question_about_december(lang):
    assert is_payment_question(QUESTION[lang])
    assert asked_period(QUESTION[lang], TODAY) == (date(2026, 12, 1), date(2026, 12, 31), "month")
    _, _, rows = rows_of(lang)
    assert named_letters(QUESTION[lang], rows) == [], "a month or a question word never names a letter"


def test_the_asked_period():
    assert asked_period("Was ist diesen Monat fällig?", TODAY)[:2] == (date(2026, 11, 1), date(2026, 11, 30))
    assert asked_period("What do I have to pay next month?", TODAY)[:2] == (date(2026, 12, 1), date(2026, 12, 31))
    assert asked_period("¿Qué tengo que pagar antes de fin de año?", TODAY)[:2] == (TODAY, date(2026, 12, 31))
    assert asked_period("Cosa devo pagare a gennaio?", TODAY)[:2] == (date(2027, 1, 1), date(2027, 1, 31))
    assert asked_period("What do I have to pay in May?", TODAY)[:2] == (date(2027, 5, 1), date(2027, 5, 31))
    assert asked_period("What may I have to pay?", TODAY) is None
    assert asked_period("Was muss ich bezahlen?", TODAY) is None


@pytest.mark.parametrize("lang", LANGS)
def test_the_overview_lists_every_payment_of_the_month_and_asks_for_all_of_them(lang):
    _, _, rows = rows_of(lang)
    block = overview_block(TODAY, rows, lang, message=QUESTION[lang])
    expected = DECEMBER[lang]
    assert f"PAYMENTS DUE IN IT: {len(expected)}" in block
    numbered = [l for l in block.splitlines() if l[:1].isdigit() and ". file=" in l]
    assert len(numbered) == len(expected)
    for (file, amount, _), line in zip(expected, numbered):
        assert file in line and f"amount={amount} " in line, line
        assert "pay_by=" in line
    assert f"must name all {len(expected)} payments" in block
    assert "Never write that there is nothing else" in block
    assert "never write that there is nothing else or nothing more to pay" in block
    assert "LIKELY FRAUD" in block  # the fake letter is listed, as a fraud, not as a payment
    assert not any("FRAUD" in l for l in numbered)


def test_objection_and_notice_dates_of_the_month_are_listed_apart_and_without_an_amount():
    _, _, rows = rows_of("es")
    block = overview_block(TODAY, rows, "es", message=QUESTION["es"])
    apart = block.split("NOT payments", 1)[1].split("ALL LETTERS:", 1)[0]
    assert "04-consejeria-reintegro-beca.pdf | item=objection_deadline" in apart and "17/12/2026" in apart
    assert "03-robledal-renovacion-seguro-salud.pdf | item=notice_deadline" in apart
    assert "amount=" not in apart


def test_a_period_question_gets_the_overview_even_when_a_word_looks_like_a_sender(monkeypatch):
    """"Was muss ich im Dezember an die Stadtwerke bezahlen?": the list of the month, not only the Stadtwerke's dates."""
    items, dates, _ = rows_of("de")
    monkeypatch.setattr(dashboard, "document_dates", lambda *a, **k: (TODAY, items, dates))
    block, rows = chat_api._dates_section(None, 1, 1, False, "Was muss ich im Dezember an die Stadtwerke bezahlen?",
                                          True, TODAY, "de")
    assert rows and "PAYMENTS DUE IN IT: 5" in block


def test_without_a_period_the_overview_has_no_period_list():
    _, _, rows = rows_of("en")
    block = overview_block(TODAY, rows, "en", message="What do I have to pay?")
    assert "ASKED PERIOD" not in block and "08-workhub-payment-reminder.pdf" in block


# ---------------------------------------------------------------- 2. the deadlines tab

def inbox_of(lang: str, workspace_id: int = 1, first_id: int = 1):
    """The inbox documents of a persona as document_inbox gives them to build_deadlines."""
    docs = []
    names = sorted(os.listdir(os.path.join(KIT, lang)))
    replaced = dashboard.replaced_documents([{1: kit(f"{lang}/{n}")} for n in names])  # as document_inbox marks them
    for i, name in enumerate(names):
        f = document_facts({1: kit(f"{lang}/{name}")}, name)
        docs.append({"scope": "ws", "id": first_id + i, "workspace_id": workspace_id, "filename": name.replace(".txt", ".pdf"),
                     "file_type": "pdf", "added": f"2026-11-28T10:00:{i:02d}", "facts": f, "status": "new",
                     "replaced": replaced[i],
                     "suspicious": "scam_signs" in (f.get("warnings") or [])})
    return {"documents": docs}


@pytest.mark.parametrize("lang", LANGS)
def test_no_invoice_treatment_offence_or_resolution_date_is_overdue(lang):
    """§49: TARI "214 giorni di ritardo" (a council resolution of 28/04/2026), the water bill twice as overdue (its
    invoice date and old due date), tr electricity "44 gün gecikmiş". Every letter of the kit was written in November
    2026 and asks for something in December or later: on 28 November nothing is overdue."""
    deadlines = build_deadlines(inbox_of(lang), TODAY.isoformat())
    assert deadlines
    assert [(d["filename"], d["date"]) for d in deadlines if d["state"] == "overdue"] == []
    assert {d["kind"] for d in deadlines} <= {"deadline", "payment", "appointment", "objection"}


def test_how_long_a_price_runs_is_no_deadline():
    """fr Lumivolt showed 31/12/2027 ("Le prix du kWh … est fixe jusqu'au 31/12/2027"), it Lucerna 30/06/2027 ("prezzo …
    bloccato fino al 30/06/2027"), it Ferretti 31/01/2033 ("si rinnova automaticamente fino al 31/01/2033")."""
    assert [d["value"] for d in facts("fr/01-lumivolt-facture-electricite.txt")["dates"]] == ["2026-12-15"]
    assert "2027-06-30" not in [d["value"] for d in facts("it/02-lucerna-bolletta-rettificativa.txt")["dates"]]
    assert "2033-01-31" not in [d["value"] for d in facts("it/06-ferretti-aggiornamento-istat-canone.txt")["dates"]]


def test_dates_before_the_letter_are_left_out_when_it_names_one_to_act_on():
    """The meter reading, the treatment, the offence, the bank return and the earlier invoice are history."""
    for name, gone in [("en/01-brightwater-energy-bill.txt", "2026-11-19"), ("es/06-clinica-sonrisa-clara-factura.txt", "2026-11-19"),
                       ("tr/04-trafik-idari-para-cezasi.txt", "2026-11-09"), ("es/07-lingua-viva-recordatorio-pago.txt", "2026-11-06"),
                       ("fr/08-eaux-villexemple-relance.txt", "2026-10-31"), ("it/05-comune-esempiopoli-avviso-tari-2026.txt", "2026-04-28"),
                       ("tr/06-gulumse-dis-poliklinigi-fatura.txt", "2026-11-10"), ("it/08-carta-e-penna-sollecito.txt", "2026-09-30")]:
        assert gone not in [d["value"] for d in facts(name)["dates"]], name


def test_a_reminder_that_only_names_the_old_due_date_keeps_it():
    text = "Stadtwerke Rheinstadt\nDatum: 20.11.2026\nZahlungserinnerung\nDie Rechnung über 55,00 EUR war fällig am 01.11.2026."
    assert [d.date for d in find_dates(text)] == ["2026-11-01"]


def test_the_objection_deadline_is_in_the_deadlines_tab_with_its_own_kind():
    deadlines = build_deadlines(inbox_of("en"), TODAY.isoformat())
    appeal = [d for d in deadlines if d["date"] == "2026-12-20"]
    assert [(d["kind"], d["amount"]) for d in appeal] == [("objection", None)]
    notice = [d for d in deadlines if d["filename"] == "04-harbourline-insurance-renewal.pdf" and d["date"] == "2026-12-31"]
    assert notice and notice[0]["cancel"] and notice[0]["amount"] is None


def test_the_tab_follows_the_open_workspace():
    """§49: the deadlines tab listed the car-insurance test letters of other workspaces."""
    en, fr = inbox_of("en", workspace_id=1, first_id=1), inbox_of("fr", workspace_id=2, first_id=100)
    kb_doc = {**fr["documents"][0], "scope": "kb", "id": 500, "workspace_id": None}
    inbox = {"documents": en["documents"] + fr["documents"] + [kb_doc]}
    only_en = in_workspace(inbox, 1)
    assert {d["workspace_id"] for d in only_en["documents"]} == {1}
    assert in_workspace(inbox, None) is inbox
    with_kb = in_workspace(inbox, 2, ({500: 7}, None))
    assert {(d["scope"], d["workspace_id"]) for d in with_kb["documents"]} == {("ws", 2), ("kb", None)}
    assert 500 not in [d["id"] for d in in_workspace(inbox, 2, ({500: 7}, {8}))["documents"]], "folder not chosen"
    files = {d["filename"] for d in build_deadlines(only_en, TODAY.isoformat())}
    assert files and files <= {d["filename"] for d in en["documents"]}
    assert "01-lumivolt-facture-electricite.pdf" not in files


def _letter(due: str) -> str:
    return f"Stadtwerke Rheinstadt\nDatum: 06.11.2026\nRechnung\nBitte überweisen Sie 96,00 EUR bis zum {due}."


def test_the_deadlines_api_follows_the_workspace(tmp_path):
    from test_document_inbox import _drop, _user
    due = (date.today() + timedelta(days=10)).strftime("%d.%m.%Y")
    ids, headers, _ = _user(tmp_path, [("Strom.pdf", _letter(due))])
    db = SessionLocal()
    try:
        other = models.Workspace(name="Car insurance test", user_id=ids[0])
        db.add(other)
        db.commit()
        path = tmp_path / f"{uuid.uuid4().hex[:6]}_Kfz.pdf"
        path.write_bytes(b"%PDF")
        doc = models.Document(workspace_id=other.id, filename="Kfz.pdf", filepath=str(path), file_type="pdf", status="indexed")
        db.add(doc)
        db.commit()
        other_id = other.id
    finally:
        db.close()
    col = rag_service.get_or_create_collection(other_id, ids[0])
    col.add(ids=[uuid.uuid4().hex], documents=[_letter(due).replace("Stadtwerke", "Kfz-Versicherung")],
            metadatas=[{"source": str(path), "page": 0, "chunk": 1}], embeddings=[[1.0, 0.0]])
    client = TestClient(app)
    try:
        everything = client.get("/api/v1/dashboard/deadlines", headers=headers).json()["deadlines"]
        first = client.get(f"/api/v1/dashboard/deadlines?workspace_id={ids[1]}", headers=headers).json()["deadlines"]
        second = client.get(f"/api/v1/dashboard/deadlines?workspace_id={other_id}&include_kb=true", headers=headers).json()["deadlines"]
        ics = client.get(f"/api/v1/dashboard/deadlines.ics?workspace_id={ids[1]}", headers=headers).text
    finally:
        _drop(ids)
        rag_service.chroma_client.delete_collection(f"user_{ids[0]}_workspace_{other_id}")
    assert sorted(d["filename"] for d in everything) == ["Kfz.pdf", "Strom.pdf"]
    assert [d["filename"] for d in first] == ["Strom.pdf"]
    assert [d["filename"] for d in second] == ["Kfz.pdf"]
    assert "Kfz.pdf" not in ics and "Stadtwerke" in ics


# ---------------------------------------------------------------- 3. a follow-up keeps its sources

FOLLOW_UPS = {
    "en": "And how much more will it cost than this year?",
    "de": "Und wie viel mehr kostet sie dann als bisher?",
    "es": "¿Y cuánto más pagaría el año que viene?",
    "fr": "Et combien cela nous coûtera de plus par mois, à nous deux ?",
    "it": "E quanto costa in più rispetto a quest'anno?",
    "tr": "Peki bu yıla göre ne kadar daha pahalı?",
}


@pytest.mark.parametrize("lang", LANGS)
def test_the_follow_ups_of_the_kit_are_follow_ups_and_the_first_questions_are_not(lang):
    assert is_follow_up(FOLLOW_UPS[lang])
    assert not is_follow_up(QUESTION[lang])


def test_standalone_questions_are_not_follow_ups():
    for q in ["Bis wann kann ich die Hausratversicherung spätestens kündigen?", "Quanto costa la polizza Torre Alta?",
              "Wie hoch ist die neue Miete ab Februar 2027 laut dem Schreiben von Kranich & Söhne?",
              "Which letters are about insurance?"]:
        assert not is_follow_up(q), q


def test_the_previous_answer_gives_its_question_and_the_documents_it_used():
    sources = {"ws": ["03-lindwurm-hausrat-beitragsanpassung.pdf (Page 1)"],
               "evidence": [{"label": "03-lindwurm-hausrat-beitragsanpassung.pdf (Page 1)", "scope": "ws", "document_id": 3},
                            {"label": "05-mieterhoehung-kranich.pdf (Page 1)", "scope": "ws", "document_id": 5}]}
    history = [("user", "Was muss ich im Dezember bezahlen?", None), ("assistant", "…", json.dumps({"evidence": []})),
               ("user", "Bis wann kann ich die Hausratversicherung spätestens kündigen?", None),
               ("assistant", "Bis 31.12.2026 …", json.dumps(sources))]
    question, docs = previous_turn(history)
    assert question == "Bis wann kann ich die Hausratversicherung spätestens kündigen?"
    assert docs == [("ws", 3)], "only the document the answer cited"
    assert "Hausratversicherung" in search_text(FOLLOW_UPS["de"], question)
    assert previous_turn([("user", "Hallo", None)]) == (None, [])


def test_the_chat_searches_a_follow_up_with_the_question_before_it_and_keeps_its_documents(tmp_path):
    from test_document_inbox import _drop, _user
    ids, headers, doc_ids = _user(tmp_path, [("03-lindwurm-hausrat-beitragsanpassung.pdf", kit("de/03-lindwurm-hausrat-beitragsanpassung.txt"))])
    db = SessionLocal()
    try:
        chat = models.Chat(workspace_id=ids[1], user_id=ids[0], title="Hausrat")
        db.add(chat)
        db.commit()
        label = "03-lindwurm-hausrat-beitragsanpassung.pdf (Page 1)"
        db.add(models.Message(chat_id=chat.id, role="user", content="Bis wann kann ich die Hausratversicherung spätestens kündigen?"))
        db.commit()
        db.add(models.Message(chat_id=chat.id, role="assistant", content="Bis 31.12.2026.", sources=json.dumps(
            {"ws": [label], "evidence": [{"label": label, "scope": "ws", "document_id": doc_ids[0]}]})))
        db.commit()
        db.add(models.Message(chat_id=chat.id, role="user", content=FOLLOW_UPS["de"]))
        db.commit()
        query, paths, before = chat_api._follow_up_context(db, chat.id, ids[1], FOLLOW_UPS["de"])
        path = db.query(models.Document).get(doc_ids[0]).filepath
    finally:
        db.close()
        _drop(ids)
    assert query.startswith("Bis wann kann ich die Hausratversicherung") and query.endswith(FOLLOW_UPS["de"])
    assert paths == [path]
    assert before == "Bis wann kann ich die Hausratversicherung spätestens kündigen?"


# ---------------------------------------------------------------- the Lucerna bills: "Scadenza" alone on its line

@pytest.mark.parametrize("name, due, amount", [("it/02-lucerna-bolletta-rettificativa.txt", "2026-12-15", "344,15 EUR"),
                                               ("it/01-lucerna-bolletta-luce-ottobre.txt", "2026-12-02", "644,14 EUR")])
def test_the_due_date_of_the_lucerna_bills_and_not_the_price_lock(name, due, amount):
    """The cards showed "due 30/06/2027": "Scadenza" stands alone above "15/12/2026" and was not read, and "prezzo …
    bloccato fino al 30/06/2027" on page 2 was taken as the deadline. Read as one text and page by page."""
    text = kit(name)
    found = [(f.date, f.kind, f.amount) for f in find_dates(text)]
    assert (due, "deadline", amount) in found and not any(d == "2027-06-30" for d, _, _ in found), found
    for page in text.split("\n\n"):
        assert not any(f.date == "2027-06-30" for f in find_dates(page))


@pytest.mark.parametrize("label, date_text, due", [
    ("Due date", "15 December 2026", "2026-12-15"), ("Fälligkeit", "15.12.2026", "2026-12-15"),
    ("Échéance", "15/12/2026", "2026-12-15"), ("Vencimiento", "15/12/2026", "2026-12-15"),
    ("Scadenza", "15/12/2026", "2026-12-15"), ("Son ödeme tarihi", "15.12.2026", "2026-12-15")])
def test_a_lone_label_line_is_read_with_the_date_below_it(label, date_text, due):
    text = f"Muster AG\nRechnung\nBetrag\n120,00 EUR\n{label}\n{date_text}\nIBAN DE00 0000 0000 0000 0000 00"
    assert [(f.date, f.kind, f.amount) for f in find_dates(text)] == [(due, "deadline", "120,00 EUR")]


@pytest.mark.parametrize("sentence", [
    "Le prix du kWh de votre offre est fixe jusqu'au 31/12/2027.",
    "Il prezzo della componente energia è bloccato fino al 31/12/2027.",
    "Der Preis ist garantiert bis 31.12.2027.",
    "The price is fixed until 31 December 2027.",
    "El precio está garantizado hasta el 31/12/2027.",
    "Birim fiyatınız 31.12.2027 tarihine kadar sabit kalır."])
def test_a_price_lock_is_no_payment_deadline(sentence):
    assert [f.date for f in find_dates(f"Muster AG\nDatum: 18.11.2026\n{sentence}")] == []
