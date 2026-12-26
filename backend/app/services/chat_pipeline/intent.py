"""Whether a question names documents (moved from app/api/chat.py, issue #564)."""
import re

DOCUMENT_WORDS = [
    # Explicit document references
    "document", "pdf", "file", "uploaded", "upload", "attachment",
    "attached", "report", "paper", "article", "knowledge base",
    "notebook", "spreadsheet", "slide", "presentation", "chapter",
    # Action verbs for documents
    "summarize", "summary", "extract", "outline", "analyze",
    "quote", "cite", "reference", "highlight", "paraphrase",
    # Relational phrases
    "what does", "according to", "says about", "mentioned in",
    "written in", "stated in", "described in", "found in",
    "based on the", "from the doc",       # "in my" / "from my" + a document word: see OWN_DOCUMENT
    # File extensions
    ".pdf", ".docx", ".doc", ".txt", ".csv", ".xlsx", ".xls",
    ".md", ".pptx", ".epub", ".rtf", ".json", ".xml",
    # Contextual clues about prior uploads
    "the author", "the table", "the chart", "the graph",
    "page ", "paragraph", "section", "conclusion",
]


# "in my contract", "how much is in my letter from ...", "from my bank statement": the document word must follow. "in my" alone
# is not enough: "write a letter to my landlord about the heating in my flat" is a letter to write, not a question about
# documents. (The list above is English; other languages are not marked by it.)
OWN_DOCUMENT = re.compile(
    r"\b(?:in|from) my (?:[\w'-]+ ){0,2}?(?:documents?|docs?|files?|folders?|letters?|contracts?|invoices?|bills?|statements?|"
    r"polic(?:y|ies)|agreements?|leases?|notices?|pdfs?|notes?|e-?mails?|mail|payslips?|receipts?|records?|papers?|forms?|"
    r"reports?|offers?|certificates?|insurance)\b")


# A keyword counts only at the start of a word: "paper" is not in "wallpaper", "file" not in "profile", "section" not in
# "intersection" (roadmap: "in my flat" in an English letter must not switch to the documents only). The words of
# _WHOLE end there too, a plural allowed: "the table" is not "the tablet", "the author" not "the authority", "report"
# not "reported". The other keywords may go on ("documents", "uploaded", "summarized", the "documento" of the Romance
# languages), as before.
_WHOLE = {"paper", "report", "file", "slide", "the table", "the author", "the chart", "the graph"}


def _keyword(word: str) -> str:
    start = "" if not word[:1].isalnum() else r"(?<![\w])"
    return start + re.escape(word) + (r"s?(?!\w)" if word in _WHOLE else "")


_KEYWORDS = re.compile("|".join(_keyword(w) for w in sorted(DOCUMENT_WORDS, key=len, reverse=True)))


def names_documents(message: str) -> bool:
    """Keyword heuristic: catches document and file questions instantly."""
    low = (message or "").lower()
    return bool(_KEYWORDS.search(low)) or bool(OWN_DOCUMENT.search(low))
