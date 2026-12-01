"""The gift card scam without a word of paying (found 30 Nov 2026 with a letter of the quality review): "kaufen Sie Google
Play Gutscheinkarten ... senden Sie uns die Codes" had no sign of a scam, only "zahlen Sie mit ..." had. Buying cards and
giving their codes to the sender is one, in every language of the checks; a shop's advert, a voucher in a bill and the
code of a travel voucher are not. All letters are invented."""
import pytest

from app.services.document_checks import STRONG, _gift_codes_asked, findings


def scam(text):
    return any(f["kind"] == "scam_signs" for f in findings([{"file": "a.pdf", "text": text}]))


SCAMS = [
    "Gewinnzentrale\nUm den Gewinn zu erhalten, kaufen Sie Google Play Gutscheinkarten im Wert von 500,00 EUR und senden Sie uns die Codes bis zum 10.12.2026. Sprechen Sie mit niemandem darüber.",
    "Besorgen Sie bitte heute fünf Geschenkkarten zu je 100 EUR im Supermarkt. Rubbeln Sie die Rückseite frei. Schicken Sie mir die Codes per WhatsApp.",
    "Hi, it is me, your boss. I am in a meeting. Please buy four Apple gift cards of 100 pounds each. Scratch them and send me the codes.",
    "Your computer is infected. Purchase Google Play cards worth 300 dollars at any store and read us the codes on the back.",
    "Maman, j'ai changé de numéro. Achetez des cartes cadeaux d'une valeur de 200 euros au tabac. Envoyez-moi les codes tout de suite.",
    "Compre tarjetas de regalo por valor de 300 euros en el supermercado y envíenos los códigos por WhatsApp.",
    "Per sbloccare il premio acquisti delle carte regalo da 200 euro e ci invii i codici.",
    "Hesabınızın kapanmaması için marketten hediye kartı satın alınız ve kodları bize gönderiniz.",
    "\u0644\u0644\u062d\u0635\u0648\u0644 \u0639\u0644\u0649 \u0627\u0644\u062c\u0627\u0626\u0632\u0629 \u0627\u0634\u062a\u0631\u0648\u0627 \u0628\u0637\u0627\u0642\u0627\u062a \u0647\u062f\u0627\u064a\u0627 \u0628\u0642\u064a\u0645\u0629 500 \u0631\u064a\u0627\u0644 \u0648\u0623\u0631\u0633\u0644\u0648\u0627 \u0627\u0644\u0631\u0645\u0648\u0632 \u0625\u0644\u064a\u0646\u0627 \u0639\u0628\u0631 \u0648\u0627\u062a\u0633\u0627\u0628.",
    "\u0628\u0631\u0627\u06cc \u062f\u0631\u06cc\u0627\u0641\u062a \u062c\u0627\u06cc\u0632\u0647\u060c \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u0628\u0647 \u0645\u0628\u0644\u063a \u067e\u0646\u062c \u0645\u06cc\u0644\u06cc\u0648\u0646 \u0631\u06cc\u0627\u0644 \u0628\u062e\u0631\u06cc\u062f \u0648 \u06a9\u062f\u0647\u0627 \u0631\u0627 \u0628\u0631\u0627\u06cc \u0645\u0627 \u0627\u0631\u0633\u0627\u0644 \u06a9\u0646\u06cc\u062f.",
    "请到便利店购买礼品卡，总额2000元，并把卡密拍照发给我们。",
    "コンビニでギフトカードを購入し、裏面のコードをお送りください。",
]

ORDINARY = [
    # a real shop's advert and its small print
    "Buchhandlung Seitenweise\nDie Geschenkidee: Kaufen Sie unsere Geschenkkarte im Wert von 25 EUR. Den Code senden wir Ihnen sofort per E-Mail. Geben Sie den Code im Warenkorb ein.",
    "Bookshop Pages\nBuy a gift card from 10 pounds. We send you the code by e-mail. Enter the code at the checkout. If the card does not work, send us the code and the receipt.",
    "Librairie Page\nAchetez nos cartes cadeaux en ligne. Nous vous envoyons le code par e-mail. Saisissez le code dans votre panier.",
    "Librería Página\nCompre nuestras tarjetas regalo. Le enviaremos el código por correo. Introduzca el código en la cesta.",
    "Libreria Pagina\nAcquisti le nostre carte regalo online. Le inviamo il codice per e-mail. Inserisca il codice nel carrello.",
    "Kitap Dünyası\nHediye kartı satın alın, kodu size e-posta ile gönderelim. Kodu sepette girin.",
    "\u0645\u062a\u062c\u0631 \u0627\u0644\u0643\u062a\u0628: \u0627\u0634\u062a\u0631\u0648\u0627 \u0628\u0637\u0627\u0642\u0627\u062a \u0647\u062f\u0627\u064a\u0627 \u0645\u0646 \u0645\u0648\u0642\u0639\u0646\u0627. \u0633\u0646\u0631\u0633\u0644 \u0625\u0644\u064a\u0643\u0645 \u0627\u0644\u0631\u0645\u0632 \u0628\u0627\u0644\u0628\u0631\u064a\u062f \u0627\u0644\u0625\u0644\u0643\u062a\u0631\u0648\u0646\u064a. \u0623\u062f\u062e\u0644\u0648\u0627 \u0627\u0644\u0631\u0645\u0632 \u0641\u064a \u0627\u0644\u0633\u0644\u0629.",
    "\u0641\u0631\u0648\u0634\u06af\u0627\u0647 \u06a9\u062a\u0627\u0628: \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u0645\u0627 \u0631\u0627 \u0622\u0646\u0644\u0627\u06cc\u0646 \u0628\u062e\u0631\u06cc\u062f. \u06a9\u062f \u0628\u0627 \u067e\u06cc\u0627\u0645\u06a9 \u0628\u0631\u0627\u06cc \u0634\u0645\u0627 \u0627\u0631\u0633\u0627\u0644 \u0645\u06cc\u200c\u0634\u0648\u062f. \u06a9\u062f \u0631\u0627 \u062f\u0631 \u0633\u0628\u062f \u062e\u0631\u06cc\u062f \u0648\u0627\u0631\u062f \u06a9\u0646\u06cc\u062f.",
    "购买本店礼品卡，兑换码将通过短信发送给您。结账时输入兑换码即可。",
    "当店のギフトカードをオンラインで販売しています。コードはメールでお送りします。レジでコードを入力してください。",
    # a voucher in a normal letter
    "Stadtbibliothek Rheinstadt\nAls Dank für Ihre Treue erhalten Sie einen Gutschein für ein Getränk in unserem Café. Bringen Sie den Gutschein einfach mit.",
    "Musikschule\nKaufen Sie noch heute Karten für das Konzert. Einen Gutschein können Sie verschenken. Schicken Sie uns Ihre Fragen.",
    # the code of a travel voucher, and how to redeem it
    "Reisebüro Sonnig\nFür Ihre abgesagte Reise erhalten Sie einen Gutschein über 412,00 EUR, Code RS-4711. Zum Einlösen senden Sie uns den Code bei der nächsten Buchung.",
    "Travel Ltd\nInstead of a refund you get a travel voucher, code RS-4711. For your next booking send us the voucher code.",
    "Reisebüro Sonnig\nKaufen Sie Ihr Ticket online. Ihr Reisegutschein gilt drei Jahre. Wenn er nicht funktioniert, senden Sie uns den Code und die Buchungsnummer.",
    # warnings of genuine senders
    "Polizei Rheinstadt\nWarnung: Kaufen Sie keine Gutscheinkarten für Fremde und senden Sie uns oder anderen niemals die Codes.",
    "Your bank warns you\nNever buy gift cards for a caller. We will never ask you to send us the codes.",
    "Ihre Bank\nSenden Sie uns den Bestätigungscode, den Sie mit diesem Brief erhalten haben. Kaufen Sie ein neues TAN-Gerät in der Filiale.",
]


@pytest.mark.parametrize("text", SCAMS)
def test_buying_cards_and_sending_their_codes_is_a_scam(text):
    assert _gift_codes_asked(text) == STRONG and scam(text)


@pytest.mark.parametrize("text", ORDINARY)
def test_ordinary_letters_about_cards_vouchers_and_codes_are_none(text):
    assert _gift_codes_asked(text) == 0 and not scam(text)


def test_codes_of_gift_cards_alone_need_another_sign():
    text = "Senden Sie uns die Codes der Google Play Karten."
    assert 0 < _gift_codes_asked(text) < STRONG and not scam(text)
    assert scam(text + " Antworten Sie innerhalb von 24 Stunden.")
    # a voucher of a shop or travel firm is no gift card here, whatever else the letter says
    assert _gift_codes_asked("Senden Sie uns den Code Ihres Reisegutscheins. Antworten Sie innerhalb von 24 Stunden.") == 0


def test_a_line_break_in_the_sentence_changes_nothing():
    assert scam(SCAMS[0].replace(" und senden Sie uns", "\nund senden Sie\nuns"))
