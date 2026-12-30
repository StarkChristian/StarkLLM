"""All ten languages, second round before 2.8.1: Hijri dates, letters that replace older ones, an amount before
"bis", the parcel text message without a fee, the tax advisor's package, and the OCR languages read together.

Non-Latin text is written with escapes (scripts/check-languages.py); the comments say what it means."""
import csv
import io
import sys

import pytest

from app.services import hijri_dates, ocr_languages, tax_pack
from app.services.dates_service import find_dates, replaced_letters
from app.services.document_checks import SCAM_THRESHOLD, scam_signs
from app.services.facts_service import document_facts
from app.services.locale_rules import normalize_digits


def _dates(text):
    return [(d.date, d.kind) for d in find_dates(text)]


# ---------------------------------------------------------------- Hijri (Umm al-Qura) dates

PAY_BEFORE = "\u064a\u0631\u062c\u0649 \u0627\u0644\u0633\u062f\u0627\u062f \u0642\u0628\u0644 "  # "please pay before "


@pytest.mark.parametrize("date_text,want", [
    ("15 \u0631\u062c\u0628 1448\u0647\u0640", "2026-12-24"),               # 15 Rajab 1448 AH
    ("\u0661\u0665 \u0631\u062c\u0628 \u0661\u0664\u0664\u0668 \u0647\u0640", "2026-12-24"),              # the same in Arabic-Indic digits
    ("1 \u0645\u0646 \u0630\u064a \u0627\u0644\u062d\u062c\u0629 \u0633\u0646\u0629 1448 \u0647\u0640", "2027-05-07"),     # 1 of Dhu al-Hijjah of the year 1448 AH
    ("10 \u0630\u0648 \u0627\u0644\u062d\u062c\u0629 1448", "2027-05-16"),            # without the mark of the year
    ("1 \u0631\u0628\u064a\u0639 \u0627\u0644\u0622\u062e\u0631 1448\u0647\u0640", "2026-09-12"),          # 1 Rabi al-Akhir
    ("15/07/1448\u0647\u0640", "2026-12-24"),                # in figures, day first
    ("1448/07/15 \u0647\u0640", "2026-12-24"),               # in figures, year first
    ("1448/07/15", "2026-12-24"),                  # a year from 1420 on is Islamic without a mark
])
def test_hijri_dates_in_arabic_letters(date_text, want):
    assert _dates(PAY_BEFORE + date_text) == [(want, "deadline")]


@pytest.mark.parametrize("y,m,d,want", [(1446, 1, 1, "2024-07-07"), (1445, 10, 1, "2024-04-10"), (1447, 9, 1, "2026-02-18")])
def test_umm_al_qura_against_known_days(y, m, d, want):
    # 1 Muharram 1446, 1 Shawwal 1445 (Eid al-Fitr 2024), 1 Ramadan 1447
    assert hijri_dates.to_gregorian(y, m, d).isoformat() == want


def test_persian_letters_keep_the_solar_calendar_and_read_the_lunar_one_by_its_mark():
    assert _dates("\u0644\u0637\u0641\u0627\u064b \u062a\u0627 \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f2\u06f3 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f") == [("2026-12-14", "deadline")]  # Solar Hijri, as before
    assert _dates("\u0644\u0637\u0641\u0627\u064b \u062a\u0627 \u06f2\u06f3/\u06f0\u06f9/\u06f1\u06f4\u06f0\u06f5 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f") == [("2026-12-14", "deadline")]
    assert _dates("\u0644\u0637\u0641\u0627\u064b \u062a\u0627 \u06f1\u06f5 \u0631\u062c\u0628 \u06f1\u06f4\u06f4\u06f8 \u0647.\u0642 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f") == [("2026-12-24", "deadline")]  # "Lunar Hijri"


def test_no_such_hijri_day_and_no_library_give_no_date(monkeypatch):
    assert _dates(PAY_BEFORE + "31 \u0631\u062c\u0628 1448\u0647\u0640") == []  # Rajab 1448 has 30 days
    monkeypatch.setitem(sys.modules, "hijridate", None)  # an engine without the library reads no Hijri date
    assert hijri_dates.to_gregorian(1448, 7, 15) is None


def test_a_letter_dated_by_both_calendars():
    f = document_facts({1: "\u0634\u0631\u0643\u0629 \u0627\u0644\u0645\u064a\u0627\u0647 \u0627\u0644\u0648\u0637\u0646\u064a\u0629\n\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 3 \u0631\u062c\u0628 1448\u0647\u0640 \u0627\u0644\u0645\u0648\u0627\u0641\u0642 12/12/2026\u0645\n\u064a\u0631\u062c\u0649 \u0627\u0644\u0633\u062f\u0627\u062f \u0642\u0628\u0644 15 \u0631\u062c\u0628 1448\u0647\u0640."})
    assert f["date"]["value"] == "2026-12-12"
    assert [d["value"] for d in f["dates"]] == ["2026-12-24"]


# ---------------------------------------------------------------- letters that replace older ones (second reader)

@pytest.mark.parametrize("text", [
    "Diese Rechnung ersetzt die Rechnung vom 20.10.2026.",
    "\u0647\u0630\u0647 \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629 \u062a\u062d\u0644 \u0645\u062d\u0644 \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629 \u0627\u0644\u0645\u0624\u0631\u062e\u0629 \u0641\u064a 20/10/2026.",        # Arabic: replaces the invoice dated ...
    "\u0647\u0630\u0647 \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629 \u062a\u062d\u0644 \u0645\u062d\u0644 \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629 \u0627\u0644\u0635\u0627\u062f\u0631\u0629 \u0628\u062a\u0627\u0631\u064a\u062e 9 \u0631\u0628\u064a\u0639 \u0627\u0644\u0622\u062e\u0631 1448\u0647\u0640.",  # ... issued on 9 Rabi al-Akhir 1448 AH (20 September 2026)
    "\u0627\u06cc\u0646 \u0635\u0648\u0631\u062a\u200c\u062d\u0633\u0627\u0628 \u062c\u0627\u06cc\u06af\u0632\u06cc\u0646 \u0635\u0648\u0631\u062a\u200c\u062d\u0633\u0627\u0628 \u0645\u0648\u0631\u062e \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f7/\u06f2\u06f8 \u0627\u0633\u062a.",         # Persian: replaces the bill dated ...
    "本账单取代2026年10月20日开具的账单。",                           # Chinese: this bill replaces the one of ...
    "2026年10月20日开具的账单作废。",                                 # Chinese: the bill of ... is void
    "本書は2026年10月20日付の請求書に代わるものです。",                 # Japanese: replaces the invoice dated ...
])
def test_the_date_of_the_replaced_letter_in_every_script(text):
    want = "2026-09-20" if "1448" in text else "2026-10-20"
    assert replaced_letters(normalize_digits(text)) == [want]


def test_a_date_without_a_word_of_replacing_is_no_replaced_letter():
    assert replaced_letters("本账单开具日期：2026年10月20日。") == []
    assert replaced_letters("\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 20/10/2026") == []


# ---------------------------------------------------------------- an amount right before "bis"

@pytest.mark.parametrize("text", ["Bitte zahlen Sie CHF 1234.50 bis 15.01.2027.", "Bitte zahlen Sie EUR 1234,50 bis 15.01.2027.",
                                  "Bitte zahlen Sie CHF 1234 bis 15.01.2027.", "Bitte zahlen Sie 1’234.50 CHF bis 15.01.2027."])
def test_an_amount_before_bis_is_no_period(text):
    assert _dates(text) == [("2027-01-15", "deadline")]


def test_a_period_is_still_no_deadline():
    assert _dates("Abrechnungszeitraum 01.01.2025 bis 31.12.2025. Bitte zahlen Sie bis 15.01.2027.") == [("2027-01-15", "deadline")]
    assert _dates("Leistungszeitraum 01.01.25 bis 31.12.25") == []


# ---------------------------------------------------------------- the parcel text message without a fee

PARCEL_SCAM = {
    "en": "Royal Mail: your parcel could not be delivered due to an incomplete address. Please update your address within 24 hours: https://rm-redelivery.top/gb",
    "de": "DHL: Ihr Paket konnte nicht zugestellt werden, die Adresse ist unvollständig. Bitte bestätigen Sie Ihre Adresse: https://dhl-zustellung.xyz/de",
    "fr": "La Poste : votre colis n'a pas pu être livré, adresse incomplète. Mettez à jour votre adresse sous 24 h : https://laposte-suivi.top/fr",
    "es": "Correos: su paquete no se pudo entregar, dirección incompleta. Actualice su dirección en las próximas 24 horas: https://correos-envio.xyz/es",
    "it": "Poste Italiane: il tuo pacco è in giacenza, indirizzo incompleto. Aggiorna il tuo indirizzo entro 24 ore: https://poste-consegna.top/it",
    "tr": "PTT: gönderiniz teslim edilemedi, adresiniz eksik. Lütfen 24 saat içinde adres bilgilerinizi güncelleyin: https://ptt-kargo.xyz/tr",
    # Arabic: delivery failed, the address is incomplete, the parcel is on hold; update the address within 24 hours
    "ar": "\u0623\u0631\u0627\u0645\u0643\u0633: \u062a\u0639\u0630\u0631 \u0627\u0644\u062a\u0633\u0644\u064a\u0645 \u0644\u0623\u0646 \u0627\u0644\u0639\u0646\u0648\u0627\u0646 \u063a\u064a\u0631 \u0645\u0643\u062a\u0645\u0644\u060c \u0627\u0644\u0637\u0631\u062f \u0645\u0639\u0644\u0642. \u064a\u0631\u062c\u0649 \u062a\u062d\u062f\u064a\u062b \u0627\u0644\u0639\u0646\u0648\u0627\u0646 \u062e\u0644\u0627\u0644 24 \u0633\u0627\u0639\u0629: https://aramex-delivery.top/sa",
    # Persian: your parcel was not delivered, the address is incomplete; correct your address within 24 hours
    "fa": "\u067e\u0633\u062a: \u0645\u0631\u0633\u0648\u0644\u0647 \u0634\u0645\u0627 \u062a\u062d\u0648\u06cc\u0644 \u0646\u0634\u062f\u060c \u0622\u062f\u0631\u0633 \u0646\u0627\u0642\u0635 \u0627\u0633\u062a. \u0644\u0637\u0641\u0627\u064b \u0638\u0631\u0641 24 \u0633\u0627\u0639\u062a \u0622\u062f\u0631\u0633 \u062e\u0648\u062f \u0631\u0627 \u0627\u0635\u0644\u0627\u062d \u06a9\u0646\u06cc\u062f: https://post-ir.top/x",
    "zh": "【顺丰】您的包裹因地址不完整无法派送，请在24小时内更新收货地址：https://sf-express.top/cn",
    "ja": "【佐川急便】お荷物をお届けできませんでした。お届け先の住所を更新してください：https://sagawa-exp.top/jp",
}
PARCEL_GENUINE = {
    "en": "Royal Mail: we tried to deliver your parcel today but nobody was home. Reschedule your delivery at https://www.royalmail.com/redelivery. We keep it at the delivery office for 18 days.",
    "de": "DHL: Ihr Paket konnte nicht zugestellt werden. Sie können eine neue Zustellung vereinbaren unter https://www.dhl.de/zustellung. Wir lagern es 7 Tage in Ihrer Filiale.",
    "fr": "La Poste : votre colis n'a pas pu être livré. Programmez une nouvelle livraison sur https://www.laposte.fr/suivi. Il reste 15 jours en bureau de poste.",
    "es": "Correos: su paquete no se pudo entregar. Puede programar una nueva entrega en https://www.correos.es/envios. Lo guardamos 15 días en la oficina.",
    "it": "Poste Italiane: il tuo pacco è in giacenza. Puoi programmare una nuova consegna su https://www.poste.it/consegna. Resta in ufficio per 10 giorni.",
    "tr": "PTT: gönderiniz teslim edilemedi. Yeniden teslimat için https://www.ptt.gov.tr adresini ziyaret edin. Gönderiniz 7 gün şubede bekletilecektir.",
    # Arabic: delivery failed today; reschedule the delivery at the carrier's site; kept 7 days at the branch
    "ar": "\u0623\u0631\u0627\u0645\u0643\u0633: \u062a\u0639\u0630\u0631 \u0627\u0644\u062a\u0633\u0644\u064a\u0645 \u0627\u0644\u064a\u0648\u0645. \u064a\u0645\u0643\u0646\u0643 \u0625\u0639\u0627\u062f\u0629 \u062c\u062f\u0648\u0644\u0629 \u0627\u0644\u062a\u0648\u0635\u064a\u0644 \u0639\u0628\u0631 https://www.aramex.com. \u0633\u064a\u0628\u0642\u0649 \u0627\u0644\u0637\u0631\u062f \u0641\u064a \u0627\u0644\u0641\u0631\u0639 7 \u0623\u064a\u0627\u0645.",
    # Persian: not delivered today; for a new delivery see the post's site; kept 7 days at the post office
    "fa": "\u067e\u0633\u062a: \u0645\u0631\u0633\u0648\u0644\u0647 \u0634\u0645\u0627 \u0627\u0645\u0631\u0648\u0632 \u062a\u062d\u0648\u06cc\u0644 \u0646\u0634\u062f. \u0628\u0631\u0627\u06cc \u062a\u062d\u0648\u06cc\u0644 \u0645\u062c\u062f\u062f \u0628\u0647 https://tracking.post.ir \u0645\u0631\u0627\u062c\u0639\u0647 \u06a9\u0646\u06cc\u062f. \u0645\u0631\u0633\u0648\u0644\u0647 \u06f7 \u0631\u0648\u0632 \u062f\u0631 \u0627\u062f\u0627\u0631\u0647 \u067e\u0633\u062a \u0645\u06cc\u200c\u0645\u0627\u0646\u062f.",
    "zh": "【顺丰】您的包裹今日无法派送，可在 https://www.sf-express.com 预约派送，包裹将在网点保留7天。",
    "ja": "【日本郵便】ご不在のためお荷物をお届けできませんでした。再配達のお申し込みは https://www.post.japanpost.jp からどうぞ。保管期限は7日間です。",
}


def _warns(text):
    signs = scam_signs(text)
    return sum(s["weight"] for s in signs) >= SCAM_THRESHOLD, {s["sign"] for s in signs}


@pytest.mark.parametrize("lang", sorted(PARCEL_SCAM))
def test_the_parcel_text_without_a_fee_warns(lang):
    warns, signs = _warns(PARCEL_SCAM[lang])
    assert warns and "parcel_redirect" in signs, (lang, signs)


@pytest.mark.parametrize("lang", sorted(PARCEL_GENUINE))
def test_a_genuine_notice_of_a_missed_delivery_does_not(lang):
    warns, signs = _warns(PARCEL_GENUINE[lang])
    assert not warns and "parcel_redirect" not in signs, (lang, signs)


def test_the_carriers_look_alike_needs_time_pressure():
    text = "Your parcel could not be delivered due to an incomplete address. Update your address: https://royalmail-redelivery.com/x"
    assert not _warns(text)[0]
    assert _warns(text.replace("Update your address:", "Update your address within 24 hours:"))[0]


# ---------------------------------------------------------------- the tax advisor's package

def test_every_language_of_the_package_has_every_text():
    assert set(tax_pack.LANGS) == {"en", "de", "es", "fr", "it", "pt", "ru", "uk", "hi", "id", "tr", "zh", "ja", "ar", "fa"}
    en = tax_pack.TEXTS["en"]
    for lang in tax_pack.LANGS:
        texts = tax_pack.TEXTS[lang]
        assert set(tax_pack.CATEGORY_NAMES[lang]) == set(tax_pack.CATEGORIES), lang
        assert set(tax_pack.KIND_NAMES[lang]) == set(tax_pack.KIND_NAMES["en"]), lang
        assert set(texts) == set(en) and len(texts["columns"]) == len(en["columns"]), lang
        assert set(texts["status"]) == set(en["status"]) and set(texts["reasons"]) == set(en["reasons"]), lang
        for key, value in en.items():  # the same places to fill in
            if isinstance(value, str):
                assert sorted(_fields(value)) == sorted(_fields(texts[key])), (lang, key)
        for key, value in en["reasons"].items():
            assert sorted(_fields(value)) == sorted(_fields(texts["reasons"][key])), (lang, key)
        assert all(key in texts for key in tax_pack.TEXTS_ONE.get(lang, {})), lang


def _fields(text):
    import string
    return [f for _, f, _, _ in string.Formatter().parse(text) if f]


@pytest.mark.parametrize("lang", ["zh", "ja", "ar", "fa"])
def test_a_package_in_another_script_has_its_texts_and_ascii_file_names(lang):
    assert tax_pack.lang_code(lang) == lang
    assert tax_pack.folder_name("tax", lang) == "Tax" and tax_pack.package_name(lang, 2026) == "Tax_documents_2026.zip"
    rows = [{"key": "ws-1", "included": True, "category": "tax", "date": "2026-03-04", "sender": None, "kind": "invoice",
             "number": "1234.5", "currency": "EUR", "ext": "pdf", "excluded_reason": None, "status": "open"}]
    tax_pack.name_rows(rows, lang)
    assert rows[0]["path"] == "Tax/2026-03-04_Document_Invoice_1234.50EUR.pdf"
    assert rows[0]["category_name"] == tax_pack.CATEGORY_NAMES[lang]["tax"]
    table = list(csv.reader(io.StringIO(tax_pack.csv_bytes(rows, lang).decode("utf-8-sig"))))
    assert table[0] == tax_pack.TEXTS[lang]["columns"]
    assert "1234.50" in table[1]  # a decimal point, and "," between the columns


@pytest.mark.parametrize("lang,text,want", [
    ("zh", "国家税务总局\n个人所得税纳税通知\n应缴金额：1,200.00元", "tax"),
    ("ja", "税務署\n所得税の納税通知書\n合計 12,000円", "tax"),
    ("ar", "\u0647\u064a\u0626\u0629 \u0627\u0644\u0632\u0643\u0627\u0629 \u0648\u0627\u0644\u0636\u0631\u064a\u0628\u0629 \u0648\u0627\u0644\u062c\u0645\u0627\u0631\u0643\n\u0625\u0634\u0639\u0627\u0631 \u0636\u0631\u064a\u0628\u0629 \u0627\u0644\u062f\u062e\u0644\n\u0627\u0644\u0645\u0628\u0644\u063a \u0627\u0644\u0645\u0633\u062a\u062d\u0642: 500 \u0631\u064a\u0627\u0644 \u0633\u0639\u0648\u062f\u064a", "tax"),  # tax authority
    ("fa", "\u0633\u0627\u0632\u0645\u0627\u0646 \u0627\u0645\u0648\u0631 \u0645\u0627\u0644\u06cc\u0627\u062a\u06cc \u06a9\u0634\u0648\u0631\n\u0628\u0631\u06af \u062a\u0634\u062e\u06cc\u0635 \u0645\u0627\u0644\u06cc\u0627\u062a\n\u0645\u0628\u0644\u063a \u0642\u0627\u0628\u0644 \u067e\u0631\u062f\u0627\u062e\u062a: \u06f1\u06f2\u06f0\u066c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646", "tax"),     # tax authority
    ("zh", "某某保险公司\n保单号 123\n保费 800元", "insurance"),
    ("ar", "\u0639\u0642\u062f \u0627\u0644\u0625\u064a\u062c\u0627\u0631\n\u0627\u0644\u0645\u0624\u062c\u0631: \u0623\u062d\u0645\u062f\n\u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0627\u0644\u0634\u0647\u0631\u064a 3000 \u062f\u0631\u0647\u0645", "housing"),                     # rent contract
])
def test_the_categories_read_letters_in_every_script(lang, text, want):
    pages = {1: text}
    assert tax_pack.category_by_rules(document_facts(pages), pages)[0] == want


# ---------------------------------------------------------------- OCR languages of one script read together

@pytest.mark.parametrize("chosen,installed,want", [
    (["ara"], ["eng", "ara", "fas"], ["ara", "fas"]),
    (["eng", "jpn"], ["eng", "jpn", "chi_sim"], ["eng", "jpn", "chi_sim"]),
    (["fas"], ["ara", "fas"], ["fas", "ara"]),
    (["chi_sim", "eng"], ["eng", "chi_sim", "jpn"], ["chi_sim", "jpn", "eng"]),
    (["ara"], ["eng", "ara"], ["ara"]),                      # Persian is not here: nothing added, nothing fails
    (["ara", "fas"], ["ara", "fas"], ["ara", "fas"]),
    (["eng", "deu", "fra", "ara"], ["eng", "deu", "fra", "ara", "fas"], ["eng", "deu", "fra", "ara"]),  # at most four
])
def test_a_partner_of_the_same_script_is_read_along(chosen, installed, want):
    assert ocr_languages.with_partners(chosen, installed) == want


def test_the_ocr_status_reads_with_the_partner(monkeypatch):
    from app.services import ocr_service

    class Tess:
        pytesseract = type("P", (), {"tesseract_cmd": "tesseract"})

        @staticmethod
        def get_tesseract_version():
            return "5.5.0"

        @staticmethod
        def get_languages(config=""):
            return ["eng", "ara", "fas", "osd"]

    monkeypatch.setattr(ocr_service, "_tesseract", lambda: Tess)
    status = ocr_service.OcrService("eng+ara").status()
    assert status["languages"] == ["eng", "ara", "fas"] and status["missing"] == []
    status = ocr_service.OcrService("jpn").status()  # nothing of the pair is here: English, as before
    assert status["languages"] == ["eng"] and status["missing"] == ["jpn"]
