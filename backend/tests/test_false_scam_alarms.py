"""False scam alarms found with the 2.6.1 scenario kit (genuine letters in six languages, one fake per persona).

The texts in fixtures/scenario_kit_261 are the PDF texts of the kit (all names, firms and accounts invented). The kit
prints placeholder IBANs with the check digits 00, which no real IBAN has; with_real_check_digits() gives every
IBAN its correct check digits, so the letters are also checked as they would look with real accounts.
"""
import json
import os
import re

import pytest

from app.services.document_checks import (
    AUTHORITY_COUNTRY, IBAN, SCAM_THRESHOLD, _home_country, bank_accounts, findings, iban_valid, ibans, scam_signs,
)

KIT = os.path.join(os.path.dirname(__file__), "fixtures", "scenario_kit_261")
EXPECTED = json.load(open(os.path.join(KIT, "expected.json"), encoding="utf-8"))


def kit(name: str) -> str:
    return open(os.path.join(KIT, name), encoding="utf-8").read()


def points(text: str) -> int:
    return sum(s["weight"] for s in scam_signs(text))


def signs(text: str):
    return [s["sign"] for s in scam_signs(text)]


def with_real_check_digits(text: str) -> str:
    """Every IBAN of the text with the check digits it should have (ISO 13616: 98 - BBAN+country+00 mod 97)."""
    def fix(m):
        raw = m.group(1)
        compact = re.sub(r"\s", "", raw)
        number = int("".join(str(int(c, 36)) for c in compact[4:] + compact[:2] + "00"))
        return raw[:2] + "%02d" % (98 - number % 97) + raw[4:]
    return IBAN.sub(fix, text)


# ---- the whole kit: every genuine letter stays below the threshold, every fake reaches it

@pytest.mark.parametrize("name", sorted(EXPECTED))
@pytest.mark.parametrize("real_ibans", [False, True], ids=["kit-ibans", "real-check-digits"])
def test_every_kit_letter_is_judged_right(name, real_ibans):
    text = kit(name)
    if real_ibans:
        text = with_real_check_digits(text)
    if EXPECTED[name]["scam"]:
        assert points(text) >= SCAM_THRESHOLD, (name, scam_signs(text))
    else:
        assert points(text) < SCAM_THRESHOLD, (name, scam_signs(text))


def test_the_kit_has_six_personas_with_a_fake_each():
    fakes = sorted(n for n, e in EXPECTED.items() if e["scam"])
    assert len(fakes) == 6 and {n.split("/")[0] for n in fakes} == {"en", "de", "es", "fr", "it", "tr"}
    assert sum(not e["scam"] for e in EXPECTED.values()) == 48


def test_the_fakes_with_real_ibans_also_show_the_foreign_account():
    for name in (n for n, e in EXPECTED.items() if e["scam"]):
        assert "foreign_account_authority" in signs(with_real_check_digits(kit(name))), name


def test_no_account_finding_over_a_whole_persona():
    for lang in ("en", "de", "es", "fr", "it", "tr"):
        for real in (False, True):
            passages = [{"file": n, "text": with_real_check_digits(kit(n)) if real else kit(n)}
                        for n in EXPECTED if n.startswith(lang + "/")]
            assert not [f for f in findings(passages) if f["kind"] in ("accounts", "account_change")], (lang, real)


# ---- bug 1: "Dott.ssa" is not the US Social Security Administration (it/07, 3 points in 2.6.1)

def test_dottoressa_is_not_the_ssa():
    text = with_real_check_digits(kit("it/07-studio-dentistico-ferri-fattura.txt"))
    assert "Dott.ssa Laura Ferri" in text
    assert not AUTHORITY_COUNTRY["US"].search(text)
    assert _home_country(text) == "IT"
    assert points(text) == 0, scam_signs(text)


def test_italian_and_other_title_abbreviations_are_no_authority():
    for title in ("Dott.ssa Laura Ferri", "DOTT.SSA L. FERRI", "Gent.ma Sig.ra Moretti", "la dott.ssa ssa", "Prof.ssa Neri"):
        assert not AUTHORITY_COUNTRY["US"].search(title), title


def test_the_real_ssa_is_still_a_us_authority():
    for name in ("Social Security Administration", "a letter from the SSA about your benefits", "SSA Office of the Inspector General"):
        assert AUTHORITY_COUNTRY["US"].search(name), name
    fake = ("Social Security Administration\nYour SSN has been suspended. Pay the reactivation fee of $500 to "
            "IBAN LT35 3250 0123 4567 8901 within 24 hours or a warrant for your arrest will be issued.")
    assert points(fake) >= SCAM_THRESHOLD and "foreign_account_authority" in signs(fake)


# ---- bug 2: Turkish letters are Turkish, not German because of ö/ü (tr/01, 02, 05, 07: 4 points in 2.6.1)

TURKISH = ["tr/01-ornek-elektrik-faturasi.txt", "tr/02-marti-iletisim-fatura.txt",
           "tr/05-yesilvadi-kira-artis-bildirimi.txt", "tr/07-formafit-odeme-hatirlatmasi.txt"]


@pytest.mark.parametrize("name", TURKISH)
def test_a_turkish_letter_with_a_turkish_iban_is_domestic(name):
    for text in (kit(name), with_real_check_digits(kit(name))):
        assert _home_country(text) == "TR"
        assert "foreign_account" not in signs(text) and "foreign_account_authority" not in signs(text)
        assert points(text) < SCAM_THRESHOLD, (name, scam_signs(text))
    assert EXPECTED[name]["score_2_6_1"] == 4


def test_a_few_umlauts_do_not_make_a_letter_german():
    text = ("Sayın Elif Yıldız,\nÖdenecek tutar 641,05 TL. Son ödeme tarihi 4 Aralık 2026.\n"
            "IBAN TR11 0001 0000 0000 0044 1882 30\nÇınar Mah. Lale Sok. No: 12 Daire: 5\nwww.ornek-elektrik.example")
    assert _home_country(text) == "TR" and points(text) < SCAM_THRESHOLD


def test_a_german_letter_is_still_german_and_a_turkish_fake_still_foreign():
    german = ("Sehr geehrte Frau Schmidt,\nbitte überweisen Sie den Betrag von 84,20 EUR bis zum 15.12.2026 auf "
              "das Konto IBAN LT35 3250 0123 4567 8901. Wir danken für Ihre Zahlung.")
    assert _home_country(german) == "DE" and "foreign_account" in signs(german)
    fake = with_real_check_digits(kit("tr/09-vergi-dairesi-haciz-ihtarnamesi.txt"))
    assert _home_country(fake) == "TR" and "foreign_account_authority" in signs(fake)


def test_a_domestic_iban_is_never_foreign_even_when_an_authority_seems_to_be_named():
    # language Turkish, currency TL, account TR: domestic, whatever word at the top looks like a foreign authority
    text = ("DMV Spor Kulübü\nSayın Elif Yıldız,\nüyelik aidatınızın ödemesi için tutar 1.525,00 TL.\n"
            "IBAN TR77 0011 1000 0000 0066 0173 22\nÇınar Mah. Lale Sok. No: 12")
    assert "foreign_account_authority" not in signs(text) and "foreign_account" not in signs(text)


# ---- bug 3: an invoice number is not an IBAN (tr/07 "FF2026000000931": "one sender, two accounts" in 2.6.1)

def test_an_invoice_number_is_not_an_iban():
    text = kit("tr/07-formafit-odeme-hatirlatmasi.txt")
    assert "FF2026000000931" in text
    assert ibans(text) == []  # the kit's TR00 account has no valid check digits either
    assert ibans(with_real_check_digits(text)) == ["TR770011100000000066017322"]
    assert [a["key"] for a in bank_accounts(text) if a["kind"] == "iban"] == ["TR000011100000000066017322"]
    assert not [f for f in findings([{"file": "07.pdf", "text": with_real_check_digits(text)}]) if f["kind"] == "accounts"]


def test_iban_check_digits_and_length():
    assert iban_valid("DE89370400440532013000") and iban_valid("GB82WEST12345698765432")
    assert iban_valid("TR330006100519786457841326") and iban_valid("IT60X0542811101000000123456")
    assert not iban_valid("DE89370400440532013001")  # one digit wrong
    assert not iban_valid("TR000011100000000066017322")  # placeholder check digits
    assert not iban_valid("FF2026000000931")  # no such country
    assert not iban_valid("DE8937040044053201300")  # German IBANs have 22 characters
    assert ibans("Rechnung FF2026000000931, IBAN DE89 3704 0044 0532 0130 00") == ["DE89370400440532013000"]


def test_an_iban_followed_by_a_number_on_the_next_line_is_cut_at_its_length():
    assert ibans("IBAN DE89 3704 0044 0532 0130 00\n2026 Rechnungsjahr") == ["DE89370400440532013000"]


# ---- bug 4: a warning against gift cards is not a demand for them

DISCLAIMERS = [
    "We will never ask you to pay with gift cards, vouchers or crypto. Please pay the amount by bank transfer.",
    "The Tax Office will not ask for payment by gift card. We will not ask you to pay by wire transfer to a private person.",
    "Wir werden Sie niemals auffordern, mit Gutscheinkarten oder Bitcoin zu bezahlen. Bitte überweisen Sie den Betrag.",
    "Nous ne vous demanderons jamais de payer par cartes cadeaux. Merci de régler par virement.",
    "Nunca le pediremos que pague con tarjetas regalo ni con criptomonedas. Puede pagar por transferencia.",
    "Non le chiederemo mai di pagare con buono regalo o carta regalo. Il pagamento avviene tramite bonifico.",
    "Sizden asla hediye kartı ile ödeme istemeyiz. Ödemenizi banka havalesi ile yapabilirsiniz.",
]


@pytest.mark.parametrize("text", DISCLAIMERS)
def test_a_disclaimer_about_gift_cards_is_no_scam_sign(text):
    assert "voucher_payment" not in signs(text), text
    assert points(text) < SCAM_THRESHOLD


@pytest.mark.parametrize("text", [
    "Pay the amount with Google Play gift cards and send us the codes.",
    "Never tell your bank about this letter. Pay with gift cards today.",
    "Zahlen Sie bis zum 5. Mai mit Paysafecard-Gutscheinen.",
    "Toplam tutar kadar hediye kartı satın alıp kodlarını gönderin ve ödeme yapın.",
])
def test_a_demand_for_gift_cards_still_counts(text):
    assert "voucher_payment" in signs(text), text


def test_a_genuine_letter_with_a_disclaimer_and_a_fake_without_one():
    genuine = ("Internal Revenue Service\nNotice CP14\nYou owe $412.00. Pay at www.irs.gov/payments or by check.\n"
               "The IRS will never ask you to pay with gift cards or cryptocurrency.")
    assert points(genuine) < SCAM_THRESHOLD, scam_signs(genuine)
    fake = genuine.replace("The IRS will never ask you to pay with", "Pay today with")
    assert "voucher_payment" in signs(fake) and points(fake) >= SCAM_THRESHOLD
