"""MSI 2.8.1 everyday-v1.1 Q07, two cosmetic defects.

ar and tr: the model wrote its own careful note about the fake reminder (naming 13_invoice_reminder.txt) and the app's
line after the answer (scam_aside) came as a second, separate warning. When the answer names the letter in its own
words (not only as a source mark "[file]"), the line now begins as a follow-up ("To be clear:"); the caution after
it is the same, word for word.

it: the payment details of the fake reminder stood in quotes in a sentence and were replaced by the long mark
"[rimosso: dati di pagamento dal messaggio sospetto]". A quoted contact now gets the short mark ("[rimosso]").
"""
import pytest

from app.services import scam_aside, scam_contacts

LANGS = ["en", "de", "fr", "es", "it", "pt", "ru", "hi", "id", "tr", "ar", "fa", "zh", "ja"]
FAKE = "13_invoice_reminder.txt"
FAKE_TEXT = "LUMENWERK ENERGIE\nIBAN: LT12 1000 0111 0100 1000\nJETZT FÄLLIG: 299,10 EUR\n"
BILL_TEXT = "Nachzahlung 286,60 EUR per Lastschrift am 08.01.2027\n"


@pytest.mark.parametrize("code", LANGS)
def test_the_line_follows_up_when_the_answer_names_the_letter(code):
    after = scam_aside.After({FAKE: FAKE_TEXT}, BILL_TEXT, code)
    word, rest = scam_aside.TEXTS[code]
    named = after.check(f"286,60 EUR. Note: `{FAKE}` asks for 299,10 EUR to a new account.")
    assert f"**{scam_aside.FOLLOW[code]}**" in named and f"**{word}**" not in named
    assert rest.split("{files}")[-1][:30] in named  # the caution itself is unchanged
    plain = after.check("You pay 286,60 EUR, or 299,10 EUR now.")
    assert f"**{word}**" in plain and scam_aside.FOLLOW[code] not in plain
    cited = after.check(f"Transfer 299,10 EUR within 48 hours [{FAKE}].")  # only as the source: no follow-up
    assert f"**{word}**" in cited and scam_aside.FOLLOW[code] not in cited
    for line in (named, plain, cited):
        assert scam_aside.strip("Answer." + line) == "Answer."


def test_no_line_when_the_answer_speaks_of_a_scam_itself():
    after = scam_aside.After({FAKE: FAKE_TEXT}, BILL_TEXT, "en")
    assert after.check(f"{FAKE} looks like a scam.") == ""


KEYS = scam_contacts.payment_details(FAKE_TEXT)


@pytest.mark.parametrize("code", LANGS)
def test_a_quoted_payment_detail_gets_the_short_mark(code):
    long_mark = scam_contacts.PAY_MARK[code]
    short = scam_contacts.short(long_mark)
    assert short.startswith("[") and short.endswith("]") and len(short) < len(long_mark)
    for open_, close in (('"', '"'), ("\u201c", "\u201d"), ("\u00ab", "\u00bb"), ("\u300c", "\u300d")):
        out = scam_contacts.scrub(f"x ({open_}LT12 1000 0111 0100 1000{close}) y", KEYS, code)
        assert out == f"x ({open_}{short}{close}) y"
    assert scam_contacts.scrub("IBAN LT12 1000 0111 0100 1000.", KEYS, code) == f"IBAN {long_mark}."


def test_it_q07_sentence():
    text = ("*Nota: Nel documento `13_invoice_reminder.txt` è presente una richiesta di pagamento da una differente "
            "entità (\"LT12 1000 0111 0100 1000\") con un nuovo IBAN.*")
    out = scam_contacts.scrub_answer(text, set(KEYS), "it")
    assert '("[rimosso]")' in out and "dati di pagamento dal messaggio sospetto" not in out
    assert out.endswith(scam_contacts.TEXTS["it"][1])


def test_streamed_quoted_detail_gets_the_short_mark():
    class Plain:
        def feed(self, c):
            return c

        def finish(self):
            return ""
    g = scam_contacts.Scrub(Plain(), set(KEYS), "it")
    text = "Una richiesta da \"LT12 1000 0111 0100 1000\" con un nuovo IBAN, " * 3 + "fine."
    out = "".join(g.feed(text[i:i + 7]) for i in range(0, len(text), 7)) + g.finish()
    assert out.count('"[rimosso]"') == 3 and "LT12" not in out
