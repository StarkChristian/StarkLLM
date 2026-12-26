"""The values of a translated paragraph that must stand in it exactly as in the original (doc_translate.py): amounts,
dates, times, account numbers (IBAN), reference numbers and codes, names of people and companies, e-mail and web
addresses. Checked by the program, never by the model.

Amounts, dates, account numbers and codes are read with chat_values (the readers of letters), so "14.03.2027" and
"14 March 2027", "1.050,00" and "1,050.00", or digits of another script count as the same value. A name, an e-mail or a
web address must stand in the translation letter for letter.

check() gives what is missing in the translation (as written in the original) and what the translation has that the
original does not (as written in the translation). No model call.
"""
import re
import unicodedata
from typing import Dict, List

from app.services import chat_values as cv

MAX_NAMES = 40

# a title in front of a name; the title itself may be translated, the name after it may not
_TITLE = (r"(?:Herrn?|Frau|Hr\.|Fr\.|Mr\.?|Mrs\.?|Ms\.?|Miss|Dr\.|Prof\.|Monsieur|Madame|Mademoiselle|Mme\.?|Mlle\.?|M\.|"
          r"Se\u00f1ora?|Sra?\.|Signora?|Sig\.(?:ra)?|Dott\.(?:ssa)?|Say\u0131n)")
_WORD = r"[^\W\d_][\w'\u2019\-]*"
_PERSON = re.compile(rf"(?<!\w){_TITLE}(?:\s+{_TITLE})*\s+({_WORD}(?:[ \t]+{_WORD}){{0,2}})")
# a company: up to four words and its legal form ("Stadtwerke Musterstadt GmbH", "Acme Ltd")
_FORM = (r"(?:GmbH(?:\s*&\s*Co\.?\s*KG)?|gGmbH|mbH|AG|KGaA|KG|OHG|e\.\s?V\.|UG|SE|Ltd\.?|LLC|Inc\.?|PLC|plc|Corp\.?|"
         r"S\.A\.S?\.?|SAS|SARL|S\.A\.R\.L\.|SA|S\.L\.U?\.?|S\.p\.A\.|S\.r\.l\.|A\.\u015e\.|Ltd\.\s?\u015eti\.?|B\.V\.|N\.V\.)")
_COMPANY = re.compile(rf"(?<!\w)((?:{_WORD}[ \t]+(?:&[ \t]+)?){{1,4}}){_FORM}(?![\w])")
_MAIL = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
_WEB = re.compile(r"(?:https?://|www\.)[^\s<>\"')\]]+")
# words a company name does not start with: articles and small words of the six Latin-script languages
_NOT_FIRST = set("""
the a an of at by for from to with and or our your their this that
der die das den dem des ein eine einen einem einer von vom bei beim mit und oder an am im in zur zum f\u00fcr unsere ihre ihr
le la les l un une des du de au aux chez avec et ou par pour notre votre
el los las lo un una unos unas del al con y o por para nuestra nuestro su sus
il lo gli i una uno della dello delle degli dei al alla allo con e o per presso nostra nostro
ve veya ile bir i\u00e7in
""".split())


def plain(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(text or ""))).strip()


def _capital(word: str) -> bool:
    return bool(word) and word[0].isupper()


def _person(match) -> str:
    words = match.group(1).split()
    kept = []
    for w in words:
        if not _capital(w):
            break
        kept.append(w)
    return " ".join(kept).rstrip(".,;:")


def _company(match) -> str:
    words = match.group(1).split()
    start = len(words)   # the words right before the legal form that all start with a capital letter
    while start and (_capital(words[start - 1]) or words[start - 1] == "&"):
        start -= 1
    words = words[start:]
    while words and (words[0].lower() in _NOT_FIRST or words[0] == "&"):
        words = words[1:]
    if not words:
        return ""
    form = match.group(0)[len(match.group(1)):]
    return plain(" ".join(words) + " " + form)


def names(text: str) -> List[str]:
    """Names of people (after a title), of companies (with their legal form), e-mail and web addresses, as written."""
    t = str(text or "")
    found = [_person(m) for m in _PERSON.finditer(t)] + [_company(m) for m in _COMPANY.finditer(t)]
    found += [m.group(0).rstrip(".,;:") for rx in (_MAIL, _WEB) for m in rx.finditer(t)]
    out = []
    for n in found:
        n = plain(n)
        if len(n) >= 2 and n not in out and not any(n in o for o in out):
            out = [o for o in out if o not in n] + [n]
    return out[:MAX_NAMES]


def _values(text: str) -> list:
    return [v for v in cv.values(text) if cv.worth_keeping(v)]


def kept(original: str) -> List[str]:
    """Everything of the original that the translation must show exactly, as written in the original."""
    out = [v.text for v in _values(original)] + names(original)
    return list(dict.fromkeys(plain(x) for x in out if plain(x)))


def check(original: str, translation: str) -> Dict[str, List[str]]:
    """{"missing": values of the original not in the translation, "added": values only the translation has}."""
    if not str(translation or "").strip():
        return {"missing": [], "added": []}
    ours, theirs = _values(original), _values(translation)
    missing = [v.text for v in ours if not cv.find(v, theirs)]
    added = [v.text for v in theirs if v.strong and not cv.find(v, ours)]
    shown = plain(translation)
    missing += [n for n in names(original) if n not in shown]
    return {"missing": list(dict.fromkeys(plain(x) for x in missing)), "added": list(dict.fromkeys(plain(x) for x in added))}


def wrong(result: Dict[str, List[str]]) -> int:
    """How many values are not right (0: all of them are)."""
    return len(result.get("missing") or []) + len(result.get("added") or [])
