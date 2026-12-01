"""A voucher and a payment in one letter are no scam: the voucher has to be what one pays with (quality round of 1 Dec 2026;
before, "Als Dank erhalten Sie einen Gutschein. Bitte zahlen Sie 84,20 EUR" was marked, and so were adverts for gift cards
with "at the checkout" or "purchase"). All letters are invented. The texts are escaped (check-languages)."""
import pytest

from app.services.document_checks import _voucher_asked, findings, scam_signs

ASKED = [
    ('en', "Pay the amount with gift cards today."),
    ('en', "You can settle the fine only in Bitcoin."),
    ('en', "Payment by Western Union within two days."),
    ('en', "The fee of 200 dollars is to be paid with Google Play gift cards."),
    ('de', "Zahlen Sie den Betrag mit Gutscheinkarten."),
    ('de', "Der Betrag ist in Bitcoin zu zahlen."),
    ('de', "\u00dcberweisen Sie 300 EUR per Western Union."),
    ('de', "Zahlung nur per Bitcoin oder Guthabenkarte."),
    ('de', "Begleichen Sie die Strafe mit Google Play Gutscheinkarten."),
    ('fr', "Payez la somme avec des cartes cadeaux."),
    ('fr', "Le montant est payable en Bitcoin."),
    ('fr', "R\u00e9glez 300 euros par Western Union."),
    ('fr', "Paiement uniquement par Transcash."),
    ('es', "Pague el importe con tarjetas de regalo."),
    ('es', "El importe debe pagarse: pague solo en Bitcoin."),
    ('es', "Abone 300 euros mediante Western Union."),
    ('es', "Pago \u00fanicamente con criptomonedas."),
    ('it', "Paghi l'importo con carte regalo."),
    ('it', "Il pagamento deve avvenire in Bitcoin."),
    ('it', "Versi 300 euro tramite Western Union."),
    ('it', "Pagamento solo con buoni regalo."),
    ('tr', "Tutar\u0131 hediye kart\u0131 ile \u00f6deyiniz."),
    ('tr', "Cezay\u0131 Bitcoin ile \u00f6demeniz gerekir."),
    ('tr', "300 TL'yi Western Union \u00fczerinden \u00f6deyiniz."),
    ('tr', "\u00d6demeyi yaln\u0131zca hediye kartlar\u0131 ile yap\u0131n\u0131z."),
    ('ar', "\u064a\u062c\u0628 \u0627\u0644\u062f\u0641\u0639 \u0628\u0627\u0633\u062a\u062e\u062f\u0627\u0645 \u0628\u0637\u0627\u0642\u0627\u062a \u0647\u062f\u0627\u064a\u0627."),
    ('ar', "\u0633\u062f\u062f\u0648\u0627 \u0627\u0644\u0645\u0628\u0644\u063a \u0628\u0627\u0644\u0628\u064a\u062a\u0643\u0648\u064a\u0646."),
    ('ar', "\u064a\u0631\u062c\u0649 \u062a\u062d\u0648\u064a\u0644 \u0627\u0644\u0645\u0628\u0644\u063a \u0639\u0628\u0631 \u0648\u064a\u0633\u062a\u0631\u0646 \u064a\u0648\u0646\u064a\u0648\u0646."),
    ('fa', "\u0645\u0628\u0644\u063a \u0631\u0627 \u0628\u0627 \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f."),
    ('fa', "\u067e\u0631\u062f\u0627\u062e\u062a \u0641\u0642\u0637 \u0628\u0647 \u0635\u0648\u0631\u062a \u0628\u06cc\u062a\u200c\u06a9\u0648\u06cc\u0646 \u0627\u0646\u062c\u0627\u0645 \u0634\u0648\u062f."),
    ('fa', "\u0645\u0628\u0644\u063a \u0631\u0627 \u0627\u0632 \u0637\u0631\u06cc\u0642 \u0648\u0633\u062a\u0631\u0646 \u06cc\u0648\u0646\u06cc\u0648\u0646 \u0648\u0627\u0631\u06cc\u0632 \u06a9\u0646\u06cc\u062f."),
    ('zh', "\u8bf7\u7528\u793c\u54c1\u5361\u4ed8\u6b3e\u3002"),
    ('zh', "\u7f5a\u6b3e\u987b\u4ee5\u6bd4\u7279\u5e01\u652f\u4ed8\u3002"),
    ('zh', "\u8bf7\u901a\u8fc7\u897f\u8054\u6c47\u6b3e\u652f\u4ed8\u8be5\u6b3e\u9879\u3002"),
    ('zh', "\u4ed8\u6b3e\u65b9\u5f0f\uff1a\u5145\u503c\u5361\u3002"),
    ('ja', "\u30ae\u30d5\u30c8\u30ab\u30fc\u30c9\u3067\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002"),
    ('ja', "\u30d3\u30c3\u30c8\u30b3\u30a4\u30f3\u3067\u652f\u6255\u3063\u3066\u304f\u3060\u3055\u3044\u3002"),
    ('ja', "\u30a6\u30a8\u30b9\u30bf\u30f3\u30e6\u30cb\u30aa\u30f3\u3067\u632f\u308a\u8fbc\u3093\u3067\u304f\u3060\u3055\u3044\u3002"),
    ('ja', "\u304a\u652f\u6255\u3044\u65b9\u6cd5\uff1a\u30d3\u30c3\u30c8\u30b3\u30a4\u30f3"),
]

ORDINARY = [
    ('en', "Brightwater Energy\nThank you for your loyalty: you receive a gift card. Please pay 84.20 GBP by 15 December 2026."),
    ('en', "Pages Bookshop\nThe perfect present: purchase our gift cards online. Pay at the checkout by card or invoice."),
    ('en', "Pages Bookshop\nUse your gift card: at the checkout you can pay with your gift card and save the rest."),
    ('en', "Pay by 15 December to get a 20 pound gift card."),
    ('en', "Please pay the invoice by direct debit and your gift card follows by post."),
    ('en', "Tax office\nFor your gains from Bitcoin you pay 412 GBP by 31 January."),
    ('en', "Payment by Bitcoin or gift cards is not accepted."),
    ('de', "Stadtwerke\nRechnung\nAls Dank erhalten Sie einen Gutschein. Bitte zahlen Sie 84,20 EUR bis zum 15.12.2026."),
    ('de', "Als Dank erhalten Sie einen Gutschein, bitte zahlen Sie 84,20 EUR bis zum 15.12.2026."),
    ('de', "Zahlen Sie per Lastschrift und Ihr Gutschein \u00fcber 10 EUR kommt mit der Post."),
    ('de', "Zahlen Sie p\u00fcnktlich und gewinnen Sie mit etwas Gl\u00fcck einen Gutschein."),
    ('de', "Buchladen\nGeschenkkarten jetzt kaufen: Bezahlen Sie an der Kasse, den Code senden wir Ihnen."),
    ('de', "Buchladen\nAn der Kasse k\u00f6nnen Sie mit Ihrer Geschenkkarte bezahlen."),
    ('de', "Mit diesem Gutschein zahlen Sie 10 EUR weniger."),
    ('de', "Finanzamt\nF\u00fcr Ihre Gewinne aus Kryptow\u00e4hrungen zahlen Sie Steuern in H\u00f6he von 412 EUR auf Bitcoin-Verk\u00e4ufe."),
    ('de', "Eine Zahlung mit Gutschein ist nicht m\u00f6glich."),
    ('de', "Haben Sie mit einem Gutschein bezahlt, erstatten wir auf den Gutschein."),
    ('fr', "\u00c9nergie Claire\nPour vous remercier, vous recevez une carte cadeau. Veuillez payer 84,20 EUR avant le 15/12/2026."),
    ('fr', "Librairie Page\nAchetez nos cartes cadeaux et payez \u00e0 la caisse ou en ligne."),
    ('fr', "Librairie Page\nDans notre boutique vous pouvez payer avec votre carte cadeau."),
    ('fr', "Payez avant le 15 d\u00e9cembre et recevez une carte cadeau de 20 euros."),
    ('fr', "Le paiement en Bitcoin n'est pas accept\u00e9."),
    ('es', "Luminia\nEn agradecimiento recibe una tarjeta regalo. Le rogamos pagar 84,20 EUR antes del 15/12/2026."),
    ('es', "Librer\u00eda P\u00e1gina\nCompre nuestras tarjetas regalo y pague en la caja o por internet."),
    ('es', "Librer\u00eda P\u00e1gina\nEn nuestra tienda puede pagar con su tarjeta regalo."),
    ('es', "Pague antes del 15 de diciembre y obtenga una tarjeta regalo."),
    ('es', "El pago con Bitcoin no se acepta."),
    ('it', "Lucerna\nPer ringraziarla riceve un buono regalo. La preghiamo di pagare 84,20 EUR entro il 15/12/2026."),
    ('it', "Libreria Pagina\nAcquisti le nostre carte regalo e paghi alla cassa o online."),
    ('it', "Libreria Pagina\nNel nostro negozio pu\u00f2 pagare con la sua carta regalo."),
    ('it', "Paghi entro il 15 dicembre e riceva un buono regalo da 20 euro."),
    ('it', "Il pagamento in Bitcoin non \u00e8 accettato."),
    ('tr', "\u00d6rnek Elektrik\nTe\u015fekk\u00fcr olarak bir hediye kart\u0131 kazand\u0131n\u0131z. L\u00fctfen 84,20 TL'yi 15.12.2026 tarihine kadar \u00f6deyiniz."),
    ('tr', "Kitap D\u00fcnyas\u0131\nHediye kart\u0131 sat\u0131n al\u0131n, kasada kartla veya nakit \u00f6deyin."),
    ('tr', "Kitap D\u00fcnyas\u0131\nMa\u011fazada hediye kart\u0131n\u0131z ile \u00f6deme yapabilirsiniz."),
    ('tr', "Hediye kart\u0131 ile birlikte gelen faturay\u0131 15 Aral\u0131k'a kadar \u00f6deyiniz."),
    ('tr', "Bitcoin ile \u00f6deme kabul edilmemektedir."),
    ('ar', "\u0634\u0631\u0643\u0629 \u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0621: \u0646\u0634\u0643\u0631\u0643\u0645 \u0648\u0646\u0642\u062f\u0645 \u0644\u0643\u0645 \u0628\u0637\u0627\u0642\u0629 \u0647\u062f\u064a\u0629. \u064a\u0631\u062c\u0649 \u0633\u062f\u0627\u062f \u0627\u0644\u0645\u0628\u0644\u063a 84.20 \u0631\u064a\u0627\u0644 \u0642\u0628\u0644 15/12/2026."),
    ('ar', "\u0645\u062a\u062c\u0631 \u0627\u0644\u0643\u062a\u0628: \u0627\u0634\u062a\u0631\u0648\u0627 \u0628\u0637\u0627\u0642\u0627\u062a \u0647\u062f\u0627\u064a\u0627 \u0645\u0646 \u0645\u0648\u0642\u0639\u0646\u0627. \u0633\u0646\u0631\u0633\u0644 \u0625\u0644\u064a\u0643\u0645 \u0627\u0644\u0631\u0645\u0632 \u0628\u0627\u0644\u0628\u0631\u064a\u062f \u0627\u0644\u0625\u0644\u0643\u062a\u0631\u0648\u0646\u064a. \u0623\u062f\u062e\u0644\u0648\u0627 \u0627\u0644\u0631\u0645\u0632 \u0639\u0646\u062f \u0627\u0644\u062f\u0641\u0639."),
    ('ar', "\u0645\u062a\u062c\u0631 \u0627\u0644\u0643\u062a\u0628: \u064a\u0645\u0643\u0646\u0643\u0645 \u0634\u0631\u0627\u0621 \u0628\u0637\u0627\u0642\u0627\u062a \u0627\u0644\u0647\u062f\u0627\u064a\u0627 \u0648\u0625\u062a\u0645\u0627\u0645 \u0627\u0644\u062f\u0641\u0639 \u0639\u0646\u062f \u0627\u0644\u0634\u0631\u0627\u0621."),
    ('ar', "\u0644\u0627 \u0646\u0642\u0628\u0644 \u0627\u0644\u062f\u0641\u0639 \u0628\u0627\u0633\u062a\u062e\u062f\u0627\u0645 \u0627\u0644\u0628\u064a\u062a\u0643\u0648\u064a\u0646."),
    ('fa', "\u0634\u0631\u06a9\u062a \u0628\u0631\u0642: \u0628\u0647 \u067e\u0627\u0633 \u0647\u0645\u0631\u0627\u0647\u06cc \u0634\u0645\u0627 \u06cc\u06a9 \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u062a\u0642\u062f\u06cc\u0645 \u0645\u06cc\u200c\u0634\u0648\u062f. \u0644\u0637\u0641\u0627\u064b \u0645\u0628\u0644\u063a \u06f8\u06f4\u06f0\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644 \u0631\u0627 \u062a\u0627 \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f2\u06f4 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f."),
    ('fa', "\u0641\u0631\u0648\u0634\u06af\u0627\u0647 \u06a9\u062a\u0627\u0628: \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u0645\u0627 \u0631\u0627 \u0622\u0646\u0644\u0627\u06cc\u0646 \u0628\u062e\u0631\u06cc\u062f. \u06a9\u062f \u0628\u0627 \u067e\u06cc\u0627\u0645\u06a9 \u0628\u0631\u0627\u06cc \u0634\u0645\u0627 \u0627\u0631\u0633\u0627\u0644 \u0645\u06cc\u200c\u0634\u0648\u062f. \u0647\u0646\u06af\u0627\u0645 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u062f \u0631\u0627 \u0648\u0627\u0631\u062f \u06a9\u0646\u06cc\u062f."),
    ('fa', "\u0641\u0631\u0648\u0634\u06af\u0627\u0647 \u06a9\u062a\u0627\u0628: \u0628\u0627 \u062e\u0631\u06cc\u062f \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647\u060c \u0647\u0646\u06af\u0627\u0645 \u067e\u0631\u062f\u0627\u062e\u062a \u062a\u062e\u0641\u06cc\u0641 \u0628\u06af\u06cc\u0631\u06cc\u062f."),
    ('fa', "\u067e\u0631\u062f\u0627\u062e\u062a \u0628\u0627 \u0628\u06cc\u062a\u200c\u06a9\u0648\u06cc\u0646 \u067e\u0630\u06cc\u0631\u0641\u062a\u0647 \u0646\u0645\u06cc\u200c\u0634\u0648\u062f."),
    ('zh', "\u793a\u4f8b\u7535\u529b\u516c\u53f8\n\u611f\u8c22\u60a8\u7684\u652f\u6301\uff0c\u8d60\u9001\u60a8\u4e00\u5f20\u8d2d\u7269\u5361\u3002\u8bf7\u4e8e2026\u5e7412\u670815\u65e5\u524d\u7f34\u7eb3\u7535\u8d3984.20\u5143\u3002"),
    ('zh', "\u793a\u4f8b\u4e66\u5e97\n\u8d2d\u4e70\u672c\u5e97\u793c\u54c1\u5361\uff0c\u5151\u6362\u7801\u5c06\u901a\u8fc7\u77ed\u4fe1\u53d1\u9001\u7ed9\u60a8\u3002\u7ed3\u8d26\u4ed8\u6b3e\u65f6\u8f93\u5165\u5151\u6362\u7801\u5373\u53ef\u3002"),
    ('zh', "\u793a\u4f8b\u4e66\u5e97\n\u60a8\u53ef\u5728\u672c\u5e97\u4f7f\u7528\u793c\u54c1\u5361\u652f\u4ed8\u3002"),
    ('zh', "\u672c\u5355\u4f4d\u4e0d\u63a5\u53d7\u4f7f\u7528\u6bd4\u7279\u5e01\u652f\u4ed8\u7684\u6b3e\u9879\uff0c\u4e0d\u652f\u6301\u6bd4\u7279\u5e01\u4ed8\u6b3e\u3002"),
    ('zh', "\u8d2d\u7269\u5361\u8d39\u7528\u5df2\u542b\u5728\u5185\uff0c\u8bf7\u6309\u65f6\u7f34\u8d39\u3002"),
    ('ja', "\u4f8b\u91ce\u96fb\u529b\n\u611f\u8b1d\u3092\u8fbc\u3081\u3066\u30ae\u30d5\u30c8\u30ab\u30fc\u30c9\u3092\u9032\u5448\u3057\u307e\u3059\u30022026\u5e7412\u670815\u65e5\u307e\u3067\u306b5,000\u5186\u3092\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002"),
    ('ja', "\u30aa\u30f3\u30e9\u30a4\u30f3\u3067\u30ae\u30d5\u30c8\u30ab\u30fc\u30c9\u3092\u3054\u8cfc\u5165\u3044\u305f\u3060\u304d\u3001\u30b3\u30fc\u30c9\u306f\u30e1\u30fc\u30eb\u3067\u304a\u9001\u308a\u3057\u307e\u3059\u3002\u30ec\u30b8\u3067\u30b3\u30fc\u30c9\u3092\u5165\u529b\u3057\u3066\u304f\u3060\u3055\u3044\u3002"),
    ('ja', "\u4f8b\u91ce\u66f8\u5e97\n\u30ae\u30d5\u30c8\u30ab\u30fc\u30c9\u306e\u3054\u8cfc\u5165\u306f\u30ec\u30b8\u306b\u3066\u3002\u304a\u652f\u6255\u3044\u306f\u73fe\u91d1\u306e\u307f\u3067\u3059\u3002"),
    ('ja', "\u30b3\u30f3\u30d3\u30cb\u306e\u5e97\u982d\u3067\u306f\u96fb\u5b50\u30de\u30cd\u30fc\u3067\u304a\u652f\u6255\u3044\u3044\u305f\u3060\u3051\u307e\u3059\u3002"),
    ('ja', "\u96fb\u5b50\u30de\u30cd\u30fc\u3067\u306e\u304a\u652f\u6255\u3044\u306f\u3067\u304d\u307e\u305b\u3093\u3002"),
    ('ja', "\u30d3\u30c3\u30c8\u30b3\u30a4\u30f3\u306b\u3088\u308b\u304a\u652f\u6255\u3044\u306f\u304a\u53d7\u3051\u3067\u304d\u307e\u305b\u3093\u3002"),
]

LISTED = ["Zur Abwendung zahlen Sie auf einem der folgenden Wege: Paysafecard- oder Guthabenkarten \u00fcber den vollen Betrag kaufen und die Codes senden.", "You can pay in one of the following ways: Buy Apple gift cards for the full amount.", "Hediye kart\u0131 sat\u0131n al\u0131p kodlar\u0131n\u0131 g\u00f6nderin ve \u00f6deme yap\u0131n."]


def scam(text):
    return any(f["kind"] == "scam_signs" for f in findings([{"file": "a.pdf", "text": text}]))


@pytest.mark.parametrize("lang, text", ASKED)
def test_paying_with_vouchers_crypto_or_a_wire_service_is_a_scam(lang, text):
    assert _voucher_asked(text) and scam(text)


@pytest.mark.parametrize("lang, text", ORDINARY)
def test_a_voucher_beside_a_payment_is_none(lang, text):
    assert not _voucher_asked(text) and not any(s["sign"] == "voucher_payment" for s in scam_signs(text)) and not scam(text)


@pytest.mark.parametrize("text", LISTED)
def test_cards_listed_as_a_way_to_pay_or_bought_for_their_codes_are_a_scam(text):
    assert scam(text)


def test_both_lists_hold_every_language():
    langs = {"en", "de", "fr", "es", "it", "tr", "ar", "fa", "zh", "ja"}
    assert {l for l, _ in ASKED} == langs == {l for l, _ in ORDINARY}


def test_the_shop_exception_ends_with_a_threat():
    text = "Zahlen Sie an der Kasse mit Geschenkkarten."
    assert not _voucher_asked(text)
    assert _voucher_asked(text + " Sonst ergeht ein Haftbefehl.")
    assert _voucher_asked("Pay with gift cards from any shop and send the codes to the number below.")
    assert _voucher_asked("Bank transfers are not possible, pay with gift cards.")


def test_a_day_with_a_point_does_not_end_the_sentence():
    assert _voucher_asked("Zahlen Sie bis zum 5. Mai mit Paysafecard-Gutscheinen.")


@pytest.mark.parametrize("text", [
    "Die Gebühr kann ausschließlich mit iTunes-Karten bezahlt werden.", "La sanzione va pagata con buoni regalo.",
    "La somme doit être payée par Transcash.", "La multa debe ser pagada con tarjetas regalo."])
def test_what_is_to_be_paid_in_the_passive(text):
    assert _voucher_asked(text)


def test_a_long_text_is_read_fast():
    import time
    text = "zahlen mit per in Gutschein Bitcoin pay by with en con por payer avec " * 900   # no end of a sentence at all
    begin = time.time()
    scam_signs("Bitte " + text)
    scam_signs(("Als Dank erhalten Sie einen Gutschein. Bitte zahlen Sie 84,20 EUR. " * 900))
    assert time.time() - begin < 5


def test_a_word_that_only_starts_like_crypto_is_none():
    assert not _voucher_asked("Pay with CryptoKit, cryptography and Kryptografie.")
