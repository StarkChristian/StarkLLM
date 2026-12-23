"""Saved e-mails as documents (owner's choice of 29 Nov): an .eml file the user adds to a workspace.

The mail becomes one document: sender, recipients, date, subject and the text of the mail are read and indexed, so the
user can ask about it and draft a reply with the reply-letter feature like for any letter. Its attachments become
documents of their own ("child documents", documents.parent_id = the mail), read by the normal upload pipeline
(protection at rest, duplicate check, OCR, facts, the checks for scams and for notes to the AI).

Only the Python standard library (email) is used. Outlook's .msg files are not read: that would need an extra package
(extract_msg) that StarkLLM does not have; Outlook can save a mail as .eml ("Save as", or drag it to a folder in
newer versions).

This is different from "Letters from e-mail" (mail_parts.py), which fetches the attachments of new mails from a mail
server and never stores the text of a mail: here the user chose this one mail, and its text is what they ask about.
Nothing is sent anywhere, the file is only read on this PC.
"""
import email
import email.utils
import os
import re
from email import policy
from typing import Callable, Dict, Iterator, List, Tuple

from app.services import mail_parts

MAIL_EXTENSIONS = {".eml"}
# what becomes a child document: what the upload accepts for letters and office files
ATTACHMENT_EXTENSIONS = mail_parts.ATTACHMENT_EXTENSIONS | {".xlsx", ".pptx", ".txt", ".csv", ".md"}
TEXT_EXTENSIONS = {".txt", ".csv", ".md"}
MAX_ATTACHMENTS = 50
MAX_ATTACHMENT_BYTES = mail_parts.MAX_ATTACHMENT_BYTES
MAX_BODY_CHARS = 400_000
MAX_ADDRESSES = 50


def is_mail(filename: str) -> bool:
    """Whether a file name is that of a saved mail (".eml")."""
    return os.path.splitext(os.path.basename(filename or "").lower())[1] in MAIL_EXTENSIONS


def _message(data: bytes):
    return email.message_from_bytes(data or b"", policy=policy.default)


def _header(msg, name: str, limit: int = 300) -> str:
    try:
        return mail_parts.clean_text(str(msg.get(name) or ""), limit)
    except Exception:   # a broken header must not stop the reading of the mail
        return ""


def _addresses(msg, name: str) -> str:
    try:
        values = msg.get_all(name) or []
    except Exception:
        return ""
    found = email.utils.getaddresses([str(v) for v in values])[:MAX_ADDRESSES]
    out = []
    for real, addr in found:
        real, addr = mail_parts.clean_text(real, 120), mail_parts.clean_text(addr, 200)
        if real and addr:
            out.append(f"{real} <{addr}>")
        elif addr or real:
            out.append(addr or real)
    return ", ".join(out)


def _body(msg) -> str:
    """The text of the mail: the plain-text part, else the HTML part as text (hidden parts left out and named, like
    for an HTML file)."""
    part = None
    try:
        part = msg.get_body(preferencelist=("plain", "html"))
    except Exception:
        part = None
    if part is None:
        return ""
    try:
        content = part.get_content()
    except Exception:
        try:
            content = (part.get_payload(decode=True) or b"").decode("utf-8", "replace")
        except Exception:
            return ""
    if not isinstance(content, str):
        return ""
    if part.get_content_type() == "text/html":
        from app.services.rag_service import HTMLTextExtractor
        extractor = HTMLTextExtractor()
        extractor.feed(content)
        content = extractor.text_with_note()
    content = content.replace("\r\n", "\n").replace("\r", "\n")
    content = re.sub(r"\n{3,}", "\n\n", content)
    return content.strip()[:MAX_BODY_CHARS]


def _looks_right(ext: str, data: bytes) -> bool:
    if ext in (".xlsx", ".pptx"):
        return data[:2] == b"PK"
    if ext in TEXT_EXTENSIONS:
        return b"\x00" not in data[:4096]
    return mail_parts._looks_right(ext, data)


def attachments(msg) -> Iterator[Tuple[str, str, bytes]]:
    """(file name, extension, bytes) of the attachments that become documents. Pictures inside the text (logos,
    signatures) and other file types are left out."""
    count = 0
    for name, ext, payload in mail_parts.attachments(msg, ATTACHMENT_EXTENSIONS):
        if count >= MAX_ATTACHMENTS:
            return
        if len(payload) > MAX_ATTACHMENT_BYTES or not _looks_right(ext, payload):
            continue
        count += 1
        yield name, ext, payload


def read(data: bytes) -> Dict:
    """What a saved mail says: sender, to, cc, date (as written, and ISO), subject, text and the names of its
    attachments."""
    msg = _message(data)
    when = mail_parts._header_date(msg.get("Date")) if msg.get("Date") else None
    names = []
    for name, ext, _ in attachments(msg):
        names.append(mail_parts.safe_filename(name, ext, when))
    return {
        "from": _addresses(msg, "From"),
        "to": _addresses(msg, "To"),
        "cc": _addresses(msg, "Cc"),
        "date": _header(msg, "Date", 100),
        "date_iso": when.isoformat() if when else None,
        "subject": _header(msg, "Subject"),
        "body": _body(msg),
        "attachments": names,
    }


def text(mail: Dict) -> str:
    """The mail as the text that is indexed and shown in the viewer: the head lines, then the text of the mail."""
    lines = [f"From: {mail['from']}" if mail["from"] else None,
             f"To: {mail['to']}" if mail["to"] else None,
             f"Cc: {mail['cc']}" if mail["cc"] else None,
             f"Date: {mail['date']}" if mail["date"] else None,
             f"Subject: {mail['subject']}" if mail["subject"] else None,
             f"Attachments: {', '.join(mail['attachments'])}" if mail["attachments"] else None]
    head = "\n".join(line for line in lines if line)
    return (head + "\n\n" + mail["body"]).strip()


def files(data: bytes) -> List[Tuple[str, bytes]]:
    """(safe file name, bytes) of the attachments that become child documents."""
    msg = _message(data)
    when = mail_parts._header_date(msg.get("Date")) if msg.get("Date") else None
    return [(mail_parts.safe_filename(name, ext, when), payload) for name, ext, payload in attachments(msg)]


def store_attachments(mail_doc_id: int, workspace_id: int, user_id: int, file_path: str, store: Callable) -> List[int]:
    """Background job after a mail was added: its attachments become documents with parent_id = the mail. A
    duplicate (the same file is already in the workspace) is linked to the mail too, unless it belongs to another
    mail. store: the upload pipeline for bytes (api/documents.store_document_bytes; this layer does not import the
    API). An attachment is never opened as a mail again (.eml is no attachment type): mails are read one level deep.
    Returns the ids of the child documents."""
    import logging
    from app.db import models
    from app.db.session import SessionLocal
    from app.services import vault

    logger = logging.getLogger(__name__)
    try:
        with vault.plain_path(file_path) as readable, open(readable, "rb") as f:
            data = f.read()
        found = files(data)
    except Exception as e:
        logger.warning(f"Attachments of mail document {mail_doc_id} not read: {e}")
        return []
    data = None
    out = []
    for name, payload in found:
        db = SessionLocal()
        try:
            if db.query(models.Document.id).filter(models.Document.id == mail_doc_id).first() is None:
                return out           # the mail was deleted meanwhile
            doc, _ = store(db, workspace_id, user_id, name, payload, parent_id=mail_doc_id)
            out.append(doc.id)
        except Exception as e:
            logger.warning(f"An attachment of mail document {mail_doc_id} was not added: {e}")
        finally:
            db.close()
    return out
