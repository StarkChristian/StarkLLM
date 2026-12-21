"""Passages and sources of a chat answer: citation labels, the evidence shown under the answer, the passage text
the model reads, replaced letters (moved from app/api/chat.py, issue #564)."""
import os
import re
import json
import logging
from app.services.rag_service import rag_service
from app.services import digit_notes, injected_names, ocr_numbers, picture_text, solar_hijri, source_weekdays
from app.services import untrusted
from app.services import whole_question
from app.services import named_files

logger = logging.getLogger("app.api.chat")


def _citation_filename(meta: dict) -> str:
    """The file's name as the chat gives and shows it; a name that speaks to an AI system as its placeholder (#599)."""
    return injected_names.shown(
        meta.get("file_name")
        # Files indexed before file_name was stored: drop the 8-character upload prefix ("529bb309_notes.md").
        or re.sub(r"^[0-9a-f]{8}_", "", os.path.basename(meta.get("source") or meta.get("file_path") or ""))
        or "unknown file"
    )


def _build_citation_label(r: dict) -> tuple[str, str]:
    """
    Constructs honest, verifiable citation labels for LLM context and UI headers.
    PDF: includes 1-indexed page number ('doc.pdf (Page 4)')
    DOCX: includes section heading or chunk locator ('doc.docx (Section: 'Overview', Chunk 1)')
    TXT/MD: includes chunk locator ('notes.md (Chunk 2)')
    """
    meta = r.get("metadata", {}) or {}
    filename = _citation_filename(meta)
    locator = meta.get("locator")
    if not locator:
        if "page" in meta and meta["page"] is not None:
            try:
                page_val = int(meta["page"]) + 1
                locator = f"Page {page_val}"
            except (ValueError, TypeError):
                locator = f"Page {meta['page']}"
        elif meta.get("section"):
            chunk_part = f" Chunk {meta['chunk']}" if meta.get("chunk") else ""
            locator = f"Section: '{meta['section']}'{chunk_part}"
        elif meta.get("chunk"):
            locator = f"Chunk {meta['chunk']}"
        elif r.get("id") and "_c" in str(r.get("id")):
            c_part = str(r.get("id")).split("_c")[-1]
            if c_part.isdigit():
                locator = f"Chunk {int(c_part) + 1}"

    if picture_text.read_by_model(meta, r.get("id")) and not str(locator or "").endswith("(Vision)"):
        locator = f"{locator} (Vision)" if locator else "Image (Vision)"  # indexed before the mark was part of it

    if locator:
        label = f"{filename} ({locator})"
    else:
        label = filename
    # a heading, a sheet or a chapter comes from the document: one line of a label, nothing more
    label = " ".join(untrusted.sanitize_passage(label).replace("<<<", "").replace(">>>", "").replace("`", "'").split())
    return label, label


EVIDENCE_CHARS = 700
EVIDENCE_PER_SOURCE = 3


def _sources_used(sources_json: str, answer: str, passages=None, always=(), known=(), told: str = "") -> str:
    """The saved sources of an answer: the workspace and knowledge-base sources reduced to the documents the answer
    used (services/answer_sources.py, N36); everything retrieved stays under "searched". passages: the text the
    answer was given; quotations of the answer that are not in it are listed under "unverified_quotes" (N44), only
    when the answer was given passages, and never for the texts in known (the turn's tool result). told: what the user wrote
    earlier in this chat (answer_sources.py)."""
    from app.services.answer_sources import best_guess, used_labels
    from app.services import photo_check, quote_check
    try:
        data = json.loads(sources_json)
        evidence = data.get("evidence") or []
        used = set(used_labels(answer, evidence, told))
        used |= {e.get("ui") or e.get("label") for e in evidence if e.get("file") in always}
        if not used and data.get("mode") == "documents":
            # a question about the documents keeps the document its answer shares the most with (#677)
            used = set(best_guess(answer, evidence, told))
        known = {e.get("ui") or e.get("label") for e in evidence}
        for key in ("ws", "kb"):
            listed = data.get(key) or []
            data.setdefault("searched", {})[key] = listed
            # a label that is not a retrieved passage (a summary of the whole document) stays when it was given
            data[key] = [l for l in listed if l in used or l not in known]
        data["used"] = True
        # figures read from a photo or scan: the app asks to check them (services/photo_check.py)
        pictures = photo_check.of_documents(answer, evidence, (data.get("ws") or []) + (data.get("kb") or []))
        if pictures:
            data["photo_check"] = pictures
            data["photo_unsure"] = photo_check.unsure(answer, [e for e in evidence if (e.get("ui") or e.get("label")) in used])
        # a warning about a letter that was only listed in the payment overview: shown when the answer used that letter
        # (it names it, or shares its numbers and words), not because the letter came along (kit 2.8.1, ja Q3)
        used_files = {e.get("file") for e in evidence if (e.get("ui") or e.get("label")) in used}
        waiting = [w for w in data.pop("waiting_warnings", None) or [] if w.get("file") in used_files]
        if waiting:
            data["warnings"] = list(data.get("warnings") or []) + waiting
        if passages is not None:
            # a quotation may carry the Gregorian date written behind a Solar Hijri one, or the Latin digits written
            # behind Arabic-Indic ones, for the model; or the weekday the model read in Persian (source_weekdays.py)
            passages = [p for p in passages if p]
            passages += [source_weekdays.named(p, "fa") for p in passages] if solar_hijri.is_persian(answer) else []
            data["unverified_quotes"] = quote_check.unverified(
                digit_notes.strip(solar_hijri.strip(answer)), [digit_notes.strip(solar_hijri.strip(p)) for p in passages], known)
        return json.dumps(data)
    except Exception as e:  # the sources line must never cost the answer
        logger.warning(f"sources of the answer not reduced: {e}")
        return sources_json


def _citation_evidence(results, scope: str, doc_ids: dict) -> list:
    """What the answer was built from, so the user can check it: per source label the file, the page and the passages
    (word for word). doc_ids maps a workspace file path to its document id, so the UI can open the document."""
    by_label = {}
    for r in results or []:
        meta = r.get("metadata") or {}
        if not meta:
            continue
        label, ui = _build_citation_label(r)
        page = meta.get("page")
        try:
            page = int(page) + 1 if page is not None else None
        except (TypeError, ValueError):
            page = None
        entry = by_label.get(label)
        if entry is None:
            path = meta.get("file_path") or meta.get("source") or ""
            entry = by_label[label] = {
                "label": label,
                "ui": ui,
                "file": _citation_filename(meta),
                "page": page,
                "scope": scope,
                "document_id": meta.get("document_id") if scope == "kb" else doc_ids.get(path),
                "passages": [],
                **({"read_by_model": True} if picture_text.read_by_model(meta, r.get("id")) else {}),
            }
        doubted = [n for n in ocr_numbers.of_meta(meta) if n not in entry.get("unsure", ())]
        if doubted:  # numbers that were hard to read on the scan or photo
            entry["unsure"] = entry.get("unsure", []) + doubted
        text = _strip_tool_fences(r.get("content") or "").strip()
        if text and len(entry["passages"]) < EVIDENCE_PER_SOURCE and text[:EVIDENCE_CHARS] not in entry["passages"]:
            entry["passages"].append(text[:EVIDENCE_CHARS])
    return list(by_label.values())


# Regex to strip fenced ```tool_call ... ``` blocks from retrieved document chunks.
# These blocks must never reach the LLM prompt as they could be misinterpreted as
# assistant-emitted tool calls. Assistant output is not affected (it is never
# passed through this function).
_TOOL_FENCE_RE = re.compile(
    r"```(?:tool_call)[\s\S]*?```",
    re.IGNORECASE,
)

def _strip_tool_fences(text: str) -> str:
    """What the model may read of a retrieved passage: no tool-call blocks (fenced or as tags), no chat-template markers,
    no invisible characters, no forged data markers. Document text is untrusted data (services/untrusted.py)."""
    return untrusted.sanitize_passage(_TOOL_FENCE_RE.sub("[tool_call block redacted from document]", text or ""))


_CHUNK_ID = re.compile(r"^(?P<prefix>.+_p\d+_c)(?P<n>\d+)$")


def _source_of(r) -> str:
    return str((r.get("metadata") or {}).get("source") or "")


def _solar_letter_dates(ws_results, kb_results, workspace_id: int, user_id: int) -> dict:
    """{source: date of the letter, ISO} for the documents whose passages hold a Solar Hijri date without a year: read
    from their passages, else (workspace) from the first piece of the document. No other document is looked up."""
    from app.services.dates_service import letter_date
    out = {}
    try:
        # a date a vision model read from a picture is no date of the letter to count from
        results = [r for r in list(ws_results or []) + list(kb_results or [])
                   if not picture_text.read_by_model(r.get("metadata"), r.get("id"))]
        for source in {_source_of(r) for r in results if solar_hijri.has_open_year(r.get("content") or "")} - {""}:
            own = [r for r in results if _source_of(r) == source]
            found = next(filter(None, (letter_date(r.get("content") or "") for r in own)), None)
            if not found and own[0] in (ws_results or []):
                stem = re.sub(r"(?:_p\d+)?_c\d+$", "", str(own[0].get("id") or ""))
                got = rag_service.get_or_create_collection(workspace_id, user_id).get(
                    ids=[f"{stem}{n}" for n in ("_p0_c0", "_p1_c0", "_c0")], include=["documents"])
                found = letter_date("\n".join(got.get("documents") or []))
            if found:
                out[source] = found
    except Exception as e:  # without the letter's date the year stays open; never block an answer
        logger.warning(f"letter dates for Solar Hijri dates skipped: {e}")
    return out


def _answers_whole(summary_sources, ws_results, message: str) -> bool:
    """The answer reads whole documents: their layered summaries, the whole workspace (retrieval_plan.py), or the
    passages of a question about the documents as a whole. "No good source" never leaves those out (MSI, 12 Dec 2026:
    "brief summary of my documents" shares no topic word with a rent contract, and the model got none of the four
    documents it had been sent whole)."""
    if summary_sources or any(r.get("_whole_workspace") for r in ws_results or []):
        return True
    # all the documents, not one the question names ("What is the letter 10-jobcenter about?": its passages stay anyway)
    return bool(ws_results and whole_question.is_summary_question(message) and not named_files.named(
        message, {_citation_filename(r.get("metadata") or {}) for r in ws_results}))


def _passage_text(r, written: dict) -> str:
    """A passage as the model reads it: cleaned, and the Solar Hijri dates converted (services/solar_hijri.py). What a
    vision model wrote about a picture says so first (services/picture_text.py). Numbers in Arabic-Indic and Persian
    digits get their Latin form next to them."""
    text = solar_hijri.annotate(_strip_tool_fences(r.get("for_model") or r["content"]), written.get(_source_of(r)))
    text = digit_notes.annotate(text)  # "\u0661\u0662\u0660\u0660 (1200)": small models misread these digits (services/digit_notes.py)
    if picture_text.read_by_model(r.get("metadata"), r.get("id")):
        return f"{picture_text.MODEL_NOTE}\n{text}"
    return text


def _letter_texts(col, sources) -> dict:
    """{source: whole text of the letter, from its passages in their order}; "" for a book or report, which is not judged
    as one letter."""
    from app.services.facts_service import is_long_document
    rows, out = {}, {}
    got = col.get(where={"source": {"$in": sorted(sources)}}, include=["documents", "metadatas"])
    for text, meta in zip(got.get("documents") or [], got.get("metadatas") or []):
        rows.setdefault((meta or {}).get("source"), []).append((text or "", meta or {}))
    for source, found in rows.items():
        found.sort(key=lambda r: (r[1].get("page") or 0, r[1].get("chunk") or 0))
        pages = {}
        for text, meta in found:
            pages.setdefault((meta.get("page") or 0) + 1, []).append(text)
        out[source] = "" if is_long_document({n: "\n".join(t) for n, t in pages.items()}) else "\n".join(t for t, _ in found)
    return out


def _mark_replaced(results, workspace_id: int, user_id: int):
    """Letters a later letter of the same sender replaces ("ersetzt die Abrechnung vom 20.10.2026", "annule et remplace
    la facture n° FB-2611-30482") are marked, and the replacing letter is added when it was not retrieved, so the
    answer uses the valid one. Decided per letter, from its whole text ("replaced_text"): decided per passage, only the
    one with the number and the amount was left out, and of a letter the question named the address and the bank account
    remained ("06 names no amount and no date"). A list of several bills (a statement, a reminder) is no such letter: only
    its passage is judged, as before. Returns the new list."""
    from app.services.corrections import INDEX_WORDS, correction, letter, lists_several, replaces, replaces_passage
    if not results:
        return results
    try:
        col = rag_service.get_or_create_collection(workspace_id, user_id)
        got = col.get(where_document={"$or": [{"$contains": w} for w in INDEX_WORDS]},
                      include=["documents", "metadatas"], limit=50)
        replacing = [{"id": cid, "content": text, "metadata": meta or {}}
                     for cid, text, meta in zip(got.get("ids") or [], got.get("documents") or [], got.get("metadatas") or [])
                     if correction(text) and not picture_text.read_by_model(meta, cid)]  # no letter is void by a model's reading
        if not replacing:
            return results
        texts = _letter_texts(col, {_source_of(r) for r in results + replacing} - {""})

        def newer_than(source, passage):
            """(the correction that replaces this letter, whether the whole letter is replaced)"""
            whole = texts.get(source) or ""
            for n in replacing:
                other = texts.get(_source_of(n)) or n["content"]
                if _source_of(n) == source:
                    continue
                if whole and not lists_several(whole, other):
                    if replaces(letter(other), letter(whole)):
                        return n, True
                elif replaces_passage(n["content"], passage):
                    return n, False
            return None, False

        out, have, decided = list(results), {_source_of(r) for r in results}, {}
        for r in results:
            source = _source_of(r)
            newer, whole = decided.get(source) or newer_than(source, r.get("content") or "")
            if not newer:
                continue
            r["replaced_by"] = _citation_filename(newer["metadata"])
            if whole:
                decided[source] = newer, True
                r["replaced_text"] = texts[source]
            if _source_of(newer) not in have:
                out.insert(0, dict(newer))
                have.add(_source_of(newer))
        return out
    except Exception as e:  # never block an answer
        logger.warning(f"replaced-letter check skipped: {e}")
        return results


DATES_IN_PROMPT = 25
