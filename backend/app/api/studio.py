import os
import json
import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from app.core.user_error import UserError
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db import models
from app.core.config import settings
from app.api.auth import get_current_user
from app.services.llm_service import llm_service, local_or_default, LLMBackendError
from app.services.language_detect import language_of
from app.services.locale_rules import language_name, LANGUAGE_NAMES
from app.services import vault
from app.services import household
from app.services import untrusted
from app.services import digit_notes

router = APIRouter()
logger = logging.getLogger(__name__)

class SynthesizeStudioRequest(BaseModel):
    type: str  # "podcast" | "briefing" | "study_guide" | "comparison"
    model: Optional[str] = None
    focus: Optional[str] = None
    language: Optional[str] = None  # the interface language ("de", "en"): the result is written in it

# Files that are plain text. Everything else (images, Word, Excel, ...) is read only through the text
# StarkLLM extracted when it indexed the file: reading an image as text gave the model JPEG bytes.
TEXT_FILES = {"txt", "md", "markdown", "csv", "tsv", "json", "xml", "log", "html", "htm", "yaml", "yml",
              "ini", "cfg", "toml"}
# Headings the prompts name, per language: told to "translate the headings", a 27B model still kept them English.
# A language without an entry here still gets the instruction to translate them. To add one, add a block like "de".
HEADINGS = {
    "de": {
        "# Executive Summary": "# Zusammenfassung",
        "## Strategic Highlights & Core Discoveries": "## Wichtigste Punkte",
        "## Risk Assessment & Critical Assumptions": "## Risiken und Annahmen",
        "## Recommended Decisions & Action Items": "## Empfohlene Entscheidungen und nächste Schritte",
        "an Executive Synthesis": "a summary headed 'Zusammenfassung'",
        "Key Divergences / Synergies": "a section headed 'Unterschiede und Gemeinsamkeiten'",
    },
    "fr": {
        "# Executive Summary": "# Synthèse",
        "## Strategic Highlights & Core Discoveries": "## Points essentiels",
        "## Risk Assessment & Critical Assumptions": "## Risques et hypothèses",
        "## Recommended Decisions & Action Items": "## Décisions recommandées et prochaines étapes",
        "an Executive Synthesis": "a summary headed 'Synthèse'",
        "Key Divergences / Synergies": "a section headed 'Différences et points communs'",
    },
}


def _localized(prompt: str, language: Optional[str]) -> str:
    for english, translated in HEADINGS.get((language or "").lower()[:2], {}).items():
        prompt = prompt.replace(english, translated)
    return prompt


def _document_text(collection, doc) -> str:
    """The text of one document: the pieces made when it was indexed (with OCR for images and scans), else
    the PDF text or the file itself if it is plain text. Never the raw bytes of a binary file."""
    if collection is not None:
        try:
            from app.services import picture_text
            got = collection.get(where={"source": doc.filepath}, include=["documents", "metadatas"])
            metas = got.get("metadatas") or [{}] * len(got.get("documents") or [])
            text = "\n".join((f"{picture_text.MODEL_NOTE}\n{d}" if picture_text.read_by_model(m) else d)
                             for d, m in zip(got.get("documents") or [], metas) if d)
            if text.strip():
                return text
        except Exception as e:
            logger.warning(f"Studio: indexed text of {doc.filename} not readable: {e}")
    if not doc.filepath or not os.path.exists(doc.filepath):
        return ""
    ext = (doc.file_type or os.path.splitext(doc.filepath)[1]).lower().strip(".")
    if ext == "pdf":
        try:
            from app.services import pdf_reader
            with vault.plain_path(doc.filepath) as readable, pdf_reader.open(readable) as pdf:
                return "\n".join(pdf[p].text() for p in range(min(len(pdf), 15)))
        except Exception as e:
            logger.warning(f"Studio: PDF {doc.filename} not readable: {e}")
            return ""
    if ext in TEXT_FILES:
        return vault.read_text(doc.filepath, encoding="utf-8")[:8000]
    return ""


def _extract_workspace_context(db: Session, workspace_id: int, user_id: int, max_chars: int = 14000) -> str:
    """Text of the workspace's documents, every document with a fair share of max_chars."""
    docs = db.query(models.Document).filter(
        models.Document.workspace_id == workspace_id,
        models.Document.status == models.DocStatus.INDEXED
    ).all()

    if not docs:
        docs = db.query(models.Document).filter(
            models.Document.workspace_id == workspace_id
        ).all()

    if not docs:
        raise UserError("studio_no_documents", 
            status_code=400,
            detail="No documents found in this workspace. Upload documents before generating studio overviews."
        )

    try:
        from app.services.rag_service import rag_service
        collection = rag_service.get_or_create_collection(workspace_id, user_id)
    except Exception as e:
        logger.warning(f"Studio: workspace collection not available: {e}")
        collection = None

    from app.services import solar_hijri
    from app.services.dates_service import letter_date
    # Before, the first three or four documents filled the budget and the rest were left out.
    share = min(4000, max(600, max_chars // len(docs)))
    context_parts = []
    for doc in docs:
        try:
            raw_text = _document_text(collection, doc)
            # Solar Hijri dates are converted for the model; the letter's date is read while the lines stand
            written = letter_date(raw_text) if solar_hijri.has_open_year(raw_text) else None
            clean_text = digit_notes.annotate(solar_hijri.annotate(" ".join(raw_text.split())[:share], written))
        except Exception as e:
            logger.warning(f"Error extracting context for {doc.filename}: {e}")
            continue
        if clean_text:
            context_parts.append(f"=== Document: {doc.filename} ===\n{clean_text}\n")

    if not context_parts:
        raise UserError("studio_no_text", 
            status_code=400,
            detail="Unable to extract readable text from workspace documents."
        )

    return "\n\n".join(context_parts)


_CODES = {name: code for code, name in reversed(list(LANGUAGE_NAMES.items()))}


def _request_language(focus: Optional[str], language: Optional[str]) -> Optional[str]:
    """The language the result is written in: that of the user's own request, else the interface's (S15: a Persian
    request in an English interface was ignored: the prompt asked for English, and the request stood in front of 14,000
    characters of documents)."""
    return _CODES.get(language_of(focus or "") or "") or language


def _request_note(focus: Optional[str]) -> str:
    """The user's own request, behind the documents, where the model reads it last."""
    focus = " ".join((focus or "").split())[:2000]
    if not focus:
        return ""
    return (f"\n\nTHE READER'S OWN REQUEST (do this; it comes before the general outline, and what it asks about is the main "
            f"subject; if the documents do not answer it, say so): {focus}\n")


def _ground_rules(language: Optional[str]) -> str:
    """Appended to every studio prompt: the answer language, today's date, no invented facts."""
    from datetime import date
    lang = language_name(language)
    write_in = (f"Write all text for the reader in {lang}, also when the documents are in another language; "
                "translate the section headings given above too (keep JSON keys as given)."
                if lang else "Write in the language of the documents.")
    return (f"\n\nToday is {date.today().isoformat()}. {write_in} Use only names, numbers and dates that appear in "
            "the source documents; never invent a date, author or recipient. If a document's text is empty or "
            "unreadable, leave it out without comment.")


def _local_model(name: Optional[str]) -> str:
    """"Made by AI on this PC": the whole workspace goes only to a model of this PC, not to an Ollama cloud model the
    user may have picked in the chat (the account's model)."""
    try:
        return local_or_default(name or settings.DEFAULT_TEXT_MODEL)
    except LLMBackendError as e:
        raise HTTPException(status_code=e.http_status, detail=str(e))


@router.post("/{workspace_id}/synthesize")
def synthesize_studio(
    workspace_id: int,
    req: SynthesizeStudioRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    AI Studio Synthesizer (Offline-first):
    Generates Podcast Audio Overviews, Executive Briefings, Study Guides & Quizzes,
    or Comparative Matrices directly from workspace documents.
    """
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id,
        household.ws_visible(current_user.id)
    ).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")

    target_model = _local_model(req.model or current_user.default_model)
    context_corpus = _extract_workspace_context(db, workspace_id, current_user.id)
    data = untrusted.data_block(context_corpus)

    request_note = _request_note(req.focus)
    write_in = _request_language(req.focus, req.language)

    if req.type == "podcast":
        system_prompt = (
            "You are an award-winning podcast producer and AI research analyst. "
            "You transform dense technical or business documents into an engaging, natural, "
            "conversational Audio Overview between two insightful hosts: "
            "Alex (curious, analytical, frames the big picture) and "
            "Taylor (sharp, grounded, dives into key evidence and practical implications).\n\n"
            "Rules for Dialogue:\n"
            "- Make it sound completely authentic, engaging, and dynamic.\n"
            "- Start with an energetic greeting and preview the topic.\n"
            "- Have hosts naturally build on each other's points, ask clarifying questions, and use conversational transitions.\n"
            "- Strictly ground all facts in the provided source documents. Do not hallucinate external facts.\n"
            "- Produce exactly 8 to 14 dialogue turns.\n"
            "- Output MUST be pure JSON with no markdown wrapping or preamble, matching this exact schema:\n"
            "{\n"
            '  "title": "Title of Podcast Episode",\n'
            '  "summary": "Brief 2-sentence episode summary",\n'
            '  "dialogue": [\n'
            '    {"speaker": "Alex", "text": "..."},\n'
            '    {"speaker": "Taylor", "text": "..."}\n'
            "  ]\n"
            "}"
        )
        user_prompt = (
            f"Here are the source documents:\n\n{data}\n\n"
            f"{request_note}Generate the conversational 2-host audio overview script in pure JSON now:"
        )

    elif req.type == "briefing":
        system_prompt = (
            "You are a top-tier management consultant and technical strategist. "
            "Synthesize the provided documents into a high-impact, professional Executive Briefing. "
            "Use clear Markdown formatting with sections: \n"
            "# Executive Summary\n"
            "## Strategic Highlights & Core Discoveries\n"
            "## Risk Assessment & Critical Assumptions\n"
            "## Recommended Decisions & Action Items\n"
            "Ground every insight strictly in the source documents with specific references."
        )
        user_prompt = (
            f"Source Documents:\n\n{data}\n\n"
            f"{request_note}Generate the comprehensive Executive Briefing now:"
        )

    elif req.type == "study_guide":
        system_prompt = (
            "You are an expert educator and research mentor. "
            "Create a master Study Guide and Interactive Quiz based on the provided documents.\n"
            "Output MUST be pure JSON matching this schema:\n"
            "{\n"
            '  "title": "Master Study Guide",\n'
            '  "overview": "Comprehensive overview paragraph",\n'
            '  "concepts": [\n'
            '    {"name": "Concept Name", "definition": "Clear concise definition grounded in text"}\n'
            '  ],\n'
            '  "quiz": [\n'
            '    {"question": "Insightful question testing understanding", "answer": "Detailed answer citing evidence from the text"}\n'
            '  ]\n'
            "}"
        )
        user_prompt = (
            f"Source Documents:\n\n{data}\n\n"
            f"{request_note}Generate the Study Guide and Quiz JSON now:"
        )

    elif req.type == "comparison":
        system_prompt = (
            "You are an analytical research scientist. "
            "Compare and contrast the themes, methodologies, viewpoints, and data across the provided workspace documents. "
            "Provide a structured Markdown output with an Executive Synthesis, a detailed Markdown comparison table, "
            "and Key Divergences / Synergies."
        )
        user_prompt = (
            f"Source Documents:\n\n{data}\n\n"
            f"{request_note}Generate the Comparative Analysis now:"
        )
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported studio synthesis type: {req.type}")

    system_prompt = _localized(system_prompt, write_in) + _ground_rules(write_in) + "\n" + untrusted.UNTRUSTED_RULE
    from app.services import solar_hijri
    if solar_hijri.annotated(context_corpus):
        system_prompt += "\n" + solar_hijri.RULE

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]

    try:
        response = llm_service.generate_chat(
            model=target_model,
            messages=messages,
            stream=False,
            options={"temperature": 0.4, "top_p": 0.9}
        )

        reply_content = response.get("message", {}).get("content", "").strip()

        # Handle JSON parsing for podcast and study_guide
        if req.type in ("podcast", "study_guide"):
            # Strip markdown json codeblocks if returned
            clean_json = reply_content
            if "```json" in clean_json:
                clean_json = clean_json.split("```json", 1)[1].split("```", 1)[0].strip()
            elif "```" in clean_json:
                clean_json = clean_json.split("```", 1)[1].split("```", 1)[0].strip()

            try:
                parsed_data = json.loads(clean_json)
                return {
                    "type": req.type,
                    "model": target_model,
                    "data": parsed_data
                }
            except Exception as json_err:
                logger.warning(f"Could not parse LLM output as JSON ({json_err}). Returning raw text.")
                return {
                    "type": req.type,
                    "model": target_model,
                    "raw": reply_content
                }
        else:
            return {
                "type": req.type,
                "model": target_model,
                "content": reply_content
            }

    except Exception as e:
        logger.error(f"Studio generation failed: {e}", exc_info=True)
        raise UserError("studio_failed", status_code=500, detail=f"Studio synthesis failed: {str(e)}", params={"error": f'{str(e)}'})
