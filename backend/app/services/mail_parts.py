"""The parts of a mail: attachments, file names, header text and dates. Shared by the IMAP import of letters
(attachments only, the text of a mail is never stored there) and by saved .eml files (mail_files.py). Only the Python
standard library; nothing here opens a connection."""
import os
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Iterator, Optional, Tuple

from app.services import untrusted

# what is imported: PDF, pictures and Word, the same types the upload accepts for them
ATTACHMENT_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".docx"}
MIME_EXTENSIONS = {
    "application/pdf": ".pdf", "image/png": ".png", "image/jpeg": ".jpg", "image/jpg": ".jpg", "image/webp": ".webp",
    "image/tiff": ".tif",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
}
MAX_ATTACHMENT_BYTES = 100 * 1024 * 1024  # the upload limit

def clean_text(value: Optional[str], limit: int = 300) -> str:
    """Untrusted header text for showing: invisible and control characters removed, one line, shortened."""
    if not value:
        return ""
    text, _ = untrusted.strip_invisible(str(value))
    text = re.sub(r"[\x00-\x1f\x7f-\x9f]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()[:limit]


def _header_date(value) -> Optional[datetime]:
    try:
        d = parsedate_to_datetime(str(value))
    except (TypeError, ValueError, IndexError):
        return None
    if d is None:
        return None
    return d.astimezone(timezone.utc).replace(tzinfo=None) if d.tzinfo else d


def safe_filename(name: Optional[str], ext: str, when: Optional[datetime]) -> str:
    base = clean_text(name or "", 150)
    base = base.replace("\\", "/").split("/")[-1].strip(" .")
    base = re.sub(r'[<>:"|?*]', "_", base)
    if not base:
        base = f"mail-attachment-{(when or datetime.utcnow()).strftime('%Y-%m-%d')}{ext}"
    if not base.lower().endswith(ext) and os.path.splitext(base)[1].lower() not in ATTACHMENT_EXTENSIONS:
        base += ext
    return base[:160]


MAX_NESTED_MAILS = 3   # a forwarded mail inside a mail is opened; deeper than this its parts are left out


def _leaves(part, in_related: bool = False, nested: int = 0):
    """The parts of a mail that are no containers. A mail attached to the mail (message/rfc822, a forwarded one) is
    opened too, up to MAX_NESTED_MAILS deep, so a file of mails inside mails cannot make the reading go on and on."""
    if part.get_content_type() == "message/rfc822":
        nested += 1
        if nested > MAX_NESTED_MAILS:
            return
    if part.is_multipart():
        related = in_related or part.get_content_subtype() == "related"
        for sub in part.iter_parts():
            yield from _leaves(sub, related, nested)
    else:
        yield part, in_related


def attachments(msg, extensions=None) -> Iterator[Tuple[str, str, bytes]]:
    """(file name, extension, bytes) of every PDF, picture and Word file of a mail (or of the given extensions). The
    text of the mail, pictures that belong to the text (with a Content-ID in the HTML of the mail, or inline: logos,
    signatures) and other types are left out."""
    wanted = ATTACHMENT_EXTENSIONS if extensions is None else extensions
    for part, in_related in _leaves(msg):
        disposition = part.get_content_disposition()
        try:
            name = part.get_filename()
        except Exception:
            name = None
        ctype = (part.get_content_type() or "").lower()
        ext = os.path.splitext(name or "")[1].lower()
        if ext not in wanted:
            ext = MIME_EXTENSIONS.get(ctype, "") if not name or ext in ("", ".bin") else ""
        if ext not in wanted:
            continue
        if ext not in (".pdf", ".docx") and part.get("Content-ID") and (in_related or disposition != "attachment"):
            continue              # a picture inside the text of the mail (logo, signature)
        if disposition != "attachment" and not name and ext not in (".pdf", ".docx"):
            continue              # a picture without a name is part of the text of the mail
        try:
            payload = part.get_payload(decode=True)
        except Exception:
            payload = None
        if not payload:
            continue
        yield name or "", ext, payload


def _looks_right(ext: str, data: bytes) -> bool:
    head = data[:1024]
    if ext == ".pdf":
        return b"%PDF" in head
    if ext == ".docx":
        return head.startswith(b"PK")
    if ext == ".png":
        return head.startswith(b"\x89PNG")
    if ext in (".jpg", ".jpeg"):
        return head.startswith(b"\xff\xd8")
    if ext in (".tif", ".tiff"):
        return head[:4] in (b"II*\x00", b"MM\x00*")
    if ext == ".webp":
        return head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    return False
