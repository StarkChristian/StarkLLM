"""Is the question about the documents (intent), and the prompt note about words no document contains."""
import logging

# the log lines of the chat stages keep the name of api/chat.py, where they were written before
logger = logging.getLogger("app.api.chat")

# Keyword heuristic: catches document/file-related queries instantly
RAG_KEYWORDS = [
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


def is_rag_intent(message: str, tool_result_turn: bool, no_documents: bool, use_web_search: bool) -> bool:
    """True when the question is about the documents (strict document mode). A tool result and "do not use documents"
    are not; web search behaves like a document question."""
    if tool_result_turn:
        logger.info("Intent Classification: TOOL RESULT")
    elif no_documents and not use_web_search:
        logger.info("Intent Classification: GENERAL (the user asks not to use the documents)")
    elif not use_web_search:
        _msg_lower = message.lower()
        _keyword_hit = any(kw in _msg_lower for kw in RAG_KEYWORDS)

        if _keyword_hit:
            logger.info(f"Intent Classification: RAG (keyword match)")
            return True
        logger.info(f"Intent Classification: GENERAL (no keyword match)")
    else:
        return True  # Web search behaves like RAG intent
    return False


def missing_terms_note(missing_terms: list) -> str:
    """The prompt note for words of the question that no document contains; empty when there are none.

    The model must not quote this note, and general knowledge must be marked and short (MSI night test of 2.3.0, N41:
    "the text explicitly notes that no document contains this term", then a novel's landlord got an invented wife)."""
    return ("\nNOT IN THE DOCUMENTS (checked by StarkLLM): no document contains the word(s) "
            + ", ".join(f'"{t}"' for t in missing_terms)
            + ". Answer about them only if a document clearly covers the same thing under another name "
              "(for example \"Kfz-Versicherung\" for \"Autoversicherung\"). Otherwise say plainly, in your own words, that "
              "you did not find it in the documents; do not mention or quote this check. If you add something "
              "from general knowledge, say that it is not from the documents, keep it to one or two sentences "
              "and add no names, numbers or details you are not sure of. "
              "Never take a number from a document about something else.\n"
            if missing_terms else "")
