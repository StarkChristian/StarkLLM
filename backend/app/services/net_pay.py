"""The net pay of the payslips among the passages, and the difference between two, worked out by the program (#571).

MSI rounds of 2.8.1 (everyday kit, Q05 "How much more net pay did I get in November than in October, and why?"): the
model worked the difference out itself and got it wrong (Turkish: 4,467.40 TL for 36,942.28 - 35,297.71 = 1,644.57 TL),
or gave both figures and no difference. Taking one amount from another is the program's job, as counting days is
(date_facts.py) and comparing amounts is (amount_facts.py). So for a question about net pay the NET PAY FACTS block names the
net pay of every payslip of the passages, by the label its payslip gives it, and for two of them the difference.

The labels are those of the ten languages ("NET PAY", "NETTOVERDIENST / AUSZAHLUNGSBETRAG", "NET PAYÉ EN EUROS",
"LÍQUIDO TOTAL A PERCIBIR", "NETTO IN BUSTA", "NET ÖDENEN", the Arabic and Persian net pay, "实发工资", "差引支給額"),
read also from a scan: letters and digits a reader of a scan mixes up (O and 0, l, I and 1) are the same here, and an
accent may be missing. The first label of a language's list that a payslip holds is taken: "NET PAYÉ EN EUROS" (paid)
before "NET À PAYER AVANT IMPÔT" (before the tax). Arabic script in escapes (docs/RULES.md, R2).

The net lines are read from the whole text of the workspace's documents, not only from the passages of the answer
(#634, MSI 15 Dec 2026, de/es/it/tr Q05: the passages held no net line of the October scan, so the block had nothing to
read and the model said the net pay was not in the documents). Only the pieces that hold a net pay label are taken.
"""
import logging
import re
import unicodedata
from typing import List, NamedTuple, Optional

logger = logging.getLogger(__name__)

from app.services import digit_notes
from app.services.locale_rules import normalize_digits

# the labels of the net pay, the paid one first
LABELS = [
    "net pay", "net paid", "take-home pay",
    "nettoverdienst", "auszahlungsbetrag", "nettobetrag", "nettolohn", "nettogehalt",
    "net payé en euros", "net payé", "net à payer",
    "líquido total a percibir", "líquido a percibir", "líquido total",
    "netto in busta", "netto a pagare", "netto del mese",
    "net ödenen", "net ödeme", "net ücret", "net maaş",
    "\u0635\u0627\u0641\u064a \u0627\u0644\u0645\u0631\u062a\u0628", "\u0635\u0627\u0641\u064a \u0627\u0644\u0631\u0627\u062a\u0628", "\u0635\u0627\u0641\u064a \u0627\u0644\u0623\u062c\u0631",
    "\u062e\u0627\u0644\u0635 \u067e\u0631\u062f\u0627\u062e", "\u062e\u0627\u0644\u0635 \u062f\u0631\u06cc\u0627\u0641\u062a\u06cc", "\u062e\u0627\u0644\u0635 \u062d\u0642\u0648\u0642",
    "实发工资", "实发金额", "实发合计", "實發工資",
    "差引支給額", "差引支給", "手取り額", "手取り",
]
# a question about net pay: the words of the ten languages
ASKED = re.compile(
    r"\bnet\b|\bnetto|\bnettolohn|\bnettogehalt|\bneto\b|l[ií]quido|take.home|\bnet\s+maa[sş]|"
    "\u0635\u0627\u0641\u064a|\u062e\u0627\u0644\u0635|实发|實發|到手|手取り|差引支給", re.IGNORECASE)
_NUMBER = re.compile(r"\d{1,3}(?:[.,\u066c\u060c\u00a0\u202f ]\d{3})+(?:[.,\u066b]\d{1,2})?|\d+(?:[.,\u066b]\d{1,2})?")
_HEADER = re.compile(r"^\[(?:Personal KB Document|Document): ([^\]\n]+?)(?: \((?:Chunk|Page)[^)\]]*\))?\]\s*$", re.M)


def _fold_char(c: str) -> str:
    base = "".join(x for x in unicodedata.normalize("NFKD", c) if not unicodedata.combining(x))[:1] or c
    return _SAME.get(base.lower(), base.lower()[:1] or base)


_SAME = {"0": "o", "1": "i", "l": "i", "\u0131": "i", "\u0649": "\u064a", "\u0629": "\u0647", "\u0623": "\u0627",
         "\u0625": "\u0627"}


def fold(text: str) -> str:
    """One letter for one: lower case, without accents, the letters a scan mixes up as one ("NETT0VERDIENST" and
    "Nettoverdienst" alike, "LlQUlD0" and "líquido" alike; Arabic \u0649 as \u064a, \u0629 as \u0647); the places of
    the text stay."""
    return "".join(_fold_char(c) for c in text or "")


_FOLDED = [fold(label) for label in LABELS]


_SIGNS = "\u00a3$\u20ac\u00a5\u20ba"  # a currency sign in front of the amount: kept with it


class NetPay(NamedTuple):
    file: str
    label: str  # as the payslip writes it
    written: str  # the amount as the payslip writes it
    shown: str  # the amount with its currency ("\u00a32,131.82", "2.471,05 EUR")
    cents: int
    rank: int  # the place of the label in LABELS


def _cents(written: str) -> Optional[int]:
    t = normalize_digits(written).replace("\u066c", ",").replace("\u066b", ".").replace("\u060c", ",")
    t = re.sub(r"[ \u00a0\u202f]", "", t)
    m = re.fullmatch(r"(\d{1,3}(?:[.,]\d{3})*|\d+)(?:([.,])(\d{1,2}))?", t)
    if not m:
        return None
    whole = int(re.sub(r"[.,]", "", m.group(1)))
    return whole * 100 + int((m.group(3) or "0").ljust(2, "0"))


def _in_line(line: str):
    """(label rank, the label as written, the amount as written) for a line that names a net pay, else None."""
    folded = fold(line)
    for rank, label in enumerate(_FOLDED):
        at = folded.find(label)
        if at < 0:
            continue
        rest = normalize_digits(line[at + len(label):])
        numbers = [m for m in _NUMBER.finditer(rest) if _cents(m.group(0))]
        if not numbers:
            continue
        start = at + len(label) + numbers[-1].start()
        written = line[start:at + len(label) + numbers[-1].end()]
        words = re.sub(r"[\s\u3000]+", " ", line[at:start]).strip(" :.-\uff1a" + _SIGNS)
        tail = re.sub(r"\s+", " ", line[start - (1 if start and line[start - 1] in _SIGNS else 0):]).strip()
        return rank, words, written.strip(), tail
    return None


def found(passages: str) -> List[NetPay]:
    """The net pay of every file of the passages that names one, in the order of the passages."""
    best = {}
    order = []
    marks = list(_HEADER.finditer(passages or ""))
    for i, m in enumerate(marks):
        file = m.group(1).strip()
        body = passages[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(passages)]
        for line in body.splitlines():
            hit = _in_line(line)
            if not hit:
                continue
            rank, label, written, shown = hit
            cents = _cents(written)
            if file not in best:
                order.append(file)
            if file not in best or rank < best[file].rank:
                best[file] = NetPay(file, label, written, shown, cents, rank)
    return [best[f] for f in order]


def _written_like(cents: int, sample: str) -> str:
    """cents written with the marks of sample: "106,43" beside "2.471,05", "96.48" beside "2,131.82"."""
    persian = bool(re.search("[\u06f0-\u06f9]", sample))
    arabic = bool(re.search("[\u0660-\u0669]", sample))
    digit = "[0-9\u06f0-\u06f9\u0660-\u0669]"
    m = re.search(f"([.,\u066b]){digit}{{1,2}}$", sample)
    decimal = m.group(1) if m else ""
    group = next((c for c in re.findall(f"{digit}([.,\u066c\u060c\u00a0\u202f ]){digit}{{3}}", sample) if c != decimal), "")
    whole, part = divmod(abs(cents), 100)
    digits = f"{whole:,}".replace(",", group or "")
    out = digits + (f"{decimal}{part:02d}" if decimal else ("" if not part else f".{part:02d}"))
    if persian:
        out = out.translate(str.maketrans("0123456789", "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9"))
    elif arabic:
        out = out.translate(str.maketrans("0123456789", "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"))
    return out


RULE = ("- NET PAY FACTS: the net pay of each payslip and the difference between two are worked out by StarkLLM in the list\n"
        "  below; never take one amount from another yourself. Give the difference as it stands there, with both\n"
        "  amounts and their files, and never name this list.\n")


MAX_PIECES = 5000  # a workspace larger than this is not read through for one question


def whole_documents(question: str, workspace) -> str:
    """The pieces of the workspace's documents that name a net pay, as passages ("[Document: name]" and the text), for
    a question about net pay; else "". workspace: (rag service, workspace id, user id) or None."""
    if not workspace or not ASKED.search(question or ""):
        return ""
    rag, workspace_id, user_id = workspace
    if workspace_id is None:
        return ""
    try:
        collection = rag.get_or_create_collection(workspace_id, user_id)
        if not 0 < collection.count() <= MAX_PIECES:
            return ""
        got = collection.get(include=["documents", "metadatas"])
    except Exception as e:  # the passages of the answer only, as before
        logger.warning(f"net pay: documents not read ({type(e).__name__}: {e})")
        return ""
    from app.services.retrieval_plan import order_key
    pieces = [{"id": i, "content": t or "", "metadata": m or {}}
              for i, t, m in zip(got.get("ids") or [], got.get("documents") or [], got.get("metadatas") or [])]
    out = []
    for piece in sorted(pieces, key=order_key):
        folded = fold(piece["content"])
        if any(label in folded for label in _FOLDED):
            meta = piece["metadata"]
            name = meta.get("file_name") or re.sub(r"^[0-9a-f]{8}_", "", str(meta.get("source") or "").replace("\\", "/").rsplit("/", 1)[-1])
            out.append(f"[Document: {name}]\n{piece['content']}")
    return "\n\n".join(out)


def section(question: str, passages: str) -> str:
    """RULE and the NET PAY FACTS block for a question about net pay with payslips among the passages, else ""."""
    if not ASKED.search(question or ""):
        return ""
    # the Latin form behind Persian and Arabic digits in the passages ("\u06f4\u06f4\u06f8 (448)", digit_notes.py) is no
    # amount of the payslip: the amounts as the payslip writes them
    pays = [p for p in found(digit_notes.strip(passages or "")) if p.cents is not None]
    if not pays:
        return ""
    lines = [f"- [{p.file}] {p.label}: {p.shown}" for p in pays]
    if len(pays) == 2:
        a, b = sorted(pays, key=lambda p: p.cents, reverse=True)
        diff = _written_like(a.cents - b.cents, a.written)
        lines.append(f"- difference: [{a.file}] {a.written} - [{b.file}] {b.written} = {diff}"
                     + (" (the same)" if a.cents == b.cents else f": [{a.file}] is {diff} higher"))
    return RULE + "NET PAY FACTS (worked out by StarkLLM from the payslips):\n" + "\n".join(lines) + "\n"
