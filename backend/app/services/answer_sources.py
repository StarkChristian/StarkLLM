"""Which of the retrieved documents an answer used, for the sources line under it.

Every retrieved passage used to be listed as a source (MSI night test of 2.3.0, N36: the answer about the energy bill
listed the bill and two pages of an unrelated contract; a German question listed a scan and a tax letter before the
contract the answer came from). Users read that line as "the answer came from these files". The answer is compared
with the passages after it is written: a document counts as used when the answer names its file, or shares its
numbers and distinctive words. An answer that says it found nothing, or a code or chat answer, uses none.
Rules only, no model call, so it costs nothing and is the same every time.

Chinese and Japanese are written without spaces, so a "word" of five letters there was a whole clause, and an answer
almost never shared one with a passage: only its numbers counted. Kit 2.8.1 (Topol, ja Q5): "according to the
contract the notice period is 3 months ... it ends on 12 March 2027" listed only the bill, which shares "2026" and "12"
with the answer, and not the contract it came from. Such text is compared by two characters in a row (a pair of
hiragana alone says nothing), and digits as numbers, so full-width digits count too.
"""
import re
from typing import Dict, List

from app.services.locale_rules import _ar_key

NUMBER = re.compile(r"\d(?:[\d.,\u00a0\u202f' ]*\d)?")
WORD = re.compile(r"[^\W\d_]{5,}", re.UNICODE)
# Han and kana: text without spaces between its words
CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")
KANA = re.compile(r"[\u3040-\u309f\u30fc]+")  # hiragana and the long vowel mark
# Arabic and Persian letters with their vowel signs, tatweel and the zero-width non-joiner
ARABIC = re.compile(r"[\u0621-\u063a\u0640-\u065f\u0670-\u06d3\u06fa-\u06fc\u200c]+")
# the article and the letters joined in front of it, longest first
ARABIC_PREFIXES = ("\u0648\u0627\u0644", "\u0641\u0627\u0644", "\u0628\u0627\u0644", "\u0643\u0627\u0644",
                   "\u0644\u0644", "\u0627\u0644")
# words of an answer's own phrasing (after _arabic_key): on, this, that, was, at, after, before, until, between, if,
# according to, today/day, date; Persian: this, is, for
ARABIC_COMMON = {
    "\u0639\u0644\u064a", "\u0647\u0630\u0627", "\u0647\u0630\u0647", "\u0630\u0644\u0643", "\u0643\u0627\u0646",
    "\u0639\u0646\u062f", "\u0628\u0639\u062f", "\u0642\u0628\u0644", "\u062d\u062a\u064a", "\u0628\u064a\u0646",
    "\u0627\u0630\u0627", "\u0648\u0641\u0642\u0627", "\u064a\u0648\u0645", "\u062a\u0627\u0631\u064a\u062e",
    "\u0627\u064a\u0646", "\u0627\u0633\u062a", "\u0628\u0631\u0627\u064a", "\u0627\u0644\u064a", "\u0641\u064a\u0647",
}
REFUSAL = re.compile(
    r"(could not|couldn'?t|can ?not|cannot|did not|didn'?t) find|not (mentioned|found|contained|included) in|"
    r"no (information|mention|details?) (about|on|of)|none of (the|these|them|which)|"
    r"(konnte|habe) .{0,40}nicht (finden|gefunden)|nicht in den (dokumenten|unterlagen)|keine (angaben?|informationen?) (zu|über)|"
    r"je n'ai pas trouvé|no (he|pude) encontrado|non (ho|sono riuscit\w) trova|bulamadım",
    re.IGNORECASE)
# An answer that says it found nothing, in the ten languages, wider than REFUSAL: best_guess never gives such an answer
# a source (#677). REFUSAL itself stays as it is, so the sources of answers that pass the bar do not change.
NOT_FOUND = re.compile(
    "|".join([
        # en
        r"(could not|couldn'?t|can ?not|cannot|did not|didn'?t|was unable to|unable to|not able to) (find|locate)",
        r"\bno (relevant |such |specific )?(information|mention|details?|data)\b", r"\bnot (mentioned|found|stated|included)\b",
        r"\bdo(es)? not (contain|mention|say)\b",
        # de
        r"nichts (\w+ ){0,3}(finden|gefunden)", r"nicht (\w+ ){0,2}(finden|gefunden)|nicht gefunden|nicht erwähnt",
        r"keine (\w+ )?(angaben?|information(en)?|hinweis(e)?)\b", r"\bfinde (ich )?(dazu |darüber )?(nichts|keine)",
        # es
        r"no (he |pude |he podido |logré |encuentro |encontré )?(encontrad|encontrar|encuentro|encontré)",
        r"no (hay|se encontr\w+|encuentro|contiene) (ninguna |ningún )?(informaci[oó]n|datos?|menci[oó]n|referencia)",
        r"ninguna informaci[oó]n",
        # fr
        r"je n'ai (pas|rien) trouvé|je ne trouve (pas|rien|aucun)|n'ai trouvé aucun|aucune (information|mention|donnée)",
        r"ne (contient|mentionne) (pas|aucun)",
        # it
        r"non (ho |sono riuscit\w |riesco a )?trova|nessuna (informazione|menzione|indicazione)|non (è|viene) (menzionat|indicat)\w*",
        r"non (contiene|riporta)",
        # tr
        r"bulamadım|bulunamadı|bilgi (yok|bulunmuyor|bulunmamaktadır)|bahsedilmiyor|yer almıyor",
        # fa: I did not find, was not found, no information
        "\u067e\u06cc\u062f\u0627 \u0646\u06a9\u0631\u062f\u0645|\u067e\u06cc\u062f\u0627 \u0646\u0634\u062f|"
        "\u06cc\u0627\u0641\u062a \u0646\u0634\u062f|\u0647\u06cc\u0686 \u0627\u0637\u0644\u0627\u0639\u0627\u062a",
        # ar: I did not find (with and without hamza), it was not found, there is no information
        "\u0644\u0645 \u0623\u062c\u062f|\u0644\u0645 \u0627\u062c\u062f|\u0644\u0645 \u064a\u062a\u0645 \u0627\u0644\u0639\u062b\u0648\u0631|"
        "\u0644\u0627 \u062a\u0648\u062c\u062f \u0645\u0639\u0644\u0648\u0645\u0627\u062a|\u0644\u0627 \u064a\u0648\u062c\u062f \u0630\u0643\u0631",
        # zh
        "没有找到|未找到|找不到|没有(相关|具体)?(信息|资料|提及|记载)|未(提及|记载)",
        # ja
        "見つかりません|見つけられません|見当たりません|"
        "記載(が|は)(ありません|ない)|記載されていません|"
        "情報(は|が)(ありません|ない)",
    ]),
    re.IGNORECASE)
# words of the answer's own phrasing that say nothing about where it came from
COMMON = {
    "about", "above", "according", "after", "again", "against", "amount", "answer", "based", "because", "before",
    "below", "between", "could", "document", "documents", "during", "every", "found", "following", "their", "there",
    "these", "those", "under", "until", "where", "which", "while", "would", "should", "within", "without", "other",
    "page", "pages", "passage", "passages", "please", "total", "information", "mentioned", "states", "stated",
    "aufgrund", "bitte", "dabei", "damit", "danach", "dokument", "dokumente", "dokumenten", "durch", "einem", "einen",
    "einer", "eines", "gemäß", "laut", "nicht", "oder", "seite", "seiten", "sowie", "steht", "unter", "wurde", "wurden",
    "werden", "zwischen", "diese", "dieser", "dieses", "ihrer", "ihrem", "ihren", "keine", "können", "müssen",
}


# an amount of money as letters write it: cents after a comma or point ("128,40", "1.234,56", "GBP 148.90")
AMOUNT = re.compile(r"\d{1,3}(?:[.,\u00a0\u202f' ]\d{3})*[.,]\d{2}")


def _amounts(text: str) -> set:
    """The amounts of money in a text, as digits ("128,40" -> "12840"). A day and month written "03.01" is a date, not
    an amount."""
    out = set()
    for m in NUMBER.findall(text or ""):
        if not AMOUNT.fullmatch(m):
            continue
        date = re.fullmatch(r"(\d{1,2})\.(\d{2})", m)
        if date and 1 <= int(date[1]) <= 31 and 1 <= int(date[2]) <= 12:
            continue
        out.add(str(int(re.sub(r"\D", "", m))))
    return out


def _numbers(text: str) -> set:
    out = set()
    for m in NUMBER.findall(text or ""):
        digits = re.sub(r"\D", "", m)
        if len(digits) >= 2:
            out.add(str(int(digits)))  # "0937" and full-width "０９３７" alike
    return out


def _arabic_key(word: str) -> str:
    """An Arabic or Persian word without its article or a joined "and"/"for"/"with" ("\u0644\u0644\u0639\u0642\u062f" and
    "\u0627\u0644\u0639\u0642\u062f" are both "\u0639\u0642\u062f"), with one form of its letters."""
    key = _ar_key(word).replace("\u0629", "\u0647")
    for prefix in ARABIC_PREFIXES:
        if key.startswith(prefix) and len(key) - len(prefix) >= 3:
            return key[len(prefix):]
    return key


def _words(text: str) -> set:
    text = text or ""
    out = {w.lower() for w in WORD.findall(ARABIC.sub(" ", CJK.sub(" ", text)))} - COMMON
    for run in CJK.findall(text):
        out |= {run[i:i + 2] for i in range(len(run) - 1) if not KANA.fullmatch(run[i:i + 2])}
    # Arabic and Persian: a word of three letters is often the whole subject (contract), and the article is part of the
    # word. Kit 2.8.1 (Topol, ar Q5): the answer "according to the contract ..." shared no word of five letters with the
    # contract, but "December" and the year with the bill, and the sources line named the bill
    for run in ARABIC.findall(text):
        key = _arabic_key(run)
        if len(key) >= 3 and key not in ARABIC_COMMON:
            out.add(key)
    return out


def _scores(answer: str, evidence: List[Dict], told: str = "") -> list:
    """(label, named, score) of each evidence entry: named when the answer names its file; the score counts the numbers
    and distinctive words the answer shares with its passages. told: what the user wrote earlier in the chat; a figure or
    a word that stands there is the chat's, whatever a passage holds (a sum of two prices the user gave listed the photo
    of a price list that held them too, 20 Dec 2026)."""
    lower = answer.lower()
    nums, words = _numbers(answer) - _numbers(told), _words(answer) - _words(told)
    scored = []
    for e in evidence:
        text = "\n".join(e.get("passages") or [])
        file = (e.get("file") or "").lower()
        named = bool(file) and (file in lower or file.rsplit(".", 1)[0] in lower)
        shared = nums & _numbers(text)
        # a year is in nearly every letter and in every answer that says today's date: it counts as a word, not as an
        # amount (ar Q5 of kit 2.8.1: "12 December 2026" of the answer and the bill's "2026" listed the bill)
        years = {n for n in shared if len(n) == 4 and 1900 <= int(n) <= 2100}
        # an amount with its cents is as sure a sign as a number and a word: a short answer that gives only the sum
        # ("Sie müssen 128,40 EUR bezahlen.") listed no source at all (2.9 hand test on the Mac, 22 Dec 2026)
        amounts = _amounts(answer) & _amounts(text) & shared
        score = 3 * len(shared - years) + len(years) + len(amounts) + len(words & _words(text))
        scored.append((e.get("ui") or e.get("label"), named, score))
    return scored


def best_guess(answer: str, evidence: List[Dict], told: str = "") -> List[str]:
    """For an answer about the documents that no document passes used_labels for: the document it shares the most
    with, the one the search ranked first among equals (evidence is in the order of the search). Tablet round 16 Dec
    2026 (#677): a German answer about an Italian payslip shared only the sender's name and the year with it ("Logistica
    Padana", "2026"), and no source was shown at all. A year alone, or an answer that says it found nothing, gives none.
    When several files share the most with it (the payslip, the contract and the bank statement of one sender), only
    the search's very first passage decides; a file further down is no better than its equals, and a wrong source is
    worse than none."""
    answer = answer or ""
    if not answer.strip() or not evidence or REFUSAL.search(answer) or NOT_FOUND.search(answer):
        return []
    scored = _scores(answer, evidence, told)
    best = max(score for _, _, score in scored)
    if best < 2:
        return []
    top = [i for i, (_, _, score) in enumerate(scored) if score == best]
    if len({(evidence[i].get("file") or scored[i][0]) for i in top}) > 1 and top[0] != 0:
        return []
    return [scored[top[0]][0]]


def used_labels(answer: str, evidence: List[Dict], told: str = "") -> List[str]:
    """The UI labels ("ui", else "label") of the evidence entries {"file", "passages", "ui"/"label"} the answer used,
    in their order."""
    answer = answer or ""
    if not answer.strip() or not evidence:
        return []
    scored = _scores(answer, evidence, told)
    if REFUSAL.search(answer):
        # "I could not find …": only a file the answer itself names as where it looked counts, and not as a source
        return []
    best = max(score for _, _, score in scored)
    out = []
    for label, named, score in scored:
        if (named or (score >= 4 and score * 2 >= best)) and label not in out:
            out.append(label)
    return out
