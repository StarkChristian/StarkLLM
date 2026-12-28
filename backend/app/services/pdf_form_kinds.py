"""What a box of a PDF form asks for when the rules do not know it: the local model's guess (docs/design/pdf-forms.md,
part 2, step 1).

The model gets the text the form shows about each unknown box (help text, printed text, text around it) as quoted
data and may only answer with a kind from a short list, or "none". Personal numbers (tax, social security, health
insurance, ID card, IBAN) are not on the list: the model never decides that a box takes one. Anything else in the
answer is ignored, so text in the form that speaks to the model can at most choose a wrong kind of the list. The
model never gives a value: a value still comes only from the user's own memories (pdf_form_fill.value_from), and a box
whose kind was guessed is always "Please check" (pdf_form_fill.proposals)."""
import re
from typing import Callable, Dict, List

from app.services import form_explain, pdf_form_fill, pdf_form_person, untrusted
from app.services.pdf_form_fill import KINDS, PERSONAL

ASKABLE = [k for k in KINDS if k not in PERSONAL]
MAX_BOXES = 60
_LINE = re.compile(r"^\s*(\d{1,3})\s*[=:]\s*([a-z_]+)\s*\.?\s*$")


def unknown(fields: List[Dict], lines: List[Dict]) -> List[Dict]:
    """The boxes to write in whose kind the rules do not know and that show some text, at most MAX_BOXES. A box about
    another person is left out: it never gets a value from the user's memories, so there is nothing to ask. A box whose
    text speaks to an AI system is left out too: the model never reads that text."""
    kinds = {line["id"]: line.get("kind") for line in lines}
    about_child = pdf_form_person.child_form(fields)
    out = []
    for field in fields:
        if field.get("id") not in kinds or kinds[field["id"]] or field.get("kind") != "text" or field.get("read_only"):
            continue
        if pdf_form_person.about(field, about_child) == "other" or pdf_form_fill.in_doubt(field):
            continue
        if form_explain.speaks_to_ai(field):
            continue
        if any(str(field.get(k) or "").strip() for k in ("tooltip", "printed", "label", "near")):
            out.append(field)
    return out[:MAX_BOXES]


def messages_for(boxes: List[Dict]) -> List[dict]:
    rules = (
        "You sort the boxes of a form. For each numbered box, say which of these kinds of information it asks for "
        "about a person: " + ", ".join(ASKABLE) + ". Answer \"none\" when it asks for something else (an amount, a "
        "date that is not a birth date, a yes/no, free text, an office's note) or when you are not sure.\n"
        "- Answer with one line per box and nothing else, in the form: 3=street\n"
        "- Use only the words of the list or none.\n"
        f"{untrusted.UNTRUSTED_RULE}"
    )
    shown = []
    for n, field in enumerate(boxes, 1):
        parts = [untrusted.safe_label(field.get(k), 160) for k in ("tooltip", "printed", "label") if field.get(k)]
        if field.get("near"):
            parts.append("around: " + untrusted.safe_label(field["near"], 160))
        shown.append(f"{n}: " + " | ".join(dict.fromkeys(p for p in parts if p)))
    return [{"role": "system", "content": rules},
            {"role": "user", "content": "The boxes:\n" + untrusted.data_block("\n".join(shown))}]


def parse(answer: str, boxes: List[Dict]) -> Dict[str, str]:
    """{box id: kind} for the lines of the answer that name a box of the list and an allowed kind; the rest is ignored."""
    out: Dict[str, str] = {}
    for line in str(answer or "").splitlines():
        m = _LINE.match(line.lower())
        if not m:
            continue
        n, kind = int(m.group(1)), m.group(2)
        if 1 <= n <= len(boxes) and kind in ASKABLE and boxes[n - 1]["id"] not in out:
            out[boxes[n - 1]["id"]] = kind
    return out


def guess(fields: List[Dict], lines: List[Dict], ask: Callable[[List[dict]], str]) -> Dict[str, str]:
    """{box id: kind} for the unknown boxes, from ask(messages) (the local model); nothing when there is no unknown
    box. ask may raise: the caller decides what a failed call means."""
    boxes = unknown(fields, lines)
    return parse(ask(messages_for(boxes)), boxes) if boxes else {}
