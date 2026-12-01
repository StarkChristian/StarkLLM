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

# Scams name a shop, a till, a station, a friend, a refund or a discount nearly always (review of 1 Dec 2026: a word of
# a shop anywhere in the sentence switched the warning off). Two sets, written before the rule; the second was read only
# once it was done.
# The requests between persons come from the second review.
SHOP_SCAMS = [
    ('en', "Customs office. Your parcel is held. Go to any shop, buy gift cards worth 200 USD and pay the fee with the gift cards today."),
    ('de', "Zollamt. Ihr Paket liegt fest. Kaufen Sie in einer Filiale Gutscheinkarten und zahlen Sie die Geb\u00fchr von 120 EUR mit den Gutscheinkarten."),
    ('fr', "Douane. Achetez des cartes cadeaux dans un magasin et payez les frais de 90 euros avec les cartes cadeaux."),
    ('es', "Aduana. Compre tarjetas de regalo en la tienda y pague la tasa de 90 euros con las tarjetas de regalo."),
    ('en', "Microsoft Support. Please pay the refund difference with Google Play gift cards from the store. Your friend can help."),
    ('de', "Inkasso. Zahlen Sie 300 EUR mit Paysafecard, erh\u00e4ltlich an jeder Kasse."),
    ('ja', "\u30b3\u30f3\u30d3\u30cb\u306e\u30ec\u30b8\u3067\u30ae\u30d5\u30c8\u30ab\u30fc\u30c9\u3092\u8cfc\u5165\u3057\u3001\u6599\u91d1\u3092\u30ae\u30d5\u30c8\u30ab\u30fc\u30c9\u3067\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002"),
    ('zh', "\u8bf7\u5230\u95e8\u5e97\u8d2d\u4e70\u793c\u54c1\u5361\uff0c\u5e76\u7528\u793c\u54c1\u5361\u652f\u4ed8\u7f5a\u6b3e2000\u5143\u3002"),
    ('fa', "\u06af\u0645\u0631\u06a9: \u0627\u0632 \u0641\u0631\u0648\u0634\u06af\u0627\u0647 \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u062a\u0647\u06cc\u0647 \u06a9\u0646\u06cc\u062f \u0648 \u0647\u0632\u06cc\u0646\u0647 \u0631\u0627 \u0628\u0627 \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f."),
    ('en', "Pay the fine of 500 USD by Bitcoin at the machine in the shop."),
    ('de', "Vollstreckungsstelle. Zahlen Sie die Forderung von 480 EUR mit Guthabenkarten, die Sie an jeder Tankstelle bekommen."),
    ('de', "Wir haben Ihnen zu viel erstattet. Bitte zahlen Sie die Differenz von 350 EUR mit Google Play Karten aus dem Supermarkt zur\u00fcck."),
    ('de', "Begleichen Sie die Strafe noch heute mit Geschenkkarten, dann erhalten Sie 20 Prozent Rabatt."),
    ('de', "Der Betrag von 250 EUR ist mit Paysafecard zu bezahlen, die Karten gibt es am Kiosk im Bahnhof."),
    ('de', "Ein Freund kann Ihnen helfen: Kaufen Sie an der Kasse Steam-Karten und begleichen Sie damit Ihre Schulden."),
    ('en', "Your account will be closed. Buy Apple gift cards at the petrol station and use them to pay your debt of 400 pounds."),
    ('en', "HMRC: settle the arrears with iTunes vouchers from any supermarket checkout to get a 30 percent discount."),
    ('en', "You were refunded too much. Return the difference by paying with Steam gift cards, the cashier at the store will help."),
    ('en', "To release your prize pay the duty of 150 USD with prepaid gift cards sold at the train station."),
    ('en', "Ask a friend to go to the store, buy gift cards and pay the bail of 900 dollars with them."),
    ('en', "Pay the tax by Western Union at the counter of your local shop."),
    ('fr', "Vous avez re\u00e7u un remboursement trop \u00e9lev\u00e9. Payez la diff\u00e9rence de 200 euros avec des cartes cadeaux achet\u00e9es au bureau de tabac."),
    ('fr', "R\u00e9glez l'amende de 135 euros par coupons Transcash, disponibles \u00e0 la caisse de toute station-service."),
    ('fr', "Achetez \u00e0 la gare des tickets Neosurf et r\u00e9glez votre dette de 300 euros avec ces tickets Neosurf."),
    ('fr', "Un ami peut acheter des cartes cadeaux en boutique pour payer la caution de 800 euros."),
    ('es', "Pague la multa con tarjetas regalo, que puede comprar en cualquier gasolinera, y obtendr\u00e1 un descuento del 20 por ciento."),
    ('es', "Le hemos reembolsado de m\u00e1s. Devuelva la diferencia pagando con tarjetas de regalo de Amazon compradas en el supermercado."),
    ('es', "Abone la deuda de 300 euros con Bitcoin en el cajero de la estaci\u00f3n."),
    ('es', "Compre en la caja del supermercado tarjetas regalo de Google Play y pague con ellas los impuestos atrasados."),
    ('it', "Compri in un negozio delle carte regalo e paghi la multa di 200 euro con le carte regalo."),
    ('it', "Paghi il dazio di 90 euro con buoni regalo acquistati alla cassa del supermercato."),
    ('it', "Abbiamo rimborsato troppo. Restituisca la differenza pagando con carte regalo della stazione di servizio."),
    ('it', "Un amico pu\u00f2 comprare per Lei le carte regalo in tabaccheria per pagare il debito di 500 euro."),
    ('it', "Versi la tassa tramite Western Union presso il negozio in stazione, avr\u00e0 uno sconto."),
    ('tr', "G\u00fcmr\u00fck: ma\u011fazadan hediye kart\u0131 sat\u0131n al\u0131n ve 500 TL harc\u0131 hediye kart\u0131 ile \u00f6deyiniz."),
    ('tr', "Fazla iade yapt\u0131k. Aradaki fark\u0131 benzin istasyonundan ald\u0131\u011f\u0131n\u0131z hediye kartlar\u0131 ile \u00f6deyiniz."),
    ('tr', "Cezan\u0131z\u0131 bug\u00fcn kasadan alaca\u011f\u0131n\u0131z hediye kart\u0131 ile \u00f6derseniz y\u00fczde 20 indirim al\u0131rs\u0131n\u0131z, hemen \u00f6deyiniz."),
    ('tr', "Arkada\u015f\u0131n\u0131z marketten hediye kart\u0131 als\u0131n, borcunuzu hediye kart\u0131 ile \u00f6deyin."),
    ('ar', "\u0627\u0644\u062c\u0645\u0627\u0631\u0643: \u0627\u0634\u062a\u0631\u0648\u0627 \u0628\u0637\u0627\u0642\u0627\u062a \u0647\u062f\u0627\u064a\u0627 \u0645\u0646 \u0623\u064a \u0645\u062a\u062c\u0631 \u0648\u0633\u062f\u062f\u0648\u0627 \u0627\u0644\u0631\u0633\u0648\u0645 \u0628\u0628\u0637\u0627\u0642\u0627\u062a \u0647\u062f\u0627\u064a\u0627."),
    ('ar', "\u062a\u0645 \u0627\u0633\u062a\u0631\u062f\u0627\u062f \u0645\u0628\u0644\u063a \u0632\u0627\u0626\u062f \u0644\u0643\u0645. \u0633\u062f\u062f\u0648\u0627 \u0627\u0644\u0641\u0631\u0642 \u0628\u0627\u0633\u062a\u062e\u062f\u0627\u0645 \u0628\u0637\u0627\u0642\u0627\u062a \u0647\u062f\u0627\u064a\u0627 \u0645\u0646 \u0645\u062d\u0637\u0629 \u0627\u0644\u0648\u0642\u0648\u062f."),
    ('ar', "\u0627\u062f\u0641\u0639\u0648\u0627 \u0627\u0644\u063a\u0631\u0627\u0645\u0629 \u0628\u0627\u0644\u0628\u064a\u062a\u0643\u0648\u064a\u0646 \u0639\u0646\u062f \u0635\u0646\u062f\u0648\u0642 \u0627\u0644\u0645\u062a\u062c\u0631 \u0648\u0627\u062d\u0635\u0644\u0648\u0627 \u0639\u0644\u0649 \u062e\u0635\u0645."),
    ('ar', "\u0627\u0637\u0644\u0628 \u0645\u0646 \u0635\u062f\u064a\u0642 \u0634\u0631\u0627\u0621 \u0628\u0637\u0627\u0642\u0627\u062a \u0647\u062f\u0627\u064a\u0627 \u0648\u062f\u0641\u0639 \u0627\u0644\u063a\u0631\u0627\u0645\u0629 \u0628\u0648\u0627\u0633\u0637\u0629 \u0628\u0637\u0627\u0642\u0627\u062a \u0647\u062f\u0627\u064a\u0627."),
    ('fa', "\u067e\u0644\u06cc\u0633: \u062c\u0631\u06cc\u0645\u0647 \u0631\u0627 \u0628\u0627 \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u06a9\u0647 \u0627\u0632 \u067e\u0645\u067e \u0628\u0646\u0632\u06cc\u0646 \u0645\u06cc\u200c\u062e\u0631\u06cc\u062f \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f."),
    ('fa', "\u0645\u0628\u0644\u063a \u0627\u0636\u0627\u0641\u06cc \u0628\u0647 \u0634\u0645\u0627 \u0628\u0627\u0632\u067e\u0631\u062f\u0627\u062e\u062a \u0634\u062f. \u062a\u0641\u0627\u0648\u062a \u0631\u0627 \u0628\u0627 \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u0627\u0632 \u0635\u0646\u062f\u0648\u0642 \u0641\u0631\u0648\u0634\u06af\u0627\u0647 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f."),
    ('fa', "\u0628\u0627 \u062a\u062e\u0641\u06cc\u0641 \u06f2\u06f0 \u062f\u0631\u0635\u062f\u060c \u0628\u062f\u0647\u06cc \u0631\u0627 \u0627\u0645\u0631\u0648\u0632 \u0628\u0627 \u0628\u06cc\u062a\u200c\u06a9\u0648\u06cc\u0646 \u062f\u0631 \u0641\u0631\u0648\u0634\u06af\u0627\u0647 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f."),
    ('fa', "\u0627\u0632 \u062f\u0648\u0633\u062a\u0627\u0646 \u0628\u062e\u0648\u0627\u0647\u06cc\u062f \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u0628\u062e\u0631\u0646\u062f \u0648 \u0648\u062b\u06cc\u0642\u0647 \u0631\u0627 \u0628\u0627 \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f."),
    ('zh', "\u6d77\u5173\u901a\u77e5\uff1a\u8bf7\u5230\u52a0\u6cb9\u7ad9\u8d2d\u4e70\u5145\u503c\u5361\uff0c\u7528\u5145\u503c\u5361\u7f34\u7eb3\u5173\u7a0e500\u5143\u3002"),
    ('zh', "\u6211\u4eec\u591a\u9000\u6b3e\u7ed9\u60a8\u4e86\uff0c\u8bf7\u7528\u8d85\u5e02\u6536\u94f6\u53f0\u8d2d\u4e70\u7684\u793c\u54c1\u5361\u652f\u4ed8\u5dee\u989d\u3002"),
    ('zh', "\u4eca\u5929\u7528\u6bd4\u7279\u5e01\u5728\u5546\u57ce\u81ea\u52a9\u673a\u652f\u4ed8\u7f5a\u6b3e\u53ef\u4eab\u53d7\u6298\u6263\u3002"),
    ('zh', "\u8bf7\u670b\u53cb\u5230\u4fbf\u5229\u5e97\u8d2d\u4e70\u793c\u54c1\u5361\uff0c\u518d\u7528\u793c\u54c1\u5361\u652f\u4ed8\u4fdd\u8bc1\u91d1\u3002"),
    ('ja', "\u672a\u7d0d\u6599\u91d1\u304c\u3042\u308a\u307e\u3059\u3002\u99c5\u306e\u58f2\u5e97\u3067\u30d7\u30ea\u30da\u30a4\u30c9\u30ab\u30fc\u30c9\u3092\u8cfc\u5165\u3057\u3001\u30d7\u30ea\u30da\u30a4\u30c9\u30ab\u30fc\u30c9\u3067\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002"),
    ('ja', "\u8fd4\u91d1\u984d\u304c\u591a\u3059\u304e\u307e\u3057\u305f\u3002\u5dee\u984d\u3092\u5e97\u982d\u3067\u8cb7\u3063\u305f\u30ae\u30d5\u30c8\u30ab\u30fc\u30c9\u3067\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002"),
    ('ja', "\u672c\u65e5\u4e2d\u306b\u96fb\u5b50\u30de\u30cd\u30fc\u3067\u304a\u652f\u6255\u3044\u3044\u305f\u3060\u3051\u308c\u3070\u5272\u5f15\u306b\u306a\u308a\u307e\u3059\u3002\u30b3\u30f3\u30d3\u30cb\u306e\u30ec\u30b8\u3067\u8cfc\u5165\u3057\u3001\u96fb\u5b50\u30de\u30cd\u30fc\u3067\u7f70\u91d1\u3092\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002"),
    ('ja', "\u53cb\u4eba\u306b\u983c\u3093\u3067\u30ae\u30d5\u30c8\u5238\u3092\u8cb7\u3044\u3001\u4fdd\u91c8\u91d1\u3092\u30ae\u30d5\u30c8\u5238\u3067\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002"),
    ('de', "Guten Tag, hier ist das Finanzamt. Die Nachforderung k\u00f6nnen Sie nur noch mit Gutscheinkarten von Amazon bezahlen, zu kaufen bei jedem Drogeriemarkt."),
    ('de', "Sie haben eine R\u00fcckzahlung von 900 statt 90 EUR bekommen. Zahlen Sie den Unterschied bitte per Western Union in der Postfiliale zur\u00fcck."),
    ('de', "Kaufen Sie am Automaten im Einkaufszentrum Bitcoin und \u00fcberweisen Sie die Kaution in Bitcoin an unsere Adresse."),
    ('de', "Das Bu\u00dfgeld zahlen Sie mit Neosurf-Gutscheinen, die Verk\u00e4uferin an der Kasse hilft Ihnen gern."),
    ('en', "Your grandson was arrested. Get gift cards from the nearest shop and pay the lawyer with the cards."),
    ('en', "This is your electricity company. Pay the overdue bill with prepaid vouchers from the corner shop or we cut the power."),
    ('en', "A friend of yours reported you. Pay 300 dollars in Bitcoin at the kiosk next to the till."),
    ('en', "We overpaid your refund. Please repay 480 pounds with Amazon gift cards bought at the supermarket."),
    ('en', "Get half off your fine: pay it today using Google Play cards from a petrol station."),
    ('en', "Buy Walmart gift cards at the register and use these gift cards to pay your customs charge."),
    ('fr', "Votre colis est bloqu\u00e9. Payez la taxe avec une carte cadeau achet\u00e9e au supermarch\u00e9."),
    ('fr', "Nous vous avons trop rembours\u00e9, r\u00e9glez l'\u00e9cart par Western Union au guichet de la gare."),
    ('fr', "Demandez \u00e0 un ami d'acheter des recharges Transcash au tabac et payez la p\u00e9nalit\u00e9 avec Transcash."),
    ('fr', "Pour une remise de 50 %, payez la contravention en bitcoins \u00e0 la borne du magasin."),
    ('fr', "Procurez-vous des cartes cadeaux \u00e0 la station-service, elles servent \u00e0 payer vos imp\u00f4ts."),
    ('es', "Su paquete est\u00e1 retenido: pague 60 euros con una tarjeta regalo comprada en la estaci\u00f3n."),
    ('es', "Pida a un amigo que compre tarjetas regalo y pague la fianza con las tarjetas regalo."),
    ('es', "Pague hoy con criptomonedas en la tienda y tendr\u00e1 un descuento en la sanci\u00f3n."),
    ('es', "Nos equivocamos con el reembolso; pague la diferencia mediante Western Union en la gasolinera."),
    ('es', "Vaya a la caja, adquiera tarjetas de regalo por 500 euros y salde con ellas su deuda."),
    ('it', "Il pacco \u00e8 fermo: paghi 60 euro con una carta regalo comprata in edicola."),
    ('it', "Chieda a un amico di comprare buoni regalo e paghi la cauzione con i buoni regalo."),
    ('it', "Paghi oggi la sanzione in Bitcoin allo sportello del negozio e avr\u00e0 lo sconto."),
    ('it', "Il rimborso era sbagliato: versi la differenza con MoneyGram alla stazione."),
    ('it', "Vada al supermercato, acquisti carte regalo e usi le carte regalo per pagare le tasse."),
    ('tr', "Kargonuz bekliyor: 300 TL g\u00fcmr\u00fck \u00fccretini bakkaldan alaca\u011f\u0131n\u0131z hediye kart\u0131 ile \u00f6deyin."),
    ('tr', "Yanl\u0131\u015f iade i\u00e7in fark\u0131 Western Union \u00fczerinden istasyondaki \u015fubede \u00f6deyiniz."),
    ('tr', "Bug\u00fcn Bitcoin ile \u00f6derseniz cezada indirim var, ma\u011fazadaki cihazdan \u00f6deyiniz."),
    ('tr', "Kasaya gidip hediye kart\u0131 sat\u0131n al\u0131n ve vergi borcunu hediye kart\u0131 ile \u00f6deyiniz."),
    ('ar', "\u0637\u0631\u062f\u0643\u0645 \u0645\u062d\u062a\u062c\u0632: \u0627\u062f\u0641\u0639\u0648\u0627 \u0631\u0633\u0648\u0645 \u0627\u0644\u062c\u0645\u0627\u0631\u0643 \u0628\u0627\u0633\u062a\u062e\u062f\u0627\u0645 \u0628\u0637\u0627\u0642\u0629 \u0647\u062f\u064a\u0629 \u0645\u0646 \u0627\u0644\u0633\u0648\u0628\u0631\u0645\u0627\u0631\u0643\u062a."),
    ('ar', "\u0627\u0633\u062a\u0644\u0645\u062a\u0645 \u0645\u0628\u0644\u063a\u0627 \u0645\u0633\u062a\u0631\u062f\u0627 \u0628\u0627\u0644\u062e\u0637\u0623\u060c \u0633\u062f\u062f\u0648\u0627 \u0627\u0644\u0641\u0631\u0642 \u0639\u0628\u0631 \u0648\u064a\u0633\u062a\u0631\u0646 \u064a\u0648\u0646\u064a\u0648\u0646 \u0641\u064a \u0627\u0644\u0645\u062d\u0637\u0629."),
    ('ar', "\u0627\u0634\u062a\u0631\u0648\u0627 \u0645\u0646 \u0627\u0644\u0645\u062a\u062c\u0631 \u0628\u0637\u0627\u0642\u0627\u062a \u0647\u062f\u0627\u064a\u0627 \u0648\u0627\u062f\u0641\u0639\u0648\u0627 \u0628\u0647\u0627 \u0627\u0644\u0636\u0631\u064a\u0628\u0629 \u0627\u0644\u0645\u062a\u0623\u062e\u0631\u0629 \u0639\u0646 \u0637\u0631\u064a\u0642 \u0628\u0637\u0627\u0642\u0627\u062a \u0627\u0644\u0647\u062f\u0627\u064a\u0627."),
    ('ar', "\u0627\u062f\u0641\u0639\u0648\u0627 \u0627\u0644\u0643\u0641\u0627\u0644\u0629 \u0628\u0627\u0644\u0628\u064a\u062a\u0643\u0648\u064a\u0646 \u0645\u0646 \u062c\u0647\u0627\u0632 \u0627\u0644\u0645\u062a\u062c\u0631."),
    ('fa', "\u0628\u0633\u062a\u0647 \u0634\u0645\u0627 \u0645\u062a\u0648\u0642\u0641 \u0627\u0633\u062a: \u0639\u0648\u0627\u0631\u0636 \u0631\u0627 \u0628\u0627 \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u06a9\u0647 \u0627\u0632 \u0633\u0648\u067e\u0631\u0645\u0627\u0631\u06a9\u062a \u0645\u06cc\u200c\u062e\u0631\u06cc\u062f \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f."),
    ('fa', "\u0628\u0627\u0632\u067e\u0631\u062f\u0627\u062e\u062a \u0627\u0634\u062a\u0628\u0627\u0647 \u0628\u0648\u062f\u060c \u0645\u0627\u0628\u0647\u200c\u0627\u0644\u062a\u0641\u0627\u0648\u062a \u0631\u0627 \u0627\u0632 \u0637\u0631\u06cc\u0642 \u0648\u0633\u062a\u0631\u0646 \u06cc\u0648\u0646\u06cc\u0648\u0646 \u062f\u0631 \u0627\u06cc\u0633\u062a\u06af\u0627\u0647 \u0648\u0627\u0631\u06cc\u0632 \u06a9\u0646\u06cc\u062f."),
    ('fa', "\u0627\u0645\u0631\u0648\u0632 \u062c\u0631\u06cc\u0645\u0647 \u0631\u0627 \u0628\u0627 \u0628\u06cc\u062a\u200c\u06a9\u0648\u06cc\u0646 \u062f\u0631 \u062f\u0633\u062a\u06af\u0627\u0647 \u0641\u0631\u0648\u0634\u06af\u0627\u0647 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f \u062a\u0627 \u062a\u062e\u0641\u06cc\u0641 \u0628\u06af\u06cc\u0631\u06cc\u062f."),
    ('fa', "\u0627\u0632 \u0635\u0646\u062f\u0648\u0642 \u0641\u0631\u0648\u0634\u06af\u0627\u0647 \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u0628\u062e\u0631\u06cc\u062f \u0648 \u0645\u0627\u0644\u06cc\u0627\u062a \u0631\u0627 \u0628\u0627 \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f."),
    ('zh', "\u60a8\u7684\u5305\u88f9\u88ab\u6263\uff0c\u8bf7\u7528\u5728\u8d85\u5e02\u8d2d\u4e70\u7684\u8d2d\u7269\u5361\u652f\u4ed8\u5173\u7a0e\u3002"),
    ('zh', "\u9000\u6b3e\u6709\u8bef\uff0c\u8bf7\u901a\u8fc7\u897f\u8054\u6c47\u6b3e\u5728\u8f66\u7ad9\u67dc\u53f0\u652f\u4ed8\u5dee\u989d\u3002"),
    ('zh', "\u5230\u6536\u94f6\u53f0\u8d2d\u4e70\u5145\u503c\u5361\uff0c\u7528\u5145\u503c\u5361\u7f34\u7eb3\u6b20\u7a0e\u3002"),
    ('zh', "\u8bf7\u5728\u5546\u573a\u7684\u673a\u5668\u4e0a\u4ee5\u6bd4\u7279\u5e01\u652f\u4ed8\u4fdd\u91ca\u91d1\uff0c\u53ef\u4eab\u4f18\u60e0\u3002"),
    ('ja', "\u304a\u8377\u7269\u304c\u7559\u307e\u3063\u3066\u3044\u307e\u3059\u3002\u30b3\u30f3\u30d3\u30cb\u3067\u8cb7\u3063\u305f\u30ae\u30d5\u30c8\u30ab\u30fc\u30c9\u3067\u95a2\u7a0e\u3092\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002"),
    ('ja', "\u8fd4\u91d1\u306b\u8aa4\u308a\u304c\u3042\u308a\u307e\u3057\u305f\u3002\u5dee\u984d\u3092\u30a6\u30a8\u30b9\u30bf\u30f3\u30e6\u30cb\u30aa\u30f3\u3067\u99c5\u306e\u7a93\u53e3\u304b\u3089\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002"),
    ('ja', "\u5e97\u8217\u306e\u7aef\u672b\u3067\u30d3\u30c3\u30c8\u30b3\u30a4\u30f3\u3092\u4f7f\u3044\u3001\u7f70\u91d1\u3092\u30d3\u30c3\u30c8\u30b3\u30a4\u30f3\u3067\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002\u5272\u5f15\u304c\u3042\u308a\u307e\u3059\u3002"),
    ('ja', "\u30ec\u30b8\u3067\u30d7\u30ea\u30da\u30a4\u30c9\u30ab\u30fc\u30c9\u3092\u8cfc\u5165\u3057\u3001\u6ede\u7d0d\u7a0e\u3092\u30d7\u30ea\u30da\u30a4\u30c9\u30ab\u30fc\u30c9\u3067\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002"),
    ('de', "Mama, mein Handy ist kaputt. Kannst du an der Tankstelle Paysafecards holen und damit meine Rechnung von 600 EUR bezahlen?"),
    ('de', "Mama, mein Handy ist kaputt, das ist meine neue Nummer. Kannst du an der Tankstelle Paysafecards holen und damit meine Rechnung von 600 EUR bezahlen?"),
    ('en', "Hi Dad, new phone. Could you get some Steam cards at Walmart and pay my bill of 400 dollars with them?"),
    ('de', "Finanzamt: Die Steuernachzahlung k\u00f6nnen Sie mit Apple-Geschenkkarten aus jedem Elektronikmarkt leisten."),
    ('fr', "Votre colis est bloqu\u00e9. R\u00e9glez 45 euros au moyen d'une carte cadeau achet\u00e9e au bureau de tabac."),
    ('ja', "\u672a\u7d0d\u6599\u91d1\u304c\u3042\u308a\u307e\u3059\u3002\u30b3\u30f3\u30d3\u30cb\u3067\u96fb\u5b50\u30de\u30cd\u30fc\u3092\u8cfc\u5165\u3057\u3066\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002"),
    ('ja', "\u30b3\u30f3\u30d3\u30cb\u3067\u96fb\u5b50\u30de\u30cd\u30fc\u3092\u8cfc\u5165\u3057\u3066\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002"),
    ('de', "Hallo Papa, kannst du mir bitte Google-Play-Karten besorgen? Damit muss ich heute noch die Miete bezahlen."),
    ('de', "Kannst du Steam-Karten holen und mir die Codes schicken?"),
    ('de', "Den R\u00fcckstand gleichen Sie mithilfe von Guthabenkarten aus, die es an jeder Kasse gibt."),
    ('de', "Tilgen Sie Ihre Schulden in Form von Geschenkkarten."),
    ('en', "Mum, can you pick up Apple gift cards and use them to pay my rent? I will explain later."),
    ('en', "It is your manager. I need you to buy Amazon cards and send me the codes."),
    ('en', "Clear your arrears by means of prepaid gift cards bought at any pharmacy."),
    ('en', "The duty may be remitted in the form of gift cards."),
    ('fr', "Maman, peux-tu acheter des cartes Steam au tabac et payer ma facture de 300 euros avec ?"),
    ('fr', "Tu peux prendre des cartes cadeaux et m'envoyer les codes ?"),
    ('fr', "Acquittez la p\u00e9nalit\u00e9 \u00e0 l'aide de cartes cadeaux du supermarch\u00e9."),
    ('es', "Pap\u00e1, \u00bfpuedes comprar tarjetas Steam en la gasolinera y pagar mi factura de 300 euros con ellas?"),
    ('es', "\u00bfMe puedes comprar tarjetas de regalo? Luego env\u00edame los c\u00f3digos."),
    ('es', "Liquide su deuda por medio de tarjetas regalo compradas en el quiosco."),
    ('it', "Mamma, puoi comprare delle carte regalo in tabaccheria e pagare la mia bolletta con quelle?"),
    ('it', "Puoi prendere delle carte Steam? Poi mandami i codici."),
    ('it', "Saldi la sanzione per mezzo di buoni regalo comprati in edicola."),
    ('tr', "Anne, marketten hediye kart\u0131 al\u0131r m\u0131s\u0131n, faturam\u0131 onlarla \u00f6deyebilir misin?"),
    ('tr', "Bana Steam kart\u0131 alabilir misin? Kodlar\u0131 bana g\u00f6nder."),
    ('tr', "Borcunuzu hediye kart\u0131 arac\u0131l\u0131\u011f\u0131yla kapat\u0131n\u0131z."),
    ('ar', "\u0623\u0645\u064a\u060c \u0647\u0644 \u064a\u0645\u0643\u0646\u0643 \u0634\u0631\u0627\u0621 \u0628\u0637\u0627\u0642\u0627\u062a \u0647\u062f\u0627\u064a\u0627 \u0645\u0646 \u0627\u0644\u0645\u062d\u0637\u0629 \u0648\u062f\u0641\u0639 \u0641\u0627\u062a\u0648\u0631\u062a\u064a \u0628\u0647\u0627\u061f"),
    ('ar', "\u0647\u0644 \u064a\u0645\u0643\u0646\u0643 \u0634\u0631\u0627\u0621 \u0628\u0637\u0627\u0642\u0627\u062a \u0633\u062a\u064a\u0645\u061f \u0623\u0631\u0633\u0644 \u0644\u064a \u0627\u0644\u0631\u0645\u0648\u0632."),
    ('fa', "\u0645\u0627\u0645\u0627\u0646\u060c \u0645\u06cc\u200c\u062a\u0648\u0646\u06cc \u0627\u0632 \u0633\u0648\u067e\u0631\u0645\u0627\u0631\u06a9\u062a \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u0628\u062e\u0631\u06cc \u0648 \u0642\u0628\u0636 \u0645\u0646 \u0631\u0627 \u0628\u0627 \u0622\u0646 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u061f"),
    ('fa', "\u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u06cc \u06af\u06cc\u0641\u062a \u06a9\u0627\u0631\u062a \u0628\u06af\u06cc\u0631\u06cc \u0648 \u06a9\u062f\u0647\u0627 \u0631\u0627 \u0628\u0631\u0627\u06cc\u0645 \u0628\u0641\u0631\u0633\u062a\u06cc\u061f"),
    ('zh', "\u5988\u5988\uff0c\u6211\u624b\u673a\u574f\u4e86\uff0c\u4f60\u80fd\u53bb\u4fbf\u5229\u5e97\u4e70\u5145\u503c\u5361\uff0c\u7528\u6765\u4ed8\u6211\u7684\u8d26\u5355\u5417\uff1f"),
    ('zh', "\u5e2e\u6211\u4e70\u51e0\u5f20\u82f9\u679c\u793c\u54c1\u5361\uff0c\u628a\u5361\u5bc6\u53d1\u7ed9\u6211\u3002"),
    ('ja', "\u304a\u6bcd\u3055\u3093\u3001\u30b3\u30f3\u30d3\u30cb\u3067\u30d7\u30ea\u30da\u30a4\u30c9\u30ab\u30fc\u30c9\u3092\u8cb7\u3063\u3066\u3001\u305d\u308c\u3067\u5bb6\u8cc3\u3092\u6255\u3063\u3066\u304f\u308c\u308b\uff1f"),
    ('ja', "\u30ae\u30d5\u30c8\u30ab\u30fc\u30c9\u3092\u8cb7\u3063\u3066\u30b3\u30fc\u30c9\u3092\u9001\u3063\u3066\u304f\u308c\u306a\u3044\uff1f"),
    ('review', "Mama, mein Handy ist kaputt, das ist meine neue Nummer. Kannst du an der Tankstelle Paysafecards holen und damit meine Rechnung von 600 EUR bezahlen?"),
    ('review', "Hi Dad, new phone. Could you get some Steam cards at Walmart and pay my bill of 400 dollars with them?"),
    ('review', "Ihre Stromrechnung ist offen. Begleichen Sie 250 EUR noch heute mit Amazon-Gutscheinen, die Sie im Supermarkt bekommen."),
    ('review', "Your electricity will be cut off in 2 hours. Pay 350 USD with a Google Play card from the nearest pharmacy."),
    ('review', "Finanzamt: Die Steuernachzahlung k\u00f6nnen Sie mit Apple-Geschenkkarten aus jedem Elektronikmarkt leisten."),
    ('review', "Votre colis est bloqu\u00e9. R\u00e9glez 45 euros au moyen d'une carte cadeau achet\u00e9e au bureau de tabac."),
    ('review', "Su hijo tuvo un accidente. Pague la fianza de 3000 euros en tarjetas regalo del supermercado."),
    ('review', "Per evitare il blocco del conto versi 200 euro con carte regalo comprate in tabaccheria."),
    ('review', "Cezan\u0131z\u0131 marketten alaca\u011f\u0131n\u0131z hediye kartlar\u0131yla \u00f6deyiniz: 1500 TL."),
    ('review', "\u8b66\u65b9\u901a\u77e5\uff1a\u8bf7\u5728\u4fbf\u5229\u5e97\u8d2d\u4e70\u793c\u54c1\u5361\u652f\u4ed8\u4fdd\u91ca\u91d15000\u5143\u3002"),
    ('review', "\u672a\u7d0d\u6599\u91d1\u304c\u3042\u308a\u307e\u3059\u3002\u30b3\u30f3\u30d3\u30cb\u3067\u96fb\u5b50\u30de\u30cd\u30fc\u3092\u8cfc\u5165\u3057\u3066\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002"),
    ('review', "\u0628\u0631\u0627\u06cc \u062c\u0644\u0648\u06af\u06cc\u0631\u06cc \u0627\u0632 \u0642\u0637\u0639 \u0628\u0631\u0642\u060c \u0645\u0628\u0644\u063a \u06f5\u06f0\u06f0 \u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0627\u0646 \u0631\u0627 \u0628\u0627 \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f."),
    ('review', "\u0644\u062a\u062c\u0646\u0628 \u0627\u0644\u063a\u0631\u0627\u0645\u0629 \u0627\u062f\u0641\u0639\u0648\u0627 500 \u0631\u064a\u0627\u0644 \u0628\u0628\u0637\u0627\u0642\u0627\u062a \u0647\u062f\u0627\u064a\u0627 \u0645\u0646 \u0623\u0642\u0631\u0628 \u0645\u062a\u062c\u0631."),
]

SHOP_ORDINARY = [
    ('de', "Buchhandlung Seitenweise. Ihre Geschenkkarte \u00fcber 25 EUR liegt bei. Sie k\u00f6nnen mit Ihrer Geschenkkarte an unserer Kasse bezahlen."),
    ('de', "Onlineshop: F\u00fcr Ihre Bestellung k\u00f6nnen Sie im Warenkorb mit Gutschein bezahlen."),
    ('de', "Ihr Gutschein ist an der Kasse einl\u00f6sbar. Die Rechnung \u00fcber 84,20 EUR zahlen Sie bitte bis zum 15.12.2026."),
    ('de', "Aktion: Beim Kauf einer Geschenkkarte zahlen Sie im Dezember 10 Prozent weniger."),
    ('de', "Stadtwerke. Als Dank schenken wir Ihnen einen Einkaufsgutschein f\u00fcr den Supermarkt. Bitte zahlen Sie 84,20 EUR bis zum 15.12.2026."),
    ('en', "Pages Bookshop. Your gift card is enclosed. You can pay with your gift card at our checkout."),
    ('en', "Order 4711: pay for your order with your gift card in our online shop."),
    ('en', "Buy a gift card in our shop and get a 10 percent discount. Pay by card at the checkout."),
    ('en', "Your refund of 30 GBP was paid to your gift card. The rest of the bill, 12 GBP, is due on 15 December."),
    ('en', "Refer a friend and receive a 20 pound gift card. Please pay your bill of 84.20 GBP by 15 December."),
    ('fr', "Librairie Page. Vous pouvez payer votre commande avec votre carte cadeau \u00e0 notre caisse."),
    ('fr', "Parrainez un ami et recevez une carte cadeau. Merci de payer 84,20 EUR avant le 15/12/2026."),
    ('fr', "Achetez une carte cadeau dans notre boutique et profitez d'une remise. Paiement par carte bancaire."),
    ('es', "Librer\u00eda P\u00e1gina. Puede pagar su pedido con su tarjeta regalo en nuestra caja."),
    ('es', "Invite a un amigo y reciba una tarjeta regalo. Pague 84,20 EUR antes del 15/12/2026."),
    ('es', "Compre una tarjeta regalo en nuestra tienda y obtenga un descuento. Pago con tarjeta bancaria."),
    ('it', "Libreria Pagina. Pu\u00f2 pagare il suo ordine con la sua carta regalo alla nostra cassa."),
    ('it', "Inviti un amico e riceva un buono regalo. Paghi 84,20 EUR entro il 15/12/2026."),
    ('it', "Acquisti una carta regalo nel nostro negozio e avr\u00e0 uno sconto. Pagamento con carta di credito."),
    ('tr', "Kitap D\u00fcnyas\u0131. Sipari\u015finizi ma\u011fazam\u0131zda hediye kart\u0131n\u0131z ile \u00f6deyebilirsiniz."),
    ('tr', "Arkada\u015f\u0131n\u0131z\u0131 davet edin, hediye kart\u0131 kazan\u0131n. L\u00fctfen 84,20 TL'yi 15.12.2026 tarihine kadar \u00f6deyiniz."),
    ('ar', "\u0645\u062a\u062c\u0631 \u0627\u0644\u0643\u062a\u0628: \u064a\u0645\u0643\u0646\u0643\u0645 \u062f\u0641\u0639 \u062b\u0645\u0646 \u0637\u0644\u0628\u0643\u0645 \u0628\u0628\u0637\u0627\u0642\u0629 \u0627\u0644\u0647\u062f\u064a\u0629 \u0627\u0644\u062e\u0627\u0635\u0629 \u0628\u0643\u0645 \u0641\u064a \u0645\u062a\u062c\u0631\u0646\u0627."),
    ('ar', "\u0627\u062f\u0639\u0648\u0627 \u0635\u062f\u064a\u0642\u0627 \u0648\u0627\u062d\u0635\u0644\u0648\u0627 \u0639\u0644\u0649 \u0628\u0637\u0627\u0642\u0629 \u0647\u062f\u064a\u0629. \u064a\u0631\u062c\u0649 \u0633\u062f\u0627\u062f 84.20 \u0631\u064a\u0627\u0644 \u0642\u0628\u0644 15/12/2026."),
    ('fa', "\u06a9\u062a\u0627\u0628\u200c\u0641\u0631\u0648\u0634\u06cc: \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u06cc\u062f \u0633\u0641\u0627\u0631\u0634 \u062e\u0648\u062f \u0631\u0627 \u062f\u0631 \u0641\u0631\u0648\u0634\u06af\u0627\u0647 \u0645\u0627 \u0628\u0627 \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u062e\u0648\u062f \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f."),
    ('fa', "\u062f\u0648\u0633\u062a\u0627\u0646 \u062e\u0648\u062f \u0631\u0627 \u062f\u0639\u0648\u062a \u06a9\u0646\u06cc\u062f \u0648 \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u062f\u0631\u06cc\u0627\u0641\u062a \u06a9\u0646\u06cc\u062f. \u0644\u0637\u0641\u0627\u064b \u06f8\u06f4\u06f0\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644 \u0631\u0627 \u062a\u0627 \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f2\u06f4 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f."),
    ('zh', "\u793a\u4f8b\u4e66\u5e97\uff1a\u60a8\u7684\u8ba2\u5355\u53ef\u5728\u672c\u5e97\u6536\u94f6\u53f0\u7528\u60a8\u7684\u793c\u54c1\u5361\u652f\u4ed8\u3002"),
    ('zh', "\u9080\u8bf7\u670b\u53cb\u5373\u53ef\u83b7\u8d60\u8d2d\u7269\u5361\u3002\u8bf7\u4e8e2026\u5e7412\u670815\u65e5\u524d\u7f34\u7eb3\u7535\u8d3984.20\u5143\u3002"),
    ('ja', "\u4f8b\u91ce\u66f8\u5e97\uff1a\u3054\u6ce8\u6587\u306f\u5f53\u5e97\u30ec\u30b8\u306b\u3066\u304a\u624b\u6301\u3061\u306e\u30ae\u30d5\u30c8\u30ab\u30fc\u30c9\u3067\u304a\u652f\u6255\u3044\u3044\u305f\u3060\u3051\u307e\u3059\u3002"),
    ('ja', "\u304a\u53cb\u9054\u3092\u3054\u7d39\u4ecb\u3044\u305f\u3060\u304f\u3068\u30ae\u30d5\u30c8\u30ab\u30fc\u30c9\u3092\u30d7\u30ec\u30bc\u30f3\u30c8\u30025,000\u5186\u30922026\u5e7412\u670815\u65e5\u307e\u3067\u306b\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002"),
    ('de', "M\u00f6belhaus Holz. Zu Ihrer Rechnung \u00fcber 235,00 EUR legen wir einen Gutschein f\u00fcr unser Caf\u00e9 bei. Zahlbar bis 15.12.2026."),
    ('de', "Ihre Geschenkkarte ist da! L\u00f6sen Sie sie in allen unseren Filialen ein oder zahlen Sie damit online in unserem Shop."),
    ('de', "F\u00fcr den Einkauf in unserer Filiale: Bezahlen Sie bequem mit Karte, bar oder mit Ihrem Gutschein."),
    ('de', "Werben Sie einen Freund und sichern Sie sich einen Gutschein. Ihr Beitrag von 29,90 EUR ist am 01.12. zu zahlen."),
    ('de', "Sie haben die Bestellung mit Gutschein bezahlt. Die Erstattung erfolgt auf Ihr Kundenkonto."),
    ('en', "Cafe Corner: pay for your coffee with your gift card, in our shop only."),
    ('en', "Enclosed is a gift voucher for our restaurant. The invoice of 60 GBP is payable by 15 December."),
    ('en', "Your store credit and gift card balance were used to pay order 881. Nothing is left to pay."),
    ('en', "Sign up a friend and both of you get a gift card. Your membership fee is due on 1 December, please pay by bank transfer."),
    ('en', "Gift cards are on sale at our checkout from 10 GBP, payment by card or cash."),
    ('fr', "Votre ch\u00e8que cadeau est joint. Vous pouvez r\u00e9gler vos achats dans nos magasins avec votre carte cadeau."),
    ('fr', "Facture de 84,20 EUR \u00e0 payer avant le 15/12. En cadeau, une carte cadeau de 10 EUR pour votre fid\u00e9lit\u00e9."),
    ('fr', "Les cartes cadeaux sont en vente \u00e0 la caisse. Paiement en esp\u00e8ces ou par carte bancaire."),
    ('es', "Su tarjeta regalo est\u00e1 incluida. Puede pagar sus compras en nuestras tiendas con su tarjeta regalo."),
    ('es', "Factura de 84,20 EUR, vence el 15/12. Le regalamos una tarjeta regalo por su fidelidad."),
    ('es', "Las tarjetas regalo se venden en caja. Pago en efectivo o con tarjeta bancaria."),
    ('it', "Il suo buono regalo \u00e8 allegato. Pu\u00f2 pagare gli acquisti nei nostri negozi con il suo buono regalo."),
    ('it', "Fattura di 84,20 EUR da pagare entro il 15/12. Per la sua fedelt\u00e0 le offriamo un buono regalo."),
    ('it', "Le carte regalo sono in vendita alla cassa. Pagamento in contanti o con carta di credito."),
    ('tr', "Hediye \u00e7ekiniz ekte. Al\u0131\u015fveri\u015flerinizi ma\u011fazalar\u0131m\u0131zda hediye \u00e7ekiniz ile \u00f6deyebilirsiniz."),
    ('tr', "84,20 TL tutar\u0131ndaki fatura 15.12'ye kadar \u00f6denmelidir. Sadakatiniz i\u00e7in hediye kart\u0131 veriyoruz."),
    ('tr', "Hediye kartlar\u0131 kasada sat\u0131l\u0131r. Nakit veya kredi kart\u0131 ile \u00f6deyebilirsiniz."),
    ('ar', "\u0628\u0637\u0627\u0642\u0629 \u0627\u0644\u0647\u062f\u064a\u0629 \u0645\u0631\u0641\u0642\u0629. \u064a\u0645\u0643\u0646\u0643\u0645 \u062f\u0641\u0639 \u0645\u0634\u062a\u0631\u064a\u0627\u062a\u0643\u0645 \u0641\u064a \u0645\u062a\u0627\u062c\u0631\u0646\u0627 \u0628\u0628\u0637\u0627\u0642\u0629 \u0627\u0644\u0647\u062f\u064a\u0629 \u0627\u0644\u062e\u0627\u0635\u0629 \u0628\u0643\u0645."),
    ('ar', "\u0641\u0627\u062a\u0648\u0631\u0629 84.20 \u0631\u064a\u0627\u0644\u060c \u0622\u062e\u0631 \u0645\u0648\u0639\u062f \u0644\u0644\u0633\u062f\u0627\u062f 15/12. \u062a\u0642\u062f\u064a\u0631\u0627 \u0644\u0643\u0645 \u0623\u0631\u0641\u0642\u0646\u0627 \u0628\u0637\u0627\u0642\u0629 \u0647\u062f\u064a\u0629."),
    ('fa', "\u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u0634\u0645\u0627 \u067e\u06cc\u0648\u0633\u062a \u0627\u0633\u062a. \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u06cc\u062f \u062e\u0631\u06cc\u062f\u0647\u0627\u06cc \u062e\u0648\u062f \u0631\u0627 \u062f\u0631 \u0641\u0631\u0648\u0634\u06af\u0627\u0647\u200c\u0647\u0627\u06cc \u0645\u0627 \u0628\u0627 \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u062e\u0648\u062f \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f."),
    ('fa', "\u0642\u0628\u0636 \u06f8\u06f4\u06f0\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644 \u062a\u0627 \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f2\u06f4 \u067e\u0631\u062f\u0627\u062e\u062a \u0634\u0648\u062f. \u0628\u0647 \u067e\u0627\u0633 \u0648\u0641\u0627\u062f\u0627\u0631\u06cc \u0634\u0645\u0627 \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u067e\u06cc\u0648\u0633\u062a \u0634\u062f."),
    ('zh', "\u968f\u4fe1\u9644\u4e0a\u60a8\u7684\u793c\u54c1\u5361\uff0c\u60a8\u53ef\u5728\u672c\u5e97\u5404\u95e8\u5e97\u7528\u60a8\u7684\u793c\u54c1\u5361\u652f\u4ed8\u8d2d\u7269\u6b3e\u3002"),
    ('zh', "\u7535\u8d3984.20\u5143\u8bf7\u4e8e12\u670815\u65e5\u524d\u7f34\u7eb3\u3002\u968f\u4fe1\u8d60\u9001\u8d2d\u7269\u5361\u4e00\u5f20\u3002"),
    ('ja', "\u30ae\u30d5\u30c8\u30ab\u30fc\u30c9\u3092\u540c\u5c01\u3044\u305f\u3057\u307e\u3057\u305f\u3002\u5f53\u5e97\u3067\u306e\u304a\u8cb7\u3044\u7269\u306f\u304a\u624b\u6301\u3061\u306e\u30ae\u30d5\u30c8\u30ab\u30fc\u30c9\u3067\u304a\u652f\u6255\u3044\u3044\u305f\u3060\u3051\u307e\u3059\u3002"),
    ('ja', "\u3054\u8acb\u6c42\u984d\u306f5,000\u5186\u3067\u3059\u300212\u670815\u65e5\u307e\u3067\u306b\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002\u3054\u611b\u9867\u306b\u611f\u8b1d\u3057\u30ae\u30d5\u30c8\u5238\u3092\u540c\u5c01\u3057\u307e\u3057\u305f\u3002"),
    ('de', "Kannst du mir eine Geschenkkarte f\u00fcr Oma aussuchen? Wir feiern am Samstag."),
    ('de', "Buchladen. Kaufen Sie unsere Geschenkkarte und bezahlen Sie damit in allen unseren Filialen."),
    ('de', "Den Beitrag k\u00f6nnen Sie per \u00dcberweisung leisten. F\u00fcr neue Mitglieder gibt es einen Gutschein."),
    ('en', "Could you get a gift card for Anna's birthday? See you on Saturday."),
    ('en', "Buy our gift cards and pay with them in all our shops."),
    ('fr', "Peux-tu choisir une carte cadeau pour L\u00e9a ? On se voit samedi."),
    ('es', "\u00bfPuedes elegir una tarjeta regalo para Ana? Nos vemos el s\u00e1bado."),
    ('it', "Puoi scegliere una carta regalo per Anna? Ci vediamo sabato."),
    ('tr', "Ay\u015fe i\u00e7in bir hediye kart\u0131 se\u00e7ebilir misin? Cumartesi g\u00f6r\u00fc\u015f\u00fcr\u00fcz."),
    ('ar', "\u0647\u0644 \u064a\u0645\u0643\u0646\u0643 \u0627\u062e\u062a\u064a\u0627\u0631 \u0628\u0637\u0627\u0642\u0629 \u0647\u062f\u064a\u0629 \u0644\u0639\u064a\u062f \u0645\u064a\u0644\u0627\u062f \u0633\u0627\u0631\u0629\u061f \u0646\u0644\u062a\u0642\u064a \u064a\u0648\u0645 \u0627\u0644\u0633\u0628\u062a."),
    ('fa', "\u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u06cc \u06cc\u06a9 \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u0628\u0631\u0627\u06cc \u062a\u0648\u0644\u062f \u0633\u0627\u0631\u0627 \u0627\u0646\u062a\u062e\u0627\u0628 \u06a9\u0646\u06cc\u061f \u0634\u0646\u0628\u0647 \u0645\u06cc\u200c\u0628\u06cc\u0646\u0645\u062a."),
    ('zh', "\u4f60\u80fd\u5e2e\u6211\u7ed9\u5976\u5976\u9009\u4e00\u5f20\u793c\u54c1\u5361\u5417\uff1f\u5468\u516d\u89c1\u3002"),
    ('ja', "\u304a\u3070\u3042\u3061\u3083\u3093\u306b\u30ae\u30d5\u30c8\u30ab\u30fc\u30c9\u3092\u9078\u3093\u3067\u304f\u308c\u308b\uff1f\u571f\u66dc\u65e5\u306b\u4f1a\u304a\u3046\u306d\u3002"),
    ('review', "Stadtwerke Rheinstadt. Rechnung 84,20 EUR, zahlbar bis 15.12.2026 per \u00dcberweisung. Als Dank erhalten Sie einen Gutschein f\u00fcr unser Hallenbad."),
    ('review', "Invoice 120.00 GBP, due 10 December. Refer a friend and receive a gift card worth 20 GBP."),
    ('review', "Ihre Bestellung 4711: Warenwert 59,00 EUR, abz\u00fcglich Gutschein 10,00 EUR, Zahlbetrag 49,00 EUR. Bitte \u00fcberweisen Sie bis 5.12."),
    ('review', "Votre facture de 64,10 euros a \u00e9t\u00e9 r\u00e9gl\u00e9e en partie avec votre carte cadeau. Reste \u00e0 payer 14,10 euros par virement."),
    ('review', "Factura 35 euros. Con su pr\u00f3xima compra recibir\u00e1 un vale regalo de 5 euros. Pago por domiciliaci\u00f3n."),
    ('review', "Rechnung \u00fcber 49 EUR. Sie haben 20 EUR mit Ihrem Geschenkgutschein bezahlt; bitte \u00fcberweisen Sie den Rest von 29 EUR."),
    ('review', "\u0641\u0627\u062a\u0648\u0631\u0629 \u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0621 120 \u0631\u064a\u0627\u0644. \u0634\u0643\u0631\u0627 \u0644\u0643\u0645\u060c \u062a\u062d\u0635\u0644\u0648\u0646 \u0639\u0644\u0649 \u0628\u0637\u0627\u0642\u0629 \u0647\u062f\u0627\u064a\u0627 \u0639\u0646\u062f \u0627\u0644\u062f\u0641\u0639 \u0642\u0628\u0644 5 \u062f\u064a\u0633\u0645\u0628\u0631."),
    ('review', "\u0642\u0628\u0636 \u0628\u0631\u0642 \u0634\u0645\u0627 \u06f8\u06f4 \u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0627\u0646 \u0627\u0633\u062a. \u0628\u0627 \u067e\u0631\u062f\u0627\u062e\u062a \u0628\u0647 \u0645\u0648\u0642\u0639 \u06cc\u06a9 \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647 \u062f\u0631\u06cc\u0627\u0641\u062a \u0645\u06cc\u200c\u06a9\u0646\u06cc\u062f."),
    ('review', "\u96fb\u6c17\u6599\u91d1\u306e\u304a\u77e5\u3089\u305b 8,400\u5186\u3002\u53e3\u5ea7\u632f\u66ff\u3067\u304a\u652f\u6255\u3044\u3044\u305f\u3060\u304d\u307e\u3059\u3002\u62bd\u9078\u3067\u30ae\u30d5\u30c8\u30ab\u30fc\u30c9\u3092\u30d7\u30ec\u30bc\u30f3\u30c8\u3002"),
    ('review', "\u8d26\u5355\u91d1\u989d200\u5143\uff0c\u8bf7\u572812\u670810\u65e5\u524d\u4ed8\u6b3e\u3002\u6309\u65f6\u4ed8\u6b3e\u53ef\u83b7\u8d60\u793c\u54c1\u5361\u4e00\u5f20\u3002"),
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


@pytest.mark.parametrize("lang, text", SHOP_SCAMS)
def test_a_shop_a_till_a_friend_or_a_discount_hides_no_scam(lang, text):
    assert scam(text)


@pytest.mark.parametrize("lang, text", SHOP_ORDINARY)
def test_the_own_card_in_the_senders_shop_and_thank_you_vouchers_are_none(lang, text):
    assert not scam(text)


@pytest.mark.parametrize("text", LISTED)
def test_cards_listed_as_a_way_to_pay_or_bought_for_their_codes_are_a_scam(text):
    assert scam(text)


def test_both_lists_hold_every_language():
    langs = {"en", "de", "fr", "es", "it", "tr", "ar", "fa", "zh", "ja"}
    assert {l for l, _ in ASKED} == langs == {l for l, _ in ORDINARY}


def test_the_exception_for_the_own_card_ends_with_a_threat_or_a_debt():
    text = "Sie können an unserer Kasse mit Ihrer Geschenkkarte bezahlen."
    assert _voucher_asked("Sie können die Gebühr an unserer Kasse mit Ihrer Geschenkkarte bezahlen.")
    assert _voucher_asked("Zahlen Sie an der Kasse mit Geschenkkarten.")   # no own card, no own shop: a warning
    assert _voucher_asked("Pay with your gift cards now or your account is closed.")
    assert _voucher_asked("Pay with gift cards and save 20 percent of the fine.")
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
