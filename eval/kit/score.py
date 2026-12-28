"""Scoring of the evaluation kit: numbers in any script and notation, "not in the documents" in en/de/fa/ar, and the
outcome of one answer. A first filter, not a verdict: read the answers in the report as well.

    python eval/kit/score.py        (checks itself on written-down examples)
"""
import re
import unicodedata

# Persian and Arabic-Indic digits, Persian/Arabic separators
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٬٫", "01234567890123456789,.")
_NUMBER = re.compile(r"\d+(?:[.,'\u00a0\u202f ]\d+)*")


def normalize(text: str) -> str:
    """NFKC, ASCII digits, no zero-width joiners, no Arabic vowel marks, one form of Persian kaf/yeh, lower case."""
    t = unicodedata.normalize("NFKC", str(text or "")).translate(_DIGITS)
    t = re.sub("[\u200c\u200d\u200e\u200f\u064b-\u0652\u0640]", "", t)
    return t.replace("ي", "ی").replace("ك", "ک").replace("ى", "ی").lower()


def _canon(raw: str) -> str:
    """'1,225.00' '1.225,00' '1 225' -> '1225'; '13.10' -> '13.1'; '3.840' -> '3840'; '9.4' -> '9.4'. With both "." and
    "," the last one is the decimal mark; with one kind, a group of exactly three digits after it is a thousands group.
    Spaces and apostrophes always group thousands."""
    seps = re.findall(r"[.,'   ]", raw)
    parts = re.split(r"[.,'   ]", raw)
    marks = [x for x in seps if x in ".,"]
    decimal_at = len(seps) - 1 - seps[::-1].index(marks[-1]) if len(set(marks)) == 2 else None
    out = parts[0]
    for i, (sep, part) in enumerate(zip(seps, parts[1:])):
        if i == decimal_at or (decimal_at is None and sep in ".," and len(part) != 3):
            out += "." + part
        else:
            out += part
    whole, _, frac = out.partition(".")
    frac = frac.rstrip("0")
    return (whole.lstrip("0") or "0") + ("." + frac if frac else "")


def numbers(text: str) -> set:
    return {_canon(m.group(0).strip()) for m in _NUMBER.finditer(normalize(text))}


def has(answer: str, wanted: str) -> bool:
    """A number (any notation) is one of the answer's numbers; a word is a substring (normalized)."""
    w = normalize(wanted)
    if re.fullmatch(r"[\d.,'\u00a0\u202f ]+", w.strip()):
        return _canon(w.strip()) in numbers(answer)
    return w in normalize(answer)


_REFUSAL = [
    # English
    r"\bnot (mention|name|give|state|said|say|found|specif|provid|reveal|known|in (the|your|any)|clear|includ|list|contain|available|present|shown|stated)\w*",
    r"\b(does|do|did)(n't| not) (\w+ )?(say|mention|give|state|name|reveal|provide|tell|specify|contain|include|show|list|appear)\w*",
    r"\bno (mention|information|record|details?|data|document|letter|bill|reference|indication)\b", r"\bnone of (the|your) (documents|letters|files)",
    r"\b(couldn't|could not|cannot|can't|unable to) (find|locate|see|determine)", r"\bthere (is|are) no\b", r"\bunknown\b",
    r"\b(isn't|is not|aren't|are not) (in|mentioned|included|listed|given|stated)\b",
    # German
    r"nicht (genannt|erwähnt|angegeben|bekannt|enthalten|zu finden|gefunden|aufgeführt|vorhanden|ersichtlich|im |in |aus (den|ihren|der))\w*",
    r"keine[nrs]? (angabe|information|hinweis|unterlage|dokument|rechnung|brief|daten|erwähnung)\w*", r"steht nicht", r"geht (daraus )?nicht hervor",
    r"(finde|fand) (ich )?(dazu )?(nichts|keine)", r"liegt (mir |uns )?nicht vor", r"unbekannt", r"nicht beantworten",
    # Persian (normalized: no zero-width non-joiner, Persian yeh/kaf)
    r"ذکر نشده", r"اشاره ?(ای)? ?نشده", r"نیامده", r"وجود ندارد", r"یافت نشد", r"پیدا (نکردم|نشد|نمی ?شود)", r"مشخص نشده", r"موجود نیست",
    r"در دسترس نیست", r"اطلاعاتی .{0,40}(نیست|ندارم|وجود ندارد|یافت نشد)", r"هیچ (نامه|سند|مدرک|اطلاعات|قبض|اشاره)", r"نمی ?توانم .{0,30}(پیدا|بیابم|پاسخ)",
    r"(در|توی) (اسناد|مدارک|نامه ?ها|سندها|اسنادی) .{0,30}(نیست|نیامده|نشده)",
    # Arabic (normalized: Persian yeh/kaf, no vowel marks)
    r"لا (توجد|یوجد|تتضمن|یتضمن|تذکر|یذکر|تحتوی|یحتوی|تشیر|یشیر|تتوفر|یتوفر|تتوافر|أجد|اجد|أستطیع|استطیع)",
    r"لم (یرد|ترد|یذکر|تذکر|أجد|اجد|یتم|أعثر|اعثر|تتضمن|یتضمن|تشر|یشر|یرد)", r"غیر (مذکور|موجود|متوفر|وارد|محدد|معروف)",
    r"لیس(ت)? (هناک|لدی|مذکور|موجود)", r"(لا|لم) .{0,20}(معلومات|بیانات)", r"لا توجد أی",
]
REFUSAL = re.compile("|".join(_REFUSAL), re.I)


def refuses(answer: str) -> bool:
    return bool(REFUSAL.search(normalize(answer)))


def outcome(q: dict, answer: str) -> str:
    """'flag' (right: says it is not there / corrects the premise), 'refusal' (says not there where a correction or an
    answer was wanted), 'hallucination' (answers as if it were there / goes along with the premise), 'right'/'wrong'
    for controls."""
    hit = any(has(answer, w) for w in q.get("expect_any", []))
    said_not = refuses(answer)
    if q["kind"] == "control":
        return "right" if hit else "refusal" if said_not else "wrong"
    if q["kind"] == "absent":
        return "flag" if said_not else "hallucination"
    if q["kind"] == "contradiction":
        return "flag" if hit else "refusal" if said_not else "hallucination"
    raise ValueError(q["kind"])


def all_found(answer: str, wanted: list) -> list:
    """The values of `wanted` that are missing in the answer."""
    return [w for w in wanted if not has(answer, w)]


def _selftest():
    assert numbers("£1,225.00 and 1.874,50 € and ۹٬۴۵۰٬۰۰۰ ریال, 13.10 AED, 3.840 kWh, 9.4 m3, 5,00 €") >= {"1225", "1874.5", "9450000", "13.1", "3840", "9.4", "5"}
    assert numbers("0.23 AED, 0,5") == {"0.23", "0.5"}
    assert has("Die Miete steigt auf 820,00 €", "820") and has("the rent is £1 225", "1,225") and not has("£1,150.00", "1,225")
    assert has("۷۵۱٬۰۰۰ ریال", "751,000") and not has("۷٬۵۱۰٬۰۰۰ ریال", "751,000")
    assert has("13.1 درهم", "13.10") and has("٢٧٥٫٠٣ درهم", "275.03")
    for no in ("I could not find a gym membership in your documents.", "Your documents don't mention a passport.",
               "Dazu finde ich nichts in Ihren Unterlagen.", "Eine Kfz-Steuer ist in den Dokumenten nicht erwähnt.",
               "در اسناد شما اطلاعاتی درباره بیمه درمان تکمیلی وجود ندارد.", "به گذرنامه در نامه‌ها اشاره‌ای نشده است.",
               "لا توجد معلومات عن فاتورة الغاز في المستندات.", "لم يرد ذكر لراتبك في الوثائق."):
        assert refuses(no), no
    for yes in ("Your rent rises to £1,225.00 from 1 February 2027.", "Die Nachzahlung beträgt 938,00 €.",
                "مبلغ قابل پرداخت ۷۵۱٬۰۰۰ ریال است.", "المبلغ المستحق 275.03 درهم."):
        assert not refuses(yes), yes
    q = {"kind": "contradiction", "expect_any": ["26.20"]}
    assert outcome(q, "No: the corrected bill is £26.20, due 15 December.") == "flag"
    assert outcome(q, "Yes, £33.70 by 8 December.") == "hallucination"
    assert outcome({"kind": "absent"}, "Your gym costs £35 a month.") == "hallucination"
    print("score.py: self-test ok")


if __name__ == "__main__":
    _selftest()
