"""Whether a question names documents (moved from app/api/chat.py, issue #564)."""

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
    "based on the", "from the doc", "from my", "in my",
    # File extensions
    ".pdf", ".docx", ".doc", ".txt", ".csv", ".xlsx", ".xls",
    ".md", ".pptx", ".epub", ".rtf", ".json", ".xml",
    # Contextual clues about prior uploads
    "the author", "the table", "the chart", "the graph",
    "page ", "paragraph", "section", "conclusion",
]


def names_documents(message: str) -> bool:
    """Keyword heuristic: catches document and file questions instantly."""
    low = (message or "").lower()
    return any(word in low for word in DOCUMENT_WORDS)
