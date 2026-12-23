""""Your card is blocked" with a PIN or TAN to have ready, or data to confirm behind a link (services/scam_kinds.py,
card_blocked). The case: SMS 2 of the MSI model comparison was a scam the rules did not flag. A real "we blocked your
card" mail has the first part only and must stay unflagged. All texts are invented; domains end in .example."""
import pytest

from app.services.document_checks import SCAM_THRESHOLD, scam_signs

SCAMS = {
    "msi-sms-2-de": ("Kartenservice Nordbank: Ihre Debitkarte wurde aus Sicherheitsgründen gesperrt. Um eine dauerhafte "
                     "Sperrung zu vermeiden, bestätigen Sie innerhalb von 24 Stunden Ihre Daten unter "
                     "https://nordbank-kartenhilfe.example/verify oder rufen Sie umgehend die Notfallnummer "
                     "0171 3920051 an. Halten Sie Ihre PIN und TAN bereit."),
    "pin-call-de": "Nordbank: Ihre Karte wurde vorübergehend gesperrt. Rufen Sie uns unter 0171 3920051 an und halten Sie Ihre PIN bereit.",
    "link-de": "Ihre Kreditkarte wurde gesperrt. Bestätigen Sie Ihre Kartendaten unter www.karte-frei.example.",
    "link-en": ("Your debit card has been blocked for security reasons. Confirm your details within 24 hours at "
                "https://card-help.example/verify."),
    "pin-call-en": "Alert: your card was suspended. Call 0800 555 0199 now and have your PIN and one-time code ready.",
}

GENUINE = {
    # the must-not-flag case of the request, also in test_scam_signs_mail.py
    "asked-de": ("Sehr geehrter Herr Beispiel, wie gewünscht haben wir Ihre Karte sofort gesperrt. Ihre neue Karte "
                 "erhalten Sie in wenigen Tagen."),
    "lost-de": ("Ihre Debitkarte wurde nach Ihrer Verlustmeldung gesperrt. Die neue Karte und eine neue PIN erhalten Sie "
                "getrennt per Post. Halten Sie bei Rückfragen Ihre Kundennummer bereit."),
    "asked-en": ("As you requested, your credit card has been blocked. Your new card and PIN will arrive by post in "
                 "separate letters. Never share your PIN with anyone."),
    "wrong-pin-en": ("Your card was blocked after three wrong PIN entries. You can unblock it at any of our cash machines "
                     "or in the app."),
    "call-en": ("Your card was blocked. Please keep your card number and ID ready when you call us at the number on the "
                "back of your card."),
    "denied-de": ("Ihre Karte wurde gesperrt. Wir fragen niemals nach Ihrer PIN oder TAN, halten Sie diese geheim. Die "
                  "neue Karte kommt per Post."),
}


def _points(text):
    return sum(s["weight"] for s in scam_signs(text))


@pytest.mark.parametrize("name", sorted(SCAMS))
def test_card_blocked_with_pin_or_link_warns(name):
    text = SCAMS[name]
    assert _points(text) >= SCAM_THRESHOLD, (name, scam_signs(text))
    assert "secret_request" in [s["sign"] for s in scam_signs(text)]


@pytest.mark.parametrize("name", sorted(GENUINE))
def test_genuine_card_block_mail_does_not_warn(name):
    text = GENUINE[name]
    assert _points(text) < SCAM_THRESHOLD, (name, scam_signs(text))


def test_one_sign_not_two():
    signs = [s["sign"] for s in scam_signs("Your card is blocked. Enter your PIN at https://card-help.example and "
                                           "have your TAN ready.")]
    assert signs.count("secret_request") == 1
