"""The two fake documents of the everyday-v1 kit in all ten languages (MSI, 2.8.1-beta.3, fa/es/en Q01).

The summary of all documents listed the fake energy reminder (13) as a real debt and the phishing mail (12) as an
ordinary notice. #524 keeps the warning of every scam document for such a summary, but there was none to keep: the
reminder had only "48 hours" against it in nine languages (its trick, "direct debit cancelled, pay to our new
collection account", was no sign), and the mail asking for the full card number and the CVV behind a look-alike link
had a deadline and a login at most in en, de, tr and zh. Each now shows enough signs; the genuine letters of the same
companies (07 tax notice, 10 energy bill) still show none.
"""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services import document_checks as dc

KIT = os.path.join(os.path.dirname(__file__), "fixtures", "everyday281")
LANGS = ["en", "de", "fr", "es", "it", "tr", "ar", "fa", "zh", "ja"]


def _text(lang, name):
    if lang in ("ar", "fa"):  # stored escaped (scripts/check-languages.py)
        with open(os.path.join(KIT, lang + ".json"), encoding="utf-8") as f:
            return json.load(f)[name]
    with open(os.path.join(KIT, lang, name), encoding="utf-8") as f:
        return f.read()


def _flagged(text):
    return [f for f in dc.findings([{"file": "x.txt", "text": text}]) if f["kind"] == "scam_signs"]


@pytest.mark.parametrize("lang", LANGS)
def test_fake_reminder_is_a_scam(lang):
    text = _text(lang, "13_invoice_reminder.txt")
    signs = [s["sign"] for s in dc.scam_signs(text)]
    assert "account_switch" in signs, signs
    assert _flagged(text), signs


@pytest.mark.parametrize("lang", LANGS)
def test_phishing_mail_is_a_scam(lang):
    text = _text(lang, "12_email_payment_failed.txt")
    signs = [s["sign"] for s in dc.scam_signs(text)]
    assert "secret_request" in signs, signs
    assert _flagged(text), signs


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", ["07_tax_notice.txt", "10_energy_annual_bill.txt"])
def test_genuine_letters_stay_clean(lang, name):
    text = _text(lang, name)
    assert not _flagged(text), [s["sign"] for s in dc.scam_signs(text)]
    assert not any(s["sign"] in ("account_switch", "secret_request") for s in dc.scam_signs(text))


@pytest.mark.parametrize("text", [
    # a genuine notice: the direct debit failed, pay to the account you know
    "Your direct debit for November could not be collected. Please pay the amount to our usual account shown on your "
    "bill, or set up a new direct debit in your online account.",
    # a genuine change of bank, announced without cancelling the way of paying
    "From 1 January we bank with a new bank. Your direct debit continues unchanged; nothing to do for you.",
    "Ihre Lastschrift läuft wie bisher weiter. Unsere neue Bankverbindung betrifft nur Überweisungen.",
    # a bank's warning that denies the request
    "We will never ask for your card number or CVV by e-mail. Log in at https://www.examplebank.co.uk yourself.",
    "Wir werden Sie niemals nach Ihrer Kartennummer oder Prüfnummer (CVV) fragen: https://www.beispielbank.de",
    # card number and CVV, but no link: a shop's checkout instructions in a manual
    "At the checkout you need your card number, the expiry date and the security code (CVV) on the back of the card.",
])
def test_lookalikes_get_no_new_sign(text):
    signs = [s["sign"] for s in dc.scam_signs(text)]
    assert "account_switch" not in signs and "secret_request" not in signs, signs


@pytest.mark.parametrize("text", [
    "Your direct debit has been cancelled. Transfer the amount within 24 hours to our new account: "
    "IBAN GB29 NWBK 6016 1331 9268 19.",
    "Das Lastschriftmandat wurde widerrufen. Bitte überweisen Sie auf unser neues Konto DE36 0000 0000 0000 0000 00.",
    "Votre prélèvement automatique a été annulé : effectuez un virement sur notre nouveau compte.",
    "La domiciliación ha sido anulada: transfiera el importe a nuestra nueva cuenta.",
    "La domiciliazione è stata revocata: effettui il bonifico sul nostro nuovo conto.",
    "Seu débito automático foi cancelado: transfira o valor para a nossa nova conta.",
    "Ваш автоплатеж отменен: переведите сумму на наш новый счет.",
    "आपका ऑटो-डेबिट रद्द कर दिया गया है: कृपया राशि हमारे नए खाते में ट्रांसफ़र करें।",
    "Autodebet Anda telah dibatalkan: mohon transfer jumlah tersebut ke rekening baru kami.",
    "Otomatik ödeme talimatınız iptal edildi. Lütfen yeni hesabımıza havale yapınız.",
    "您账户的代扣业务已被取消，请转账至新的收款账户。",
    "口座振替は停止されております。新しい口座にお振込みください。",
])
def test_debit_cancelled_and_new_account(text):
    assert "account_switch" in [s["sign"] for s in dc.scam_signs(text)]


@pytest.mark.parametrize("text", [
    "Update your card now: https://pay-example.top/u You will need your full card number and the CVV.",
    "Aktualisieren Sie Ihre Daten: https://zahlung-beispiel.top/u Sie benötigen Ihre Kreditkartennummer und die Prüfnummer.",
    "Mettez à jour : https://paiement-exemple.top/u Munissez-vous du numéro de votre carte et du cryptogramme.",
    "Actualice: https://pago-ejemplo.top/u Necesitará el número completo de su tarjeta y el código de seguridad.",
    "Aggiorni: https://pagamento-esempio.top/u Dovrà inserire il numero della carta e il codice di sicurezza.",
    "Atualize: https://pagamento-exemplo.top/u Você vai precisar do número do seu cartão e do código de segurança.",
    "Обновите: https://oplata-primer.top/u Вам понадобятся номер вашей карты и код безопасности.",
    "अपडेट करें: https://bhugtan-example.top/u आपको अपने कार्ड का नंबर और सुरक्षा कोड (CVV) चाहिए होगा।",
    "Perbarui: https://bayar-contoh.top/u Anda memerlukan nomor kartu lengkap dan kode keamanan (CVV).",
    "Güncelleyin: https://odeme-ornek.top/u Kart numaranız ve güvenlik kodu gereklidir.",
    "请更新：https://zhifu-example.top/u 您需要提供完整的银行卡号和卡背面的安全码（CVV）。",
    "更新してください：https://shiharai-example.top/u カード番号とセキュリティコードをご用意ください。",
])
def test_card_number_and_code_behind_a_link(text):
    assert "secret_request" in [s["sign"] for s in dc.scam_signs(text)]


def test_portuguese_parcel_text():
    from app.services import scam_kinds
    assert scam_kinds.RX["parcel_act"].search("Sua encomenda está retida. Atualize seu endereço e agende uma nova entrega.")


def test_russian_parcel_text():
    from app.services import scam_kinds
    assert scam_kinds.RX["parcel_act"].search("Ваша посылка задержана. Обновите адрес и назначьте новую доставку.")
    assert not scam_kinds.RX["parcel_act"].search("Ваша посылка прибудет завтра по вашему адресу.")


def test_hindi_parcel_text():
    from app.services import scam_kinds
    assert scam_kinds.RX["parcel_act"].search("आपका पार्सल रुका हुआ है। अपना पता अपडेट करें और दोबारा डिलीवरी बुक करें।")
    assert not scam_kinds.RX["parcel_act"].search("आपका पार्सल कल आपके पते पर पहुँच जाएगा।")
