"""No contact of a scam in the answer (2.8.1).

The MSI model comparison (gemma4:26b, German, prompt P9) called an SMS a scam, as it should, and then told the user to
call "umgehend die Notfallnummer 0171 3920051": the scammer's own number, taken from that same SMS. Once a message is
judged a scam, the answer must never send the user to a phone number, link or e-mail address of that message; the way
to check is the contact the user already knows (the number on the card, the contract, the official website typed in
by hand).

The prompt says so (document_checks.fact_block), and this module makes sure of it by rule:

* contacts(text): the phone numbers, e-mail addresses and web addresses of a text, as keys to compare;
* payment_details(text): the account numbers (IBAN or a national number after its label) and the payee of a text
  (2.8.1: MSI ja Q22 of 2.8.1-beta.3 began "ご指摘の通り" and gave the fake reminder's account 0000123 and payee in full);
* for_answer(warnings, message): the contacts of the documents with a scam_signs finding in this answer (the finding
  carries them, document_checks.findings), and of the question itself when it is a scam message the user pasted;
* Scrub: wraps the AnswerSanitizer of an answer (feed/finish, chunk by chunk): every phone number, e-mail or web
  address of the answer that is one of those is replaced by a short bracket, and one sentence at the end says which
  contact to use instead. A number of a genuine letter, or one the scam does not hold, stays as it is.

The texts in fr, es, it, pt, ru, hi, id, tr, ar, fa, zh and ja are drafts. Arabic script in escapes (docs/RULES.md, R2).
"""
import re
from typing import Iterable, List, Optional, Set

# a phone number: 7 to 15 digits in groups (spaces, dashes, slashes, brackets), optionally with + in front; dots and
# commas are left out, so dates (29.11.2026) and amounts (1.486,00) are no numbers
PHONE = re.compile(r"(?<![\w+/.,-])(?:\+|00)?\(?\d[\d \-/()]{5,22}\d(?![\w/.,-]*\d)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", re.UNICODE)
WEB = re.compile(r"(?<![\w@.-])(?:https?://)?(?:www\.)?((?:[a-z0-9-]+\.)+[a-z]{2,})(?:[/?#][^\s<>\"'\])]*)?",
                 re.IGNORECASE)
# an account number (IBAN) is a payment detail of its own (payment_check.py), not a phone number
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,4})?\b")
# a date written with dashes or slashes is no phone number (2026-11-29, 11/29/2026)
DATE = re.compile(r"\d{1,4}[-/]\d{1,2}[-/]\d{1,4}")
# a file name is no web address ("letter.pdf")
FILE_ENDINGS = {"pdf", "doc", "docx", "txt", "jpg", "jpeg", "png", "gif", "heic", "xls", "xlsx", "csv", "odt", "rtf",
                "eml", "msg", "html", "htm", "md", "json", "zip", "tif", "tiff", "webp", "bmp", "ppt", "pptx"}
MIN_DIGITS = 7

# (in place of a contact, the sentence after the answer). The sentence names "the suspicious message", never "this
# message" (#570, MSI 2.8.1 rc, Japanese Q23 "Is the tax office's notice genuine?": the answer judged the notice genuine
# and warned of the phishing mail, whose link was removed; "never use the contacts of this message" under it read as if
# the genuine notice were meant).
TEXTS = {
    "en": ("[removed: contact from the suspicious message]",
           "Only use a phone number or website you already know, for example the one on your card, in your contract or "
           "the official website you type in yourself, never one from the suspicious message."),
    "de": ("[entfernt: Kontakt aus der verdächtigen Nachricht]",
           "Nutzen Sie nur eine Telefonnummer oder Website, die Sie selbst schon kennen, zum Beispiel die auf Ihrer Karte, "
           "in Ihrem Vertrag oder die offizielle Website, die Sie selbst eintippen, nie eine aus der verdächtigen Nachricht."),
    "fr": ("[supprimé : contact du message suspect]",
           "N'utilisez qu'un numéro de téléphone ou un site que vous connaissez déjà, par exemple celui de votre carte, de "
           "votre contrat ou le site officiel que vous saisissez vous-même, jamais ceux du message suspect."),
    "es": ("[eliminado: contacto del mensaje sospechoso]",
           "Use solo un teléfono o una web que ya conozca, por ejemplo el de su tarjeta, su contrato o la web oficial que "
           "escriba usted mismo, nunca los del mensaje sospechoso."),
    "it": ("[rimosso: contatto dal messaggio sospetto]",
           "Usi solo un numero di telefono o un sito che conosce già, per esempio quello sulla sua carta, sul suo contratto "
           "o il sito ufficiale che digita lei stesso, mai quelli del messaggio sospetto."),
    "pt": ("[removido: contato da mensagem suspeita]",
           "Use só um telefone ou site que você já conhece, por exemplo o do seu cartão, do seu contrato ou o site "
           "oficial que você mesmo digita, nunca os da mensagem suspeita."),
    "hi": ("[हटाया गया: संदिग्ध संदेश का संपर्क]",
           "सिर्फ़ वही फ़ोन नंबर या वेबसाइट इस्तेमाल करें जिसे आप पहले से जानते हैं, जैसे आपके कार्ड पर या आपके अनुबंध में लिखा नंबर "
           "या वह आधिकारिक वेबसाइट जिसका पता आप ख़ुद टाइप करते हैं; संदिग्ध संदेश में दिया गया नंबर या लिंक कभी नहीं।"),
    "ru": ("[удалено: контакт из подозрительного сообщения]",
           "Пользуйтесь только номером телефона или сайтом, которые вы уже знаете, например с вашей карты, из вашего "
           "договора или официальным сайтом, адрес которого вы вводите сами, но не теми, что указаны в подозрительном сообщении."),
    "uk": ("[видалено: контакт із підозрілого повідомлення]",
           "Користуйтеся лише номером телефону чи сайтом, які ви вже знаєте, наприклад із вашої картки, з вашого договору "
           "або офіційним сайтом, адресу якого ви вводите самі, але не тими, що вказані в підозрілому повідомленні."),
    "id": ("[dihapus: kontak dari pesan yang mencurigakan]",
           "Gunakan hanya nomor telepon atau situs web yang sudah Anda kenal, misalnya yang tertera di kartu Anda, di kontrak Anda, "
           "atau situs web resmi yang Anda ketik sendiri; jangan pernah yang berasal dari pesan yang mencurigakan."),
    "tr": ("[kaldırıldı: şüpheli mesajdaki iletişim bilgisi]",
           "Yalnızca zaten bildiğiniz bir telefon numarasını veya web sitesini kullanın, örneğin kartınızdaki, "
           "sözleşmenizdeki numarayı ya da kendiniz yazdığınız resmi web sitesini; asla şüpheli mesajdakileri değil."),
    "fa": ("[\u062d\u0630\u0641 \u0634\u062f: \u0631\u0627\u0647 \u062a\u0645\u0627\u0633 \u0627\u0632 \u067e\u06cc\u0627\u0645 \u0645\u0634\u06a9\u0648\u06a9]",
           "\u0641\u0642\u0637 \u0627\u0632 \u0634\u0645\u0627\u0631\u0647 \u062a\u0644\u0641\u0646 \u06cc\u0627 \u0648\u0628\u200c\u0633\u0627\u06cc\u062a\u06cc \u0627\u0633\u062a\u0641\u0627\u062f\u0647 \u06a9\u0646\u06cc\u062f \u06a9\u0647 \u0627\u0632 \u0642\u0628\u0644 \u0645\u06cc\u200c\u0634\u0646\u0627\u0633\u06cc\u062f\u060c \u0645\u062b\u0644\u0627\u064b \u0634\u0645\u0627\u0631\u0647 \u0631\u0648\u06cc \u06a9\u0627\u0631\u062a \u06cc\u0627 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u062e\u0648\u062f \u06cc\u0627 "
           "\u0648\u0628\u200c\u0633\u0627\u06cc\u062a \u0631\u0633\u0645\u06cc \u06a9\u0647 \u062e\u0648\u062f\u062a\u0627\u0646 \u062a\u0627\u06cc\u067e \u0645\u06cc\u200c\u06a9\u0646\u06cc\u062f\u061b \u0647\u0631\u06af\u0632 \u0627\u0632 \u0631\u0627\u0647\u200c\u0647\u0627\u06cc \u062a\u0645\u0627\u0633 \u067e\u06cc\u0627\u0645 \u0645\u0634\u06a9\u0648\u06a9 \u0627\u0633\u062a\u0641\u0627\u062f\u0647 \u0646\u06a9\u0646\u06cc\u062f."),
    "ar": ("[\u062a\u0645 \u0627\u0644\u062d\u0630\u0641: \u0648\u0633\u064a\u0644\u0629 \u0627\u062a\u0635\u0627\u0644 \u0645\u0646 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0627\u0644\u0645\u0634\u0628\u0648\u0647\u0629]",
           "\u0627\u0633\u062a\u062e\u062f\u0645 \u0641\u0642\u0637 \u0631\u0642\u0645 \u0647\u0627\u062a\u0641 \u0623\u0648 \u0645\u0648\u0642\u0639\u064b\u0627 \u0625\u0644\u0643\u062a\u0631\u0648\u0646\u064a\u064b\u0627 \u062a\u0639\u0631\u0641\u0647 \u0645\u0633\u0628\u0642\u064b\u0627\u060c \u0645\u062b\u0644 \u0627\u0644\u0631\u0642\u0645 \u0627\u0644\u0645\u0648\u062c\u0648\u062f \u0639\u0644\u0649 \u0628\u0637\u0627\u0642\u062a\u0643 \u0623\u0648 \u0641\u064a \u0639\u0642\u062f\u0643 \u0623\u0648 \u0627\u0644\u0645\u0648\u0642\u0639 "
           "\u0627\u0644\u0631\u0633\u0645\u064a \u0627\u0644\u0630\u064a \u062a\u0643\u062a\u0628\u0647 \u0628\u0646\u0641\u0633\u0643\u060c \u0648\u0644\u0627 \u062a\u0633\u062a\u062e\u062f\u0645 \u0623\u0628\u062f\u064b\u0627 \u0648\u0633\u0627\u0626\u0644 \u0627\u0644\u0627\u062a\u0635\u0627\u0644 \u0627\u0644\u0648\u0627\u0631\u062f\u0629 \u0641\u064a \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0627\u0644\u0645\u0634\u0628\u0648\u0647\u0629."),
    "zh": ("[已删除：可疑消息中的联系方式]",
           "请只使用您已经知道的电话号码或网站，例如银行卡或合同上的号码，或您自己输入的官方网站，切勿使用可疑消息中的联系方式。"),
    "ja": ("[削除済み：不審なメッセージ内の連絡先]",
           "連絡には、カードや契約書に記載された番号や、ご自身で入力した公式サイトなど、すでにご存じの電話番号やウェブサイトだけを"
           "使ってください。不審なメッセージ内の連絡先は決して使わないでください。"),
}

# in place of an account number or a payee of the suspicious message
PAY_MARK = {
    "en": "[removed: payment details from the suspicious message]",
    "de": "[entfernt: Zahlungsdaten aus der verdächtigen Nachricht]",
    "fr": "[supprimé : coordonnées de paiement du message suspect]",
    "es": "[eliminado: datos de pago del mensaje sospechoso]",
    "it": "[rimosso: dati di pagamento dal messaggio sospetto]",
    "pt": "[removido: dados de pagamento da mensagem suspeita]",
    "hi": "[हटाया गया: संदिग्ध संदेश का भुगतान विवरण]",
    "ru": "[удалено: платежные данные из подозрительного сообщения]",
    "uk": "[видалено: платіжні дані з підозрілого повідомлення]",
    "id": "[dihapus: data pembayaran dari pesan yang mencurigakan]",
    "tr": "[kaldırıldı: şüpheli mesajdaki ödeme bilgisi]",
    "ar": "[\u062a\u0645 \u0627\u0644\u062d\u0630\u0641: \u0628\u064a\u0627\u0646\u0627\u062a \u0627\u0644\u062f\u0641\u0639 \u0645\u0646 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0627\u0644\u0645\u0634\u0628\u0648\u0647\u0629]",
    "fa": "[\u062d\u0630\u0641 \u0634\u062f: \u0627\u0637\u0644\u0627\u0639\u0627\u062a \u067e\u0631\u062f\u0627\u062e\u062a \u0627\u0632 \u067e\u06cc\u0627\u0645 \u0645\u0634\u06a9\u0648\u06a9]",
    "zh": "[已删除：可疑消息中的付款信息]",
    "ja": "[削除済み：不審なメッセージ内の支払先情報]",
}

# a national account number after its label ("口座番号 0000123", "普通　0000123", "账号：6217 0000 ...", "Account
# number: 12345678"); the payee after its label, near an account number of the same letter (a letter may name the
# user as account holder at its top: "户名：陈静")
_ACCOUNT_LABEL = re.compile(
    r"account (?:number|no\.?)|acct\.?|kontonummer|konto-?nr\.?|n(?:°|º|o\.?|uméro) de compte|número de cuenta|"
    r"n(?:ú|u)m\. de cuenta|numero di conto|n\. conto|n[úu]mero da conta|conta corrente|conta n[º°]|номер\w* сч[её]та|расч[её]тн\w+ сч[её]т\w*|сч[её]т №|р/с|номер\w* карты|номер\w* рахунк\w+|розрахунков\w+ рахун\w+|поточн\w+ рахун\w+|рахунок №|р/р|п/р|номер\w* картк\w+|на картк\w+|खाता (?:संख्या|नंबर|नम्बर|क्रमांक|सं\.?)|अकाउंट (?:नंबर|नं\.?)|कार्ड नंबर|a/c(?: no\.?)?|\b(?:nomor|no\.?|nmr) rek(?:ening)?\b\.?|\bnorek\b|\brekening\b(?: (?:bank|tujuan|bca|bri|bni|btn|bsi|mandiri))?|\b(?:nomor|no\.?) kartu\b|\bvirtual account\b|\b(?:nomor|no\.?) va\b|hesap (?:no|numarası)|账号|帐号|收款账户|卡号|口座番号|普通|当座|"
    r"\u0631\u0642\u0645 \u0627\u0644\u062d\u0633\u0627\u0628|\u0634\u0645\u0627\u0631\u0647 \u062d\u0633\u0627\u0628|\u0634\u0645\u0627\u0631\u0647 \u06a9\u0627\u0631\u062a", re.IGNORECASE)
_ACCOUNT_NUMBER = re.compile(r"\d[\d \-\u3000]{4,30}\d")
MIN_ACCOUNT_DIGITS = 6
_PAYEE = re.compile(
    r"(?:account (?:name|holder)|payee|beneficiary|kontoinhaber(?:in)?|zahlungsempfänger|empfänger|bénéficiaire|"
    r"titulaire(?: du compte)?|beneficiario|benefici[áa]rio|favorecido|titular|получатель(?: платежа)?|владелец сч[её]та|бенефициар|отримувач(?: платежу)?|одержувач|власник рахунку|бенефіціар|खाताधारक(?: का नाम)?|लाभार्थी(?: का नाम)?|प्राप्तकर्ता(?: का नाम)?|खाते का नाम|beneficiary name|atas nama|a\.n\.?|a/n|nama penerima|penerima|(?:nama )?pemilik rekening|nama rekening|intestatario|alıcı(?: adı)?|hesap sahibi|户名|收款人|收款单位|"
    r"口座名義|受取人|\u0627\u0633\u0645 \u0627\u0644\u0645\u0633\u062a\u0641\u064a\u062f|\u0627\u0644\u0645\u0633\u062a\u0641\u064a\u062f|\u0635\u0627\u062d\u0628 \u062d\u0633\u0627\u0628|\u0628\u0647 \u0646\u0627\u0645)\s*[:：]\s*([^\n(（]{3,80})", re.IGNORECASE)
# Indonesian: the payee stands behind "a.n." or "atas nama" without a colon ("Rekening BCA 1234567890 a.n. Budi Santoso"); only a name
# written with capital letters, as "atas nama perusahaan kami" names nobody
_ID_PAYEE = re.compile(r"(?<![\w.])(?i:a\.n\.?|a/n|atas nama)\s*[:：]?\s*((?:[A-Z][\w.'-]*)(?: [A-Z][\w.'-]*){0,4})")
PAYEE_NEAR = 3  # lines between the payee and an account number of the letter
MIN_PAYEE = 4


def _iban_key(s: str) -> str:
    return re.sub(r"\s", "", s).upper()


def _same_iban(a: str, b: str) -> bool:
    """One account: the same IBAN, also when the answer cut it short (its first 12 characters and more agree)."""
    short, long_ = sorted((a, b), key=len)
    return short == long_ or (len(short) >= 12 and long_.startswith(short)) or (len(short) >= 16 and a[:16] == b[:16])


def payment_details(text: str) -> List[str]:
    """The payment details of a text as keys: "iban:<IBAN>", "acct:<digits>", "name:<payee, casefolded>"."""
    out: List[str] = []
    lines = (text or "").splitlines()
    numbered = set()
    for i, line in enumerate(lines):
        for m in IBAN.finditer(line):
            out.append("iban:" + _iban_key(m.group(0)))
            numbered.add(i)
        for label in _ACCOUNT_LABEL.finditer(line):
            m = _ACCOUNT_NUMBER.search(line, label.end(), label.end() + 40)
            if m and len(_digits(m.group(0))) >= MIN_ACCOUNT_DIGITS:
                out.append("acct:" + _digits(m.group(0)))
                numbered.add(i)
    for i, line in enumerate(lines):
        if not any(abs(i - j) <= PAYEE_NEAR for j in numbered):
            continue
        for m in list(_PAYEE.finditer(line)) + list(_ID_PAYEE.finditer(line)):
            name = m.group(1).strip(" \t\u3000.,;:")
            if len(name) >= MIN_PAYEE:
                out.append("name:" + name.casefold())
    return list(dict.fromkeys(out))


# what the answer may still hold back at the end of a chunk: a contact can be cut between two chunks
HOLD = 80


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def _phone_key(s: str) -> str:
    """The digits without the leading zeros of a national number: "0171 3920051" and "+49 171 3920051" share
    "1713920051" (compared by its end, same_phone)."""
    return _digits(s).lstrip("0")


def _host(s: str) -> str:
    h = s.lower()
    return h[4:] if h.startswith("www.") else h


def _phones(text: str):
    masked = IBAN.sub(lambda m: " " * len(m.group(0)), text)
    for m in PHONE.finditer(masked):
        if len(_digits(m.group(0))) >= MIN_DIGITS and not DATE.fullmatch(m.group(0).strip()):
            yield m


def _webs(text: str):
    no_mail = EMAIL.sub(lambda m: " " * len(m.group(0)), text)
    for m in WEB.finditer(no_mail):
        host = m.group(1)
        if host.rsplit(".", 1)[-1].lower() not in FILE_ENDINGS:
            yield m


def contacts(text: str) -> List[str]:
    """The contacts of a text as keys: "tel:<digits>", "mail:<address>", "web:<host>"."""
    out: List[str] = []
    for m in _phones(text or ""):
        out.append("tel:" + _phone_key(m.group(0)))
    for m in EMAIL.finditer(text or ""):
        out.append("mail:" + m.group(0).lower().rstrip("."))
    for m in _webs(text or ""):
        out.append("web:" + _host(m.group(1)))
    return list(dict.fromkeys(out))


def same_phone(a: str, b: str) -> bool:
    """Two phone keys are one number when the longer ends with the shorter (a country code in front of one of them)
    and the shorter has at least MIN_DIGITS digits."""
    short, long_ = sorted((a, b), key=len)
    return len(short) >= MIN_DIGITS - 1 and long_.endswith(short)


def for_answer(warnings: Iterable[dict], message: str = "") -> Set[str]:
    """The contacts the answer may not give: those of the documents with a scam_signs finding, and of the question
    when it is itself a scam message (several signs of a scam, document_checks.scam_signs)."""
    keys: Set[str] = set()
    for w in warnings or ():
        if w.get("kind") == "scam_signs":
            keys.update(w.get("contacts") or ())
    asked = contacts(message) + payment_details(message) if message else []
    if asked:
        from app.services import document_checks as dc
        if sum(s["weight"] for s in dc.scam_signs(message)) >= dc.SCAM_THRESHOLD:
            keys.update(asked)
    return keys


def _bad(kind: str, value: str, keys: Set[str]) -> bool:
    if kind == "tel":
        return any(k.startswith("tel:") and same_phone(value, k[4:]) for k in keys)
    if kind == "web":
        return any(k.startswith("web:") and (value == k[4:] or value.endswith("." + k[4:])) for k in keys)
    return f"{kind}:{value}" in keys


def _payment_spans(text: str, keys: Set[str]):
    """(start, end) of the payment details of text that are in keys (payment_details)."""
    for m in IBAN.finditer(text):
        if any(k.startswith("iban:") and _same_iban(_iban_key(m.group(0)), k[5:]) for k in keys):
            yield m.start(), m.end()
    for m in _ACCOUNT_NUMBER.finditer(text):
        digits = _digits(m.group(0))
        if len(digits) >= MIN_ACCOUNT_DIGITS and f"acct:{digits}" in keys:
            yield m.start(), m.end()
    for k in keys:
        if k.startswith("name:"):
            for m in re.finditer(re.escape(k[5:]), text, re.IGNORECASE):
                yield m.start(), m.end()


def _spans(text: str, keys: Set[str]):
    """(start, end, payment) of the contacts and payment details of text that are in keys, in order, without
    overlaps."""
    found = [(s, e, True) for s, e in _payment_spans(text, keys)]
    for m in EMAIL.finditer(text):
        if _bad("mail", m.group(0).lower().rstrip("."), keys):
            found.append((m.start(), m.end(), False))
    for m in _webs(text):
        if _bad("web", _host(m.group(1)), keys):
            found.append((m.start(), m.end(), False))
    for m in _phones(text):
        if _bad("tel", _phone_key(m.group(0)), keys) and not any(s <= m.start() < e for s, e, _ in found):
            found.append((m.start(), m.end(), False))
    out = []
    for s, e, pay in sorted(found):
        if out and s < out[-1][1]:
            out[-1] = (out[-1][0], max(e, out[-1][1]), out[-1][2] or pay)
        else:
            out.append((s, e, pay))
    return out


def _texts(code: Optional[str]):
    return TEXTS.get((code or "en").lower().split("-")[0], TEXTS["en"])


# a contact quoted in a sentence ("da un'entità diversa (\"...\")"): the short mark, "[rimosso]" (MSI 2.8.1, it Q07: the
# long mark stood in quotes in the middle of a sentence)
_OPEN_QUOTES, _CLOSE_QUOTES = "\"'`\u201c\u201e\u2018\u00ab\u300c\u300e\u2039", "\"'`\u201d\u2019\u00bb\u300d\u300f\u203a"


def short(mark: str) -> str:
    """The mark without its explanation: "[rimosso: dati di pagamento ...]" -> "[rimosso]"."""
    return re.split(r"\s*[:\uff1a]", mark, 1)[0] + "]"


def _quoted(text: str, s: int, e: int) -> bool:
    return (s > 0 and text[s - 1] in _OPEN_QUOTES) or (e < len(text) and text[e] in _CLOSE_QUOTES)


def scrub(text: str, keys: Set[str], code: Optional[str] = None) -> str:
    """text with the contacts of keys replaced (no sentence added: see Scrub and scrub_answer); a quoted one by the
    short mark."""
    if not keys or not text:
        return text
    mark = _texts(code)[0]
    pay_mark = PAY_MARK.get((code or "en").lower().split("-")[0], PAY_MARK["en"])
    out, last = [], 0
    for s, e, pay in _spans(text, keys):
        m = pay_mark if pay else mark
        out.append(text[last:s] + (short(m) if _quoted(text, s, e) else m))
        last = e
    return "".join(out) + text[last:]


def scrub_answer(text: str, keys: Set[str], code: Optional[str] = None) -> str:
    """A whole answer: the contacts replaced and, when one was, the sentence about the contact to use after it."""
    if not keys or not text or not _spans(text, keys):
        return text
    return scrub(text, keys, code).rstrip() + "\n\n" + _texts(code)[1]


class Scrub:
    """In place of the AnswerSanitizer of an answer (the same feed/finish; its other attributes pass through): what it
    lets through, without the contacts of keys. The end of each chunk is held back (HOLD characters, never in the
    middle of a word or of a contact) until the next chunk shows whether a contact goes on there."""

    def __init__(self, sanitizer, keys: Set[str], code: Optional[str] = None):
        self.sanitizer = sanitizer
        self.keys = set(keys or ())
        self.code = code
        self.held = ""
        self.removed = False

    def __getattr__(self, name):
        return getattr(self.__dict__["sanitizer"], name)

    def _out(self, part: str) -> str:
        clean = scrub(part, self.keys, self.code)
        if clean != part:
            self.removed = True
        return clean

    def feed(self, chunk: str) -> str:
        out = self.sanitizer.feed(chunk)
        if not self.keys:
            return out
        self.held += out
        cut = len(self.held) - HOLD
        if cut <= 0:
            return ""
        spans = _spans(self.held, self.keys)
        moved = True
        while moved and cut > 0:
            moved = False
            for s, e, _ in spans:
                if s < cut < e:
                    cut, moved = s, True
            # never in the middle of a word or a web address
            while cut > 0 and not self.held[cut - 1].isspace():
                cut, moved = cut - 1, True
        part, self.held = self.held[:cut], self.held[cut:]
        return self._out(part)

    def finish(self) -> str:
        out = self.sanitizer.finish()
        if not self.keys:
            return out
        rest = self._out(self.held + out)
        self.held = ""
        if self.removed:
            rest = rest.rstrip() + "\n\n" + _texts(self.code)[1]
        return rest


def wrap(sanitizer, keys: Set[str], code: Optional[str] = None):
    """The sanitizer itself when there is nothing to remove, else a Scrub around it."""
    return Scrub(sanitizer, keys, code) if keys else sanitizer
