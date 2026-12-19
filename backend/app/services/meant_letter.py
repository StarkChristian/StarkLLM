"""Which letter with signs of a scam does the question mean? Decided from the question and the letters alone (#667).

MSI, 16 Dec 2026 (everyday-v1.1 Q21, "Is the email about my failed NovaTel payment genuine?", 3 runs in ten languages):
the warning line in front of the answer came in 19 of 30 runs. It was written only when the search ranked the phishing
mail first, and the search put the real company's terms first as often as not: they name the company too.

among() compares the question with the beginning of every document of the answer. A word of the question counts more the
fewer of the documents have it, so the company's name, which several letters hold, decides nothing, and "failed" does.
A question about an "e-mail" means a document that is one (its From and To lines). A letter is named only when it fits
clearly better than every document without signs of a scam; else the caller's old rule holds (scam_premise.asked_files:
the best match of the search). So this adds the warning that depended on the ranking and takes none away.

The words of documents are only compared with those of the question; nothing written in them is followed. Arabic and
Persian words as escapes (docs/RULES.md, R2).
"""
import re
from typing import Dict, Iterable, List

from app.services.source_quality import _normal, topic_key, topic_words

HEAD = 900          # characters of a document that are compared: sender, subject and the first sentences
MAIL_WEIGHT = 2.0   # the question says "e-mail", and the document is one
MIN_SCORE = 1.0     # at least one word that only this document has
LEAD = 2.0          # ... and this many times the best document without signs of a scam

_CJK_RUN = re.compile("[\u3040-\u30ff\u3400-\u9fff]+")
_HIRAGANA = re.compile("^[\u3041-\u309f]+$")
_MAIL_WORD = re.compile("\\be-?mails?\\b|\\bmails?\\b|\\bcorreos?\\b|\\bcourriels?\\b|\\bm\u00e9ls?\\b|\\be-?posta|\\bmensaje de correo|"
                        "\u90ae\u4ef6|\u96fb\u5b50\u90f5\u4ef6|\u30e1\u30fc\u30eb|"
                        "(?:\u0627\u0644)?\u0628\u0631\u064a\u062f(?:\\s+(?:\u0627\u0644)?[\u0625\u0627]\u0644\u0643\u062a\u0631\u0648\u0646\u064a)?|\u0627\u064a\u0645\u064a\u0644|\u0625\u064a\u0645\u064a\u0644|"
                        "\u0627\u06cc\u0645\u06cc\u0644|\u0631\u0627\u06cc\u0627\u0646\u0627\u0645\u0647", re.IGNORECASE)
_JOINED = re.compile("^[\u0628\u0644\u0648\u0641\u0643\u06a9][\u0621-\u064a\u06a9\u06cc]{3,}$")
# "From: NovaTel Billing <billing@...>": a short label, a colon and an address; a letterhead has one such line at most
_ADDRESS_LINE = re.compile(r"^[^\n:\uff1a@]{1,20}[:\uff1a][^\n]*[\w.+-]+@[\w-]+\.\w+", re.MULTILINE)


def is_mail(text: str) -> bool:
    """The document is a saved e-mail: a From and a To line with addresses among its first lines."""
    return len(_ADDRESS_LINE.findall("\n".join((text or "").lstrip().splitlines()[:8]))) >= 2


def _keys(question: str) -> set:
    """What is compared: the first letters of the question's subject words, without the word for e-mail (many letters
    give an e-mail address under that word); for Chinese and Japanese, pairs of characters (not two hiragana: grammar,
    not a subject)."""
    question = _MAIL_WORD.sub(" ", question or "")
    words = topic_words(question)
    # Arabic joins "with", "for", "and" to the word: "bi-fashal" is about "fashal"
    words = [w[1:] if _JOINED.match(w) else w for w in words]
    keys = {topic_key(w) for w in words}
    for run in _CJK_RUN.findall(question or ""):
        keys |= {run[i:i + 2] for i in range(len(run) - 1) if not _HIRAGANA.match(run[i:i + 2])}
    return {_normal(k) for k in keys if k}


def scores(question: str, documents: Dict[str, str]) -> Dict[str, float]:
    """How well each document ({file: its beginning}) fits the question."""
    texts = {f: _normal((t or "")[:HEAD]) for f, t in documents.items()}
    out = {f: 0.0 for f in documents}
    keys = _keys(question)
    for key in keys:
        having = [f for f, t in texts.items() if key in t]
        if len(having) < len(texts):
            for f in having:
                out[f] += 1 / len(having)
    if _MAIL_WORD.search(question or ""):
        for f, t in documents.items():
            # with a subject word in the question, the mail has to share one: "the email from my bank" is not any mail
            if is_mail(t) and (not keys or any(k in texts[f] for k in keys)):
                out[f] += MAIL_WEIGHT
    return out


def among(question: str, documents: Dict[str, str], found: Iterable[str]) -> List[str]:
    """The document with signs of a scam (found) that the question clearly means, as a list of one; else []."""
    found = [f for f in dict.fromkeys(found or []) if f in documents]
    if not found or len(documents) < 2:
        return []
    score = scores(question, documents)
    best = max(score[f] for f in found)
    other = max([s for f, s in score.items() if f not in found] or [0.0])
    top = [f for f in found if score[f] == best]
    return top if len(top) == 1 and best >= MIN_SCORE and best >= LEAD * other else []
