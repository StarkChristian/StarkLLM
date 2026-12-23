"""What a file is, by its first bytes and not by its name.

A PDF saved as letter.txt was read as text: its raw bytes went into the search, it was announced as ready, and the real
PDF was then refused as a duplicate (test of 1 December). Now a file is read as what it is; a file that is no document at
all (a program, an archive, unknown bytes) is refused with a reason the app shows in the user's language.

    extension_of(path, ".txt")   -> ".pdf"      how to read the file; raises NotADocument
"""
import contextlib
import logging
import os
import shutil
import tempfile
import unicodedata
import zipfile
from typing import Optional

logger = logging.getLogger(__name__)

HEAD = 4096
OFFICE = {"word/document.xml": ".docx", "xl/workbook.xml": ".xlsx", "ppt/presentation.xml": ".pptx"}
ZIPPED = {".docx", ".xlsx", ".pptx", ".epub"}
TEXT = {".txt", ".md", ".markdown", ".csv", ".json", ".xml", ".log", ".html"}
PICTURES = {".png": ".png", ".jpg": ".jpg", ".jpeg": ".jpg", ".webp": ".webp", ".tif": ".tiff", ".tiff": ".tiff"}


class NotADocument(ValueError):
    """The file is no document that can be read; the text is the reason (frontend utils/indexingError.js)."""


PROGRAM = "This file is a program, not a document, so it was not read."
ARCHIVE = "This file is an archive. Unpack it and add the documents in it."
OLD_OFFICE = ("This file is protected with a password or saved in an old Office format. Save a copy without the password as "
              ".docx, .xlsx or .pptx and add it again.")
PICTURE = "This kind of picture cannot be read. Save it as JPG or PNG and add it again."
NO_TEXT = "This file has no readable text; it is not the kind of file its name says."


def _zip_kind(path: str) -> str:
    """The kind of a ZIP file, by what is in it; "zip" when it is no document, "" when it is damaged."""
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            for name, ext in OFFICE.items():
                if name in names:
                    return ext
            if "META-INF/container.xml" in names:
                return ".epub"
            if "[Content_Types].xml" in names:
                return ""                                  # an Office file without its main part
            return "zip"
    except (zipfile.BadZipFile, OSError, ValueError, RuntimeError, NotImplementedError):
        return ""


def _is_text(head: bytes, whole: bool) -> bool:
    """Whether the bytes are text in UTF-8, or in a one-byte code: no control characters."""
    if head.startswith((b"\xff\xfe", b"\xfe\xff")):
        return True                                        # UTF-16 with its mark
    try:
        text = head.decode("utf-8")
    except UnicodeDecodeError as e:
        text = head.decode("cp1252", "replace") if whole or e.start < len(head) - 4 else head[:e.start].decode("utf-8")
    bad = sum(1 for c in text if unicodedata.category(c) in ("Cc", "Cn") and c not in "\n\r\t\f\x0b\x1a\x1b" or c == "\ufffd")
    return bad <= len(text) // 200


def sniff(path: str) -> str:
    """What the bytes of a (readable) file are: an extension ('.pdf', '.docx', '.png', '.html', ...), 'text', 'program',
    'archive', 'old-office', 'picture' (one that is not read), 'binary', or '' for an empty or damaged one."""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        head = f.read(HEAD)
    if not head:
        return ""
    start = head.lstrip(b"\xef\xbb\xbf \t\r\n")
    if start.startswith(b"%PDF-"):
        return ".pdf"
    if head.startswith(b"PK\x03\x04"):
        return {"zip": "archive"}.get(_zip_kind(path), _zip_kind(path))
    if head.startswith((b"PK\x05\x06", b"PK\x07\x08", b"\x1f\x8b", b"7z\xbc\xaf\x27\x1c", b"Rar!\x1a\x07", b"BZh", b"\xfd7zXZ\x00")):
        return "archive"
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return "old-office"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if head.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        return ".webp"
    if head.startswith((b"II*\x00", b"MM\x00*")):
        return ".tiff"
    if head.startswith((b"GIF87a", b"GIF89a")) or (head.startswith(b"BM") and len(head) > 26 and head[14:18] in (
            b"\x28\x00\x00\x00", b"\x7c\x00\x00\x00", b"\x6c\x00\x00\x00", b"\x0c\x00\x00\x00")):
        return "picture"
    if head[4:8] == b"ftyp" and head[8:12] in (b"heic", b"heix", b"hevc", b"mif1", b"msf1", b"avif"):
        return "picture"
    if head.startswith((b"\x7fELF", b"\xfe\xed\xfa\xce", b"\xfe\xed\xfa\xcf", b"\xce\xfa\xed\xfe", b"\xcf\xfa\xed\xfe",
                        b"\xca\xfe\xba\xbe")):
        return "program"
    if head.startswith(b"MZ") and not _is_text(head, size <= HEAD):
        return "program"
    if not _is_text(head, size <= HEAD):
        return "binary"
    low = start[:300].lower()
    if low.startswith((b"<!doctype html", b"<html")):
        return ".html"
    return "text"


REFUSED = {"program": PROGRAM, "archive": ARCHIVE, "old-office": OLD_OFFICE, "picture": PICTURE}


def extension_of(path: str, ext: str) -> str:
    """How to read the file: its extension, or that of what it really is. Raises NotADocument."""
    ext = (ext or "").lower()
    if ext and not ext.startswith("."):
        ext = "." + ext
    if ext not in TEXT | ZIPPED | set(PICTURES) | {".pdf"}:
        return ext                                         # recordings and others: their own readers decide
    if ext == ".pdf":
        with open(path, "rb") as f:
            if b"%PDF-" in f.read(1024):                   # a PDF may have something in front of it
                return ext
    kind = sniff(path)
    if kind in REFUSED:
        raise NotADocument(REFUSED[kind])
    if kind == "binary":
        # a PDF, Office file or picture that is damaged: its reader says so. Text it is not.
        if ext in TEXT:
            raise NotADocument(NO_TEXT)
        return ext
    if kind in ("", "text"):
        if kind == "text" and ext not in TEXT:
            return ".txt"
        return ext
    if kind == ".html":
        return ext if ext in TEXT else ".html"
    if PICTURES.get(ext, ext) == PICTURES.get(kind, kind):
        return ext
    return kind


def misnamed(path: str) -> bool:
    """Whether the content of a stored file is not what its extension says: an older version read it as something else."""
    ext = os.path.splitext(path)[1].lower()
    try:
        return extension_of(path, ext) != ext
    except NotADocument:
        return True
    except OSError:
        return False


def _utf16(path: str) -> Optional[str]:
    with open(path, "rb") as f:
        mark = f.read(2)
    return "utf-16" if mark in (b"\xff\xfe", b"\xfe\xff") else None


@contextlib.contextmanager
def readable_as(path: str, ext: str, temp_dir: str):
    """(path, extension) to read the file with. A reader that goes by the name, and text in UTF-16, get a temporary copy
    (removed afterwards); the file itself is not changed."""
    real = extension_of(path, ext)
    code = _utf16(path) if real in TEXT else None
    if real == (ext or "").lower() and not code:
        yield path, real
        return
    folder = tempfile.mkdtemp(dir=temp_dir)
    try:
        copy = os.path.join(folder, "file" + real)
        if code:
            with open(path, encoding=code, errors="replace") as src, open(copy, "w", encoding="utf-8") as dst:
                shutil.copyfileobj(src, dst)
        else:
            shutil.copyfile(path, copy)
        yield copy, real
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def as_what_it_is(file_path: str, ext: str):
    """(path, extension) of a saved copy (an upload, maybe protected): a file that is not what its name says gets the
    extension of what it is, so it is read and shown as that. One that is no document keeps its name and fails with
    the reason when it is read."""
    from app.services import vault
    ext = (ext or "").lower().lstrip(".")
    try:
        with vault.plain_path(file_path) as readable:
            real = extension_of(readable, "." + ext).lstrip(".")
    except (NotADocument, OSError):
        return file_path, ext
    if real == ext:
        return file_path, ext
    new_path = os.path.splitext(file_path)[0] + "." + real
    if os.path.exists(new_path):
        new_path = file_path + "." + real
    os.rename(file_path, new_path)
    logger.info(f"A file named .{ext} is a .{real} and is read as that")
    return new_path, real


def stored_misread(path: str) -> bool:
    """An older version read this saved copy (maybe protected) as something else than it is (a PDF named .txt): what is
    in the search is not its content, so it does not stand for the file."""
    from app.services import vault
    with vault.plain_path(path) as readable:
        return misnamed(readable)
