"""The account number and the amount in an answer, checked against the text the model read (2.8.1).

On scanned letters (qwen3:14b) the model stated payment data that was not on the letter as if it were certain: a "BEZAHLT"
stamp over the IBAN line gave an IBAN with one wrong digit (its check digits do not fit), a letter scanned at a slant
gave an IBAN cut short and the amount 1.234,56 as "1,234.50". The model cannot tell; rules can. After the answer is
written, every IBAN-like string in it is looked at:

* it is no IBAN of its country (the length of the country, the mod-97 check digits of document_checks.iban_valid), or
* it is a valid IBAN, but not one of the text the model read (the passages, the earlier answers, the question),

and every amount with a currency next to it that the documents do not contain, also not as a sum, difference, multiple,
share or rounding of their amounts. An amount is only looked at when the text read from the documents holds amounts at
all; a figure the model may have worked out is not an alarm.

The wrong digits mostly come from the reader of the scan (OCR, a vision model), not from the model: two models given the
same text gave the same wrong IBAN (Topol). So the import records an IBAN-like string of a scan or a picture that is no
IBAN (document_checks.unreadable_ibans, in the passages' metadata), the checks of the answer find it
("unreadable_account"), and the note is written for an answer from that document also when the answer names no IBAN.

Then the chat writes line() after the answer, by rule, in the language of the answer: the account number or the amount
could not be read reliably, check it on the paper letter before paying. Like scam_alert.py the line is plain text of the
answer (shown, saved and exported) and taken out of the earlier answers a model reads again (strip, through
replaced_notice.strip). Nothing is blocked or held back: the check is string work on the finished answer. The texts in
fr, es, it, tr, ar, fa, zh and ja are drafts. Arabic script in escapes (docs/RULES.md, R2).
"""
import bisect
import re
from typing import Iterable, List, Optional, Set

from app.services import digit_notes, document_checks as dc
from app.services.locale_rules import normalize_digits

# (head word, IBAN invalid, an IBAN of the document unreadable, IBAN not in the text read, amount not in the text
# read, check it on paper)
TEXTS = {
    "en": ("Check before paying:",
           "The account number (IBAN) in this answer could not be read reliably; it is not a valid IBAN.",
           "An account number in the document could not be read reliably from the scan.",
           "The account number (IBAN) in this answer could not be read reliably; it was not found like this in the document.",
           "The amount in this answer could not be read reliably; it was not found like this in the document.",
           "Check it on the paper letter before you pay."),
    "de": ("Vor dem Zahlen prüfen:",
           "Die Kontonummer (IBAN) in dieser Antwort konnte nicht sicher gelesen werden; sie ist keine gültige IBAN.",
           "Eine Kontonummer im Dokument konnte aus dem Scan nicht sicher gelesen werden.",
           "Die Kontonummer (IBAN) in dieser Antwort konnte nicht sicher gelesen werden; sie steht so nicht im Dokument.",
           "Der Betrag in dieser Antwort konnte nicht sicher gelesen werden; er steht so nicht im Dokument.",
           "Prüfen Sie die Angabe auf dem Papierbrief, bevor Sie zahlen."),
    "fr": ("À vérifier avant de payer :",
           "Le numéro de compte (IBAN) de cette réponse n'a pas pu être lu de façon fiable ; ce n'est pas un IBAN valide.",
           "Un numéro de compte du document n'a pas pu être lu de façon fiable sur le scan.",
           "Le numéro de compte (IBAN) de cette réponse n'a pas pu être lu de façon fiable ; il ne figure pas ainsi dans "
           "le document.",
           "Le montant de cette réponse n'a pas pu être lu de façon fiable ; il ne figure pas ainsi dans le document.",
           "Vérifiez cette donnée sur la lettre papier avant de payer."),
    "es": ("Compruébelo antes de pagar:",
           "El número de cuenta (IBAN) de esta respuesta no se pudo leer con seguridad; no es un IBAN válido.",
           "Un número de cuenta del documento no se pudo leer con seguridad en el escaneo.",
           "El número de cuenta (IBAN) de esta respuesta no se pudo leer con seguridad; no aparece así en el documento.",
           "El importe de esta respuesta no se pudo leer con seguridad; no aparece así en el documento.",
           "Compruebe el dato en la carta en papel antes de pagar."),
    "it": ("Da controllare prima di pagare:",
           "Il numero di conto (IBAN) di questa risposta non è stato letto in modo affidabile; non è un IBAN valido.",
           "Un numero di conto del documento non è stato letto in modo affidabile dalla scansione.",
           "Il numero di conto (IBAN) di questa risposta non è stato letto in modo affidabile; non compare così nel "
           "documento.",
           "L'importo di questa risposta non è stato letto in modo affidabile; non compare così nel documento.",
           "Controlli il dato sulla lettera cartacea prima di pagare."),
    "pt": ("Confira antes de pagar:",
           "O número da conta (IBAN) desta resposta não pôde ser lido com segurança; não é um IBAN válido.",
           "Um número de conta do documento não pôde ser lido com segurança na digitalização.",
           "O número da conta (IBAN) desta resposta não pôde ser lido com segurança; ele não aparece assim no documento.",
           "O valor desta resposta não pôde ser lido com segurança; ele não aparece assim no documento.",
           "Confira o dado na carta em papel antes de pagar."),
    "ru": ("Проверьте перед оплатой:",
           "Номер счета (IBAN) в этом ответе не удалось надежно прочитать: это недействительный IBAN.",
           "Один из номеров счета в документе не удалось надежно прочитать на скане.",
           "Номер счета (IBAN) в этом ответе не удалось надежно прочитать: в документе его в таком виде нет.",
           "Сумму в этом ответе не удалось надежно прочитать: в документе ее в таком виде нет.",
           "Перед оплатой сверьте эти данные с бумажным письмом."),
    "uk": ("Перевірте перед оплатою:",
           "Номер рахунку (IBAN) у цій відповіді не вдалося надійно прочитати: це недійсний IBAN.",
           "Один із номерів рахунку в документі не вдалося надійно прочитати на скані.",
           "Номер рахунку (IBAN) у цій відповіді не вдалося надійно прочитати: у документі його в такому вигляді немає.",
           "Суму в цій відповіді не вдалося надійно прочитати: у документі її в такому вигляді немає.",
           "Перед оплатою звірте ці дані з паперовим листом."),
    "hi": ("भुगतान से पहले जाँच लें:",
           "इस जवाब का खाता नंबर (IBAN) ठीक से पढ़ा नहीं जा सका: यह मान्य IBAN नहीं है।",
           "दस्तावेज़ का एक खाता नंबर स्कैन से ठीक से पढ़ा नहीं जा सका।",
           "इस जवाब का खाता नंबर (IBAN) ठीक से पढ़ा नहीं जा सका: दस्तावेज़ में यह इस रूप में नहीं मिला।",
           "इस जवाब की राशि ठीक से पढ़ी नहीं जा सकी: दस्तावेज़ में यह इस रूप में नहीं मिली।",
           "भुगतान से पहले यह जानकारी काग़ज़ वाले पत्र से मिला लें।"),
    "id": ("Periksa sebelum membayar:",
           "Nomor rekening (IBAN) dalam jawaban ini tidak terbaca dengan pasti; ini bukan IBAN yang valid.",
           "Sebuah nomor rekening dalam dokumen tidak terbaca dengan pasti dari hasil pindaian.",
           "Nomor rekening (IBAN) dalam jawaban ini tidak terbaca dengan pasti; nomor ini tidak ditemukan seperti ini dalam dokumen.",
           "Jumlah dalam jawaban ini tidak terbaca dengan pasti; jumlah ini tidak ditemukan seperti ini dalam dokumen.",
           "Mohon periksa data ini pada surat kertasnya sebelum membayar."),
    "tr": ("Ödemeden önce kontrol edin:",
           "Bu yanıttaki hesap numarası (IBAN) güvenilir şekilde okunamadı; geçerli bir IBAN değil.",
           "Belgedeki bir hesap numarası taramadan güvenilir şekilde okunamadı.",
           "Bu yanıttaki hesap numarası (IBAN) güvenilir şekilde okunamadı; belgede bu şekilde bulunamadı.",
           "Bu yanıttaki tutar güvenilir şekilde okunamadı; belgede bu şekilde bulunamadı.",
           "Ödeme yapmadan önce bu bilgiyi kâğıt mektup üzerinden kontrol edin."),
    "ar": ("\u062a\u062d\u0642\u0642 \u0642\u0628\u0644 \u0627\u0644\u062f\u0641\u0639:",
           "\u062a\u0639\u0630\u0631\u062a \u0642\u0631\u0627\u0621\u0629 \u0631\u0642\u0645 \u0627\u0644\u062d\u0633\u0627\u0628 (IBAN) \u0641\u064a \u0647\u0630\u0647 \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0628\u0634\u0643\u0644 \u0645\u0648\u062b\u0648\u0642\u061b \u0641\u0647\u0648 \u0644\u064a\u0633 \u0631\u0642\u0645 IBAN \u0635\u0627\u0644\u062d\u0627.",
           "\u062a\u0639\u0630\u0631\u062a \u0642\u0631\u0627\u0621\u0629 \u0631\u0642\u0645 \u062d\u0633\u0627\u0628 \u0641\u064a \u0627\u0644\u0645\u0633\u062a\u0646\u062f \u0645\u0646 \u0627\u0644\u0635\u0648\u0631\u0629 \u0627\u0644\u0645\u0645\u0633\u0648\u062d\u0629 \u0628\u0634\u0643\u0644 \u0645\u0648\u062b\u0648\u0642.",
           "\u062a\u0639\u0630\u0631\u062a \u0642\u0631\u0627\u0621\u0629 \u0631\u0642\u0645 \u0627\u0644\u062d\u0633\u0627\u0628 (IBAN) \u0641\u064a \u0647\u0630\u0647 \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0628\u0634\u0643\u0644 \u0645\u0648\u062b\u0648\u0642\u061b \u0644\u0645 \u064a\u0639\u062b\u0631 \u0639\u0644\u064a\u0647 \u0628\u0647\u0630\u0627 \u0627\u0644\u0634\u0643\u0644 \u0641\u064a \u0627\u0644\u0645\u0633\u062a\u0646\u062f.",
           "\u062a\u0639\u0630\u0631\u062a \u0642\u0631\u0627\u0621\u0629 \u0627\u0644\u0645\u0628\u0644\u063a \u0641\u064a \u0647\u0630\u0647 \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0628\u0634\u0643\u0644 \u0645\u0648\u062b\u0648\u0642\u061b \u0644\u0645 \u064a\u0639\u062b\u0631 \u0639\u0644\u064a\u0647 \u0628\u0647\u0630\u0627 \u0627\u0644\u0634\u0643\u0644 \u0641\u064a \u0627\u0644\u0645\u0633\u062a\u0646\u062f.",
           "\u062a\u062d\u0642\u0642 \u0645\u0646\u0647 \u0641\u064a \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0627\u0644\u0648\u0631\u0642\u064a\u0629 \u0642\u0628\u0644 \u0627\u0644\u062f\u0641\u0639."),
    "fa": ("\u067e\u06cc\u0634 \u0627\u0632 \u067e\u0631\u062f\u0627\u062e\u062a \u0628\u0631\u0631\u0633\u06cc \u06a9\u0646\u06cc\u062f:",
           "\u0634\u0645\u0627\u0631\u0647 \u062d\u0633\u0627\u0628 (IBAN) \u062f\u0631 \u0627\u06cc\u0646 \u067e\u0627\u0633\u062e \u0628\u0647\u200c\u0637\u0648\u0631 \u0645\u0637\u0645\u0626\u0646 \u062e\u0648\u0627\u0646\u062f\u0647 \u0646\u0634\u062f\u061b \u0627\u06cc\u0646 \u0634\u0645\u0627\u0631\u0647 \u06cc\u06a9 IBAN \u0645\u0639\u062a\u0628\u0631 \u0646\u06cc\u0633\u062a.",
           "\u06cc\u06a9 \u0634\u0645\u0627\u0631\u0647 \u062d\u0633\u0627\u0628 \u062f\u0631 \u0633\u0646\u062f \u0627\u0632 \u062a\u0635\u0648\u06cc\u0631 \u0627\u0633\u06a9\u0646\u200c\u0634\u062f\u0647 \u0628\u0647\u200c\u0637\u0648\u0631 \u0645\u0637\u0645\u0626\u0646 \u062e\u0648\u0627\u0646\u062f\u0647 \u0646\u0634\u062f.",
           "\u0634\u0645\u0627\u0631\u0647 \u062d\u0633\u0627\u0628 (IBAN) \u062f\u0631 \u0627\u06cc\u0646 \u067e\u0627\u0633\u062e \u0628\u0647\u200c\u0637\u0648\u0631 \u0645\u0637\u0645\u0626\u0646 \u062e\u0648\u0627\u0646\u062f\u0647 \u0646\u0634\u062f\u061b \u0628\u0647 \u0627\u06cc\u0646 \u0634\u06a9\u0644 \u062f\u0631 \u0633\u0646\u062f \u067e\u06cc\u062f\u0627 \u0646\u0634\u062f.",
           "\u0645\u0628\u0644\u063a \u062f\u0631 \u0627\u06cc\u0646 \u067e\u0627\u0633\u062e \u0628\u0647\u200c\u0637\u0648\u0631 \u0645\u0637\u0645\u0626\u0646 \u062e\u0648\u0627\u0646\u062f\u0647 \u0646\u0634\u062f\u061b \u0628\u0647 \u0627\u06cc\u0646 \u0634\u06a9\u0644 \u062f\u0631 \u0633\u0646\u062f \u067e\u06cc\u062f\u0627 \u0646\u0634\u062f.",
           "\u067e\u06cc\u0634 \u0627\u0632 \u067e\u0631\u062f\u0627\u062e\u062a\u060c \u0622\u0646 \u0631\u0627 \u0631\u0648\u06cc \u0646\u0627\u0645\u0647 \u06a9\u0627\u063a\u0630\u06cc \u0628\u0631\u0631\u0633\u06cc \u06a9\u0646\u06cc\u062f."),
    "zh": ("付款前请核对：",
           "本回答中的账号（IBAN）未能可靠识别：它不是有效的 IBAN。",
           "文件中的一个账号无法从扫描件中可靠识别。",
           "本回答中的账号（IBAN）未能可靠识别：文件中没有这样写的账号。",
           "本回答中的金额未能可靠识别：文件中没有这样写的金额。",
           "付款前请对照纸质信件核对。"),
    "ja": ("支払い前に確認してください：",
           "この回答の口座番号（IBAN）は確実に読み取れませんでした。有効なIBANではありません。",
           "文書の口座番号をスキャンから確実に読み取れませんでした。",
           "この回答の口座番号（IBAN）は確実に読み取れませんでした。文書にこの形では見つかりません。",
           "この回答の金額は確実に読み取れませんでした。文書にこの形では見つかりません。",
           "支払う前に紙の手紙で確認してください。"),
}
KINDS = ("iban_invalid", "iban_unreadable", "iban_not_found", "amount_not_found")
_CLOSE = ("zh", "ja")  # no space between sentences

# ---- account numbers ------------------------------------------------------------------------------------------------
def _compact(text: str) -> str:
    return re.sub(r"[\s\u00a0\u200c\u200b-]", "", normalize_digits(text or "")).upper()


def _iban_problems(answer: str, read: str) -> Set[str]:
    found = set()
    read_compact = None
    for iban in dc.iban_candidates(normalize_digits(answer)):
        if not dc.iban_valid(iban):
            found.add("iban_invalid")
            continue
        if read_compact is None:
            read_compact = _compact(read)
        if iban not in read_compact:
            found.add("iban_not_found")
    return found


# ---- amounts --------------------------------------------------------------------------------------------------------
_CURRENCY_BEFORE = re.compile(
    r"(?:€|\$|£|¥|₺|₽|₹|₴|\ufdfc|\b(?:UAH|EUR|USD|GBP|CHF|TRY|TL|JPY|CNY|RMB|IRR|IRT|SAR|AED|CAD|AUD|SEK|NOK|DKK|PLN|BRL|RUB|INR|Rs|IDR|Rp)\.?|रु\.?)"
    r"[ \u00a0]?$")
_CURRENCY_AFTER = re.compile(
    r"^[ \u00a0\u200c]?(?:€|\$|£|¥|₺|₽|₹|₴|\ufdfc|円|元|रुपय[ेा]|रुपए|रु\.?(?![\u0900-\u0963\u0971-\u097f])|"
    r"(?:EUR|USD|GBP|CHF|TRY|TL|JPY|CNY|RMB|IRR|IRT|SAR|AED|CAD|AUD|SEK|NOK|DKK|PLN|BRL|[Rr]eais|INR|Rs\.?|[Rr]upees?|IDR|Rp\.?|[Rr]upiah|RUB|UAH|грн\.?|гривень|гривні|гривня|руб(?:\.|лей|ля|ль)?|евро|доллар(?:ов|а)?|"
    r"[Ee]uros?|[Dd]ollars?|[Pp]ounds?|[Ff]ranken|[Ff]rancs?|[Ll]ira|[Ll]iras|[Yy]en|[Yy]uan|"
    r"\u06cc\u0648\u0631\u0648|\u062a\u0648\u0645\u0627\u0646|\u0631\u06cc\u0627\u0644|\u062f\u0644\u0627\u0631|\u067e\u0648\u0646\u062f|\u064a\u0648\u0631\u0648|\u062f\u0648\u0644\u0627\u0631|\u0631\u064a\u0627\u0644|\u062c\u0646\u064a\u0647|\u062f\u0631\u0647\u0645|\u0644\u064a\u0631\u0629)(?![A-Za-z]))")
# a number: groups of three after spaces ("1 234,56"), or digits with . , ' and one / ("\u06f8\u06f4/\u06f2\u06f0 \u06cc\u0648\u0631\u0648" is 84.20)
_NUMBER = re.compile(r"(?<![\d.,'/])(?:\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?:[.,]\d{1,2})?|\d(?:[\d.,'’/]*\d)?)(?![\d])")
# "125 \u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0627\u0646", "3万円", "2 Mio. Euro", "Rp 1,5 juta": the number times the word
_SCALE_AFTER = re.compile(r"^[ \u00a0\u200c]?(\u0647\u0632\u0627\u0631|\u0645\u06cc\u0644\u06cc\u0648\u0646|\u0645\u064a\u0644\u064a\u0648\u0646|\u0623\u0644\u0641|\u0622\u0644\u0627\u0641|万|千|億|हज़ार|हजार|लाख|करोड़|lakhs?\b|crores?\b|ribu\b|juta\b|miliar\b|milyar\b|triliun\b|rb\b|jt\b|thousand|million|Mio\b|Tsd\b|Mrd\b)", re.IGNORECASE)
_SCALE = {"ribu": 1000, "rb": 1000, "juta": 1000000, "jt": 1000000, "miliar": 1000000000, "milyar": 1000000000, "triliun": 1000000000000,
          "हज़ार": 1000, "हजार": 1000, "लाख": 100000, "lakh": 100000, "lakhs": 100000, "करोड़": 10000000, "crore": 10000000, "crores": 10000000,
          "\u0647\u0632\u0627\u0631": 1000, "\u0623\u0644\u0641": 1000, "\u0622\u0644\u0627\u0641": 1000, "千": 1000, "thousand": 1000, "tsd": 1000, "万": 10000,
          "\u0645\u06cc\u0644\u06cc\u0648\u0646": 1000000, "\u0645\u064a\u0644\u064a\u0648\u0646": 1000000, "million": 1000000, "mio": 1000000, "億": 100000000, "mrd": 1000000000}
_PERCENT = re.compile(r"(?<![\d.,])(\d{1,2}(?:[.,]\d{1,2})?)[ \u00a0]?%")


def _cents(token: str, indian: bool = False) -> Set[int]:
    """The values a written number can mean, in cents: "1.234,56", "1,234.56" and "1234.56" are 123456; "1,234" is
    123400 (a decimal part has one or two digits); a date "12.11.2026" or a phone number with dots is none."""
    t = re.sub(r"[ \u00a0\u202f'’]", "", token)
    if "/" in t:
        m = re.fullmatch(r"(\d+)/(\d{2})", t)
        return {int(m.group(1)) * 100 + int(m.group(2))} if m else set()
    seps = [i for i, c in enumerate(t) if c in ".,"]
    if not seps:
        return {int(t) * 100} if len(t) <= 12 else set()
    last = t[seps[-1]]
    head, tail = t[:seps[-1]], t[seps[-1] + 1:]
    kinds = {t[i] for i in seps}
    if len(kinds) == 2 or (len(seps) == 1 and len(tail) in (1, 2)):
        # the last mark is the decimal one; the others group thousands
        if len(tail) not in (1, 2) or last in head or not _grouped(head, indian):
            return set()
        whole = int(re.sub(r"[.,]", "", head) or "0")
        return {whole * 100 + int(tail.ljust(2, "0"))}
    # one kind of mark: thousands groups ("1.234.567", "1,234")
    return {int(re.sub(r"[.,]", "", t)) * 100} if _grouped(t, indian) else set()


# Hindi script or rupees in the text: only there "1,25,000" is one number (thousands, then groups of two)
_INDIA = re.compile(r"[\u0900-\u097f₹]|\b(?:INR|Rs|[Rr]upees?)\b")
# rupiah in the text ("Rp" in front of a number, "IDR", "rupiah"): only there "Rp", "rb" and "jt" are money words. Elsewhere
# "RB 48" is a German train, "50 Rp." Swiss Rappen and "12 JT" a code.
_RUPIAH = re.compile(r"\b(?:IDR|[Rr]upiah)\b|\bRp\.?[ \u00a0]?\d")
_RUPIAH_ONLY = re.compile(r"^[ \u00a0\u200c]?(?:rp|rb|jt)\b", re.IGNORECASE)


def _grouped(text: str, indian: bool = False) -> bool:
    parts = re.split(r"[.,]", text)
    if indian and re.fullmatch(r"\d{1,2}(?:,\d{2})+,\d{3}", text):
        return True
    return bool(parts[0]) and len(parts[0]) <= 3 and all(len(p) == 3 for p in parts[1:]) if len(parts) > 1 else bool(text)


def _plain(text: str) -> str:
    # Arabic thousands and decimal marks, as normalize_digits leaves them
    return normalize_digits(text or "").replace("\u066c", ",").replace("\u066b", ".")


def _money(text: str, spans: bool = False):
    """(value in cents, has a currency beside it, has a decimal part) for every number of the text; with spans also
    (start, end) of the number with its currency sign or word."""
    indian, rupiah = bool(_INDIA.search(text)), bool(_RUPIAH.search(text))
    for m in _NUMBER.finditer(text):
        values = _cents(m.group(0), indian)
        if not values:
            continue
        before = _CURRENCY_BEFORE.search(text[max(0, m.start() - 6):m.start()])
        after = _CURRENCY_AFTER.match(text[m.end():m.end() + 8])
        decimal = bool(re.search(r"[.,/]\d{1,2}$", re.sub(r"[ \u00a0\u202f]", "", m.group(0))))
        scale = _SCALE_AFTER.match(text[m.end():m.end() + 10])
        if not rupiah:  # without rupiah in the text these three are no money words
            before = None if before and _RUPIAH_ONLY.match(before.group(0)) else before
            after = None if after and _RUPIAH_ONLY.match(after.group(0)) else after
            scale = None if scale and _RUPIAH_ONLY.match(scale.group(0)) else scale
        currency = bool(before or after)
        span = (max(0, m.start() - 6) + before.start() if before else m.start(),
                m.end() + after.end() if after else m.end())
        if scale:  # "Rp 1,5 juta", "€2 million": the amount is the number times the word; the number alone is no amount of money
            currency, span = False, (span[0], max(span[1], m.end() + scale.end()))
        for v in values:
            yield (v, currency, decimal, span) if spans else (v, currency, decimal)
            if scale:
                yield (v * _SCALE[scale.group(1).lower()], True, False, span) if spans else \
                    (v * _SCALE[scale.group(1).lower()], True, False)


def gives_short_money(text: str) -> bool:
    """Whether the text gives an amount of money of one or two digits: a number with a currency beside it, also in Persian
    or Arabic digits. A date, a page number or a phone number is none. Never raises."""
    try:
        plain = _plain(text)
        return any(currency and sum(c.isdigit() for c in plain[start:end]) < 3
                   for _, currency, _, (start, end) in _money(plain, spans=True))
    except Exception:
        return False


def _explained(x: int, rounded: bool, every: Set[int], money: List[int], percents: List[float]) -> bool:
    """Is the amount one of the text read, or one worked out of its amounts?"""
    if x in every:
        return True
    for a in money:
        if x - a in every or a - x in every:  # a sum or a difference of two
            return True
        if a and any(x == a * k or a == x * k for k in range(2, 13)):  # monthly / yearly, items, rial and toman
            return True
        for p in percents:
            if any(abs(x - a * f) <= 1 for f in (p / 100, 1 + p / 100, 1 - p / 100)):
                return True
    if money and x == sum(set(money)):
        return True
    # a difference over the months of a year or a contract (#571, MSI 2.8.1, Turkish Q25: the monthly premium goes from
    # 1.485,00 to 1.742,50 TL, "yearly 3.090,00 TL" = 257,50 x 12 got the note "not found in the document")
    if len(money) <= 400:
        for k in range(2, 13):
            if x % k == 0 and any(x // k + a in every for a in money):
                return True
    if rounded:  # "about 1,235 euros"
        i = bisect.bisect_left(money, x - 100)
        if i < len(money) and money[i] < x + 100:
            return True
    return False


def _amount_problems(answer: str, read: str) -> Set[str]:
    return {"amount_not_found"} if _unexplained(answer, read) else set()


def doubtful_amounts(answer: str, read: str) -> List[str]:
    """The amounts of the answer the text read does not explain, as the answer writes them, at most two (#588: the
    note names the amount it means, MSI 2.8.1 tr Q05 "4.467,40 TL" beside the payslips' 1.644,57 TL). Never raises."""
    try:
        answer = answer or ""
        plain = _plain(answer)
        if len(plain) != len(answer):  # normalize_digits keeps the length; if not, the spans would not fit
            return []
        open_ = set(_unexplained(answer, read or ""))
        out = []
        for v, currency, decimal, (start, end) in _money(plain, spans=True):
            written = answer[start:end].strip()
            if currency and (v, decimal) in open_ and written not in out:
                out.append(written)
        return out[:2]
    except Exception:
        return []


def _unexplained(answer: str, read: str) -> List[tuple]:
    """(value, decimal) of the answer's amounts the text read does not hold and that are not worked out of it."""
    asked = [(v, decimal) for v, currency, decimal in _money(_plain(answer)) if currency and v]
    if not asked:
        return []
    # the Latin form the model's copy has behind Persian and Arabic digits ("\u06f9\u066c\u06f8\u06f5\u06f0 (9,850) \u0631\u06cc\u0627\u0644",
    # digit_notes.py) parted the amount from its currency, so the premiums were no money and the yearly increase worked
    # out of them got the note (#632, MSI 15 Dec 2026, fa Q25)
    read_plain = _plain(digit_notes.strip(read))
    every, money = set(), set()
    for v, currency, decimal in _money(read_plain):
        every.add(v)
        if currency or decimal:
            money.add(v)
    if not money:
        return []  # the text read holds no amounts: nothing to compare with
    money_sorted = sorted(money)
    percents = [float(p.replace(",", ".")) for p in _PERCENT.findall(read_plain + "\n" + _plain(answer))]
    # an amount of the answer worked out of amounts the answer works out first is worked out too: the difference of the
    # two deductions, each a sum of the payslip's lines (#632, MSI 15 Dec 2026, fa Q05: 86.525.600 - 77.000.000)
    open_ = list(dict.fromkeys(asked))
    while open_:
        done = [(v, d) for v, d in open_ if _explained(v, not d and v % 100 == 0, every, money_sorted, percents)]
        if not done:
            return open_
        for v, _ in done:
            every.add(v)
            if v not in money_sorted:
                bisect.insort(money_sorted, v)
        open_ = [x for x in open_ if x not in done]
    return []


def problems(answer: str, read: str, unreadable: bool = False) -> List[str]:
    """What is wrong with the payment data of the answer, in the order of KINDS. read is the text the model was given
    (documents, earlier answers, the question); unreadable: a document of the answer has an account number its reader
    got wrong (document_checks.unreadable_ibans, recorded at import), said also when the answer does not name it.
    Never raises."""
    try:
        found = _iban_problems(answer or "", read or "") | _amount_problems(answer or "", read or "")
    except Exception:  # a check of its own may never cost the answer
        found = set()
    if unreadable and "iban_invalid" not in found:
        found.add("iban_unreadable")
    return [k for k in KINDS if k in found]


def _code(language: Optional[str]) -> str:
    code = (language or "").lower().split("-")[0]
    return code if code in TEXTS else "en"


def _with_amounts(sentence: str, code: str, amounts: List[str]) -> str:
    """The amount sentence with the amounts it means in brackets before its full stop (#588)."""
    if code in _CLOSE:
        named = "\uff08" + "\u3001".join(amounts) + "\uff09"
    elif code in ("ar", "fa"):  # isolated, so a number in Latin digits does not flip the bracket in RTL text
        named = " (" + "\u060c ".join("\u2068" + a + "\u2069" for a in amounts) + ")"
    else:
        named = " (" + ", ".join(amounts) + ")"
    return sentence[:-1] + named + sentence[-1]


def line(language: Optional[str], kinds: Iterable[str], amounts: Iterable[str] = ()) -> str:
    """The note after the answer, starting with an empty line, or "" without problems. amounts: the doubtful amounts
    as the answer writes them (doubtful_amounts), named in the amount sentence."""
    kinds = [k for k in KINDS if k in set(kinds or ())]
    if not kinds:
        return ""
    code = _code(language)
    word, *sentences, rest = TEXTS[code]
    sep = "" if code in _CLOSE else " "
    said = dict(zip(KINDS, sentences))
    amounts = [a for a in amounts or () if a][:2]
    if amounts:
        said["amount_not_found"] = _with_amounts(said["amount_not_found"], code, amounts)
    return "\n\n**" + word + "** " + sep.join([said[k] for k in kinds] + [rest])


def check(answer: str, read: str, language: Optional[str], unreadable: bool = False) -> str:
    """line() for the problems of the answer: "" when there are none."""
    kinds = problems(answer, read, unreadable)
    amounts = doubtful_amounts(answer, read) if "amount_not_found" in kinds else []
    return line(language, kinds, amounts)


def _sentence_pattern(sentence: str, amount: bool) -> str:
    if not amount:
        return re.escape(sentence)
    # the doubtful amounts in brackets before the full stop (#588)
    return re.escape(sentence[:-1]) + r"(?: ?[(\uff08][^()\uff08\uff09\n]{1,80}[)\uff09])?" + re.escape(sentence[-1])


_LINE = re.compile(r"\s*(?:" + "|".join(
    rf"\*\*{re.escape(word)}\*\* (?:(?:"
    rf"{'|'.join(_sentence_pattern(s, k == 'amount_not_found') for k, s in zip(KINDS, sentences))}) ?)+{re.escape(rest)}"
    for word, *sentences, rest in TEXTS.values()) + r")\s*\Z")


def strip(answer: str) -> str:
    """An earlier answer as a model may read it again: without the note after it."""
    return _LINE.sub("", answer or "")
