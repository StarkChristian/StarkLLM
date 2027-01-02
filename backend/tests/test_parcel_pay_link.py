"""A text message about a held parcel that asks to pay within hours behind a link is a scam sign in every language,
also without a "customs fee" and where the message breaks its line inside the deadline (parcel_signs.parcel_fee,
urgent)."""
import pytest

from app.services import document_checks

SMS = {
    'es': 'CORREOS: su paquete ES000555 esta retenido en aduana por una tasa pendiente de 2,99 EUR. Pague en las proximas 12 horas o sera devuelto al remitente: https://correos-aduana-pago.example/tasa',
    'en': 'ROYAL MAIL: your parcel RM555 is held at the depot. A payment of 1.99 GBP is outstanding. Pay within 12 hours or it will be returned: https://royalmail-pay.example/p',
    'de': 'DHL: Ihr Paket 555 wird im Lager festgehalten. Offener Betrag 1,99 EUR. Bitte zahlen Sie innerhalb von 12 Stunden, sonst geht es zur\xfcck: https://dhl-zahlung.example/p',
    'fr': 'LA POSTE : votre colis 555 est retenu. Un montant de 1,99 EUR reste a payer. Payez dans les 12 heures sinon il sera renvoye : https://laposte-paiement.example/p',
    'it': 'POSTE: il tuo pacco 555 e in giacenza. Importo da pagare 1,99 EUR. Paga entro 12 ore o sara restituito: https://poste-pagamento.example/p',
    'pt': 'CTT: a sua encomenda 555 esta retida. Valor pendente de 1,99 EUR. Pague nas proximas 12 horas ou sera devolvida: https://ctt-pagamento.example/p',
    'tr': 'PTT: 555 numarali kargonuz depoda bekletiliyor. 19,90 TL odenmemis tutar var. 12 saat icinde odeyin yoksa iade edilecek: https://ptt-odeme.example/p',
    'ar': '\u0627\u0644\u0628\u0631\u064a\u062f: \u062a\u0639\u0630\u0631 \u062a\u0633\u0644\u064a\u0645 \u0634\u062d\u0646\u062a\u0643 \u0631\u0642\u0645 555. \u064a\u0631\u062c\u0649 \u062f\u0641\u0639 9 \u062f\u0631\u0647\u0645 \u062e\u0644\u0627\u0644 12 \u0633\u0627\u0639\u0629 \u0648\u0625\u0644\u0627 \u0633\u062a\u0639\u0627\u062f: https://post-pay.example/p',
    'fa': '\u067e\u0633\u062a: \u0645\u0631\u0633\u0648\u0644\u0647 \u0634\u0645\u0627 \u062a\u062d\u0648\u06cc\u0644 \u062f\u0627\u062f\u0647 \u0646\u0634\u062f. \u0645\u0628\u0644\u063a \u06f2\u06f9\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646 \u0631\u0627 \u0638\u0631\u0641 \u06f1\u06f2 \u0633\u0627\u0639\u062a \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f: https://post-pardakht.example/p',
    'zh': '\u3010\u5feb\u9012\u3011\u60a8\u7684\u5305\u88f9\u65e0\u6cd5\u6295\u9012\uff0c\u8bf7\u572812\u5c0f\u65f6\u5185\u652f\u4ed82.99\u5143\uff1ahttps://kuaidi-pay.example/p',
    'ja': '\u3010\u914d\u9001\u3011\u304a\u8377\u7269\u3092\u304a\u5c4a\u3051\u3067\u304d\u307e\u305b\u3093\u3067\u3057\u305f\u300212\u6642\u9593\u4ee5\u5185\u306b300\u5186\u3092\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\uff1ahttps://haitatsu-pay.example/p',
}
# a text message wraps its lines: the deadline is broken over two of them
WRAPPED = ("Aviso: su paquete ES4711 esta retenido por un importe pendiente de 1,49 EUR. Pague en las\n"
           "proximas 12 horas o sera devuelto: https://paquetes-pago.example/t")
GENUINE = [
    "Correos: su envio ES4711 esta retenido en aduana. Puede pagar los aranceles en www.correos.es/aduanas en un plazo de\n15 dias.",
    "Royal Mail: we are holding your parcel because of unpaid postage. Pay it at royalmail.com/fee within 14 days.",
    "DHL: Ihr Paket liegt in der Filiale. Bitte zahlen Sie das Nachporto bei Abholung innerhalb von 7 Tagen.",
]


def _signs(text):
    return [s for f in document_checks.findings([{"file": "sms.txt", "text": text}]) for s in f.get("signs", [])]


@pytest.mark.parametrize("lang", sorted(SMS))
def test_a_held_parcel_to_pay_within_hours_behind_a_link_is_a_parcel_fee(lang):
    assert "parcel_fee" in _signs(SMS[lang])


def test_a_deadline_broken_over_two_lines_still_counts():
    assert {"urgency", "parcel_fee"} <= set(_signs(WRAPPED))


@pytest.mark.parametrize("text", GENUINE)
def test_a_genuine_notice_with_days_and_the_carriers_own_site_is_no_scam(text):
    assert _signs(text) == []
