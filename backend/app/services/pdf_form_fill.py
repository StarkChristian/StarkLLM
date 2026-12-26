"""Proposed values for the boxes of a PDF form (docs/design/pdf-forms.md, part 2), so the user does not type the same
name, address and numbers again and again.

Two steps, and no model in either, so no value is ever invented:

1. What does the box ask for? `kind_of` matches the box's tooltip, printed label and name against short word lists
   in the eleven languages (first name, street, IBAN, ...). A box it does not know gets no proposal.
2. Where is a value of that kind? Only in the user's own memories (accepted facts, never suggestions): a memory that
   names the kind and gives a value after ":" or "is" ("My street: Lindenweg 7"), or, for e-mail, IBAN and phone,
   one that holds exactly one such value. The memory is named as the source.
3. Whose box is it? A box about another person (a child, a partner, a landlord: pdf_form_person) gets no value of
   the user's own; `other_person` says so.

Every value is checked before it is proposed (IBAN check digits, e-mail shape, length of the box). Personal numbers
(tax, social security, health insurance, ID card, IBAN) are proposed only to be checked by the user: `check` is True
and the app never puts them in by itself.
"""
import re
from typing import Dict, List, Optional, Tuple

from app.services import pdf_form_person, pdf_form_write

PERSONAL = {"iban", "tax_number", "social_number", "health_number", "id_number"}
# asked once about the user (pdf_form_person, 5.); a later one is another person's, a new or earlier flat, an office
ONCE = {"last_name", "first_name", "birth_date", "birth_place", "street", "postcode", "city"}

# kind -> words for it (lower case; matched as the start of a word). The word that stands first in the label wins;
# at the same place the kind listed first ("first name" before "name").
_WORDS = [
    ("email", ["e-mail", "email", "e‑mail", "courriel", "correo electr", "posta elettr", "e-posta", "eposta",
               "邮箱", "电子邮件", "メール", "\u0627\u0644\u0628\u0631\u064a\u062f \u0627\u0644\u0625\u0644\u0643\u062a\u0631\u0648\u0646\u064a", "\u0627\u06cc\u0645\u06cc\u0644", "\u067e\u0633\u062a \u0627\u0644\u06a9\u062a\u0631\u0648\u0646\u06cc\u06a9"]),
    ("iban", ["iban"]),
    ("bic", ["bic", "swift"]),
    ("tax_number", ["steuernummer", "steuer-id", "steueridentifikationsnummer", "identifikationsnummer",
                    "tax number", "tax id", "taxpayer", "numéro fiscal", "número de identificación fiscal", "nif",
                    "codice fiscale", "vergi numara", "vergi kimlik", "納税者番号", "税号", "\u0627\u0644\u0631\u0642\u0645 \u0627\u0644\u0636\u0631\u064a\u0628\u064a", "\u0634\u0645\u0627\u0631\u0647 \u0645\u0627\u0644\u06cc\u0627\u062a\u06cc"]),
    ("social_number", ["sozialversicherungsnummer", "rentenversicherungsnummer", "social security", "national insurance",
                       "sécurité sociale", "seguridad social", "previdenza", "sgk", "社会保障", "社会保险",
                       "\u0627\u0644\u0636\u0645\u0627\u0646 \u0627\u0644\u0627\u062c\u062a\u0645\u0627\u0639\u064a", "\u062a\u0627\u0645\u06cc\u0646 \u0627\u062c\u062a\u0645\u0627\u0639\u06cc"]),
    ("health_number", ["krankenversichertennummer", "versichertennummer", "health insurance number",
                       "numéro d'assuré", "tarjeta sanitaria", "tessera sanitaria", "保険証番号", "医保"]),
    ("id_number", ["personalausweisnummer", "ausweisnummer", "passnummer", "id card number", "passport number",
                   "carte d'identité", "dni", "carta d'identità", "kimlik no", "tc kimlik", "身份证", "旅券番号",
                   "\u0631\u0642\u0645 \u0627\u0644\u0647\u0648\u064a\u0629", "\u06a9\u062f \u0645\u0644\u06cc", "\u0634\u0645\u0627\u0631\u0647 \u0645\u0644\u06cc"]),
    ("birth_date", ["geburtsdatum", "geboren am", "date of birth", "birth date", "date de naissance",
                    "fecha de nacimiento", "data di nascita", "data de nascimento", "doğum tarihi", "生年月日",
                    "出生日期", "\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0645\u064a\u0644\u0627\u062f", "\u062a\u0627\u0631\u06cc\u062e \u062a\u0648\u0644\u062f"]),
    ("birth_place", ["geburtsort", "place of birth", "lieu de naissance", "lugar de nacimiento", "luogo di nascita",
                     "local de nascimento", "doğum yeri", "出生地", "\u0645\u0643\u0627\u0646 \u0627\u0644\u0645\u064a\u0644\u0627\u062f", "\u0645\u062d\u0644 \u062a\u0648\u0644\u062f"]),
    ("first_name", ["vorname", "first name", "given name", "forename", "prénom", "nombre de pila", "nome proprio",
                    "primeiro nome", "adı", "名（", "名前（名）", "\u0627\u0644\u0627\u0633\u0645 \u0627\u0644\u0623\u0648\u0644", "\u0646\u0627\u0645 \u06a9\u0648\u0686\u06a9"]),
    ("last_name", ["familienname", "nachname", "family name", "last name", "surname", "nom de famille", "apellido",
                   "cognome", "sobrenome", "soyadı", "soyad", "姓（", "\u0627\u0633\u0645 \u0627\u0644\u0639\u0627\u0626\u0644\u0629", "\u0646\u0627\u0645 \u062e\u0627\u0646\u0648\u0627\u062f\u06af\u06cc"]),
    ("street", ["straße", "strasse", "str.", "street", "rue", "calle", "via ", "rua", "sokak", "cadde", "通り",
                "街道", "\u0627\u0644\u0634\u0627\u0631\u0639", "\u062e\u06cc\u0627\u0628\u0627\u0646"]),
    ("postcode", ["postleitzahl", "plz", "postcode", "post code", "zip", "code postal", "código postal",
                  "codice postale", "cap ", "posta kodu", "郵便番号", "邮编", "\u0627\u0644\u0631\u0645\u0632 \u0627\u0644\u0628\u0631\u064a\u062f\u064a", "\u06a9\u062f \u067e\u0633\u062a\u06cc"]),
    ("city", ["wohnort", "ort", "city", "town", "ville", "ciudad", "città", "cidade", "şehir", "il ", "市区町村",
              "城市", "\u0627\u0644\u0645\u062f\u064a\u0646\u0629", "\u0634\u0647\u0631"]),
    ("phone", ["telefon", "phone", "téléphone", "teléfono", "telefono", "mobil", "handy", "電話", "电话",
               "\u0627\u0644\u0647\u0627\u062a\u0641", "\u062a\u0644\u0641\u0646"]),
    ("name", ["name", "nom", "nombre", "nome", "isim", "ad soyad", "氏名", "姓名", "\u0627\u0644\u0627\u0633\u0645", "\u0646\u0627\u0645"]),
]
# things a box may ask for that are never proposed: when its label names one of them and none of the kinds above, the
# label wins over the technical name ("Fax:" over a box named "EMail")
_NEVER = ["fax", "telefax", "télécopie", "faks", "ファックス", "传真", "\u0641\u0627\u06a9\u0633",
          "\u0641\u06a9\u0633", "\u062f\u0648\u0631\u0646\u06af\u0627\u0631"]
# a box that asks for a kind, but not the user's own: a work phone, a bank's name, the city of a wedding, an earlier
# address, the place and date of signing. Nothing is proposed for it and nothing remembered from it
_WORK = ["dienstlich", "geschäftlich", "beruflich", "arbeit", "work", "office", "business", "bureau", "professionnel",
         "trabajo", "lavoro", "trabalho", "iş"]
_NOT_A_PERSON = ["bank", "krankenkasse", "kreditinstitut", "schule", "school", "company", "firma", "card", "karte",
                 "verein", "versicherung", "insurance", "hausverwaltung", "haustier", "pet", "fahrzeug", "vehicle",
                 "école", "banque", "escuela", "banco", "scuola", "escola", "okul", "şirket"]
_EARLIER = ["bisherige", "bisherigen", "frühere", "früheren", "vorherige", "vorherigen", "alte anschrift",
            "previous", "former", "ancienne", "anterior", "precedente", "önceki", "ortsteil", "arbeitsort", "destination"]
_PLACE = r"(?:ort|place|lieu|lugar|luogo|local|yer)"
_DATE_WORD = r"(?:datum|date|fecha|data|tarih)"
_AND = r"\s*(?:,|/|und|and|et|y|e|ve)\s*"
_PLACE_DATE = re.compile(rf"\b{_PLACE}{_AND}{_DATE_WORD}\b|\b{_DATE_WORD}{_AND}{_PLACE}\b")   # "Ort, Datum", "Datum, Ort"
_OF_WORDS = r"\s+(?:der|des|of|du|de|del|della|dello)\b"
_OF = {"name": re.compile(r"\b(?:name|vorname|nachname|familienname|nom|nombre|nome)" + _OF_WORDS),
       "place": re.compile(r"\b(?:ort|stadt|straße|strasse|city|town|street)" + _OF_WORDS)}
_SECRET = ["kundennummer", "versicherungsnummer", "versichertennummer", "mitgliedsnummer", "vertragsnummer",
           "kreditkarte", "card", "karte", "passwort", "password", "kennwort", "pin", "benutzer", "user", "login",
           "konto", "account", "ausweis", "pass "]
# "Straße und Hausnummer: Lindenweg 7": the street label may name the house number too
_NUMBER_TOO = r"(?:\s*(?:und|and|&|,|/)\s*(?:hausnummer|hausnr\.?|house number|nr\.?|number|numéro|número|numero))?"
# words a value starts after in a memory: "my street: ...", "meine Straße ist ...", "my IBAN is ..."
_AFTER = r"\s*(?:[:=：]|\bis\b|\bist\b|\best\b|\bes\b|\bè\b|\bé\b)\s*"

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){2,7}(?:\s?[A-Z0-9]{1,3})?\b")
# a full stop after a word of three letters or more, then a capital: the next sentence ("Dr. Erika" and
# "12.08.1964" stay whole)
_SENTENCE_END = re.compile(r"(?<=[^\W\d_]{3})\.\s+(?=[^\W\d_])(?=\w*[A-ZÄÖÜ])")
_PHONE = re.compile(r"(?<!\w)\+?\d[\d /().-]{6,}\d(?!\w)")
_TAX = re.compile(r"(?<!\d)\d{2,3}/\d{3,4}/\d{4,5}(?!\d)")   # "12/345/67890"
_DATE = re.compile(r"\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{4}[./-]\d{1,2}[./-]\d{1,2}")


def _norm(text: str) -> str:
    return " " + " ".join(str(text or "").lower().replace("_", " ").split()) + " "


def _first(text: str, words) -> Optional[int]:
    """Where the first of the words starts a word in the text, or None."""
    best = None
    for word in words:
        i = text.find(word)
        while i >= 0:
            if i == 0 or not text[i - 1].isalnum():
                best = i if best is None else min(best, i)
                break
            i = text.find(word, i + 1)
    return best


KINDS = [kind for kind, _ in _WORDS]


def _read(source) -> Optional[Tuple[str, str]]:
    """(kind, word) from one text of the box: its help text, printed label or technical name."""
    text = _norm(source)
    found = [(_first(text, words), n, kind) for n, (kind, words) in enumerate(_WORDS)]
    found = [f for f in found if f[0] is not None]
    if not found:
        return None
    at, _, kind = min(found)   # the word that comes first ("Familienname, Vorname" asks for the family name)
    plain = " ".join(str(source).replace("_", " ").split())
    words = [w.strip() for w in dict(_WORDS)[kind] if text.startswith(w, at)]
    longest = max(words, key=len) if words else ""
    word = re.match(re.escape(longest) + r"[^\s:,;(/]*", plain[max(at - 1, 0):], re.IGNORECASE)
    return kind, (word.group(0) if word else kind)


def not_the_users(source, kind: str) -> bool:
    """True when a box's text asks for the kind, but not the user's own ("Telefon dienstlich", "Name der Bank",
    "Ort der Eheschließung", "Bisherige Wohnung: Straße", "Ort, Datum"). "Name of" a person is a person's name: the
    user's ("Name des Antragstellers") or another's ("Vorname des Kindes", which `pdf_form_person` then keeps empty)."""
    text = _norm(source)
    if kind in ("phone", "email") and (_first(text, _NEVER) is not None or _first(text, _WORK) is not None):
        return True
    if kind in ("street", "postcode", "city") and (_first(text, _EARLIER) is not None or _PLACE_DATE.search(text)):
        return True
    if kind in ("name", "first_name", "last_name") and _first(text, _NOT_A_PERSON) is not None:
        return True
    of = _OF["name"] if kind in ("name", "first_name", "last_name") else _OF["place"] if kind in ("street", "city") else None
    return bool(of and of.search(text)) and not pdf_form_person.names_a_person(text)


def _from_label(field: Dict):
    """(kind, word) from the help text or printed label; "never" for a label that names a thing never proposed."""
    # the form's own help text, when there is one, says what the box asks for: the printed text near it may belong to
    # another box ("Geschlecht des Kindes" under a printed "Familienname")
    printed = None if field.get("tooltip") else field.get("printed") or field.get("label")
    for source in (field.get("tooltip"), printed):
        found = _read(source)
        if found:
            return "never" if not_the_users(source, found[0]) else found
        if _first(_norm(source), _NEVER) is not None:
            return "never"
    return None


def _against(found: Tuple[str, str], name) -> Optional[Tuple[str, str]]:
    """What the technical name of the box says when it clearly says something else than the label, or None. Not a
    disagreement: "Nachname" on a box named "name"; "Ort" on a box named "antrag_plz_ort"."""
    by_name = _read(name)
    if not by_name or by_name[0] == found[0]:
        return None
    if by_name[0] == "name" and found[0] in ("first_name", "last_name"):
        return None
    if _first(_norm(name), dict(_WORDS)[found[0]]) is not None:
        return None
    return by_name


def _decide(field: Dict):
    """(kind, word), None when nothing says, or "doubt" when the label and the technical name disagree. The name was
    given to this very box, while a help text can be copied from the box next to it: help text "Telefon" on a box
    named "f1_03_email" whose printed label says "E-mail" asks for the e-mail. When nothing settles it, nothing is
    proposed: the user's own data in the wrong box is worse than an empty line."""
    if field.get("kind") not in ("text", "choice"):
        return None
    found = _from_label(field)
    if found == "never":
        return None
    if found is None:
        return _read(field.get("name"))
    by_name = _against(found, field.get("name"))
    if by_name is None:
        return found
    printed = _read(field.get("printed")) if field.get("tooltip") else None
    return by_name if printed and printed[0] == by_name[0] else "doubt"


def _match(field: Dict) -> Optional[Tuple[str, str]]:
    """(what the box asks for, the word of the form that says so: "Geburtsdatum"), or None."""
    found = _decide(field)
    return None if found == "doubt" else found


def in_doubt(field: Dict) -> bool:
    """True when the label and the technical name of the box say different things (then nothing is proposed for it,
    and the local model is not asked either)."""
    return _decide(field) == "doubt"


def kind_of(field: Dict) -> Optional[str]:
    """What the box asks for, from its tooltip, printed label and name; None when the rules do not know it."""
    found = _match(field)
    return found[0] if found else None


def iban_ok(text: str) -> bool:
    s = re.sub(r"\s", "", str(text or "")).upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", s):
        return False
    digits = "".join(str(int(ch, 36)) for ch in s[4:] + s[:4])
    return int(digits) % 97 == 1


def _valid(kind: str, value: str, field: Dict) -> bool:
    if not value or not pdf_form_write.drawable(value):
        return False
    if field.get("max_len") and len(re.sub(r"\s", "", value) if kind == "iban" else value) > field["max_len"]:
        return False
    if field.get("kind") == "choice" and value not in (field.get("options") or []):
        return False
    if kind == "email":
        return bool(_EMAIL.fullmatch(value))
    if kind == "iban":
        return iban_ok(value)
    if kind == "phone":
        digits = re.sub(r"\D", "", value)
        return 6 <= len(digits) <= 15 and not _DATE.fullmatch(value.strip()) and not _TAX.search(value)
    return True


def _plain(kind: str, value: str) -> bool:
    """A typed value that fits its kind and is no personal number in disguise, before it is offered to remember: a name
    or city has no digits, a street no long number, a phone number no 11-digit tax ID."""
    if _IBAN.search(value.upper()) or iban_ok(value):
        return False
    if kind in ("name", "first_name", "last_name", "city", "birth_place"):
        return not re.search(r"\d", value)
    if kind == "street":
        return bool(re.search(r"[^\W\d_]", value)) and not re.search(r"\d{5}", value)
    if kind == "phone":
        digits = re.sub(r"\D", "", value)
        return not (len(digits) == 11 and value.strip()[:1] not in "0+(")
    return True


def _labelled(content: str, kind: str) -> Optional[str]:
    """The value after a word for the kind: "Meine Straße: Lindenweg 7" -> "Lindenweg 7"."""
    low = content.lower()
    for word in dict(_WORDS)[kind]:
        word = word.strip()
        also = _NUMBER_TOO if kind == "street" else ""
        for m in re.finditer(re.escape(word) + r"\w*" + also + _AFTER, low):
            if m.start() and low[m.start() - 1].isalnum():
                continue
            value = re.split(r"[,;\n]| und | and | et | y | e ", content[m.end():], maxsplit=1)[0]
            value = _SENTENCE_END.split(value, maxsplit=1)[0]
            value = value.strip(" .\"'“”„")
            if value:
                return value[:200]
    return None


def _found(content: str, kind: str) -> Optional[str]:
    """For kinds that look the same everywhere: the one such value a memory holds."""
    pattern = {"email": _EMAIL, "iban": _IBAN, "phone": _PHONE}.get(kind)
    if pattern is None:
        return None
    if kind == "phone":
        # the digit groups of an IBAN, a tax, social security, health insurance or ID card number look like a phone
        # number: a memory about one of them gives no phone number unless it says "phone"
        if any(_first(_norm(content), dict(_WORDS)[k]) is not None for k in PERSONAL):
            return None
        # nor does a memory that labels its value as something else ("Name: 65 170839 J 008")
        if _labelled(content, "phone") is None and any(_labelled(content, k) for k in KINDS if k != "phone"):
            return None
        content = _IBAN.sub(" ", content)
    hits = {h.strip() for h in pattern.findall(content)}
    if kind == "phone":  # a number with nothing that marks it as a phone number may be a date, a tax or an ID number
        hits = {h for h in hits if not _DATE.fullmatch(h) and (h.startswith("+") or re.search(r"[ /()-]", h))}
    return hits.pop() if len(hits) == 1 else None


def value_from(memories: List[Dict], kind: str, field: Dict) -> Optional[Dict]:
    """The newest memory that gives a valid value of the kind, with its source (a corrected street replaces the old)."""
    for memory in sorted(memories, key=lambda m: str(m.get("created_at") or ""), reverse=True):
        content = str(memory.get("content") or "")
        for value in (_labelled(content, kind), _found(content, kind)):
            if value and _valid(kind, value, field):
                return {"value": value, "source": {"type": "memory", "id": memory.get("id"), "text": content[:200]}}
    return None


def proposals(fields: List[Dict], memories: List[Dict], guessed: Optional[Dict[str, str]] = None) -> List[Dict]:
    """One line per box that can be written: its kind, the proposed value with its source (or none), and whether the
    user must check it before it goes in. guessed: {box id: kind} from the local model for boxes the rules do not
    know (pdf_form_kinds); such a line says `guessed` and always needs a check."""
    out = []
    about_child = pdf_form_person.child_form(fields)
    asked = set()   # the kinds of ONCE already asked about the user
    for field in fields:
        again = False
        if field.get("kind") in ("signature", "button") or field.get("read_only"):
            continue
        kind = kind_of(field)
        by_model = kind is None and (guessed or {}).get(field["id"]) in KINDS and guessed[field["id"]] not in PERSONAL
        kind = guessed[field["id"]] if by_model else kind
        # an IBAN is always checked; the account-holder choice next to it is not a heading about another person
        other = kind is not None and pdf_form_person.about(field, about_child, headings=kind != "iban") == "other"
        if kind in ONCE and not other:
            other = again = kind in asked and not pdf_form_person.says_self(field)
            asked.add(kind)
        line = {"id": field["id"], "kind": kind, "value": None, "source": None, "check": kind in PERSONAL or by_model,
                "other_person": other, "guessed": by_model, "asked_again": again}
        found = value_from(memories, kind, field) if kind and not other else None
        if found and kind == "iban" and field.get("max_len") and len(found["value"]) > field["max_len"]:
            found["value"] = re.sub(r"\s", "", found["value"])   # "IBAN (22-stellig)": the groups without spaces
        if found:
            line.update(found)
        out.append(line)
    _spread(fields, out, memories)
    return out


def single_boxes(fields: List[Dict]) -> List[List[Dict]]:
    """Rows of boxes for one character each that together take one value ("IBAN" in 22 small boxes): at least four
    boxes of the same kind side by side on one row, each for one character (MaxLen 1) or not wider than it is tall."""
    rows, row = [], []
    for field in fields:
        x0, y0, x1, y1 = field.get("rect") or (0, 0, 0, 0)
        narrow = field.get("kind") == "text" and (field.get("max_len") == 1 or 0 < x1 - x0 <= 1.2 * (y1 - y0))
        if row:
            last = row[-1]
            lx0, ly0, lx1, _ly1 = last["rect"]
            beside = (narrow and field.get("page") == last.get("page") and abs(y0 - ly0) <= 2
                      and -2 <= x0 - lx1 <= 0.5 * (lx1 - lx0) and kind_of(field) == kind_of(last))
            if beside:
                row.append(field)
                continue
            if len(row) >= 4:
                rows.append(row)
            row = []
        if narrow and kind_of(field):
            row = [field]
    if len(row) >= 4:
        rows.append(row)
    return rows


def _spread(fields: List[Dict], out: List[Dict], memories: List[Dict]) -> None:
    """A value for a row of one-character boxes goes one character to a box, without its spaces; when the number of
    boxes is not the number of characters, nothing is proposed there (the user types it)."""
    by_id = {line["id"]: line for line in out}
    for row in single_boxes(fields):
        lines = [by_id[f["id"]] for f in row if f["id"] in by_id]
        if len(lines) != len(row) or any(line["other_person"] for line in lines):
            continue
        found = value_from(memories, lines[0]["kind"], dict(row[0], max_len=None))
        chars = re.sub(r"\s+", "", found["value"]) if found else ""
        for n, line in enumerate(lines):
            line.update(value=None, source=None, check=True, group=row[0]["id"])   # the app shows the row as one box
            if chars and len(chars) == len(row):
                line.update(value=chars[n], source=found["source"])


def remember_lines(fields: List[Dict], values: Dict, lines: List[Dict]) -> List[Dict]:
    """What the user typed into the form that the next form could take from memory: one short line per value, in
    the words of the form ("Geburtsdatum: 12.08.1964"), so that `proposals` finds it again. Only boxes about the user,
    of a kind the rules know; never a personal number (tax, social security, ID card, IBAN), never a value that came
    from memory or is already proposed. Nothing is saved here: the app saves a line
    through the memory route when the user ticks it and presses the button."""
    by_id = {line["id"]: line for line in lines}
    out, typed = [], {}
    for field in fields:
        line = by_id.get(field.get("id"))
        value = values.get(field.get("id"))
        again = bool(line and line.get("asked_again"))   # whose it is was not sure: counted below, never offered
        if not line or (line.get("other_person") and not again) or not isinstance(value, str) or _secret_box(field):
            continue
        value = " ".join(value.split())
        found = _match(field)
        if not found or found[0] in PERSONAL or not value:
            continue
        kind, word = found
        typed.setdefault(kind, set()).add(value)
        if again:
            continue
        text = f"{word[:1].upper()}{word[1:]}: {value}"
        if value == line.get("value") or len(value) > 200 or not _valid(kind, value, dict(field, max_len=None)):
            continue
        if not _plain(kind, value) or _labelled(text, kind) != value:   # the line must give the value back
            continue
        out.append({"id": field["id"], "kind": kind, "text": text})
    # two different values of one kind (the user's first name and a household member's): which one is the user's is
    # not clear, so neither is offered; one line per kind
    out = [o for o in out if len(typed[o["kind"]]) == 1]
    return [o for n, o in enumerate(out) if o["kind"] not in {p["kind"] for p in out[:n]}]


def _secret_box(field: Dict) -> bool:
    """A box whose text also names a personal or secret number ("Telefon / Steuernummer", "Name on card",
    "Benutzer Name"): what is typed there is never offered to remember."""
    text = _norm(" / ".join(str(field.get(k) or "") for k in ("tooltip", "printed", "label", "name")))
    return _first(text, _SECRET) is not None or any(_first(text, dict(_WORDS)[k]) is not None for k in PERSONAL)
