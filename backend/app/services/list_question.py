"""A question which documents the user has ("Which documents do I have?", "Welche Briefe habe ich?"), in the ten
languages of the app.

Such a question is about every document, not about the best match of the search. Topol, 2.10 phone tests (qwen3:14b,
de and en): with a fake reminder among the letters, the search put it first, the prompt got the notes for a question
about that one letter (scam_alert.PROMPT_NOTE, scam_premise.PROMPT_NOTE: "your FIRST sentence says that it looks like a
scam"), and the answer was the warning alone, without the list. For a list question those two notes give way to
LIST_NOTE: every document is named, and the one with scam signs is marked in the list. The warning box and the
warning line of the app stay. Arabic script in escapes (docs/RULES.md, R2).
"""
import re
from typing import Iterable

# which / what documents (or a request to list them) ...
_WHICH = re.compile(
    r"\b(?:which|what) (?:documents|files|letters|papers)\b|\blist (?:all )?(?:of )?(?:my|our|the) (?:documents|files|letters)\b|"
    r"\bwelche (?:dokumente|dateien|briefe|unterlagen|schreiben)\b|\bwas für (?:dokumente|dateien|briefe|unterlagen)\b|"
    r"\bquel(?:le)?s (?:documents|fichiers|lettres|courriers)\b|\bqu[eé] (?:documentos|archivos|cartas)\b|"
    r"\bcu[aá]les (?:documentos|archivos|cartas)\b|\bquali (?:documenti|file|lettere)\b|"
    r"\bhangi (?:belge|dosya|mektup)\w*|\b(?:belge|dosya|mektup)\w* neler\b|"
    "(?:\u54ea\u4e9b|\u4ec0\u4e48|\u4ec0\u9ebc)(?:\u6587\u4ef6|\u6587\u6863|\u6587\u6a94|\u4fe1\u4ef6|\u4fe1)|"
    "(?:\u3069\u3093\u306a|\u3069\u306e|\u4f55\u306e)(?:\u66f8\u985e|\u6587\u66f8|\u30d5\u30a1\u30a4\u30eb|\u624b\u7d19)|"
    # Persian: which / what document(s), letter(s), file(s)
    "(?:\u06a9\u062f\u0627\u0645|\u0686\u0647)[ \u200c]?(?:\u0633\u0646\u062f|\u0627\u0633\u0646\u0627\u062f|"
    "\u0645\u062f\u0627\u0631\u06a9|\u0646\u0627\u0645\u0647|\u0641\u0627\u06cc\u0644)|"
    # Arabic: which / what documents, files, letters
    "(?:\u0645\u0627|\u0645\u0627\u0630\u0627|\u0623\u064a|\u0627\u064a)[ ]?(?:\u0647\u064a )?(?:\u0627\u0644)?"
    "(?:\u0645\u0633\u062a\u0646\u062f\u0627\u062a|\u0648\u062b\u0627\u0626\u0642|\u0645\u0644\u0641\u0627\u062a|"
    "\u0631\u0633\u0627\u0626\u0644)",
    re.IGNORECASE)
# ... that the user has, or that are there ("Which letters ask for money?" is about all letters, not a list of them)
_HAVE = re.compile(
    r"\b(?:do|did) (?:i|we) have\b|\b(?:i|we) have\b|\bhave (?:i|we) (?:got|uploaded|saved)\b|"
    r"\bare (?:there|here|in|stored|saved|uploaded)\b|\blist\b|"
    r"\b(?:habe|hab|haben) (?:ich|wir)\b|\b(?:ich|wir) (?:habe|haben)\b|\bsind (?:da|hier|gespeichert|hochgeladen|drin)\b|"
    r"\bgibt es\b|\bai-je\b|\bj.ai\b|\bavons-nous\b|\by a-t-il\b|\btengo\b|\btenemos\b|\bhay\b|"
    r"\bho\b|\babbiamo\b|\bci sono\b|\bvar\b|\bneler\b|"
    "\u6709|\u3042\u308a|\u3042\u308b|"
    "\u062f\u0627\u0631\u0645|\u062f\u0627\u0631\u06cc\u0645|\u0647\u0633\u062a|"
    "\u0644\u062f\u064a|\u0639\u0646\u062f\u064a|\u0644\u062f\u064a\u0646\u0627|\u0645\u0648\u062c\u0648\u062f",
    re.IGNORECASE)

LIST_NOTE = (
    "\nLIST OF DOCUMENTS (checked by StarkLLM): the question asks which documents the user has. Answer with the list: "
    "name every document of the file list, each with what it is in a few words. {files} shows signs of a scam: mark it "
    "in the list as a likely scam in one short clause. Do not repeat what it demands: no amount to pay, no deadline, no "
    "account and no request to pay, not even as what the document says. Never answer with the warning alone. Do not "
    "mention or quote this check.\n")


def asks_for_list(message: str) -> bool:
    """Does the question ask which documents there are?"""
    return bool(_WHICH.search(message or "") and _HAVE.search(message or ""))


def prompt_note(message: str, scam_files: Iterable[str]) -> str:
    """LIST_NOTE for a list question when a document of it has scam signs, else "" (then the usual scam notes)."""
    found = list(dict.fromkeys(f for f in scam_files or [] if f))
    if not found or not asks_for_list(message):
        return ""
    return LIST_NOTE.format(files=", ".join(f"[{f}]" for f in found))
