"""The text message about a parcel held back: until a fee is paid, or until details are entered behind a link. Moved
out of document_checks.py, which uses these through sign() and urgent(); the patterns stay there (PARCEL_HELD,
PARCEL_FEE, PARCEL_ACT, LINK, ODD_LINK, URGENCY, PAY_WORDS)."""
from typing import Optional, Tuple


def _dc():
    from app.services import document_checks  # lazy: document_checks imports this module
    return document_checks


def urgent(text: str) -> bool:
    """A deadline of hours or "today", also where a text message breaks its line inside it ("Pague en las
    proximas 12 horas", countries-v1 es-sms-correos)."""
    dc = _dc()
    return bool(dc.URGENCY.search(text) or dc.URGENCY.search(" ".join(text.split())))


def _near_held(text: str, found) -> bool:
    """found(piece) for the text around a parcel held back."""
    return any(found(text[max(0, m.start() - 300):m.end() + 300]) for m in _dc().PARCEL_HELD.finditer(text))


def _link_in_a_hurry(text: str) -> bool:
    """A link, and an odd link or a deadline of hours: a genuine notice links to the carrier's own site and gives days
    ("we keep it for 7 days"), never hours."""
    dc = _dc()
    return bool(dc.LINK.search(text)) and bool(dc.ODD_LINK.search(text) or urgent(text))


def parcel_fee(text: str) -> bool:
    """A parcel held back and a fee near it ("your package is on hold: pay the 1.99 EUR customs fee"), or a word of
    paying near it behind a link in a hurry: the message that names no "customs fee" but asks to pay "the pending
    2,99 EUR" within 12 hours (countries-v1 es-sms-correos: "una tasa pendiente" was no fee word, and the fake SMS got
    no warning; the same in the other languages)."""
    dc = _dc()
    return _near_held(text, dc.PARCEL_FEE.search) or (_link_in_a_hurry(text) and _near_held(text, dc.PAY_WORDS.search))


def parcel_redirect(text: str) -> bool:
    """A parcel held back, the address or a new delivery to enter near it, behind a link in a hurry: the text message
    that asks for no fee but for card details on the page behind the link."""
    dc = _dc()
    return _link_in_a_hurry(text) and _near_held(text, lambda piece: dc._said(dc.PARCEL_ACT, piece))


def sign(text: str) -> Optional[Tuple[str, int]]:
    """(sign, weight) of a parcel text message, else None. An odd link alone makes the redirect strong; with the
    carrier's look-alike, time pressure adds to it."""
    dc = _dc()
    if parcel_fee(text):
        return "parcel_fee", dc.MEDIUM
    if parcel_redirect(text):
        odd = any(dc.ODD_LINK.search(m.group(0)) for m in dc.LINK.finditer(text))
        return "parcel_redirect", dc.STRONG if odd else dc.MEDIUM
    return None
