"""Letters a question names by a word of their sender or file name ("Stadtwerke", "Finanzamt", "car insurance"), for
the payment overview of the chat (moved here from payments_overview.py in 2.8.1).

Question words, verbs and time words never count, so "¿Qué tengo que pagar antes de fin de año?" names none: a letter
named by mistake keeps the dates of every other letter out of the answer (N50). Before 2.8.1 these words were those of
the six languages in Latin letters: a Persian or Arabic question named every letter of a company by the word for
"company" or "payment", and a Chinese or Japanese question named none, because its words are not parted by spaces.
The Arabic and Persian words are data (locale_data/<code>.json, payments.question_words); a word is compared without
the Arabic article and with one form of yeh, kaf and alef. In Chinese and Japanese the sender's own part of its name
("示例电力" of "示例电力有限公司") is looked for in the question as it is, or by three characters in a row.
"""
import re
from typing import Dict, Iterable, List

from app.services.locale_rules import DATA, _ar_key

_STOP = set("""
what which when where have need must should will still much many pay paying payment payments paid bill bills due
until year years month months week weeks today tomorrow end next upcoming open outstanding owe deadline deadlines
appointment appointments letter letters there their this that these those does from with about
muss musst müssen habe haben ich bezahlen zahlen nachzahlen einzahlen zahlung zahlungen frist fristen termin termine
jahresende ende jahres monat monats woche wochen heute morgen noch bald welche welcher alles insgesamt bitte brief briefe
qué tengo debo tiene pagar pago pagos antes hasta final año años mes semana hoy mañana cuánto cuándo todo todos plazo
plazos vencimiento fecha fechas carta cartas factura facturas
dois doit devrais payer paiement paiements avant jusqu fin année années mois semaine aujourd demain combien quand tout
tous lettre lettres facture factures échéance échéances date dates limite
cosa devo deve pagare pagamento pagamenti entro fine anno anni mese settimana oggi domani quanto quando tutto tutti
scadenza scadenze lettera lettere bolletta bollette
sonuna kadar ödemem ödemeliyim gerekiyor ödeme ödemeler ödenecek yıl yılın ayın hafta bugün yarın kadar ne zaman tüm
hepsi mektup mektuplar fatura faturalar son tarih
must have need does what when nous devons avons quelle quel quels quelles payer régler dobbiamo abbiamo tenemos
debemos müssen wir haben neyi zamana ayında aralık ayı gereken
january february march april june july august september october november december
januar februar märz april juni juli august oktober dezember
enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre
janvier février mars avril juin juillet août septembre octobre novembre décembre
gennaio febbraio aprile maggio giugno luglio agosto settembre ottobre dicembre
ocak şubat mart nisan mayıs haziran temmuz ağustos eylül ekim kasım aralık
""".split())
_ARABIC = re.compile("[\u0600-\u06ff]")
# Chinese and Japanese: words of a name that every company or every letter has
_CJK_RUN = re.compile(r"[぀-ヿ㐀-鿿]+")
_CJK_GENERIC = re.compile(
    "股份有限公司|有限责任公司|有限公司|股份|公司|集团|集團|株式会社|有限会社|合同会社|"
    "账单|帳單|发票|發票|通知书|通知書|通知|缴费|繳費|收据|收據|合同|請求書|請求|お知らせ|明細書|明細|領収書|契約書|御中")


def _words(text: str) -> List[str]:
    # Arabic and Persian names are often words of three letters ("gaz", "ab")
    return [w for w in re.findall(r"[^\W\d_]+", (text or "").lower()) if len(w) >= 4 or (len(w) == 3 and _ARABIC.match(w))]


def _key(word: str) -> str:
    """An Arabic or Persian word without the article, with one form of its letters; other words as they are."""
    if not _ARABIC.search(word):
        return word
    key = _ar_key(word)
    return key[2:] if key.startswith("\u0627\u0644") and len(key) > 4 else key


_STOP_ARABIC = {_key(w) for d in DATA.values() for w in ((d.get("payments") or {}).get("question_words") or "").split()}


def _cjk_names(text: str) -> List[str]:
    """The parts of a sender or file name in Chinese or Japanese that are its own (two characters or more)."""
    out = []
    for run in _CJK_RUN.findall(text or ""):
        out += [p for p in _CJK_GENERIC.split(run) if len(p) >= 2]
    return out


def _cjk_named(message: str, head: str) -> bool:
    for part in _cjk_names(head):
        if part in message or (len(part) >= 4 and any(part[i:i + 3] in message for i in range(len(part) - 2))):
            return True
    return False


def named_letters(message: str, letters: Iterable[Dict]) -> List[str]:
    """The file names of the letters the question names by a word of their sender or file name ("Stadtwerke",
    "Finanzamt", "car insurance"). Question words, verbs and time words of the ten languages never count, so
    "¿Qué tengo que pagar antes de fin de año?" names none."""
    asked = [_key(w) for w in _words(message) if w not in _STOP and not _CJK_RUN.fullmatch(w)]
    asked = [w for w in asked if w not in _STOP_ARABIC and len(w) >= 3]
    cjk = bool(_CJK_RUN.search(message or ""))
    if not asked and not cjk:
        return []
    out = []
    for letter in letters:
        name = re.sub(r"\.[a-z0-9]{2,5}$", "", letter.get("filename") or "", flags=re.I) + " " + (letter.get("sender") or "")
        head = [_key(h) for h in _words(name)]
        if any(any(h == w or (len(w) >= 6 and h.startswith(w[:6])) or (len(h) >= 6 and w.startswith(h[:6]))
                   for h in head) for w in asked) or (cjk and _cjk_named(message, name)):
            out.append(letter["filename"])
    return out
