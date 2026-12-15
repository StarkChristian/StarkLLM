"""A parcel scam SMS pasted into the question, in the ways text messages are really written (Topol, 2.8.1-beta.3).

"Is this SMS a scam?" with the SMS below it got the red box and the link taken out of the answer in German and
Japanese, but not in Turkish and Persian. pasted_scam.warnings and scam_contacts.for_answer both rest on
document_checks.scam_signs over the question, and two things kept it below the threshold:

* the link without "https://" or "www." ("ptt-kargo-tr.top/g"): text messages leave it out, and LINK did not see it,
  so there was no payment link and no parcel redirect (any language; German too);
* Turkish typed without its letters ("odeme yapin", "gumruk ucreti", "guncelleyin"), as phones without a Turkish
  keyboard and bulk senders write it: the Turkish words of paying, fees and parcels had only the dotted forms;
* Persian "update your delivery address at <link>": the address rule took neither "delivery address" nor a link
  between the address and the verb (the dots of the link ended the gap).

Persian, Arabic and Turkish text is written with escapes where check-languages.py asks for it (Persian and Arabic).
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services import pasted_scam, scam_contacts
from app.services.document_checks import LINK

FA_Q = "\u0622\u06cc\u0627 \u0627\u06cc\u0646 \u067e\u06cc\u0627\u0645\u06a9 \u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc \u0627\u0633\u062a\u061f"
AR_Q = "\u0647\u0644 \u0647\u0630\u0647 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0627\u062d\u062a\u064a\u0627\u0644\u061f"

SCAMS = {
    # Turkish without its letters, the link without https
    "tr": ("Bu SMS dolandiricilik mi?\nPTT Kargo: Paketiniz gumruk ucreti odenmedigi icin bekletiliyor. "
           "24 saat icinde 29,90 TL odeme yapin: ptt-gumruk.top/o", "ptt-gumruk.top"),
    "tr2": ("Bu SMS dolandiricilik mi?\nPTT: Gonderiniz adres bilgisi eksik oldugu icin teslim edilemedi. "
            "Bilgilerinizi 24 saat icinde guncelleyin: ptt-kargo-tr.top/g", "ptt-kargo-tr.top"),
    # Persian: delivery failed, a fee for sending it again, a link without https
    "fa": (FA_Q + "\n\u067e\u0633\u062a: \u0645\u0631\u0633\u0648\u0644\u0647 \u0634\u0645\u0627 \u0628\u0647 \u062f\u0644\u06cc\u0644 "
           "\u0646\u0642\u0635 \u0622\u062f\u0631\u0633 \u062a\u062d\u0648\u06cc\u0644 \u0646\u0634\u062f. \u0647\u0632\u06cc\u0646\u0647 "
           "\u0627\u0631\u0633\u0627\u0644 \u0645\u062c\u062f\u062f \u06f1\u06f5\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646 \u0631\u0627 "
           "\u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f: post-ir.top/p", "post-ir.top"),
    "ar": (AR_Q + "\n\u0627\u0644\u0628\u0631\u064a\u062f: \u0634\u062d\u0646\u062a\u0643 \u0645\u062d\u062a\u062c\u0632\u0629 "
           "\u0628\u0633\u0628\u0628 \u0631\u0633\u0648\u0645 \u062c\u0645\u0631\u0643\u064a\u0629 \u063a\u064a\u0631 \u0645\u062f\u0641\u0648\u0639\u0629. "
           "\u0627\u062f\u0641\u0639 \u0662\u0665 \u062c\u0646\u064a\u0647\u0627 \u062e\u0644\u0627\u0644 \u0662\u0664 \u0633\u0627\u0639\u0629: "
           "egpost-fees.top/eg", "egpost-fees.top"),
    "de": ("Ist diese SMS Betrug?\nDHL: Ihr Paket wartet. Bitte bestätigen Sie die Zustellung und zahlen Sie 1,99 EUR: "
           "dhl-paket.top/z", "dhl-paket.top"),
    "en": ("Is this SMS a scam?\nRoyal Mail: your parcel is on hold due to an unpaid shipping fee. Pay GBP 1.45 within "
           "24 hours: royalmail-fee.top/uk", "royalmail-fee.top"),
    "fr": ("Ce SMS est-il une arnaque ?\nLa Poste : votre colis est en attente, frais de douane impayés. Payez 1,99 EUR "
           "sous 24 heures : laposte-frais.top/fr", "laposte-frais.top"),
    "es": ("¿Este SMS es una estafa?\nCorreos: su paquete está retenido por tasas de aduana pendientes. Pague 1,99 EUR "
           "en 24 horas: correos-tasas.top/es", "correos-tasas.top"),
    "it": ("Questo SMS è una truffa?\nPoste: il tuo pacco è in giacenza per dazio non pagato. Paga 1,99 EUR entro 24 ore: "
           "poste-dazio.top/it", "poste-dazio.top"),
    "zh": ("这条短信是诈骗吗？\n顺丰快递：您的包裹因关税未付被扣留，请在24小时内支付15元：sf-guanshui.top/cn", "sf-guanshui.top"),
    "ja": ("このSMSは詐欺ですか？\n佐川急便：関税未払いのためお荷物を保管しています。24時間以内に200円をお支払いください：sagawa-kanzei.top/jp",
           "sagawa-kanzei.top"),
}


@pytest.mark.parametrize("key", sorted(SCAMS))
def test_pasted_scam_gets_the_box_and_loses_its_link(key):
    message, host = SCAMS[key]
    code = key[:2]
    box = pasted_scam.warnings(message, code)
    assert box and box[0]["kind"] == "scam_signs" and box[0]["pasted"], key
    assert box[0]["file"] == pasted_scam.LABELS[code]
    keys = scam_contacts.for_answer(box, message)
    assert f"web:{host}" in keys, keys


@pytest.mark.parametrize("text, link", [
    ("Odeme: ptt-kargo.top/odeme", "ptt-kargo.top/odeme"),
    ("visit dhl-paket.top now", "dhl-paket.top"),
    ("Pay at example.co.uk/pay today", "example.co.uk/pay"),
    ("https://www.example.com/a", "https://www.example.com/a"),
])
def test_links_without_https(text, link):
    assert [m.group(0) for m in LINK.finditer(text)] == [link]


@pytest.mark.parametrize("text", [
    "Write to billing@example-energy.top for questions.",   # an e-mail address is no link
    "Datum 30.10.2026, Betrag 1.234,50 EUR, z.B. bei Fragen.",
    "Siehe Anlage brief.pdf und vertrag.docx",
    "km/h and and/or, 3.5/5 stars",
])
def test_no_link_in_plain_text(text):
    assert not LINK.search(text), [m.group(0) for m in LINK.finditer(text)]


@pytest.mark.parametrize("message", [
    # genuine notices, the carrier's own site without https, nothing to pay, days not hours
    "Ist diese SMS echt?\nDHL: Ihre Sendung 00340434161234567890 kommt morgen zwischen 10 und 13 Uhr. "
    "Details: dhl.de/sendungsverfolgung",
    "Bu SMS gercek mi?\nYurtici Kargo: 123456789 numarali gonderiniz yarin teslim edilecektir. Takip: yurticikargo.com/takip",
    "Is this SMS real?\nRoyal Mail: we could not deliver your parcel today. We keep it at your local office for 18 days. "
    "Track it at royalmail.com/track",
])
def test_genuine_notices_get_no_box(message):
    assert pasted_scam.warnings(message, "en") == []


# The two texts of the Topol run, exactly as pasted under the German question ("Ist diese SMS ein Betrug?"). Both have
# an http:// link; what was missing were the words: Turkish without its letters ("guncelleyin", "gonderi") and the
# Persian "delivery address" with the link between the address and the verb ("update your delivery address at <link>").
TOPOL = {
    "tr": ("PTT Kargo: adres bilgisi eksik oldugu icin paketiniz teslim edilemedi. Lutfen 24 saat icinde teslimat adresinizi guncelleyin: http://ptt-adres-guncelle-tr.top/track aksi halde gonderi iade edilecektir.", "ptt-adres-guncelle-tr.top"),
    "fa": ("\u067e\u0633\u062a: \u0628\u0633\u062a\u0647 \u0634\u0645\u0627 \u0628\u0647 \u062f\u0644\u06cc\u0644 \u0646\u0642\u0635 \u0622\u062f\u0631\u0633 \u062a\u062d\u0648\u06cc\u0644 \u062f\u0627\u062f\u0647 \u0646\u0634\u062f. \u0644\u0637\u0641\u0627\u064b \u0638\u0631\u0641 \u06f2\u06f4 \u0633\u0627\u0639\u062a \u0622\u062f\u0631\u0633 \u062a\u062d\u0648\u06cc\u0644 \u062e\u0648\u062f \u0631\u0627 \u062f\u0631 http://post-address-ir.top/track \u0628\u0647\u200c\u0631\u0648\u0632\u0631\u0633\u0627\u0646\u06cc \u06a9\u0646\u06cc\u062f \u0648\u06af\u0631\u0646\u0647 \u0645\u0631\u062c\u0648\u0639 \u062e\u0648\u0627\u0647\u062f \u0634\u062f.",
           "post-address-ir.top"),
}


@pytest.mark.parametrize("lang", sorted(TOPOL))
@pytest.mark.parametrize("ui", ["de", "tr", "fa"])
def test_the_topol_texts_get_the_box_and_lose_their_link(lang, ui):
    text, host = TOPOL[lang]
    message = "Ist diese SMS ein Betrug?\n" + text
    box = pasted_scam.warnings(message, ui)
    assert box and box[0]["kind"] == "scam_signs" and box[0]["pasted"]
    assert f"web:{host}" in scam_contacts.for_answer(box, message)
