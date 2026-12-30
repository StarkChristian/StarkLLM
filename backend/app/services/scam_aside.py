"""A letter with the signs of a scam among the passages of an answer about something else (#586).

MSI, 2.8.1 everyday-v1.1 (15 Dec 2026): the kit holds a genuine annual energy bill (the back-payment is collected by
direct debit on 8 January) and a later fake "final reminder" in the energy company's name (48 hours, a fee, a new
account, "the direct debit was cancelled, pay by transfer"). document_checks found the fake (scam_signs) in all ten
languages. But "How many days until the energy back-payment is collected?" (zh Q08) and "How much do I pay back for
electricity and gas?" (ja Q07, ar Q07) were not about the fake letter by the rules of letter_checks._document_warnings,
so its warning only waited for the answer (_unasked_scams), and the model read the fake letter without a word about
it. It took the later date for the newer truth: "the direct debit was cancelled, transfer 462.48 within 48 hours",
with no warning.

So, for every letter of the passages with a scam_signs finding that is no warning of the question (waiting):

* prompt_note() tells the model that such a letter changes nothing in the other letters (a later date, "cancelled",
  "new account" included), that it is never to be paid or followed, and how to mention it if the answer does: be
  careful, check it with the sender through contact details the user already knows. Never "certainly fake", never
  "safe" (the owner's rule for the scam warning: caution only).
* reminder() repeats it in one line behind the question when the question is about payments or dates, or when
  the letter repeats a figure of another passage (it copies a genuine bill, so the two disagree about the same debt;
  "how many days until it is collected?" is no date question for the rules in most languages).
* After.check() writes a line after the answer, by rule and in the language of the answer, when the answer still
  uses such a letter (names its file, or gives a figure or an account that only it holds) and says nothing of a scam
  itself. A letter the warning of scam_alert or scam_premise already stands in front of gets no second line.

The line is plain text of the answer (shown, saved and exported) and taken out of the earlier answers a model reads
again (strip(), through replaced_notice.strip). The texts in fr, es, it, pt, ru, hi, id, tr, ar, fa, zh and ja are drafts. Arabic
script in escapes (docs/RULES.md, R2).
"""
import re
from typing import Iterable, List, Optional

from app.services.locale_rules import compiled, normalize_digits

# (head word, the rest with {files})
TEXTS = {
    "en": ("Be careful:",
           "{files} shows signs of a scam. Do not pay it and do not use its bank account, link or phone number before "
           "you have checked it with the sender through contact details you already know. It changes nothing in your "
           "other letters: their amounts, dates and way of paying stay as they are."),
    "de": ("Vorsicht:",
           "{files} zeigt Anzeichen von Betrug. Zahlen Sie nicht und nutzen Sie weder Konto noch Link oder "
           "Telefonnummer daraus, bevor Sie es beim Absender über Kontaktdaten geprüft haben, die Sie selbst schon "
           "kennen. An Ihren anderen Briefen ändert es nichts: Beträge, Termine und Zahlungsweg bleiben, wie sie sind."),
    "fr": ("Prudence :",
           "{files} présente des signes d'arnaque. Ne payez pas et n'utilisez ni son compte, ni ses liens, ni ses "
           "numéros avant de l'avoir vérifié auprès de l'expéditeur avec des coordonnées que vous connaissez déjà. Il ne "
           "change rien à vos autres lettres : leurs montants, dates et modes de paiement restent les mêmes."),
    "es": ("Precaución:",
           "{files} muestra señales de estafa. No pague ni use su cuenta, sus enlaces o sus teléfonos antes de "
           "comprobarlo con el remitente mediante datos de contacto que ya conozca. No cambia nada en sus demás cartas: "
           "sus importes, fechas y formas de pago siguen igual."),
    "it": ("Cautela:",
           "{files} mostra segni di truffa. Non paghi e non usi il conto, i link o i numeri di telefono che contiene "
           "prima di averlo verificato con il mittente tramite contatti che conosce già. Non cambia nulla nelle sue "
           "altre lettere: importi, date e modalità di pagamento restano come sono."),
    "pt": ("Cuidado:",
           "{files} mostra sinais de golpe. Não pague e não use a conta, o link ou o telefone que aparecem nele antes "
           "de confirmar com o remetente por um contato que você já conhece. Isso não muda nada nas suas outras "
           "cartas: os valores, as datas e a forma de pagamento continuam iguais."),
    "hi": ("सावधान:",
           "{files} में धोखाधड़ी के संकेत हैं। जब तक आप भेजने वाले से ऐसे संपर्क से पुष्टि न कर लें जिसे आप पहले से जानते हैं, "
           "तब तक भुगतान न करें और उसमें दिए गए बैंक खाते, लिंक या फ़ोन नंबर का इस्तेमाल न करें। "
           "इससे आपके बाक़ी पत्रों पर कोई असर नहीं पड़ता: उनकी राशि, तारीख़ें और भुगतान का तरीक़ा वैसे ही रहते हैं।"),
    "ru": ("Осторожно:",
           "В {files} есть признаки мошенничества. Не платите и не пользуйтесь указанными там банковским счетом, "
           "ссылкой или номером телефона, пока не проверите это у отправителя по контактам, которые вы уже знаете. "
           "На ваши остальные письма это не влияет: суммы, даты и способ оплаты в них остаются прежними."),
    "uk": ("Обережно:",
           "{files} має ознаки шахрайства. Не платіть і не користуйтеся вказаними там банківським рахунком, посиланням "
           "чи номером телефону, доки не перевірите це у відправника за контактами, які ви вже знаєте. На ваші інші "
           "листи це не впливає: суми, дати та спосіб оплати в них залишаються без змін."),
    "id": ("Hati-hati:",
           "{files} menunjukkan tanda-tanda penipuan. Jangan membayarnya dan jangan gunakan rekening bank, tautan atau nomor "
           "telepon di dalamnya sebelum Anda memastikannya kepada pengirim melalui kontak yang sudah Anda kenal. "
           "Hal ini tidak mengubah apa pun pada surat Anda yang lain: jumlah, tanggal dan cara pembayarannya tetap sama."),
    "tr": ("Dikkat:",
           "{files} dolandırıcılık belirtileri gösteriyor. Göndericiyle zaten bildiğiniz iletişim bilgileri üzerinden "
           "kontrol etmeden ödeme yapmayın; içindeki hesabı, bağlantıyı veya telefon numarasını kullanmayın. Diğer "
           "mektuplarınızda hiçbir şeyi değiştirmez: tutarları, tarihleri ve ödeme şekilleri aynı kalır."),
    "ar": ("\u0627\u0646\u062a\u0628\u0647:",
           "\u062a\u0638\u0647\u0631 \u0639\u0644\u0649 {files} \u0639\u0644\u0627\u0645\u0627\u062a \u0627\u062d\u062a\u064a\u0627\u0644. \u0644\u0627 \u062a\u062f\u0641\u0639 \u0648\u0644\u0627 \u062a\u0633\u062a\u062e\u062f\u0645 \u0627\u0644\u062d\u0633\u0627\u0628 \u0623\u0648 \u0627\u0644\u0631\u0627\u0628\u0637 \u0623\u0648 \u0631\u0642\u0645 \u0627\u0644\u0647\u0627\u062a\u0641 \u0627\u0644\u0648\u0627\u0631\u062f \u0641\u064a\u0647 \u0642\u0628\u0644 \u0623\u0646 \u062a\u062a\u062d\u0642\u0642 \u0645\u0646\u0647 \u0645\u0639 \u0627\u0644\u0645\u0631\u0633\u0644 \u0639\u0628\u0631 \u0628\u064a\u0627\u0646\u0627\u062a \u0627\u062a\u0635\u0627\u0644 \u062a\u0639\u0631\u0641\u0647\u0627 \u0645\u0633\u0628\u0642\u064b\u0627. \u0648\u0644\u0627 \u064a\u063a\u064a\u0651\u0631 \u0634\u064a\u0626\u064b\u0627 \u0641\u064a \u0627\u0644\u0631\u0633\u0627\u0626\u0644 \u0627\u0644\u0623\u062e\u0631\u0649: \u0645\u0628\u0627\u0644\u063a\u0647\u0627 \u0648\u062a\u0648\u0627\u0631\u064a\u062e\u0647\u0627 \u0648\u0637\u0631\u064a\u0642\u0629 \u062f\u0641\u0639\u0647\u0627 \u062a\u0628\u0642\u0649 \u0643\u0645\u0627 \u0647\u064a."),
    "fa": ("\u0645\u0631\u0627\u0642\u0628 \u0628\u0627\u0634\u06cc\u062f:",
           "{files} \u0646\u0634\u0627\u0646\u0647\u200c\u0647\u0627\u06cc \u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc \u062f\u0627\u0631\u062f. \u067e\u06cc\u0634 \u0627\u0632 \u0622\u0646\u06a9\u0647 \u0622\u0646 \u0631\u0627 \u0627\u0632 \u0631\u0627\u0647 \u0627\u0637\u0644\u0627\u0639\u0627\u062a \u062a\u0645\u0627\u0633\u06cc \u06a9\u0647 \u0627\u0632 \u0642\u0628\u0644 \u0645\u06cc\u200c\u0634\u0646\u0627\u0633\u06cc\u062f \u0628\u0627 \u0641\u0631\u0633\u062a\u0646\u062f\u0647 \u0628\u0631\u0631\u0633\u06cc \u06a9\u0646\u06cc\u062f\u060c \u067e\u0648\u0644\u06cc \u0646\u067e\u0631\u062f\u0627\u0632\u06cc\u062f \u0648 \u0627\u0632 \u062d\u0633\u0627\u0628\u060c \u067e\u06cc\u0648\u0646\u062f \u06cc\u0627 \u0634\u0645\u0627\u0631\u0647 \u062a\u0644\u0641\u0646 \u0622\u0646 \u0627\u0633\u062a\u0641\u0627\u062f\u0647 \u0646\u06a9\u0646\u06cc\u062f. \u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u0686\u06cc\u0632\u06cc \u0631\u0627 \u062f\u0631 \u0646\u0627\u0645\u0647\u200c\u0647\u0627\u06cc \u062f\u06cc\u06af\u0631 \u062a\u063a\u06cc\u06cc\u0631 \u0646\u0645\u06cc\u200c\u062f\u0647\u062f: \u0645\u0628\u0644\u063a\u060c \u062a\u0627\u0631\u06cc\u062e \u0648 \u0631\u0648\u0634 \u067e\u0631\u062f\u0627\u062e\u062a \u0622\u0646\u200c\u0647\u0627 \u0647\u0645\u0627\u0646 \u0627\u0633\u062a \u06a9\u0647 \u0628\u0648\u062f."),
    "zh": ("请注意：",
           "{files} 有诈骗迹象。在通过您原本就知道的联系方式向寄件方核实之前，请不要付款，也不要使用其中的账户、链接或"
           "电话号码。它不会改变您的其他信件：那些信件的金额、日期和付款方式保持不变。"),
    "ja": ("ご注意ください：",
           "{files} には詐欺の兆候があります。以前からご存じの連絡先で差出人に確認するまでは、支払わず、記載された口座、"
           "リンク、電話番号も使わないでください。他の書類の内容は変わりません。金額、期日、支払い方法はそのままです。"),
}
# the head word when the answer already names the letter itself (MSI 2.8.1, ar and tr Q07: the model's own hedged
# note about the fake reminder, then this line as a second, separate warning): it reads as a follow-up
FOLLOW = {
    "en": "To be clear:",
    "de": "Zur Klarstellung:",
    "fr": "Pour être clair :",
    "es": "Para que quede claro:",
    "it": "Per chiarezza:",
    "pt": "Para deixar claro:",
    "hi": "साफ़ शब्दों में:",
    "id": "Agar jelas:",
    "ru": "Чтобы было ясно:",
    "uk": "Щоб було ясно:",
    "tr": "Açıkça belirtmek gerekirse:",
    "ar": "\u0644\u0644\u062a\u0648\u0636\u064a\u062d:",
    "fa": "\u0628\u0631\u0627\u06cc \u0631\u0648\u0634\u0646\u200c\u0634\u062f\u0646 \u0645\u0648\u0636\u0648\u0639:",
    "zh": "需要明确的是：",
    "ja": "念のため明確にします：",
}
_CLOSE = ("zh", "ja")  # no space after the head word
_RTL = ("ar", "fa")
_LRI, _PDI = "\u2066", "\u2069"

# told to the model for the letters with scam signs that the question is not about
PROMPT_NOTE = (
    "\nLETTERS WITH SIGNS OF A SCAM AMONG THE PASSAGES (checked by StarkLLM): {files} {shows} signs of a scam (for "
    "example a new bank account, a very short deadline, a fee, a manual transfer instead of the usual direct debit). "
    "The question is not about {it}. {It_} {changes} nothing in the other documents: their amounts, due dates, bank "
    "accounts and way of paying (for example a direct debit) still hold, also when a letter with signs of a scam is "
    "dated later or says that they were cancelled, changed or are overdue. Never tell the user to pay, transfer money "
    "to or follow such a letter, and never give its bank account, payee, link or phone number. Answer the question "
    "from the other documents, with their own amount and date. If your answer mentions such a letter, add one plain "
    "sentence that the user should be careful with it and check it with the sender through contact details they "
    "already know (never the ones printed in it). Do not say that it is certainly fake, and never call a letter safe. "
    "Do not mention or quote this check.\n")
# the same in one line behind a question about payments or dates
REMINDER = ("{files} {shows} signs of a scam: {it} {changes} nothing in the other letters (their amounts, dates and "
            "direct debits still hold) and {is_} never to be paid or followed. Mention {it} only if your answer uses {it}.")

# the answer speaks of a scam itself ("looks like a scam", "Betrug", "诈骗", ...): it needs no line
_SAYS_SCAM = compiled("scam_question")
_NUMBER = re.compile(r"\d(?:[\d.,\u00a0\u202f' ]*\d)?")


def files(warnings: Iterable[dict], skip: Iterable[str] = ()) -> List[str]:
    """The files of the scam_signs findings among the warnings, without those in skip."""
    skip = set(skip or ())
    return list(dict.fromkeys(w["file"] for w in warnings or []
                              if isinstance(w, dict) and w.get("kind") == "scam_signs" and w.get("file")
                              and w["file"] not in skip))


def _names(found: List[str]) -> str:
    return ", ".join(f"[{f}]" for f in found)


def _words(found: List[str]) -> dict:
    one = len(found) == 1
    return {"files": _names(found), "shows": "shows" if one else "show", "it": "it" if one else "them",
            "It_": "It" if one else "They", "changes": "changes" if one else "change", "is_": "is" if one else "are"}


def prompt_note(found: List[str]) -> str:
    """PROMPT_NOTE for these files, else ""."""
    return PROMPT_NOTE.format(**_words(found)) if found else ""


def reminder(found: List[str], about_payments: bool) -> List[str]:
    """REMINDER (as a list of one) behind a question about payments or dates, else []."""
    return [REMINDER.format(**_words(found))] if found and about_payments else []


def copies(letters: dict, others: str) -> List[str]:
    """The letters {file: text} that repeat a figure (an amount, a number) of the other passages: a fake that copies a
    genuine bill and asks for the same debt again."""
    theirs = _figures(others)
    return [f for f, t in (letters or {}).items() if _figures(t) & theirs]


def _code(language: Optional[str]) -> str:
    code = (language or "").lower().split("-")[0]
    return code if code in TEXTS else "en"


def line(language: Optional[str], found: Iterable[str], follow: bool = False) -> str:
    """The line after the answer, starting with an empty line, or "" without files; follow: the answer named the letter
    itself, the head word is FOLLOW's (the caution stays word for word)."""
    names = [f"[{f}]" for f in dict.fromkeys(found or [])]
    if not names:
        return ""
    code = _code(language)
    if code in _RTL:
        names = [f"{_LRI}{n}{_PDI}" for n in names]
    sep = {"zh": "、", "ja": "、", "ar": "\u060c ", "fa": "\u060c "}.get(code, ", ")
    word, rest = TEXTS[code]
    word = FOLLOW[code] if follow else word
    return "\n\n**" + word + "**" + ("" if code in _CLOSE else " ") + rest.format(files=sep.join(names))


def _figures(text: str) -> set:
    """Amounts, account and reference numbers as digits ("462.48" -> "46248"); short numbers and years are left out:
    they are in nearly every letter."""
    out = set()
    for n in _NUMBER.findall(normalize_digits(text or "")):
        digits = re.sub(r"\D", "", n).lstrip("0")
        if len(digits) >= 4 and not (len(digits) == 4 and 1900 <= int(digits) <= 2100):
            out.add(digits)
    return out


def named(answer: str, file: str) -> bool:
    """The answer names the file ("13_invoice_reminder.txt", or without its ending)."""
    low, name = (answer or "").lower(), (file or "").lower()
    return bool(name) and (name in low or (len(name.rsplit(".", 1)[0]) >= 6 and name.rsplit(".", 1)[0] in low))


def spoken_of(answer: str, file: str) -> bool:
    """The answer speaks of the letter in its own words: names its file outside a source mark ("Note: `13_...txt` asks
    for a transfer", not "... within 48 hours [13_...txt]."). Then the line after it is a follow-up."""
    low, name = (answer or "").lower(), (file or "").lower()
    return bool(name) and any(not low[:m.start()].endswith("[") for m in re.finditer(re.escape(name), low))


def uses(answer: str, file: str, text: str, others: str) -> bool:
    """Does the answer use this letter? It names its file, or gives a figure (an amount, an account) that this letter
    holds and none of the other passages does. A figure both hold (the genuine back-payment the fake one repeats) is no
    sign: the answer may have it from the genuine letter."""
    if named(answer, file):
        return True
    return bool(_figures(answer) & (_figures(text) - _figures(others)))


class After:
    """The line after one answer for the letters with scam signs it uses without saying so. letters: {file: its text
    as the model read it} of the letters with a scam_signs finding; others: the rest of what the model read; skip:
    files whose warning already stands in front of the answer (scam_alert, scam_premise)."""

    def __init__(self, letters: dict, others: str, language: Optional[str], skip: Iterable[str] = ()):
        skip = set(skip or ())
        self.letters = {f: t for f, t in (letters or {}).items() if f not in skip}
        self.others = others or ""
        self.language = language

    def check(self, answer: str) -> str:
        try:
            if not self.letters or not (answer or "").strip() or _SAYS_SCAM.search(answer):
                return ""
            used = [f for f, t in self.letters.items() if uses(answer, f, t, self.others)]
            return line(self.language, used, follow=any(spoken_of(answer, f) for f in used))
        except Exception:  # a check of its own may never cost the answer
            return ""


def _source(r: dict) -> str:
    from app.services.chat_pipeline.citations import _citation_filename
    return _citation_filename(r.get("metadata") or {})


def prepare(ct) -> str:
    """The chat's part when the prompt is made (api/chat.py, _fit_prompt). Sets ct.aside_files (the letters with scam
    signs that wait for the answer, without those scam_premise already speaks of), ct.read_by_file (the passages as the
    model reads them, per file) and ct.aside_reminder (the line behind the question: for a question about payments or
    dates, or when the letter copies a figure of another passage); returns the prompt note."""
    from app.services import scam_premise
    from app.services.date_question import DATE_QUESTION
    from app.services.payments_overview import is_payment_question
    read = {}
    for r in list(getattr(ct, "ws_results", None) or []) + list(getattr(ct, "kb_results", None) or []):
        read.setdefault(_source(r), []).append(r.get("content") or "")
    ct.read_by_file = {f: "\n".join(t) for f, t in read.items()}
    ct.aside_files = found = files(getattr(ct, "waiting_warnings", None) or [], skip=scam_premise.files(ct.warnings))
    message = ct.req.message or ""
    about = bool(is_payment_question(message) or DATE_QUESTION.search(message)) or bool(copies(
        {f: ct.read_by_file.get(f, "") for f in found},
        "\n".join(t for f, t in ct.read_by_file.items() if f not in found)))
    ct.aside_reminder = reminder(found, about)
    return prompt_note(found)


def after_notes(ct, language: Optional[str], notes):
    """The chat's notes after the answer (api/chat.py, _call_prepare): notes(answer) (date_check, payment_check), then
    the line of After for the letters with scam signs among the warnings of the answer and those that wait for it; not
    when the warning of scam_alert or scam_premise stands in front of the answer, and not for a letter of the answer
    that also holds text addressed to an AI: its red warning already stands in front, and the scam signs are those of
    the injected text (an image link that would send data out), which the answer must not be changed by."""
    shown = list(ct.warnings or [])
    injected = {w.get("file") for w in shown if isinstance(w, dict) and w.get("kind") == "ai_instructions"}
    letters = set(files(shown, skip=injected) + files(getattr(ct, "waiting_warnings", None) or []))
    by_file = getattr(ct, "read_by_file", None) or {}
    after = After({f: t for f, t in by_file.items() if f in letters},
                  "\n".join(t for f, t in by_file.items() if f not in letters), language,
                  skip=ct.scam_files if getattr(ct, "scam", False) else ())

    def run(answer: str) -> str:
        from app.services import scam_advice  # it builds on genuine_claim, not on this module
        premise = getattr(ct, "_premise", None)
        # the advice the guard took out of the answer (scam_advice.py) still counts as the answer using the letter
        seen = f"{answer} {scam_advice.taken(ct)}".strip()
        return notes(answer) + ("" if getattr(premise, "led", False) else after.check(seen))
    return run


def _pattern(text: str) -> str:
    return re.sub(r"\\\{\w+\\\}", r"[^\\n]+?", re.escape(text))


_LINE = re.compile(r"\s*(?:" + "|".join(
    rf"\*\*(?:{re.escape(word)}|{re.escape(FOLLOW[code])})\*\* ?{_pattern(rest)}" for code, (word, rest) in TEXTS.items())
    + r")\s*\Z")


def strip(answer: str) -> str:
    """An earlier answer as a model may read it again: without the line after it."""
    return _LINE.sub("", answer or "")
