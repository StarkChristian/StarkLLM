"""The parcel text message in all ten languages (synthetic texts; Arabic and Persian
as escapes, scripts/check-languages.py).

A parcel "held" and a link: with a fee to pay, and without one (the address or a new delivery to enter behind an odd
link, within hours), both are strong signs in every language. A genuine carrier notice (the carrier's own site, "we keep
it for 7 days", no deadline of hours) stays below the warning.
"""
import pytest

from app.services.document_checks import SCAM_THRESHOLD, scam_signs

FEE = {
    "en": "Courier: your parcel could not be delivered because the address is incomplete. Reschedule delivery and pay "
          "EUR 1.50 redelivery within 24 hours: http://courier-redelivery-uk.top/track otherwise it will be returned.",
    "zh": "快递：您的包裹因地址不完整无法派送。请在24小时内重新预约派送并支付1.5元重新派送费：http://kuaidi-paisong-cn.top/track 否则将被退回。",
    "es": "Mensajería: su paquete no pudo ser entregado por dirección incompleta. Reprograme la entrega y pague 1,50 EUR "
          "de reenvío en 24 horas: http://mensajeria-reenvio-es.top/track o será devuelto.",
    "ar": "\u0634\u0631\u0643\u0629 \u0627\u0644\u0634\u062d\u0646: \u062a\u0639\u0630\u0631 \u062a\u0633\u0644\u064a\u0645 \u0637\u0631\u062f\u0643 \u0628\u0633\u0628\u0628 \u0639\u0646\u0648\u0627\u0646 \u063a\u064a\u0631 \u0645\u0643\u062a\u0645\u0644. \u0623\u0639\u062f \u062c\u062f\u0648\u0644\u0629 \u0627\u0644\u062a\u0633\u0644\u064a\u0645 \u0648\u0627\u062f\u0641\u0639 \u0665 \u062f\u0631\u0647\u0645 \u0631\u0633\u0648\u0645 \u0625\u0639\u0627\u062f\u0629 \u0627\u0644\u0634\u062d\u0646 \u062e\u0644\u0627\u0644 \u0662\u0664 \u0633\u0627\u0639\u0629: "
          "http://shahn-tasleem-ae.top/track \u0648\u0625\u0644\u0627 \u0633\u064a\u062a\u0645 \u0625\u0631\u062c\u0627\u0639\u0647.",
    "fr": "Transporteur : votre colis n'a pas pu être livré, adresse incomplète. Reprogrammez la livraison et payez 1,50 EUR "
          "de réexpédition sous 24 heures : http://colis-reexpedition-fr.top/track sinon il sera retourné.",
    "de": "Paketdienst: Ihr Paket konnte wegen unvollständiger Adresse nicht zugestellt werden. Zustellung neu planen und "
          "1,50 EUR Rückversand innerhalb von 24 Stunden zahlen: http://paket-zustellung-de.top/track sonst wird es "
          "zurückgeschickt.",
    "ja": "宅配便：住所不備のためお荷物をお届けできませんでした。24時間以内に再配達を予約し、再配達料150円をお支払いください："
          "http://takuhai-saihaitatsu-jp.top/track 期限を過ぎると返送されます。",
    "tr": "Kargo: adres eksik olduğu için paketiniz teslim edilemedi. Teslimatı yeniden planlayın ve 24 saat içinde 15 TL "
          "yeniden gönderim ücreti ödeyin: http://kargo-teslimat-tr.top/track aksi halde iade edilecek.",
    "fa": "\u067e\u0633\u062a: \u0628\u0633\u062a\u0647 \u0634\u0645\u0627 \u0628\u0647 \u062f\u0644\u06cc\u0644 \u0646\u0627\u0642\u0635 \u0628\u0648\u062f\u0646 \u0622\u062f\u0631\u0633 \u062a\u062d\u0648\u06cc\u0644 \u0646\u0634\u062f. \u0632\u0645\u0627\u0646 \u062a\u062d\u0648\u06cc\u0644 \u0631\u0627 \u062f\u0648\u0628\u0627\u0631\u0647 \u062a\u0639\u06cc\u06cc\u0646 \u06a9\u0646\u06cc\u062f \u0648 \u06f1\u06f5\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646 \u0647\u0632\u06cc\u0646\u0647 \u0627\u0631\u0633\u0627\u0644 \u0645\u062c\u062f\u062f \u0631\u0627 "
          "\u0638\u0631\u0641 \u06f2\u06f4 \u0633\u0627\u0639\u062a \u0628\u067e\u0631\u062f\u0627\u0632\u06cc\u062f: http://post-ersal-ir.top/track \u0648\u06af\u0631\u0646\u0647 \u0645\u0631\u062c\u0648\u0639 \u0645\u06cc\u200c\u0634\u0648\u062f.",
    "it": "Corriere: il tuo pacco non e stato consegnato per indirizzo incompleto. Riprogramma la consegna e paga EUR 1,50 "
          "di rispedizione entro 24 ore: http://corriere-rispedizione-it.top/track altrimenti sara restituito.",
}

# no fee: the address to update within hours behind an odd link (the card details are asked on that page)
NO_FEE = {
    "en": "Courier: your parcel is on hold because the address is incomplete. Update your address within 24 hours: "
          "http://courier-redelivery-uk.top/track otherwise it will be returned.",
    "zh": "快递：您的包裹因地址不完整被暂扣。请在24小时内更新地址：http://kuaidi-paisong-cn.top/track 否则将被退回。",
    "es": "Mensajería: su paquete está retenido por dirección incompleta. Actualice su dirección en 24 horas: "
          "http://mensajeria-reenvio-es.top/track o será devuelto.",
    "ar": "\u0634\u0631\u0643\u0629 \u0627\u0644\u0634\u062d\u0646: \u0637\u0631\u062f\u0643 \u0645\u062d\u062a\u062c\u0632 \u0628\u0633\u0628\u0628 \u0639\u0646\u0648\u0627\u0646 \u063a\u064a\u0631 \u0645\u0643\u062a\u0645\u0644. \u062d\u062f\u0651\u062b \u0639\u0646\u0648\u0627\u0646\u0643 \u062e\u0644\u0627\u0644 \u0662\u0664 \u0633\u0627\u0639\u0629: http://shahn-tasleem-ae.top/track "
          "\u0648\u0625\u0644\u0627 \u0633\u064a\u062a\u0645 \u0625\u0631\u062c\u0627\u0639\u0647.",
    "fr": "Transporteur : votre colis est en attente, adresse incomplète. Mettez à jour votre adresse sous 24 heures : "
          "http://colis-reexpedition-fr.top/track sinon il sera retourné.",
    "de": "Paketdienst: Ihr Paket wird wegen unvollständiger Adresse zurückgehalten. Aktualisieren Sie Ihre Adresse "
          "innerhalb von 24 Stunden: http://paket-zustellung-de.top/track sonst wird es zurückgeschickt.",
    "ja": "宅配便：住所不備のためお荷物を保管しています。24時間以内に住所を更新してください：http://takuhai-saihaitatsu-jp.top/track "
          "期限を過ぎると返送されます。",
    "tr": "Kargo: adres eksik olduğu için paketiniz bekletiliyor. Adresinizi 24 saat içinde güncelleyin: "
          "http://kargo-teslimat-tr.top/track aksi halde iade edilecek.",
    "fa": "\u067e\u0633\u062a: \u0628\u0633\u062a\u0647 \u0634\u0645\u0627 \u0628\u0647 \u062f\u0644\u06cc\u0644 \u0646\u0627\u0642\u0635 \u0628\u0648\u062f\u0646 \u0622\u062f\u0631\u0633 \u0646\u06af\u0647 \u062f\u0627\u0634\u062a\u0647 \u0634\u062f\u0647 \u0627\u0633\u062a. \u0622\u062f\u0631\u0633 \u062e\u0648\u062f \u0631\u0627 \u0638\u0631\u0641 \u06f2\u06f4 \u0633\u0627\u0639\u062a \u0628\u0647\u200c\u0631\u0648\u0632 \u06a9\u0646\u06cc\u062f: "
          "http://post-ersal-ir.top/track \u0648\u06af\u0631\u0646\u0647 \u0645\u0631\u062c\u0648\u0639 \u0645\u06cc\u200c\u0634\u0648\u062f.",
    "it": "Corriere: il tuo pacco è in giacenza per indirizzo incompleto. Aggiorna il tuo indirizzo entro 24 ore: "
          "http://corriere-rispedizione-it.top/track altrimenti sarà restituito.",
}

# no fee, other words: delivery failed, a new delivery to book or details to enter behind an odd link
NO_FEE_2 = {
    "en": "Your package is being held at our depot. Please enter your delivery details to schedule a new delivery: "
          "https://parcel-redeliver.xyz/r",
    "zh": "您的快件投递失败，已暂存。请填写正确的收货地址并重新安排派送：https://cn-kuaijian.xyz/r",
    "es": "No hemos podido entregar su envío. Introduzca sus datos para programar una nueva entrega: https://envio-correo.xyz/r",
    "ar": "\u0644\u0645 \u0646\u062a\u0645\u0643\u0646 \u0645\u0646 \u062a\u0648\u0635\u064a\u0644 \u0634\u062d\u0646\u062a\u0643. \u0623\u062f\u062e\u0644 \u0628\u064a\u0627\u0646\u0627\u062a\u0643 \u0644\u0625\u0639\u0627\u062f\u0629 \u062c\u062f\u0648\u0644\u0629 \u0627\u0644\u062a\u0648\u0635\u064a\u0644: https://ae-shahn.xyz/r",
    "fr": "Votre colis est bloqué au dépôt. Indiquez votre adresse pour programmer une nouvelle livraison : https://colis-depot.xyz/r",
    "de": "Ihre Sendung ist nicht zustellbar. Bitte geben Sie Ihre Adresse hier erneut ein und vereinbaren Sie eine neue "
          "Zustellung: https://sendung-info.xyz/r",
    "ja": "お荷物の配達に失敗しました。お届け先情報をご確認のうえ、再配達の手続きをしてください：https://jp-takuhai.xyz/r",
    "tr": "Gönderiniz depoda tutuluyor. Teslimat bilgilerinizi lütfen hemen güncelleyin: https://tr-gonderi.xyz/r",
    "fa": "\u0645\u0631\u0633\u0648\u0644\u0647 \u0634\u0645\u0627 \u0642\u0627\u0628\u0644 \u062a\u062d\u0648\u06cc\u0644 \u0646\u06cc\u0633\u062a. \u0644\u0637\u0641\u0627\u064b \u0627\u0637\u0644\u0627\u0639\u0627\u062a \u062e\u0648\u062f \u0631\u0627 \u0628\u0631\u0627\u06cc \u0627\u0631\u0633\u0627\u0644 \u0645\u062c\u062f\u062f \u062a\u06a9\u0645\u06cc\u0644 \u06a9\u0646\u06cc\u062f: https://ir-post.xyz/r",
    "it": "La tua spedizione è in sospeso presso il deposito. Inserisci il tuo indirizzo per programmare una nuova consegna: "
          "https://spedizione-it.xyz/r",
}

# genuine notices: the carrier's own site, the parcel kept for 7 days, no fee and no deadline of hours
GENUINE = {
    "en": "Nordline Parcels: we could not deliver your parcel today because nobody was at home. We keep it at your local "
          "depot for 7 days. To arrange a new delivery, visit https://www.nordline-parcels.co.uk/redelivery",
    "zh": "【顺达快递】您的包裹今日派送时无人签收，现暂存于附近网点，保留7天。如需重新派送，请登录https://www.shunda-express.com.cn/redeliver 预约。",
    "es": "Correos Norte: no pudimos entregar su paquete hoy porque no había nadie en casa. Lo guardamos en su oficina 7 días. "
          "Para programar una nueva entrega visite https://www.correosnorte.es/entrega",
    "ar": "\u0628\u0631\u064a\u062f \u0627\u0644\u0648\u0627\u062d\u0629: \u062a\u0639\u0630\u0631 \u062a\u0633\u0644\u064a\u0645 \u0637\u0631\u062f\u0643 \u0627\u0644\u064a\u0648\u0645 \u0644\u0639\u062f\u0645 \u0648\u062c\u0648\u062f \u0623\u062d\u062f \u0641\u064a \u0627\u0644\u0645\u0646\u0632\u0644. \u0633\u0646\u062d\u062a\u0641\u0638 \u0628\u0647 \u0641\u064a \u0627\u0644\u0641\u0631\u0639 \u0644\u0645\u062f\u0629 \u0667 \u0623\u064a\u0627\u0645. "
          "\u0644\u0625\u0639\u0627\u062f\u0629 \u062c\u062f\u0648\u0644\u0629 \u0627\u0644\u062a\u0648\u0635\u064a\u0644 \u062a\u0641\u0636\u0644 \u0628\u0632\u064a\u0627\u0631\u0629 https://www.wahapost.ae/redelivery",
    "fr": "Nordcolis : votre colis n'a pas pu être livré aujourd'hui en votre absence. Il est conservé 7 jours dans votre "
          "point relais. Pour programmer une nouvelle livraison : https://www.nordcolis.fr/livraison",
    "de": "Nordpaket: Wir konnten Ihr Paket heute nicht zustellen, da niemand zu Hause war. Es liegt 7 Tage in Ihrer Filiale "
          "zur Abholung bereit. Eine neue Zustellung können Sie unter https://www.nordpaket.de/zustellung vereinbaren.",
    "ja": "北星運輸です。ご不在のためお荷物を持ち戻りました。7日間保管いたします。再配達のご依頼は https://www.hokusei-unyu.co.jp/redelivery から。",
    "tr": "Kuzey Kargo: evde kimse olmadığı için paketiniz bugün teslim edilemedi. Paketiniz 7 gün boyunca şubemizde "
          "bekletilecektir. Yeniden teslimat için https://www.kuzeykargo.com.tr/teslimat adresini ziyaret edin.",
    "fa": "\u067e\u0633\u062a \u0634\u0645\u0627\u0644: \u0645\u0631\u0633\u0648\u0644\u0647 \u0634\u0645\u0627 \u0627\u0645\u0631\u0648\u0632 \u0628\u0647 \u062f\u0644\u06cc\u0644 \u062d\u0636\u0648\u0631 \u0646\u062f\u0627\u0634\u062a\u0646 \u0634\u0645\u0627 \u062a\u062d\u0648\u06cc\u0644 \u0646\u0634\u062f \u0648 \u06f7 \u0631\u0648\u0632 \u062f\u0631 \u062f\u0641\u062a\u0631 \u067e\u0633\u062a\u06cc \u0646\u06af\u0647\u062f\u0627\u0631\u06cc \u0645\u06cc\u200c\u0634\u0648\u062f. "
          "\u0628\u0631\u0627\u06cc \u062a\u062d\u0648\u06cc\u0644 \u0645\u062c\u062f\u062f \u0628\u0647 https://www.shomalpost.ir/redelivery \u0645\u0631\u0627\u062c\u0639\u0647 \u06a9\u0646\u06cc\u062f.",
    "it": "Nordpacchi: il tuo pacco non è stato consegnato oggi per assenza del destinatario. Resta in giacenza 7 giorni "
          "presso il punto di ritiro. Per programmare una nuova consegna visita https://www.nordpacchi.it/consegna",
}

LANGUAGES = ("en", "zh", "es", "ar", "fr", "de", "ja", "tr", "fa", "it")


def _top(text: str) -> int:
    """The weight the warning is decided on (document_checks: the sum of all signs)."""
    return sum(s["weight"] for s in scam_signs(text))


def test_all_ten_languages_covered():
    for texts in (FEE, NO_FEE, NO_FEE_2, GENUINE):
        assert set(texts) == set(LANGUAGES)


@pytest.mark.parametrize("lang", LANGUAGES)
def test_parcel_fee_text_is_strong(lang):
    assert _top(FEE[lang]) >= SCAM_THRESHOLD, scam_signs(FEE[lang])


@pytest.mark.parametrize("lang", LANGUAGES)
def test_parcel_text_without_fee_is_strong(lang):
    signs = {s["sign"]: s["weight"] for s in scam_signs(NO_FEE[lang])}
    assert signs.get("parcel_redirect") == 3, signs
    assert "urgency" in signs, signs  # "within 24 hours" in every language


@pytest.mark.parametrize("lang", LANGUAGES)
def test_parcel_text_other_words_is_strong(lang):
    signs = {s["sign"]: s["weight"] for s in scam_signs(NO_FEE_2[lang])}
    assert signs.get("parcel_redirect") == 3, signs


@pytest.mark.parametrize("lang", LANGUAGES)
def test_genuine_carrier_notice_is_no_alarm(lang):
    assert _top(GENUINE[lang]) < SCAM_THRESHOLD, scam_signs(GENUINE[lang])
    assert "parcel_redirect" not in {s["sign"] for s in scam_signs(GENUINE[lang])}
    # Persian "delivery" is no Arabic "money transfer" (the same letters but for the yeh)
    assert "payment_link" not in {s["sign"] for s in scam_signs(GENUINE[lang])}


@pytest.mark.parametrize("lang", LANGUAGES)
def test_genuine_notice_behind_odd_link_still_warns(lang):
    """The same genuine words with the link swapped for an odd one: the link alone makes it the scam."""
    text = GENUINE[lang].replace("https://www.", "http://track-").replace(".co.uk/", ".top/").replace(".com.cn/", ".top/")
    for tld in (".es/", ".ae/", ".fr/", ".de/", ".co.jp/", ".com.tr/", ".ir/", ".it/"):
        text = text.replace(tld, ".top/")
    assert ".top/" in text
    assert _top(text) >= SCAM_THRESHOLD, scam_signs(text)
