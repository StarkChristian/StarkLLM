"""Which way the money of a letter goes: something to pay, or money the sender pays to the user (a refund, a credit).

Quality review, 30 Nov 2026 (A8): "Ihr Guthaben von 123,45 EUR erstatten wir Ihnen bis zum 15.12.2026" was listed as a
payment due, with an order to the model to name it. Rules for the ten languages; the Arabic, Persian, Chinese and
Japanese words are data (locale_data/<code>.json, "payments": incoming, incoming_label, not_incoming, owed, debit).

A sentence counts as incoming money only when nothing in it asks for money or names the due day of a payment ("Die
Kaution von 500 EUR ist bis 15.12. fällig und wird bei Auszug erstattet", "Bitte erstatten Sie uns ..."). When in doubt
the date stays a payment: a payment shown that is none costs a look at the letter, a payment missed costs money.
"""
import re
from typing import Dict, Optional, Tuple

from app.services.locale_rules import PAYMENTS as _DATA, normalize_digits


def _words(words: str, key: str) -> str:
    more = f"|(?:{_DATA[key]})" if _DATA.get(key) else ""
    return rf"(?<!\w)(?:{words})(?!\w){more}"


# the money comes to the user, said by a verb ("erstatten wir", "will be refunded", "nous vous rembourserons")
_INCOMING = _words(
    # German
    r"(?:rück)?erstatten wir|(?:überweisen|zahlen|vergüten|schreiben) wir (?:ihnen|ihrem konto|das guthaben|auf ihr konto)|"
    r"wir (?:(?:rück)?erstatten|überweisen ihnen|zahlen ihnen|vergüten ihnen|schreiben ihnen|schreiben ihrem konto)|"
    r"(?:rück|zurück)?erstattet|gutgeschrieben|ausgezahlt|auszahlung\w*|auf ihr konto|ihnen (?:\S+ ){0,6}überwiesen|"
    r"zurücküberwiesen|"
    # English
    r"(?:we|will|shall|to be|been|being|is|are) (?:\w+ ){0,2}refund(?:ed|ing)?|refunded|reimbursed|"
    r"(?:we(?:['’]ll| will| shall)? )(?:\w+ )?(?:refund|reimburse|repay you|pay you|credit (?:you|your))|"
    r"credited to (?:you|your)|paid (?:out )?to you|due to you|you(?:['’]ll| will) (?:receive|get) (?:a |your |the )?"
    r"(?:\w+ )?(?:refund|rebate|reimbursement)|"
    # Spanish
    r"(?:le|les|te|se le) (?:devolver|reembolsar|ingresar)\w+|le abonaremos|(?:será|serán) (?:devuelt|reembolsad)\w+|"
    r"(?:será|serán) (?:ingresad|abonad)\w+ en su cuenta|devolveremos|reembolsaremos|a su favor|"
    # French
    r"vous (?:rembours|restitu|crédit|vers)(?:erons|ons)|vous (?:sera|seront) (?:\w+ )?(?:remboursé|versé|crédité|restitué)\w*|"
    r"(?:sera|seront) (?:\w+ )?(?:remboursé|restitué)\w*|en votre faveur|sur votre compte|"
    # Italian
    r"(?:le|vi) (?:rimborseremo|accrediteremo|restituiremo|verseremo)|(?:sarà|verrà|saranno|verranno) (?:\w+ )?"
    r"(?:rimborsat|accreditat|restituit)\w|rimborseremo|accrediteremo|a (?:suo|vostro) favore|"
    # Turkish
    r"iade (?:edilecek|edeceğiz|ediyoruz|edilmiş|edilir)\w*|hesab[ıi]n[ıi]za (?:\S+ ){0,4}(?:yat[ıi]r|aktar|öden|havale|iade)\w*|"
    r"size (?:\S+ )?(?:öden|iade)\w*|taraf[ıi]n[ıi]za (?:\S+ ){0,2}(?:iade|öden)\w*", "incoming")

# the label of an amount that comes to the user ("Guthaben: 123,45 EUR", "Refund £50.00"); only right before the amount
_LABEL = _words(
    r"guthaben|gutschrift\w*|(?:steuer|rück)?erstattung(?:sbetrag)?|rückvergütung|"
    r"refund(?: amount)?|credit (?:note|balance)|tax refund|rebate|"
    r"reembolso|devolución|importe a devolver|saldo a su favor|a devolver|abono|"
    r"remboursement|avoir|trop[- ](?:perçu|versé)|solde créditeur|"
    r"rimborso|nota di credito|accredito|credito a suo favore|"
    r"iade(?: tutar[ıi])?|alacak bakiyesi", "incoming_label")

# "keine Erstattung", "non-refundable"
_NOT_INCOMING = _words(
    r"keine?\w* (?:\w+ )?(?:erstattung\w*|gutschrift\w*|guthaben|auszahlung\w*)|nicht (?:\w+ )?(?:erstattet|ausgezahlt|gutgeschrieben)|"
    r"non[- ]?refundable|no refunds?|not (?:be )?(?:refunded|refundable|reimbursed)|"
    r"no (?:se )?(?:le )?(?:reembols|devolver)\w+|sin (?:derecho a )?(?:reembolso|devolución)|"
    r"non[- ]remboursable\w*|(?:pas|aucun) (?:\w+ )?rembours\w+|"
    r"non (?:è |sarà |verrà )?rimborsa\w+|nessun rimborso|iade edil(?:mez|meyecek)\w*", "not_incoming")

# a demand or the due day of a payment: such a sentence is never incoming money
_OWED = _words(
    # German
    r"zahlen sie|überweisen sie|begleichen sie|entrichten sie|bitte (?:\S+ ){0,5}(?:zahlen|bezahlen|überweisen|begleichen|entrichten)|"
    r"zu (?:be)?zahlen\w*|zu überweisen\w*|zu begleichen\w*|zu entrichten\w*|zu erstatten\w*|zurückzuzahlen\w*|zurückzahlen|zahlbar|"
    r"nachzahl\w*|(?:be)?zahlen müssen|müssen (?:sie )?(?:\S+ ){0,6}(?:be)?zahlen|fällig\w*|überfällig\w*|offene\w*|restbetrag|"
    r"erstatten sie|erstattungsforderung\w*|rückforder\w*|hinterleg\w*|zahlung bis|zahlungsfrist|zahlungsziel|abzüglich|abzgl\.?|"
    r"verrechne\w*|verrechnung|dauerauftrag|"
    # English
    r"please (?:\w+ ){0,3}(?:pay|return|repay)|pay by|(?:must|have to|need to|should) (?:\w+ )?(?:pay|be paid|repay)|payable|"
    r"amount due|due(?! to you)|overdue|outstanding|less (?:a |the )?(?:credit|refund)|you owe|standing order|"
    # Spanish
    r"pague|abone|ingrese|pagar|pagadero\w*|debe (?:pagar|abonar|devolver)|deberá|vence|vencimiento|menos (?:el )?abono|reintegre|"
    # French
    r"veuillez|merci de|payer|régler|à verser|à rembourser|nous rembourser|rembourser (?:la|cette) somme|devez|exigible|"
    r"échéance|déduction|"
    # Italian
    r"pagare|paghi|versare|saldare|pagabile|scadenza|scade|dovut\w|deve|restituire|al netto|"
    # Turkish
    r"ödeyiniz|ödemeniz|ödemelisiniz|ödenmeli\w*|ödenmesi gerek\w*|yatırınız|yatırmanız|borc\w*|borç\w*|son ödeme\w*|vade\w*|"
    r"iade ediniz|iade etmeniz", "owed")

# a direct debit: on its day the money is taken, nobody is late
_DEBIT = _words(
    r"abgebucht|abbuch\w*|eingezogen|einzug|einzugs\w*|einziehen|lastschrift\w*|"
    r"direct debit\w*|debited|will be (?:charged|taken)|"
    r"prélev\w+|domicili\w+|cargo en (?:su )?cuenta|cargaremos|"
    r"addebit\w+|otomatik ödeme\w*|hesab[ıi]n[ıi]zdan|tahsil edil\w*", "debit")

INCOMING = re.compile(_INCOMING, re.IGNORECASE)
NOT_INCOMING = re.compile(_NOT_INCOMING, re.IGNORECASE)
OWED = re.compile(_OWED, re.IGNORECASE)
DEBIT = re.compile(_DEBIT, re.IGNORECASE)
# a refund label right before an amount, with the little words and the sign between them
_LABEL_BEFORE = re.compile(
    rf"(?:{_LABEL})(?:\s*\([^)\n]{{0,20}}\))?(?:\s+(?:von|in höhe von|beträgt|über|of|amounts to|is|de|est de|es de|di|è di|"
    rf"sağlanan))?\s*[:=：は为]?\s*[-−]?$", re.IGNORECASE)
_MINUS_BEFORE = re.compile(r"(?:^|[\s:(])[-−]$")


def amount_value(amount: Optional[str]) -> Optional[Tuple[str, str]]:
    """(value, currency) of an amount as the rules write it: "1.234,56 EUR" -> ("1234.56", "EUR"); None when there is
    none. Two amounts are the same when these are, never because one text stands inside the other ("2,00 EUR" in
    "112,00 EUR", A10)."""
    from app.services.dates_service import AMOUNT, amount_parts, parse_number
    text = normalize_digits(amount or "").strip()
    number, _, code = text.rpartition(" ")
    if re.fullmatch(r"[A-Z]{3}", code) and parse_number(number, code):
        return parse_number(number, code), code
    m = AMOUNT.search(text)
    value = amount_parts(m)[1:] if m else None
    return value if value and value[0] else None


def _labelled(text: str, amount: Optional[str]) -> bool:
    """The amount stands right behind a refund label, or with a minus sign of its own ("Saldo: -50,00 EUR")."""
    from app.services.dates_service import AMOUNT, amount_parts
    wanted = amount_value(amount)
    if not wanted:
        return False
    for m in AMOUNT.finditer(text):
        if amount_parts(m, text)[1:] == wanted:
            before = text[max(0, m.start() - 70):m.start()]
            if _LABEL_BEFORE.search(before) or _MINUS_BEFORE.search(before):
                return True
    return False


def is_incoming(text: Optional[str], amount: Optional[str] = None, page: Optional[str] = None) -> bool:
    """The sentence is about money the user gets. amount: the amount read from it; page: the whole page or letter,
    for a sentence that names no direction itself ("Der Betrag kommt bis zum 15.12.2026" below "Guthaben: 123,45 EUR")."""
    text = normalize_digits(text)
    if not text or NOT_INCOMING.search(text) or OWED.search(text) or DEBIT.search(text):
        return False
    if INCOMING.search(text) or _labelled(text, amount):
        return True
    page = normalize_digits(page)
    return bool(page and amount and not OWED.search(page) and not DEBIT.search(page) and not NOT_INCOMING.search(page)
                and _labelled(page, amount))


def is_debit(text: Optional[str]) -> bool:
    """The sentence announces a direct debit."""
    return bool(DEBIT.search(normalize_digits(text)))


def date_is_incoming(d: Dict) -> bool:
    """A date of a letter (find_dates, facts_service or the chat's list) on which the user gets money. The flag
    "incoming", set where the whole page is known, counts; else the sentence of the date decides."""
    if d.get("kind") not in ("payment", "deadline") or d.get("notice") or d.get("cancel"):
        return False
    return bool(d.get("incoming")) or is_incoming(d.get("text"), d.get("amount"))
