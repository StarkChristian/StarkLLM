"""The sources line lists the documents an answer used, not every retrieved passage (N36)."""
from app.services.answer_sources import used_labels, _amounts

INVOICE = {"ui": "en-invoice.pdf (Page 1)", "file": "en-invoice.pdf",
           "passages": ["Example Energy Ltd. Invoice INV-2026-118. Total amount due: GBP 148.90 by 12 December 2026."]}
CONTRACT1 = {"ui": "contract.pdf (Page 1)", "file": "contract.pdf",
             "passages": ["Service agreement between Harbourside Studios and the client. Term: 1 April 2026 to 31 March 2027."]}
CONTRACT3 = {"ui": "contract.pdf (Page 3)", "file": "contract.pdf",
             "passages": ["Either party may terminate with written notice at least 30 days before the end of the term."]}
SCAN = {"ui": "ocr-umlaut-221.png (Image (OCR))", "file": "ocr-umlaut-221.png",
        "passages": ["Gärtnerei Grünfeld KG. Mitteilung über die Größe Ihrer Lieferung: 12 Säcke Blumenerde zu je 40 l."]}
ALL = [INVOICE, CONTRACT1, CONTRACT3, SCAN]


def test_the_answer_from_one_bill_lists_only_that_bill():
    answer = "The total amount due on the Example Energy invoice is GBP 148.90, payable by 12 December 2026 (Page 1)."
    assert used_labels(answer, ALL) == ["en-invoice.pdf (Page 1)"]


def test_a_named_file_counts_and_a_german_answer_finds_its_scan():
    assert used_labels("Laut contract.pdf endet der Vertrag am 31. März 2027.", ALL)[0] == "contract.pdf (Page 1)"
    assert used_labels("Die Gärtnerei Grünfeld KG liefert 12 Säcke Blumenerde zu je 40 Litern.", ALL) == [
        "ocr-umlaut-221.png (Image (OCR))"]


def test_a_refusal_code_or_greeting_uses_no_document():
    assert used_labels("I could not find any information about a potting soil delivery in the documents.", ALL) == []
    assert used_labels("```python\ndef add(a, b):\n    return a + b\n```", ALL) == []
    assert used_labels("Hello! How can I help you today?", ALL) == []


def test_two_documents_used_together_are_both_listed():
    answer = ("The contract runs from 1 April 2026 to 31 March 2027; notice must be given at least 30 days before the "
              "end of the term, so by 1 March 2027.")
    used = used_labels(answer, ALL)
    assert "contract.pdf (Page 1)" in used and "contract.pdf (Page 3)" in used and "en-invoice.pdf (Page 1)" not in used


def test_the_saved_sources_keep_the_used_documents_and_what_was_searched():
    import json
    from app.api.chat import _sources_used
    saved = json.loads(_sources_used(json.dumps({
        "mode": "maybe", "ws": ["en-invoice.pdf (Page 1)", "contract.pdf (Page 1)", "moby-dick.pdf (summary of the whole document)"],
        "kb": [], "evidence": [{**INVOICE, "label": "[en-invoice.pdf, page 1]"}, {**CONTRACT1, "label": "[contract.pdf, page 1]"}]}),
        "The total due is GBP 148.90 by 12 December 2026."))
    assert saved["used"] is True
    assert saved["ws"] == ["en-invoice.pdf (Page 1)", "moby-dick.pdf (summary of the whole document)"]
    assert saved["searched"]["ws"][1] == "contract.pdf (Page 1)"
    assert _sources_used("not json", "x") == "not json"



def test_a_quotation_that_is_not_in_the_passages_is_listed():
    # N44 (MSI night test of 2.3.0): an invented sentence was given as a quote from Moby-Dick, chapter 3
    import json
    from app.api.chat import _sources_used
    from app.services.quote_check import unverified
    page = ("Entering that gable-ended Spouter-Inn, you found yourself in a wide, low, straggling entry with "
            "old-fashioned wainscots. The Spouter Inn:—Peter Coffin.")
    fake = ('In Chapter 3: "Peter Coffin himself, a corpulent, genial old man... and his wife, a very fat, very '
            'good-natured woman, named Houck."')
    real = 'Ishmael says: "you found yourself in a wide, low, straggling entry with old-fashioned wainscots."'
    assert unverified(fake, [page]) and unverified(real, [page]) == []
    assert unverified('He answered "yes" and left.', [page]) == []  # too short to be a quotation
    saved = json.loads(_sources_used(json.dumps({"ws": [], "kb": [], "evidence": []}), fake, [page, ""]))
    assert saved["unverified_quotes"] == [fake.split(': "', 1)[1].rstrip('."') + "."]


# Tablet round 16 Dec 2026 (#677): the answers as the PC gave them, about an Italian payslip asked in German. They share
# only the sender's name and the year with the letters of that sender, and no source was shown under either.
PAYSLIP = {"ui": "02_payslip_2026-11.txt (Chunk 1)", "file": "02_payslip_2026-11.txt",
           "passages": ["LOGISTICA PADANA S.R.L. - CEDOLINO PAGA (BUSTA PAGA)\nPeriodo di paga: NOVEMBRE 2026\n"
                        "NETTO IN BUSTA 1.669,31\nAccredito su IBAN IT60 X054 2811 1010 0000 0123 456"]}
EMPLOYMENT = {"ui": "01_employment_contract.txt (Chunk 1)", "file": "01_employment_contract.txt",
              "passages": ["Datore di lavoro: Logistica Padana S.r.l. Decorrenza dal 1 marzo 2026."]}
STATEMENT = {"ui": "03_bank_statement_2026-11.txt (Chunk 1)", "file": "03_bank_statement_2026-11.txt",
             "passages": ["27/11 ACCREDITO STIPENDIO LOGISTICA PADANA SRL 1.669,31 - Saldo al 30/11/2026"]}
LETTERS = [PAYSLIP, EMPLOYMENT, STATEMENT]
ASKED = ("Der Brief von Logistica Padana verlangt nichts spezifisch von Ihnen. Er ist ein Lohnzettel, der Ihre "
         "Gehaltszahlung für den Monat November 2026 bestätigt.")
WHY = ("Die Frage „Warum?“ ist etwas vage. Es handelt sich um einen Lohnzettel von Logistica Padana, der Ihre "
       "Gehaltszahlung für den Monat November 2026 bestätigt.")


def _saved(mode, answer, evidence=LETTERS):
    import json
    from app.api.chat import _sources_used
    return json.loads(_sources_used(json.dumps({"mode": mode, "ws": [e["ui"] for e in evidence], "kb": [],
                                                "evidence": evidence}), answer))


def test_an_answer_about_the_documents_that_shares_little_keeps_the_first_best_document():
    from app.services.answer_sources import best_guess
    assert used_labels(ASKED, LETTERS) == []          # below the bar: only "Logistica", "Padana" and the year
    assert best_guess(ASKED, LETTERS) == ["02_payslip_2026-11.txt (Chunk 1)"]   # the search's first among equals
    assert _saved("documents", ASKED)["ws"] == ["02_payslip_2026-11.txt (Chunk 1)"]
    assert _saved("documents", WHY)["ws"] == ["02_payslip_2026-11.txt (Chunk 1)"]
    # the order of the search decides among equals
    assert _saved("documents", ASKED, [STATEMENT, PAYSLIP, EMPLOYMENT])["ws"] == ["03_bank_statement_2026-11.txt (Chunk 1)"]


def test_the_best_guess_is_only_for_questions_about_the_documents_and_never_for_a_year_or_a_refusal():
    from app.services.answer_sources import best_guess
    assert _saved("maybe", ASKED)["ws"] == []          # a message that only may be about them: as before (§15)
    assert best_guess("Heute ist der 16. Dezember 2026.", LETTERS) == []
    assert best_guess("Zu Logistica Padana habe ich keine Informationen über eine Kündigung.", LETTERS) == []
    assert _saved("documents", "Hallo! Wie kann ich helfen?")["ws"] == []
    # an answer that passes the bar keeps what it used, not the guess
    assert _saved("documents", "Laut Logistica Padana beträgt das Netto 1.669,31 €.")["ws"] == [
        "02_payslip_2026-11.txt (Chunk 1)", "03_bank_statement_2026-11.txt (Chunk 1)"]


TAX = {"ui": "07_tax_notice.txt (Chunk 1)", "file": "07_tax_notice.txt",
       "passages": ["Agenzia delle Entrate. Avviso di pagamento, scadenza 31/01/2027."]}


def test_a_tie_of_different_files_is_guessed_only_when_the_search_ranked_one_of_them_first():
    from app.services.answer_sources import best_guess
    # payslip, contract and bank statement of one sender share the same with the answer; the search put the payslip first
    assert best_guess(ASKED, [PAYSLIP, EMPLOYMENT, STATEMENT]) == ["02_payslip_2026-11.txt (Chunk 1)"]
    # another letter came first in the search: none of the three is clearly the one, so no source rather than a wrong one
    assert best_guess(ASKED, [TAX, PAYSLIP, EMPLOYMENT, STATEMENT]) == []
    assert _saved("documents", ASKED, [TAX, PAYSLIP, EMPLOYMENT, STATEMENT])["ws"] == []
    # two passages of one file are no tie between files
    page2 = {**PAYSLIP, "ui": "02_payslip_2026-11.txt (Chunk 2)"}
    assert best_guess(ASKED, [TAX, PAYSLIP, page2]) == ["02_payslip_2026-11.txt (Chunk 1)"]


# "I found nothing about it" in the ten languages, each with the sender and the year, which alone would be a guess
REFUSALS = [
    "I couldn't find anything about Logistica Padana in 2026.",
    "There is no information about a Logistica Padana bonus in 2026.",
    "Zu Logistica Padana konnte ich für 2026 nichts finden.",
    "Über Logistica Padana habe ich 2026 nichts gefunden.",
    "Die Dokumente enthalten keine Information zu Logistica Padana 2026.",
    "No he encontrado nada sobre Logistica Padana en 2026.",
    "No hay información sobre Logistica Padana en 2026.",
    "Je n'ai rien trouvé sur Logistica Padana en 2026.",
    "Aucune information sur Logistica Padana en 2026.",
    "Non ho trovato nulla su Logistica Padana nel 2026.",
    "Nessuna informazione su Logistica Padana nel 2026.",
    "Logistica Padana 2026 hakkında bir şey bulamadım.",
    "Logistica Padana 2026 hakkında bilgi bulunmuyor.",
    "\u062f\u0631\u0628\u0627\u0631\u0647 Logistica Padana 2026 \u0686\u06cc\u0632\u06cc \u067e\u06cc\u062f\u0627 \u0646\u06a9\u0631\u062f\u0645.",
    "\u0647\u06cc\u0686 \u0627\u0637\u0644\u0627\u0639\u0627\u062a\u06cc \u062f\u0631\u0628\u0627\u0631\u0647 Logistica Padana 2026 \u0646\u06cc\u0633\u062a.",
    "\u0644\u0645 \u0623\u062c\u062f \u0634\u064a\u0626\u0627 \u0639\u0646 Logistica Padana 2026.",
    "\u0644\u0627 \u062a\u0648\u062c\u062f \u0645\u0639\u0644\u0648\u0645\u0627\u062a \u0639\u0646 Logistica Padana 2026.",
    "\u5728\u6587\u4ef6\u4e2d\u6ca1\u6709\u627e\u5230 Logistica Padana 2026 \u7684\u4fe1\u606f\u3002",
    "\u6587\u4ef6\u4e2d\u6ca1\u6709\u76f8\u5173\u4fe1\u606f\uff1aLogistica Padana 2026\u3002",
    "Logistica Padana 2026 \u306b\u3064\u3044\u3066\u306f\u898b\u3064\u304b\u308a\u307e\u305b\u3093\u3067\u3057\u305f\u3002",
    "Logistica Padana 2026 \u306b\u3064\u3044\u3066\u306e\u8a18\u8f09\u306f\u3042\u308a\u307e\u305b\u3093\u3002",
]


def test_an_answer_that_found_nothing_never_gets_a_guessed_source():
    from app.services.answer_sources import best_guess
    for refusal in REFUSALS:
        assert best_guess(refusal, LETTERS) == [], refusal
        assert _saved("documents", refusal)["ws"] == [], refusal
    # the answers of the tablet round are no refusals
    assert best_guess(ASKED, LETTERS) and best_guess(WHY, LETTERS)


BILL = {"ui": "rechnung.png (Image (OCR))", "file": "rechnung.png",
        "passages": ["Stadtwerke Musterstadt. Rechnung Nr. 4711 vom 02.12.2026. Für die Lieferung von Strom und Wasser im "
                     "November berechnen wir Ihnen folgenden Betrag: Rechnungsbetrag: 128,40 EUR. Zahlbar bis zum 03.01.2027"]}


def test_a_short_answer_that_gives_only_the_amount_lists_its_letter():
    # 2.9 hand test on the Mac: "Wie viel muss ich bezahlen?" -> the right sum, and no source under it
    assert used_labels("Sie müssen 128,40 EUR bezahlen.", [BILL]) == ["rechnung.png (Image (OCR))"]
    assert used_labels("You have to pay GBP 148.90.", ALL) == ["en-invoice.pdf (Page 1)"]


def test_a_date_a_count_or_the_users_own_sum_is_not_an_amount():
    assert _amounts("bis zum 03.01. zahlen") == set()  # a day and a month
    assert _amounts("12 Säcke zu je 40 l, Nr. 4711") == set()
    assert _amounts("1.234,56 EUR und 12.50 USD") == {"123456", "1250"}
    assert used_labels("Bis zum 03.01. sind es 12 Tage.", [BILL]) == []
    assert used_labels("Sie müssen 128,40 EUR bezahlen.", [BILL], told="Ich habe 128,40 EUR überwiesen.") == []
