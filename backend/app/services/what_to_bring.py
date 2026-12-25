"""What to bring to an appointment: the checklist of an appointment letter (office, doctor, Jobcenter, immigration
office ...).

* Only for a letter with an appointment among its dates (dates_service: kind "appointment"; a called-off one is none).
* The list has two parts that are never mixed:
  - from_letter: what the letter itself asks for, found by code ("Bitte bringen Sie ... mit", "please bring", "veuillez
    apporter", "ご持参ください" ...), each item word for word as the letter writes it, with the sentence, page and line;
  - general: a few hints that hold for any appointment ("id", "letter"), shown with the label "General hints, not from
    the letter". One is left out when the letter already asks for it.
* Nothing is invented: no model is asked, and a letter that names nothing gets only the general part.
* Off switch for the eval: STARKLLM_WHAT_TO_BRING=off.
"""
import os
import re
from typing import Dict, List, Optional

MAX_ITEMS = 15
MAX_ITEM_CHARS = 140
GENERAL = ("id", "letter")

# The words that ask the reader to bring something. FORWARD: the things follow ("please bring your passport");
# BACKWARD: the things come first ("Ihren Ausweis mitzubringen", "kimliğinizi getiriniz", "保険証をご持参ください").
# Arabic and Persian as escapes (scripts/check-languages.py).
FORWARD = re.compile(
    r"\b(?:please|kindly|also|must|should|need to|needs to|remember to|forget to|will need to)\s+(?:also\s+)?bring\b(?:\s+(?:along|with you))?"
    r"|\bbring\s+(?:along|with you|the following)\b|\bhave the following (?:with you|ready)\b"
    r"|\bbringen\s+sie\s+(?:bitte\s+)?(?:auch\s+)?(?:unbedingt\s+)?|\bbitte\s+(?:auch\s+)?mitbringen\s*:|\bmitzubringen\s+sind\s*:?|\bbitte\s+denken\s+sie\s+an\b"
    r"|\b(?:veuillez|merci de|pensez à|n['\u2019]oubliez pas de)\s+(?:vous\s+)?(?:apporter|munir\s+(?:de|d['\u2019]))"
    r"|\bmunissez-vous\s+(?:de|d['\u2019])|\bapportez\b|\bse munir\s+(?:de|d['\u2019])"
    r"|\b(?:traiga|traer|aporte|no olvide traer|deber[áa] traer|debe traer|acuda con|pres[ée]ntese con)\b"
    r"|\b(?:porti con s[ée]|portare con s[ée]|munirsi di|si munisca di|presentarsi munit[oai] di|porti|portare)\b"
    r"|\b(?:traga|trazer|leve consigo|levar consigo|munid[oa] de)\b"
    r"|(?:\u064a\u0631\u062c\u0649|\u064a\u064f\u0631\u062c\u0649|\u0627\u0644\u0631\u062c\u0627\u0621)\s+(?:\u0625\u062d\u0636\u0627\u0631|\u0627\u062d\u0636\u0627\u0631)"
    r"|(?<!\w)(?:\u0623\u062d\u0636\u0631|\u0627\u062d\u0636\u0631|\u0623\u062d\u0636\u0631\u0648\u0627)(?!\w)"
    "|\u8bf7\u643a\u5e26|\u8bf7\u5e26\u4e0a|\u9700\u643a\u5e26|\u987b\u643a\u5e26|\u8bf7\u5e26",
    re.IGNORECASE)
BACKWARD = re.compile(
    r"\bmitzubringen\b|\bmitbringen\b"
    r"|\b(?:yan[ıi]n[ıi]zda\s+)?getir(?:iniz|in|meniz(?:\s+gerekmektedir|\s+rica\s+olunur)?)\b|\byan[ıi]n[ıi]zda\s+bulundur\w*"
    "|\u0647\u0645\u0631\u0627\u0647(?: \u062e\u0648\u062f)? (?:\u062f\u0627\u0634\u062a\u0647 \u0628\u0627\u0634\u06cc\u062f|\u0628\u06cc\u0627\u0648\u0631\u06cc\u062f)"
    "|\u3092?(?:\u3054\u6301\u53c2\u304f\u3060\u3055\u3044|\u3054\u6301\u53c2\u4e0b\u3055\u3044|\u6301\u53c2\u3057\u3066\u304f\u3060\u3055\u3044|\u304a\u6301\u3061\u304f\u3060\u3055\u3044)",
    re.IGNORECASE)
# words around the things that are not things: "mit" at the end of "bringen Sie ... mit", "with you", "please"
_TAIL = re.compile(
    r"(?:\s+(?:mit|zum termin mit|with you|along|avec vous|con s[ée]|consigo|al appuntamento|yan[ıi]n[ıi]zda))+\s*$"
    r"|\s*\u0645\u0639\u0643(?:\u0645)?\s*$|\s+(?:\u0631\u0627|\u0631\u0648)\s*$", re.IGNORECASE)
_HEAD = re.compile(
    r"^(?:(?:bitte|unbedingt|auch|zum termin|zu (?:ihrem|dem) termin|folgende(?:s|n)?(?: unterlagen| dokumente)?|"
    r"please|also|the following(?: documents)?|following|l[üu]tfen|randevuya gelirken|"
    "\u0644\u0637\u0641\u0627\u064b?|\u0644\u0637\u0641\u0627"
    r")\s*[:,]?\s*)+", re.IGNORECASE)
_SPLIT = re.compile(
    r"\s*[,;\u060c\u3001\uff0c\uff1b]\s*|\s+(?:und|sowie|and|as well as|et|ainsi que|y|e|ed|ve|ile)\s+"
    "|\\s+\u0648\\s*|\u548c|\u4ee5\u53ca|\u53ca|(?<=[\u3040-\u30ff\u4e00-\u9fff])\u3068(?=[\u3040-\u30ff\u4e00-\u9fff])", re.IGNORECASE)
_SENTENCE_END = re.compile(r"[.!?\u061f](?=\s|$)|[\u3002\uff01\uff1f]|\n\s*\n")
_BULLET = re.compile("^\\s*(?:[-\u2022*\u2013\u00b7\u25aa\u25cf\u25cb\u25a1\u2610\u2611\u2713\u2714>]|\\(?\\d{1,2}[.)]|[a-z][.)])\\s*(?P<item>.+)$")
_SENTENCE_LINE = re.compile(r"^\s*(?:\S+\s+){5,}\S*[.!?\u061f\u3002]\s*$")
_CLOSING = re.compile(
    r"^\s*(?:mit freundlichen|freundliche gr|hochachtungsvoll|sincerely|kind regards|regards|yours (?:faithfully|sincerely)|"
    r"cordialement|salutations|veuillez agr|atentamente|saludos|cordiali saluti|distinti saluti|atenciosamente|"
    r"sayg[ıi]lar[ıi]m)"
    "|^\\s*(?:\u0628\u0627 \u0627\u062d\u062a\u0631\u0627\u0645|\u0645\u0639 \u0627\u0644\u062a\u062d\u064a\u0629|\u0645\u0639 \u062e\u0627\u0644\u0635|\u6b64\u81f4|\u656c\u5177|\u4ee5\u4e0a)",
    re.IGNORECASE)
_ID = re.compile(
    r"ausweis|reisepass|\bpass\b|passport|identity card|\bid card\b|photo id|pi[èe]ce d['\u2019]identit|carte d['\u2019]identit|"
    r"passeport|\bdni\b|documento (?:de |d['\u2019])identi|pasaporte|carta d['\u2019]identit|passaporto|identidade|passaporte|"
    r"kimli[kğ]|pasaport|aufenthaltstitel|residence permit|cart[ãa]o de cidad[ãa]o"
    "|\u06a9\u0627\u0631\u062a \u0645\u0644\u06cc|\u0634\u0646\u0627\u0633\u0646\u0627\u0645\u0647|\u06af\u0630\u0631\u0646\u0627\u0645\u0647|\u067e\u0627\u0633\u067e\u0648\u0631\u062a"
    "|\u0647\u0648\u064a\u0629|\u062c\u0648\u0627\u0632|\u8eab\u4efd\u8bc1|\u62a4\u7167|\u8eab\u5206\u8a3c|\u30d1\u30b9\u30dd\u30fc\u30c8|\u5728\u7559\u30ab\u30fc\u30c9",
    re.IGNORECASE)
_LETTER = re.compile(
    r"dieses schreiben|diesen brief|dieses einladungsschreiben|die(?:se)? einladung|this letter|the letter|this invitation|"
    r"cette (?:lettre|convocation)|la (?:pr[ée]sente )?convocation|esta (?:carta|citaci[óo]n)|la citaci[óo]n|"
    r"questa (?:lettera|convocazione)|la (?:lettera|convocazione)|esta (?:carta|convoca[çc][ãa]o)|bu (?:mektub|yaz[ıi]|davet)"
    "|\u0627\u06cc\u0646 \u0646\u0627\u0645\u0647|\u0647\u0630\u0647 \u0627\u0644\u0631\u0633\u0627\u0644\u0629|\u672c\u901a\u77e5|\u6b64\u4fe1|\u3053\u306e(?:\u901a\u77e5|\u624b\u7d19|\u66f8\u9762)|\u672c\u72b6",
    re.IGNORECASE)


def enabled() -> bool:
    return os.environ.get("STARKLLM_WHAT_TO_BRING", "").strip().lower() not in ("off", "0", "false", "no")


def is_appointment_letter(facts: Dict) -> bool:
    return bool((facts or {}).get("letter")) and any(d.get("kind") == "appointment" for d in (facts or {}).get("dates") or [])


def _line_of(text: str, at: int) -> int:
    """The number of the line at a position, empty lines not counted (as FoundDate.line)."""
    lines = text[:at].split("\n")
    return sum(1 for line in lines[:-1] if line.strip()) + 1


def _sentence(text: str, start: int, end: int):
    """The bounds of the sentence around [start, end)."""
    before = [m.end() for m in _SENTENCE_END.finditer(text, 0, start)]
    left = before[-1] if before else 0
    after = _SENTENCE_END.search(text, end)
    right = len(text) if not after else after.start() if after.group(0).startswith("\n") else after.end()
    return left, right


def _list_after(text: str, at: int):
    """The lines of a list under "... mit:" (bullets, or short lines up to a blank line or the closing), and where the
    list ends."""
    out, pos, end, bulleted = [], text.find("\n", at), at, False
    while pos >= 0 and len(out) < MAX_ITEMS:
        nxt = text.find("\n", pos + 1)
        line = text[pos + 1:nxt if nxt >= 0 else len(text)]
        pos = nxt
        if not line.strip():
            if out:
                break
            continue
        if _CLOSING.search(line) or len(line.strip()) > 100:
            break
        bullet = _BULLET.match(line)
        # the list ends at the letter's next sentence: a line without a bullet under a bulleted list, or a whole
        # sentence (six words or more, ending like one) under a plain list
        if not bullet and (bulleted or _SENTENCE_LINE.search(line)):
            break
        bulleted = bulleted or bool(bullet)
        out.append((bullet.group("item") if bullet else line).strip())
        end = nxt if nxt >= 0 else len(text)
    return out, end


def _clean(item: str) -> str:
    item = _TAIL.sub("", _HEAD.sub("", item.strip())).strip(" \t:;,.-\u3002\u060c")
    return item[:MAX_ITEM_CHARS]


def _items(clause: str) -> List[str]:
    return [i for i in (_clean(p) for p in _SPLIT.split(_clean(clause))) if len(i) >= 2]


def _found_on_page(text: str, page: int) -> List[dict]:
    out = []
    for rule, forward in ((FORWARD, True), (BACKWARD, False)):
        for m in rule.finditer(text):
            left, right = _sentence(text, m.start(), m.end())
            quote = " ".join(text[left:right].split())
            line_end = text.find("\n", m.end())
            rest_of_line = text[m.end():line_end if line_end >= 0 else len(text)]
            if forward and rest_of_line.rstrip().endswith(":") or forward and m.group(0).rstrip().endswith(":"):
                things, end = _list_after(text, m.end())
                quote = " ".join(text[left:max(end, line_end)].split())
            elif forward:
                things = _items(text[m.end():right])
            else:
                clause = text[left:m.start()]
                clause = re.split(r"[,:\u060c]\s*(?=[^,:\u060c]*$)", clause)[-1] if re.search(r"[,:\u060c]", clause) else clause
                things = _items(clause)
            for thing in things:
                out.append({"text": thing, "quote": quote[:400], "page": page, "line": _line_of(text, m.start())})
    return out


def from_letter(pages: Dict[int, str]) -> List[dict]:
    """What the letter asks the reader to bring, word for word, in the order it stands; each thing once."""
    found, seen = [], set()
    for page in sorted(pages or {}):
        for item in sorted(_found_on_page(pages[page] or "", page), key=lambda i: i["line"]):
            key = item["text"].casefold()
            if key not in seen:
                seen.add(key)
                found.append(item)
    return found[:MAX_ITEMS]


def checklist(pages: Dict[int, str], facts: Dict) -> Optional[dict]:
    """{"from_letter": [{text, quote, page, line}], "general": ["id", "letter"]} for an appointment letter, else None."""
    if not enabled() or not is_appointment_letter(facts):
        return None
    items = from_letter(pages)
    asked = " ".join(i["text"] for i in items)
    general = [g for g in GENERAL if not (g == "id" and _ID.search(asked) or g == "letter" and _LETTER.search(asked))]
    return {"from_letter": items, "general": general}
