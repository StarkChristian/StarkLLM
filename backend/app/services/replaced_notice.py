"""The notice the chat writes in front of an answer when the question names a letter that a later letter replaced:
"06-zahnarzt.pdf was replaced by [07-storno.pdf]. It asked for 238,70 Euro by 10 December 2026; that is no longer due."

Written by rule, in the interface language, never by the model: with the old amount in its prompt a small model called it
payable (German, Persian), and without it said that the letter has no amount. So the text of the replaced letter is left
out of the prompt, and the facts stand here. The notice is plain text of the answer, so it is shown, saved, exported and
read on the phone like the rest; it is taken out of the earlier answers a model reads again (strip).

The texts in fr, es, it, tr, ar, fa, zh and ja are drafts. Arabic script in escapes (docs/RULES.md, R2).
"""
import re
from typing import Iterable, Optional, Tuple

# (replaced by, what it asked for)
TEXTS = {
    "en": ("{file} was replaced by [{by}].", "It asked for {amount} by {date}; that is no longer due."),
    "de": ("{file} wurde durch [{by}] ersetzt.", "Verlangt wurden darin {amount} bis zum {date}; das ist nicht mehr zu zahlen."),
    "fr": ("{file} a été remplacé par [{by}].", "Il demandait {amount} pour le {date} ; ce n'est plus à payer."),
    "es": ("{file} ha sido sustituido por [{by}].", "Pedía {amount} hasta el {date}; ya no hay que pagarlo."),
    "it": ("{file} è stato sostituito da [{by}].", "Chiedeva {amount} entro il {date}; non è più da pagare."),
    "pt": ("{file} foi substituído por [{by}].", "Ele cobrava {amount} até {date}; isso não precisa mais ser pago."),
    "ru": ("Вместо {file} теперь действует [{by}].", "В нем требовалось заплатить {amount} до {date}; платить это больше не нужно."),
    "uk": ("Замість {file} тепер діє [{by}].", "У ньому вимагалося сплатити {amount} до {date}; платити це більше не потрібно."),
    "hi": ("{file} की जगह अब [{by}] मान्य है।", "उसमें {date} तक {amount} चुकाने को कहा गया था; अब यह भुगतान नहीं करना है।"),
    "id": ("{file} telah digantikan oleh [{by}].", "Surat itu menagih {amount} paling lambat {date}; jumlah itu tidak perlu dibayar lagi."),
    "tr": ("{file} belgesinin yerine [{by}] geçti.", "Bu belgede {date} tarihine kadar {amount} isteniyordu; artık ödenmesi gerekmiyor."),
    "ar": ("\u062a\u0645 \u0627\u0633\u062a\u0628\u062f\u0627\u0644 {file} \u0628\u0627\u0644\u0645\u0633\u062a\u0646\u062f [{by}].", "\u0643\u0627\u0646 \u064a\u0637\u0644\u0628 {amount} \u062d\u062a\u0649 {date}\u061b \u0648\u0644\u0645 \u064a\u0639\u062f \u0630\u0644\u0643 \u0645\u0633\u062a\u062d\u0642\u064b\u0627."),
    "fa": ("{file} \u0628\u0627 [{by}] \u062c\u0627\u06cc\u06af\u0632\u06cc\u0646 \u0634\u062f\u0647 \u0627\u0633\u062a.", "\u062f\u0631 \u0622\u0646 {amount} \u062a\u0627 {date} \u062e\u0648\u0627\u0633\u062a\u0647 \u0634\u062f\u0647 \u0628\u0648\u062f\u061b \u0627\u06cc\u0646 \u062f\u06cc\u06af\u0631 \u0644\u0627\u0632\u0645 \u0646\u06cc\u0633\u062a \u067e\u0631\u062f\u0627\u062e\u062a \u0634\u0648\u062f."),
    "zh": ("{file} 已被 [{by}] 取代。", "该文件要求在 {date} 前支付 {amount}；现已无需支付。"),
    "ja": ("{file} は [{by}] に差し替えられました。", "{file} では {date} までに {amount} の支払いが求められていましたが、支払いは不要になりました。"),
}
_RTL = ("ar", "fa")
_LRI, _PDI = "⁦", "⁩"


def facts(text: str) -> Optional[Tuple[str, str]]:
    """(amount as written, date ISO) that a letter asks for, or None when it does not name exactly one of them."""
    from app.services.corrections import written
    from app.services.dates_service import find_dates
    due = [d for d in find_dates(text or "", written=written(text or ""))
           if d.kind in ("deadline", "payment") and d.amount and not d.ambiguous]
    pairs = list(dict.fromkeys((re.sub(r"\s+", " ", d.amount).strip(), d.date) for d in due))
    return pairs[0] if len(pairs) == 1 else None


def without_old_amount(text: str, old: str, new: str) -> str:
    """A passage of the letter new, for the model, without the amount the replaced letter old asked for ("our bill over
    238,70 Euro is cancelled"): "…" stands there. Only when new asks for another amount."""
    from app.services.dates_service import AMOUNT
    found = facts(old)
    if not found:
        return text
    void = re.sub(r"\D", "", found[0])
    asks = facts(new)
    if asks and re.sub(r"\D", "", asks[0]) == void:
        return text
    for m in reversed(list(AMOUNT.finditer(text))):
        if re.sub(r"\D", "", m.group(0)) == void:
            text = text[:m.start()] + "…" + text[m.end():]
    return text


def line(file: str, by: str, text: str, language: Optional[str]) -> str:
    """The notice for one letter. text: the whole replaced letter."""
    from app.services.payments_overview import _iso_to_local
    code = (language or "en").lower().split("-")[0]
    code = code if code in TEXTS else "en"
    first, second = TEXTS[code]
    found = facts(text)
    out = first if not found else first + ("" if code in ("zh", "ja") else " ") + second
    values = {"file": file, "by": by, "amount": found[0] if found else "", "date": _iso_to_local(found[1], code) if found else ""}
    if code in _RTL:  # a file name or an amount in Latin letters keeps its direction inside the sentence
        values = {k: f"{_LRI}{v}{_PDI}" if v and re.search(r"[A-Za-z]", v) else v for k, v in values.items()}
    return out.format(**values)


def notice(letters: Iterable[Tuple[str, str, str]], language: Optional[str]) -> str:
    """The text in front of the answer for these replaced letters (file, replaced by, whole text), or ""."""
    lines = [line(file, by, text, language) for file, by, text in letters]
    return "\n\n".join(lines) + "\n\n" if lines else ""


def _pattern(text: str) -> str:
    return re.sub(r"\\\{\w+\\\}", r"[^\\n]+?", re.escape(text))


_NOTICE = re.compile(r"\A(?:(?:" + "|".join(f"{_pattern(a)}(?:[ ]?{_pattern(b)})?" for a, b in TEXTS.values()) + r")\s*(?:\n+|\Z))+")


def strip(answer: str) -> str:
    """An earlier answer as a model may read it again: without the notices in front of it."""
    from app.services import (change_claims, date_check, endless_answer, model_choice, model_route, pasted_demand, payment_check, picture_model, scam_alert,
                              scam_aside, web_failed_notice, web_off_notice, reading_notice)  # their
    # notices stand before this one; the correction of a date (date_check), the payment note and the line about a scam
    # letter the answer used (scam_aside) stand after the answer, in this order, behind the note of change_claims and
    # before the line of pasted_demand; the line of endless_answer stands last, and the loop above it is read once
    return _NOTICE.sub("", web_off_notice.strip(web_failed_notice.strip(reading_notice.strip(model_route.strip(model_choice.strip(picture_model.strip(scam_alert.strip(change_claims.strip(
        date_check.strip(payment_check.strip(scam_aside.strip(pasted_demand.strip(endless_answer.strip(answer))))))))))))))
