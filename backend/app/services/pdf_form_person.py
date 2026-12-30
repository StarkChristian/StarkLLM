"""Whose box is it? (docs/design/pdf-forms.md, part 2) Many forms ask for the same things about several people: the
person who applies, a child, a partner, other members of the household, a landlord, an employer. The user's own name,
birth date and address belong only in the boxes about the user. `about` tells the two apart without a model:

1. The words of the box (its help text and printed label) name another person ("des Kindes", "of the spouse"):
   another person. They name the person who applies ("der antragstellenden Person", "applicant"): the user.
   An office's address, a person who has died and a person taken into the household are other people too.
2. The box is in a lower row of a table of people ("Familienname (3)", "Person 2"): another person.
3. The technical name of the box names another person ("Vorname-Partner", "Name-and-Person", "HHM3"), or the text
   printed right around it opens a section about others ("Angaben zu den Kindern"): another person.
4. The whole form is about a child (the "Anlage Kind" of the Familienkasse): another person.
5. Else: the user. But a form asks for the user's own name, birth and address once: a later box of the same kind
   that does not say it is the applicant's ("Familienname" in a table of the household's income, "Anschrift" of a
   third person who pays, the flat one moves into) is not sure (`says_self`, used by pdf_form_fill.proposals), so it
   counts as another person's.

When it is not sure, a box counts as another person's: then no value is proposed and the user types it, which is
safer than the user's own data in the wrong box.

    pdf_form_person.about(field, child_form(fields))  # "self" or "other"
"""
import re
from typing import Dict, List

# words for another person, matched as whole words (lower case); Arabic and Persian in \u escapes (docs/RULES.md)
_OTHER = [
    "kind", "kindes", "kinder", "kindern", "partner", "partners", "partnerin", "ehegatte", "ehegatten", "ehegattin",
    "ehepartner", "ehepartnerin", "ehemann", "ehefrau", "lebenspartner", "lebenspartnerin", "mutter", "vater",
    "elternteil", "eltern", "haushaltsmitglied", "haushaltsmitglieder", "haushaltsmitglieds", "anderen person",
    "andere person", "betreffenden person", "beziehenden person", "beschäftigten", "steuerberater", "steuerberaters",
    "rechtsanwalt", "rechtsanwalts", "bevollmächtigte", "bevollmächtigten", "kontoinhaber", "kontoinhabers",
    "kontoinhaberin", "vermieter", "vermieters", "vermieterin", "wohnungsgeber", "wohnungsgebers", "eigentümer",
    "eigentümers", "arbeitgeber", "arbeitgebers", "dienstherrn", "familienkasse", "vormund", "e/l/k/v",
    "abweichend von", "mitbewohner", "mitbewohnerin", "verstorbene", "verstorben", "verstorbenen", "verstorbener",
    "tochter", "sohn", "sohnes", "schwester", "bruder", "bruders", "geschwister", "mieter", "mieters", "mieterin",
    "mitantragsteller", "mitantragstellerin", "mitantragstellers", "zeuge", "zeugen", "zeugin", "arzt", "arztes",
    "ärztin", "notfallkontakt", "notfallkontakts", "weitere personen", "unterhaltsberechtigte", "unterhaltsberechtigten",
    "zahlungsempfänger", "zahlungsempfängers", "falls abweichend", "co-applicant", "joint applicant", "sibling",
    "siblings", "brother", "sister", "emergency contact", "referee", "next of kin", "witness", "doctor", "tenant",
    "payee", "bailleur", "fils", "fille", "frère", "sœur", "témoin", "hermano", "hermana", "fratello", "sorella",
    "irmão", "irmã", "kardeş",
    # partner and household member: fa, ar
    "\u0634\u0631\u06cc\u06a9 \u0632\u0646\u062f\u06af\u06cc", "\u0639\u0636\u0648 \u062e\u0627\u0646\u0648\u0627\u0631", "\u0627\u0639\u0636\u0627\u06cc \u062e\u0627\u0646\u0648\u0627\u0631", "\u0639\u0636\u0648 \u062e\u0627\u0646\u0648\u0627\u062f\u0647",
    "\u0627\u0644\u0634\u0631\u064a\u0643", "\u0634\u0631\u064a\u0643 \u0627\u0644\u062d\u064a\u0627\u0629", "\u0641\u0631\u062f \u0627\u0644\u0623\u0633\u0631\u0629", "\u0623\u0641\u0631\u0627\u062f \u0627\u0644\u0623\u0633\u0631\u0629", "\u0639\u0636\u0648 \u0627\u0644\u0623\u0633\u0631\u0629",
    # a second or third applicant or person: fa, ar (before the words for the applicant, who is the user)
    "\u0645\u062a\u0642\u0627\u0636\u06cc \u062f\u0648\u0645", "\u0645\u062a\u0642\u0627\u0636\u06cc \u0633\u0648\u0645", "\u0646\u0641\u0631 \u062f\u0648\u0645", "\u0646\u0641\u0631 \u0633\u0648\u0645", "\u0634\u062e\u0635 \u062f\u0648\u0645", "\u0634\u062e\u0635 \u0633\u0648\u0645",
    "\u0645\u0642\u062f\u0645 \u0627\u0644\u0637\u0644\u0628 \u0627\u0644\u062b\u0627\u0646\u064a", "\u0645\u0642\u062f\u0645 \u0627\u0644\u0637\u0644\u0628 \u0627\u0644\u062b\u0627\u0644\u062b", "\u0627\u0644\u0645\u062a\u0642\u062f\u0645 \u0627\u0644\u062b\u0627\u0646\u064a", "\u0627\u0644\u0634\u062e\u0635 \u0627\u0644\u062b\u0627\u0646\u064a", "\u0627\u0644\u0634\u062e\u0635 \u0627\u0644\u062b\u0627\u0644\u062b",
    "deceased", "décédé", "décédée", "défunt", "défunte", "fallecido", "fallecida", "difunto", "difunta", "deceduto",
    "deceduta", "defunto", "defunta", "falecido", "falecida", "vefat eden", "ölen", "故人", "死亡者", "已故", "死者",
    "\u0627\u0644\u0645\u062a\u0648\u0641\u0649", "\u0645\u062a\u0648\u0641\u06cc",
    "child", "children", "son", "daughter", "spouse", "husband", "wife", "mother", "father", "parent", "landlord",
    "employer", "account holder", "other person", "guardian",
    "enfant", "enfants", "conjoint", "conjointe", "époux", "épouse", "partenaire", "mère", "père", "propriétaire",
    "employeur", "titulaire du compte",
    "hijo", "hija", "hijos", "niño", "niña", "cónyuge", "pareja", "esposo", "esposa", "madre", "padre", "arrendador",
    "empleador",
    "figlio", "figlia", "figli", "bambino", "coniuge", "marito", "moglie", "locatore", "datore di lavoro",
    "filho", "filha", "filhos", "criança", "cônjuge", "parceiro", "parceira", "marido", "mãe", "pai", "senhorio",
    "empregador",
    "çocuk", "çocuğun", "eşi", "eşinin", "anne", "baba", "ev sahibi", "işveren", "hesap sahibi",
    "子供", "子ども", "お子", "配偶者", "家主", "雇用主",
    "子女", "孩子", "儿童", "配偶", "丈夫", "妻子", "母亲", "父亲", "房东", "雇主",
    "\u0637\u0641\u0644", "\u0627\u0644\u0637\u0641\u0644", "\u0627\u0644\u0623\u0637\u0641\u0627\u0644",
    "\u0627\u0644\u0632\u0648\u062c", "\u0627\u0644\u0632\u0648\u062c\u0629", "\u0627\u0644\u0623\u0645",
    "\u0627\u0644\u0623\u0628", "\u0635\u0627\u062d\u0628 \u0627\u0644\u0639\u0645\u0644",
    "\u0641\u0631\u0632\u0646\u062f", "\u06a9\u0648\u062f\u06a9", "\u0647\u0645\u0633\u0631",
    "\u0645\u0627\u062f\u0631", "\u067e\u062f\u0631", "\u06a9\u0627\u0631\u0641\u0631\u0645\u0627",
    # landlord and account holder: ar, fa, ja, zh
    "\u0627\u0644\u0645\u0624\u062c\u0631", "\u0645\u0624\u062c\u0631", "\u0635\u0627\u062d\u0628 \u0627\u0644\u062d\u0633\u0627\u0628",
    "\u0645\u0648\u062c\u0631", "\u0635\u0627\u062d\u0628\u062e\u0627\u0646\u0647", "\u0635\u0627\u062d\u0628 \u062d\u0633\u0627\u0628",
    "\u53e3\u5ea7\u540d\u7fa9\u4eba", "\u8d26\u6237\u6301\u6709\u4eba",
]
# words for the person who applies (the user)
_SELF = [
    "antragstellende", "antragstellenden", "antragstellender", "antragsteller", "antragstellerin", "antragstellers",
    "kindergeldberechtigte", "kindergeldberechtigten", "kindergeldbeziehende", "kindergeldbeziehenden",
    "wohngeldberechtigte", "wohngeldberechtigten", "wohngeldantragsteller", "wohngeldantragstellers",
    "wohngeldantragstellerin", "anmeldende",
    "anmeldenden", "applicant", "demandeur", "demandeuse", "solicitante", "richiedente", "requerente",
    "başvuru sahibi", "申請者", "申请人", "\u0645\u0642\u062f\u0645 \u0627\u0644\u0637\u0644\u0628",
    "\u0645\u062a\u0642\u0627\u0636\u06cc",
    # on a form about a child, the parent who fills it in
    "parent or carer", "parent or guardian", "parent/guardian", "parent/carer", "erziehungsberechtigte",
    "erziehungsberechtigten", "erziehungsberechtigter", "sorgeberechtigte", "sorgeberechtigten", "représentant légal",
    "padre o tutor", "genitore o tutore", "responsável legal", "veli",
]
# words that make a box another's only in its own label or name, not as a heading near it ("Nur vom Amt auszufüllen"
# near the user's boxes): an office or authority (its address is not the user's) and a person taken into the household
_BOX_OTHER = [
    "behörde", "behörden", "amt", "amtes", "finanzamt", "finanzamts", "finanzamtes", "dienststelle", "wohngeldstelle",
    "wohngeldbehörde", "jobcenter", "authority", "agency", "council", "autorité", "administration", "organismo",
    "autoridad", "autorità", "ente", "órgão", "autoridade", "kurum", "kurumun", "役所", "官公署", "机关", "机构",
    "\u0627\u0644\u062c\u0647\u0629", "\u0627\u0644\u062f\u0627\u0626\u0631\u0629", "\u0627\u062f\u0627\u0631\u0647",
    "\u0633\u0627\u0632\u0645\u0627\u0646",
    "aufgenommen", "aufgenommene", "aufgenommenen", "aufgenommener", "weitere person", "weiteren person",
    "\u0627\u0641\u0632\u0648\u062f\u0647 \u0628\u0647 \u062e\u0627\u0646\u0648\u0627\u0631", "\u0627\u0636\u0627\u0641\u0647 \u0634\u062f\u0647 \u0628\u0647 \u062e\u0627\u0646\u0648\u0627\u0631", "\u0627\u0644\u0645\u0636\u0627\u0641 \u0625\u0644\u0649 \u0627\u0644\u0623\u0633\u0631\u0629", "\u0623\u0636\u064a\u0641 \u0625\u0644\u0649 \u0627\u0644\u0623\u0633\u0631\u0629",
]
_CJK = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
_ROW = re.compile(r"\((\d{1,2})\)\s*$")                 # "Familienname (3)": the row of a table of people
# "Person 2: Vorname", "Person B", "2. Antragsteller", "Second person: first name", "Familienname 2"
_PERSON = re.compile(r"\bperson\s*(?:[2-9]|[b-d])\b|\b[2-9]\.\s*(?:antragsteller|person)|\b(?:second|third|zweite|dritte)"
                     r"\s+(?:person|applicant|antragsteller)|(?:name|vorname|geburts\w*|first name|surname)\s+[2-9]\s*$", re.I)
_NAME_OTHER = re.compile(r"(?:^|[^a-z])(kind|kinder|partner|partnerin|ehegatte|and|andere|abweichende|kontoinhaber|"
                         r"beschaeftigter|beschäftigter|vermieter|arbeitgeber|zählkinder|zaehlkinder|behoerde|behörde|child|spouse|son|"
                         r"daughter|tochter|sohn|mieter|"
                         r"verstorbene[rn]?)(?:[^a-z]|$)|hhm\s*[2-9]|(?:applicant|antragsteller|person)\s*[2-9]|"
                         r"second\s+applicant|co\s+applicant")
# a section about other people, in the printed text right around the box: "Angaben zu den Kindern", the legal
# representatives of a registration form ("E/L/K/V": parents, partner, child, guardian)
_SECTION_OTHER = re.compile(r"angaben (?:zu den|zum|zur) (?:kindern|kind|partner|partnerin|ehegatten)\b|e/l/k/v"
                            r"|gesetzliche[rn]? vertret")
_CHILD_FORM = re.compile(r"\banlage\s+kind\b")


def _pattern(words: List[str]) -> re.Pattern:
    parts = [re.escape(w) if _CJK.search(w) else r"(?<!\w)" + re.escape(w) + r"(?!\w)" for w in words]
    return re.compile("|".join(parts))


_OTHER_RE = _pattern(_OTHER)
_SELF_RE = _pattern(_SELF)
_BOX_OTHER_RE = _pattern(_BOX_OTHER)


def _words(text: str) -> str:
    return " ".join(str(text or "").lower().split())


def _name_words(name: str) -> str:
    """The technical name in words: "Vorname-Partner[0]" -> "vorname partner 0", "HaushaltHHM3" -> "haushalt hhm3"."""
    text = re.sub(r"([a-zäöü])([A-ZÄÖÜ])", r"\1 \2", str(name or ""))
    return " ".join(re.split(r"[^\wäöüß]+|_", text.lower()))


def child_form(fields: List[Dict]) -> bool:
    """True for a form that is about a child as a whole (the printed text around its boxes says "Anlage Kind")."""
    return sum(1 for f in fields if _CHILD_FORM.search(_words(f.get("near")))) >= 3


_ASKS = re.compile(r"(?:\bist|\bis|\best|\bes|:|\?)\s*$")


def _other_heading(near: str) -> bool:
    """A short line near the box that names another person and not the user: a heading such as "Partner or spouse",
    "About the child", "Angaben für das 1. Haushaltsmitglied". The text around a box spans several lines in every
    direction (pdf_form._near), so a long sentence there ("Bitte fügen Sie für jedes Kind ... bei") says nothing."""
    for line in near.split(" / "):
        if _ASKS.search(line):   # "Kontoinhaber(in) ist", "Account holder is:": a question with choices to tick
            continue
        if len(line.split()) <= 6 and _OTHER_RE.search(line) and not _SELF_RE.search(line):
            return True
    return False


def names_a_person(text: str) -> bool:
    """True when the text names the person who applies ("Name des Antragstellers") or another person ("des Kindes")."""
    words = _words(text)
    return bool(_SELF_RE.search(words) or _OTHER_RE.search(words) or _BOX_OTHER_RE.search(words))


def says_self(field: Dict) -> bool:
    """True when the words of the box name the person who applies ("Vorname der antragstellenden Person")."""
    return bool(_SELF_RE.search(_words(f"{field.get('tooltip') or ''} / {field.get('printed') or field.get('label') or ''}")))


def about(field: Dict, about_child: bool = False, headings: bool = True) -> str:
    """"self" when the box is about the user, "other" when it is about another person (or it is not sure).
    headings=False: short lines near the box do not count (an IBAN box next to the choice "Kontoinhaber:
    Haushaltsmitglied / Antragsteller" is about the account, whose it is the choice says)."""
    words = _words(f"{field.get('tooltip') or ''} / {field.get('printed') or field.get('label') or ''}")
    if _OTHER_RE.search(words) or _BOX_OTHER_RE.search(words) or _PERSON.search(words):   # "des 2. Antragstellers"
        return "other"
    if _SELF_RE.search(words):
        return "self"
    row = _ROW.search(str(field.get("printed") or field.get("label") or ""))
    if row and int(row.group(1)) >= 2:
        return "other"
    near = _words(field.get("near"))
    if _NAME_OTHER.search(_name_words(field.get("name"))) or _SECTION_OTHER.search(near) or (headings and _other_heading(near)):
        return "other"
    return "other" if about_child else "self"
