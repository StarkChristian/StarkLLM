"""Files a question names ("What is the letter 10-jobcenter about?", "Was steht in 06-zahnarzt.pdf?").

The search already put a named file first, but the check for "no good source" (source_quality.py) did not know the
name: an English question shares no word with a German letter, so the passages of the file it named were left out and
the answer was "not found". Names in other scripts than Latin were not recognised at all.

A name counts when its words and numbers stand in the question one after the other, whatever is between them ("06
Zahnarzt", "06_zahnarzt", "06-zahnarzt.pdf"), and not inside another word. A name that is one everyday word
("letter.pdf", "Rechnung.pdf") or only a number counts only when it is written with its ending: every second question
has the word. When one name is part of another one that stands at the same place, the longer one is meant.
"""
import os
import re
import unicodedata
from typing import Iterable, Set

from app.services.language_detect import language_of

# everyday words for documents, folded like _fold below; one such word alone is no file name. Arabic script in escapes
# (docs/RULES.md, R2): letter, bill, invoice, contract, document, file, scan, photo, receipt, insurance.
COMMON_WORDS = set((
    "letter letters mail post document documents doc docs file files scan scans scanned photo photos image images img "
    "picture pictures screenshot pdf text note notes notice invoice invoices bill bills receipt receipts statement "
    "contract report form copy page untitled "
    "brief briefe schreiben dokument dokumente datei dateien unterlagen foto bild bilder notiz notizen rechnung "
    "rechnungen quittung beleg belege vertrag bescheid mahnung kuendigung bericht formular kopie seite anlage anhang "
    "angebot abrechnung versicherung miete steuer "
    "lettre courrier fichier facture factures recu contrat rapport formulaire copie "
    "carta documento documentos archivo factura recibo contrato informe formulario copia imagen nota "
    "lettera fattura fatture bolletta ricevuta contratto documenti immagine modulo "
    "mektup belge dosya fatura makbuz sozlesme rapor resim "
    "\u0646\u0627\u0645\u0647 \u0642\u0628\u0636 \u0641\u0627\u06a9\u062a\u0648\u0631 \u0635\u0648\u0631\u062a\u062d\u0633\u0627\u0628 "
    "\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0633\u0646\u062f \u0641\u0627\u06cc\u0644 \u0627\u0633\u06a9\u0646 \u0639\u06a9\u0633 "
    "\u0631\u0633\u06cc\u062f \u0628\u06cc\u0645\u0647 "
    "\u0631\u0633\u0627\u0644\u0629 \u062e\u0637\u0627\u0628 \u0641\u0627\u062a\u0648\u0631\u0629 \u0639\u0642\u062f "
    "\u0648\u062b\u06cc\u0642\u0629 \u0645\u0633\u062a\u0646\u062f \u0645\u0644\u0641 \u0635\u0648\u0631\u0629 "
    "信 信件 账单 发票 合同 文件 文档 扫描 照片 图片 請求書 書類 手紙 契約 契約書 写真 領収書").split())
_PART = re.compile(r"\d+|[^\W\d_]+")
_NOT_INSIDE = r"[^\W_]"


def _fold(text: str) -> str:
    """Lower case, one form per letter and digit; umlauts as written without them (Kündigung = Kuendigung)."""
    text = unicodedata.normalize("NFKC", text or "").lower()
    # kaf and yeh as different keyboards type them; the zero-width non-joiner parts words, marks are no letters
    text = text.translate({0x0643: "\u06a9", 0x064a: "\u06cc", 0x0649: "\u06cc", 0x200c: " ", 0x200d: None, 0x0640: None})
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(a, b)
    text = "".join(str(unicodedata.digit(c)) if c.isdigit() and unicodedata.digit(c, None) is not None else c for c in text)
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))


# little words a question puts between the words of a name ("facture d'électricité" for facture-electricite.pdf,
# "contrato de alquiler" for contrato-alquiler.pdf); in a name they may be left out in the question
_FILLER = r"(?:de|del|della|delle|dello|des|du|di|da|of|the|for|von|vom|der|la|le|el|il|lo|d|l)"
_ARABIC_LETTER = re.compile("[\u0600-\u06ff]")
# Arabic joins "and", "so", "with", "like", "for" to the next word ("bi-fatura"): one or two of them before a name
_ARABIC_BEFORE = "(?:(?<![^\\W_])|(?<=(?<![^\\W_])[\u0648\u0641\u0628\u0643\u0644])|(?<=(?<![^\\W_])[\u0648\u0641][\u0628\u0643\u0644]))"
# Persian adds the plural or the ezafe to the last word, with or without a zero-width non-joiner ("qabz-e", "qabz-ha")
_PERSIAN_AFTER = "(?:[ \u200c]?(?:\u0647\u0627\u06cc|\u0647\u0627|\u06cc))?"
# Turkish adds its endings to the name ("iptal mektubunda", "faturası", "Fatura'yı"); folded: ü is ue, ö is oe
_V = r"(?:ue|oe|[aeıiuo])"
_TURKISH_AFTER = (rf"(?:['’]?(?:s{_V}|n{_V}n|{_V}n|n?[dt][ae]n?|[dt][ae]ki|ki|y?[ae]|y?{_V}|n[ae]|n{_V}|l[ae]r|m{_V}z)"
                  r"{1,3})?")
_TURKISH = re.compile(r"[ğışİıĞŞ]")


_GAP = rf"[\W_]*(?:{_FILLER}[\W_]+)*?"


def _join(words) -> str:
    """The words of a name one after the other, little words between them allowed, and a little word of the name
    itself (not its first or last) optional."""
    out = re.escape(words[0])
    for i, word in enumerate(words[1:], 1):
        if re.fullmatch(_FILLER, word) and i < len(words) - 1:
            out += rf"(?:{_GAP}{re.escape(word)})?"
        else:
            out += _GAP + re.escape(word)
    return out


def _pattern(filename: str, turkish: bool = False):
    stem, ext = os.path.splitext(_fold(os.path.basename(filename or "")))
    parts = _PART.findall(stem)
    if not parts:
        return None
    alone = len(parts) == 1 and (parts[0] in COMMON_WORDS or parts[0].isdigit() or len(parts[0]) < 3)
    if alone and not ext:
        return None
    body = _join(parts)
    # "06-qabz.pdf" asked for as "qabz 06": a number in front may also stand behind the words
    if len(parts) >= 2 and parts[0].isdigit() and not any(p.isdigit() for p in parts[1:]):
        body = f"(?:{body}|{_join(parts[1:] + parts[:1])})"
    # Chinese and Japanese have no spaces between words: a name there may touch the words around it
    cjk = any("\u3040" <= c <= "\u9fff" for c in stem)
    before, after = ("", "") if cjk else (f"(?<!{_NOT_INSIDE})", f"(?!{_NOT_INSIDE})")
    if _ARABIC_LETTER.search(stem[:1] + stem[-1:]):
        before = _ARABIC_BEFORE if _ARABIC_LETTER.match(stem) else before
        after = (_PERSIAN_AFTER + after) if _ARABIC_LETTER.search(stem[-1:]) else after
    elif turkish and not alone and not cjk:
        after = _TURKISH_AFTER + after
    return re.compile(before + body + (re.escape(ext) if alone else "") + after)


def named(question: str, filenames: Iterable[str]) -> Set[str]:
    """The file names (as given) that the question names."""
    text = _fold(question)
    if not text.strip():
        return set()
    turkish = bool(_TURKISH.search(question or "")) or language_of(question or "") == "Turkish"
    hits = []
    for name in {n for n in filenames if n}:
        pattern = _pattern(name, turkish)
        for m in pattern.finditer(text) if pattern else ():
            hits.append((m.start(), m.end(), name))
    return {name for start, end, name in hits
            if not any(s <= start and end <= e and e - s > end - start for s, e, _ in hits)}
