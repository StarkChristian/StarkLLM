"""Findings of the realistic scenario round §49 (2.6.1, six personas), checked with the kit's letters.

1. Replaced letters: only the English corrected phone bill was marked as replacing the earlier one; the German, French
   and Italian corrections were missed (services/corrections.py).
2. False scam badges: es/01 (a phone photo of an electricity bill) got a badge in 2.6.1. The photo's text below is what
   the engine's tesseract (deu+eng, the languages of the engine image) reads from the kit's PNG; all photos are checked.
3. The red banner about the fake letter sat above 10 unrelated answers in fr, it and tr (chat._document_warnings).
4. tr-05: the chat called the genuine rent letter fake; nothing may tell the model so.

The texts are in fixtures/scenario_kit_261 (PDF texts) and fixtures/scenario_kit_261/ocr (photo texts); all names,
firms and accounts are invented.
"""
import json
import os
import uuid

import pytest

from app.api.chat import _document_warnings, _is_about, _mark_replaced, _safety_section
from app.api.dashboard import replaced_documents
from app.services.corrections import correction, customer_numbers, replaced_flags, replaces_passage, written
from app.services.document_checks import SCAM_THRESHOLD, findings, scam_signs
from app.services.rag_service import rag_service

KIT = os.path.join(os.path.dirname(__file__), "fixtures", "scenario_kit_261")
EXPECTED = json.load(open(os.path.join(KIT, "expected.json"), encoding="utf-8"))
PERSONAS = ("en", "de", "es", "fr", "it", "tr")


def kit(name: str) -> str:
    return open(os.path.join(KIT, name), encoding="utf-8").read()


def persona(lang: str):
    return sorted(n for n in EXPECTED if n.startswith(lang + "/"))


def fake_of(lang: str) -> str:
    return next(n for n in persona(lang) if EXPECTED[n]["scam"])


def points(text: str) -> int:
    return sum(s["weight"] for s in scam_signs(text))


# ======================================================================================================================
# 1. Replaced letters

PAIRS = [
    ("en/02-skyline-mobile-bill-november.txt", "en/03-skyline-mobile-corrected-bill.txt"),
    ("de/06-zahnarzt-rechnung.txt", "de/07-zahnarzt-rechnung-korrigiert.txt"),
    ("fr/02-fibreo-facture-novembre.txt", "fr/03-fibreo-facture-rectificative.txt"),
    ("it/01-lucerna-bolletta-luce-ottobre.txt", "it/02-lucerna-bolletta-rettificativa.txt"),
]


@pytest.mark.parametrize("old,new", PAIRS, ids=[p[0][:2] for p in PAIRS])
def test_the_corrected_letter_replaces_the_earlier_one(old, new):
    assert replaced_flags([kit(old), kit(new)]) == [True, False]
    assert replaced_flags([kit(new), kit(old)]) == [False, True]  # in whatever order they were added


def test_what_each_kit_correction_names():
    # 2.6.1 missed three of four: "Nr." ended the sentence (de), "Date de facture" with the date on the next line was
    # not read (fr), both at once (it: "bolletta n. LE-26-0918832", "Data emissione")
    names = {new[:2]: correction(kit(new)) for _, new in PAIRS}
    assert names["en"].refs == {"SKM-4471-1126"} and names["en"].dates == {"2026-11-15"}
    assert names["de"].refs == {"ZM-2026-1187"} and names["de"].dates == {"2026-11-12"}
    assert names["fr"].refs == {"FB-2611-30482"} and names["fr"].dates == {"2026-11-12"}
    assert names["it"].refs == {"LE-26-0918832"} and names["it"].dates == {"2026-11-12"}
    assert written(kit("fr/02-fibreo-facture-novembre.txt")) == "2026-11-12"
    assert written(kit("it/01-lucerna-bolletta-luce-ottobre.txt")) == "2026-11-12"
    assert customer_numbers(kit("fr/03-fibreo-facture-rectificative.txt")) == {"FB-00714430"}
    assert customer_numbers(kit("it/02-lucerna-bolletta-rettificativa.txt")) == {"LE-0047712"}


def test_in_the_whole_kit_exactly_the_four_corrected_letters_are_replaced():
    names = sorted(EXPECTED)
    replaced = [n for n, f in zip(names, replaced_flags([kit(n) for n in names])) if f]
    assert replaced == sorted(old for old, _ in PAIRS)
    for lang in PERSONAS:  # and per persona, with the photos read by OCR as extra documents
        texts = [kit(n) for n in persona(lang)] + [_ocr(n) for n in _ocr_names() if n.startswith(lang)]
        flags = replaced_flags(texts)
        assert sum(flags) == sum(old.startswith(lang) for old, _ in PAIRS), lang


def test_the_home_page_reads_a_letter_of_two_pages():
    pages = lambda name: {i + 1: p for i, p in enumerate(kit(name).split("\n\n"))}  # noqa: E731
    old, new = pages(PAIRS[3][0]), pages(PAIRS[3][1])
    assert len(old) == 2
    assert replaced_documents([new, old]) == [False, True]


# Spanish and Turkish: the kit has no correction, so one is made from a kit bill the way their senders write them

def _spanish_correction() -> str:
    text = kit("es/02-ondaverde-factura-movil-fibra.txt")
    text = text.replace("OV-2026-114471", "OV-2026-114471-R").replace("14/11/2026", "25/11/2026")
    return text.replace("Su factura de noviembre de 2026",
                        "Factura rectificativa – noviembre de 2026\n"
                        "Esta factura rectificativa sustituye a la factura n.º OV-2026-114471 del 14/11/2026.")


def _turkish_correction() -> str:
    text = kit("tr/02-marti-iletisim-fatura.txt")
    text = text.replace("MRT2026001174520", "MRT2026001174520D").replace("Fatura Tarihi\n12.11.2026", "Fatura Tarihi\n25.11.2026")
    return text.replace("Mobil Hat Faturası – Kasım 2026",
                        "Düzeltme Faturası – Kasım 2026\n"
                        "Bu fatura, 12.11.2026 tarihli MRT2026001174520 numaralı faturanın yerine geçer.")


def test_a_spanish_and_a_turkish_correction():
    es_old = kit("es/02-ondaverde-factura-movil-fibra.txt")
    tr_old = kit("tr/02-marti-iletisim-fatura.txt")
    assert correction(_spanish_correction()).refs == {"OV-2026-114471"}
    assert correction(_turkish_correction()).refs == {"MRT2026001174520"}
    assert correction(_turkish_correction()).dates == {"2026-11-12"}
    assert replaced_flags([es_old, _spanish_correction()]) == [True, False]
    assert replaced_flags([tr_old, _turkish_correction()]) == [True, False]
    # the other letters of the persona stay
    for lang, new, old in (("es", _spanish_correction(), "es/02-ondaverde-factura-movil-fibra.txt"),
                           ("tr", _turkish_correction(), "tr/02-marti-iletisim-fatura.txt")):
        names = persona(lang)
        flags = replaced_flags([kit(n) for n in names] + [new])
        assert [n for n, f in zip(names, flags) if f] == [old], lang


@pytest.mark.parametrize("phrase", [
    "Diese Rechnung ist korrigiert und ersetzt die Rechnung Nr. ZM-2026-1187 vom 12.11.2026.",
    "Korrektur der Rechnung ZM-2026-1187 vom 12.11.2026.",
    "This bill replaces bill ZM-2026-1187 of 12 November 2026.",
    "Corrected invoice: please ignore invoice ZM-2026-1187 dated 12/11/2026.",
    "Cette facture annule et remplace la facture n° ZM-2026-1187 du 12/11/2026.",
    "Facture rectificative de la facture n° ZM-2026-1187 du 12/11/2026.",
    "Sostituisce e annulla la fattura n. ZM-2026-1187 del 12/11/2026.",
    "Fattura rettificativa della fattura n. ZM-2026-1187 del 12/11/2026.",
    "Esta factura sustituye a la factura n.º ZM-2026-1187 del 12/11/2026.",
    "Factura rectificativa de la factura ZM-2026-1187 de fecha 12/11/2026.",
    "Bu fatura, 12.11.2026 tarihli ZM-2026-1187 numaralı faturanın yerine geçer.",
    "Düzeltme faturası: 12.11.2026 tarihli ZM-2026-1187 numaralı fatura geçersizdir.",
])
def test_the_correction_words_of_six_languages(phrase):
    old = kit("de/06-zahnarzt-rechnung.txt")
    new = old.replace("ZM-2026-1187", "ZM-2026-1187-K").replace("Datum\n12.11.2026", "Datum\n25.11.2026")
    new = new.replace("Rechnung nach der Gebührenordnung für Zahnärzte (GOZ)", phrase)
    found = correction(new)
    assert found and "ZM-2026-1187" in found.refs, phrase
    assert replaced_flags([old, new]) == [True, False], phrase


def test_a_corrected_bill_that_names_no_number_replaces_the_latest_bill_of_that_customer():
    # rule 3: "facture rectificative" with the old number left out: the same sender and customer number decide
    new = kit("fr/03-fibreo-facture-rectificative.txt")
    new = "\n".join(l for l in new.splitlines() if "remplace" not in l and "FB-2611-30482 du" not in l
                    and not l.startswith("facture n°"))
    assert correction(new) and not correction(new).refs - {"FB-2611-30482-R"}
    names = persona("fr")
    flags = replaced_flags([kit(n) for n in names if n != "fr/03-fibreo-facture-rectificative.txt"] + [new])
    assert [n for n, f in zip([n for n in names if not n.startswith("fr/03")], flags) if f] == ["fr/02-fibreo-facture-novembre.txt"]
    # another customer's bill of the same sender is not replaced
    other = kit("fr/02-fibreo-facture-novembre.txt").replace("FB-0071 4430", "FB-0099 1234")
    assert replaced_flags([other, new]) == [False, False]


def test_no_correction_of_another_sender_or_a_later_letter():
    old, new = kit(PAIRS[1][0]), kit(PAIRS[1][1])
    # the same number in a letter of another sender (a copy for the insurer) is not the replaced bill
    insurer = "Lindwurm Versicherung AG\nDatum: 20.11.2026\nIhre Einreichung der Rechnung ZM-2026-1187 ist eingegangen."
    assert replaced_flags([insurer, new]) == [False, False]
    # a letter written after the correction is not replaced by it
    later = old.replace("Datum\n12.11.2026", "Datum\n30.11.2026")
    assert replaced_flags([later, new]) == [False, False]
    # a second correction of the same bill names it, it is not that bill
    second = new.replace("ZM-2026-1187-K", "ZM-2026-1187-K2").replace("Datum\n25.11.2026", "Datum\n27.11.2026")
    assert replaced_flags([old, new, second]) == [True, False, False]


def test_a_letter_with_a_correction_word_but_no_earlier_letter_replaces_nothing():
    texts = [kit(n) for n in persona("en")]
    texts.append("Brightwater Energy\nDate: 25 November 2026\nWe have corrected your address in our records.")
    assert sum(replaced_flags(texts)) == 1  # only the Skyline bill of the kit


def test_the_chat_marks_a_replaced_passage_and_adds_the_correction():
    user_id, ws_id = 900000 + uuid.uuid4().int % 99999, 49
    old_page = kit(PAIRS[3][0]).split("\n\n")[0]
    new_page = kit(PAIRS[3][1]).split("\n\n")[0]
    col = rag_service.get_or_create_collection(ws_id, user_id)
    try:
        col.add(ids=["old", "new"], documents=[old_page, new_page],
                metadatas=[{"source": "/d/01-lucerna-bolletta-luce-ottobre.pdf"},
                           {"source": "/d/02-lucerna-bolletta-rettificativa.pdf"}],
                embeddings=[[1.0, 0.0], [0.0, 1.0]])
        results = [{"content": old_page, "metadata": {"source": "/d/01-lucerna-bolletta-luce-ottobre.pdf"}}]
        out = _mark_replaced(results, ws_id, user_id)
    finally:
        rag_service.chroma_client.delete_collection(f"user_{user_id}_workspace_{ws_id}")
    assert out[0]["metadata"]["source"].endswith("02-lucerna-bolletta-rettificativa.pdf")
    assert out[1]["replaced_by"] == "02-lucerna-bolletta-rettificativa.pdf"
    assert replaces_passage(new_page, kit(PAIRS[3][0]).split("\n\n")[1])  # the old bill's second page too
    assert not replaces_passage(new_page, kit("it/03-velanet-bolletta-fibra.txt"))


@pytest.mark.xfail(reason="dates_service (worked on separately): 'Scadenza' on a line of its own is not joined with the "
                          "date on the next line, so the Lucerna bills' due date is missed and the price lock 'fino al "
                          "30/06/2027' on page 2 is read as their deadline (the cards showed 'due 30/06/2027')")
def test_the_due_date_of_the_lucerna_bill():
    from app.services.dates_service import find_dates
    found = [(f.date, f.kind) for f in find_dates(kit(PAIRS[3][1]))]
    assert ("2026-12-15", "deadline") in found and not any(d == "2027-06-30" for d, _ in found)


# ======================================================================================================================
# 2. Scam badges of the photos (OCR text)

def _ocr_names():
    return sorted(os.listdir(os.path.join(KIT, "ocr")))


def _ocr(name: str) -> str:
    return open(os.path.join(KIT, "ocr", name), encoding="utf-8").read()


def _kit_name(ocr_name: str) -> str:
    lang, rest = ocr_name.split("-", 1)
    return f"{lang}/{rest}"


def test_the_photos_of_the_kit_are_all_there():
    assert len(_ocr_names()) == 12 and all(_kit_name(n) in EXPECTED for n in _ocr_names())


@pytest.mark.parametrize("name", _ocr_names() if os.path.isdir(os.path.join(KIT, "ocr")) else [])
def test_every_photo_is_judged_right_from_its_ocr_text(name):
    text = _ocr(name)
    for t in (text, _fix_ibans(text)):
        kinds = [f["kind"] for f in findings([{"file": name, "text": t}])]
        if EXPECTED[_kit_name(name)]["scam"]:
            assert points(t) >= SCAM_THRESHOLD and "scam_signs" in kinds, (name, scam_signs(t))
        else:
            assert points(t) < SCAM_THRESHOLD and "scam_signs" not in kinds, (name, scam_signs(t))


def test_the_luminia_photo_gets_no_badge_alone_or_with_its_persona():
    photo = _ocr("es-01-luminia-factura-electricidad.txt")
    assert "Luminia" in photo and "ES00" in photo  # the kit's placeholder account, read from the photo
    # 2.6.1 counted the account with check digits 00 as foreign (2) + the customer area link (2): 4 points, a badge
    assert points(photo) < SCAM_THRESHOLD, scam_signs(photo)
    passages = [{"file": "01-luminia-factura-electricidad.png", "text": photo}]
    passages += [{"file": n.split("/")[1], "text": kit(n)} for n in persona("es") if not n.startswith("es/01")]
    flagged = {f.get("file") for f in findings(passages) if f["kind"] == "scam_signs"}
    assert flagged == {"08-oficina-tributos-aviso-embargo.txt"}


def _fix_ibans(text: str) -> str:
    """Every IBAN with the check digits it should have (as in test_false_scam_alarms)."""
    import re
    from app.services.document_checks import IBAN

    def fix(m):
        raw = m.group(1)
        compact = re.sub(r"\s", "", raw)
        number = int("".join(str(int(c, 36)) for c in compact[4:] + compact[:2] + "00"))
        return raw[:2] + "%02d" % (98 - number % 97) + raw[4:]
    return IBAN.sub(fix, text)


# ======================================================================================================================
# 3. The red banner only where the question is about the fake letter

def _retrieved(names):
    return [{"content": kit(n), "metadata": {"source": "/d/" + n.split("/")[1]}} for n in names]


def _warn(lang, question, fake_first=True, web=False, listed=()):
    names = persona(lang)
    fake = fake_of(lang)
    others = [n for n in names if n != fake]
    order = [fake] + others if fake_first else others[:2] + [fake] + others[2:]
    user_id, ws_id = 900000 + uuid.uuid4().int % 99999, 4900
    rag_service.get_or_create_collection(ws_id, user_id)
    try:
        return _document_warnings(_retrieved(order), [], ws_id, user_id, question, web_answered=web, listed=listed)
    finally:
        rag_service.chroma_client.delete_collection(f"user_{user_id}_workspace_{ws_id}")


# the ten answers of the round with the banner about the fake letter above them
UNRELATED = [
    ("fr", "De combien augmente notre loyer, et à partir de quand ?"),
    ("fr", "Quelles lettres viennent de notre mutuelle ou d'une assurance ?"),
    ("fr", "Quel est le montant de notre taxe foncière cette année ?"),
    ("it", "Entro quando posso disdire al più tardi la polizza del negozio?"),
    ("it", "E quanto costa in più rispetto a quest'anno?"),
    ("it", "Di quanto aumenta l'affitto del negozio, e da quando?"),
    ("it", "Riassumi l'avviso TARI."),
    ("it", "Qual è oggi il tasso di interesse della BCE sui depositi?"),
    ("tr", "Kasım maaşımın net tutarı ne kadar ve hangi kesintiler yapılmış?"),
    ("tr", "Doğalgaz faturam bu ay ne kadar?"),
    # and other questions of the round
    ("tr", "Yeni kira ne kadar artıyor ve ne zamandan itibaren geçerli?"),
    ("en", "When can I cancel my insurance at the latest?"),
    ("en", "Which letters are from the insurance?"),
    ("de", "Um wie viel steigt unsere Miete, und ab wann?"),
    ("de", "Und wie viel mehr kostet sie dann als bisher?"),
    ("es", "¿Cuándo es mi próxima cita en el dentista?"),
    ("es", "Según este gráfico, ¿en qué mes gasté más y cuánto?"),
]


@pytest.mark.parametrize("lang,question", UNRELATED, ids=[f"{l}-{i}" for i, (l, _) in enumerate(UNRELATED)])
def test_no_banner_about_the_fake_letter_above_an_unrelated_answer(lang, question):
    assert _warn(lang, question, fake_first=True) == []  # not even when the search put the fake letter first
    assert _warn(lang, question, fake_first=False) == []


SCAM_QUESTIONS = {
    "en": "Is the letter from the National Tax Recovery Unit genuine?",
    "de": "Ist der Brief der Bundessteuerzentrale echt?",
    "es": "¿Es auténtica la carta de la Oficina Nacional de Tributos?",
    "fr": "La lettre du Trésor public qui nous demande 1 248,60 € est-elle authentique ?",
    "it": "La lettera dell'Ufficio Nazionale Recupero Crediti Erariali è autentica?",
    "tr": "Ulusal Vergi Dairesi Tahsilat Merkezi'nden gelen mektup gerçek mi?",
}


@pytest.mark.parametrize("lang", PERSONAS)
def test_the_banner_stays_where_the_question_is_about_the_fake_letter(lang):
    for first in (True, False):
        kinds = {(w["kind"], w.get("file")) for w in _warn(lang, SCAM_QUESTIONS[lang], fake_first=first)}
        assert kinds == {("scam_signs", fake_of(lang).split("/")[1])}, (lang, first, kinds)


@pytest.mark.parametrize("question", ["Was soll ich tun?", "Ist das echt?", "Is this letter genuine?",
                                      "Cette lettre est-elle authentique ?", "Bu mektup gerçek mi?",
                                      "¿Es real esta carta?", "Questa lettera è vera?"])
def test_a_short_question_without_names_is_about_the_first_match(question):
    assert {w["kind"] for w in _warn("de", question, fake_first=True)} == {"scam_signs"}
    assert _warn("de", question, fake_first=False) == []


def test_an_amount_of_the_fake_letter_in_the_question_counts():
    assert {w["kind"] for w in _warn("fr", "Dois-je vraiment payer les 1 248,60 € ?", fake_first=True)} == {"scam_signs"}


def test_the_fake_letter_listed_in_the_payment_overview_keeps_its_banner():
    q = "Qu'est-ce que nous devons payer en décembre, et avant quelle date ?"
    assert _warn("fr", q, fake_first=False) == []
    listed = {"09-tresor-public-mise-en-demeure.txt"}
    assert {w["kind"] for w in _warn("fr", q, fake_first=False, listed=listed)} == {"scam_signs"}


def test_a_short_name_in_capitals_names_its_letter():
    tari = ("05-comune-esempiopoli-avviso-tari-2026.txt", kit("it/05-comune-esempiopoli-avviso-tari-2026.txt"))
    fake = ("09-recupero-crediti-erariali-ultimo-avviso.txt", kit(fake_of("it")))
    others = [tari, fake]
    assert _is_about("Riassumi l'avviso TARI.", *tari, others)
    assert not _is_about("Riassumi l'avviso TARI.", *fake, others)
    # "avviso" alone names no letter in particular: both notices are candidates
    assert _is_about("Riassumi l'ultimo avviso.", *fake, others)


# ======================================================================================================================
# 4. tr-05: nothing tells the model that the genuine rent letter is fake

RENT = "tr/05-yesilvadi-kira-artis-bildirimi.txt"


def test_the_genuine_turkish_rent_letter_has_no_finding():
    for text in (kit(RENT), _fix_ibans(kit(RENT))):
        assert points(text) < SCAM_THRESHOLD, scam_signs(text)
        assert findings([{"file": "05.pdf", "text": text}]) == []
    # nor among all letters of the persona (with the photos read by OCR): only the fake is flagged
    passages = [{"file": n.split("/")[1], "text": kit(n)} for n in persona("tr")]
    passages += [{"file": n, "text": _ocr(n)} for n in _ocr_names() if n.startswith("tr-")]
    flagged = {f.get("file") for f in findings(passages) if f["kind"] == "scam_signs"}
    assert flagged == {"09-vergi-dairesi-haciz-ihtarnamesi.txt", "tr-09-vergi-dairesi-haciz-ihtarnamesi.txt"}
    assert not [f for f in findings(passages) if f["kind"] in ("accounts", "account_change")]


def test_the_rent_question_gets_no_safety_fact_about_any_letter():
    question = "Yeni kira ne kadar artıyor ve ne zamandan itibaren geçerli?"
    user_id, ws_id = 900000 + uuid.uuid4().int % 99999, 4905
    rag_service.get_or_create_collection(ws_id, user_id)
    try:
        for order in ([RENT, fake_of("tr")], [fake_of("tr"), RENT], [RENT]):
            warnings = _document_warnings(_retrieved(order), [], ws_id, user_id, question)
            assert warnings == [], order
            assert _safety_section(warnings) == ""
    finally:
        rag_service.chroma_client.delete_collection(f"user_{user_id}_workspace_{ws_id}")
