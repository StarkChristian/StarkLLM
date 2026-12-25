"""A question about a file that is not added to a workspace ("Open with" in Windows, "Only ask": docs/open-with.md).

The file is read by the same readers as an upload (text, OCR) from a scratch copy that is deleted straight away. Nothing
of it is kept: no document, no search index, no chat. The text is untrusted data, as that of every document."""
import os
import re
import shutil
import tempfile
import threading
from typing import List, Optional, Tuple

from app.services import untrusted
from app.services.side_question import clip

# what "Open with" hands over (desktop/open-with.js, keep equal)
EXTENSIONS = ("pdf", "docx", "txt", "md", "png", "jpg", "jpeg", "webp", "tif", "tiff")
MAX_BYTES = 100 * 1024 * 1024     # as an upload
MAX_TEXT = 16_000                 # characters of the file that go with the question
MAX_QUESTION = 2000
MAX_PREVIOUS = 4000

_one_file = threading.Lock()      # one file is read at a time: reading a scan takes much memory


def extension(name: str) -> str:
    base = os.path.basename(str(name or "").replace("\\", "/"))
    return base.rsplit(".", 1)[-1].lower() if "." in base else ""


def read_passages(source, ext: str) -> List[str]:
    """The text of an uploaded file, in passages. source: an open binary file. The copy on disk is gone afterwards."""
    from app.services import vault
    from app.services.rag_service import rag_service
    if ext not in EXTENSIONS:
        raise ValueError("unsupported")
    with _one_file:
        folder = tempfile.mkdtemp(dir=vault.temp_dir())
        try:
            path = os.path.join(folder, f"file.{ext}")   # never the name the file came with
            with open(path, "wb") as out:
                shutil.copyfileobj(source, out)
            return rag_service._process_file_to_chunks(path)[0]
        finally:
            shutil.rmtree(folder, ignore_errors=True)


def _words(text: str) -> set:
    return {w for w in re.findall(r"\w+", text.lower()) if len(w) > 3 or not w.isascii()}


def choose(passages: List[str], question: str, limit: int = MAX_TEXT) -> Tuple[str, bool]:
    """(text for the model, whether it is the whole file). A file that is too long: its beginning, and from the rest the
    passages that share the most words with the question, in the order of the file."""
    if sum(len(p) + 2 for p in passages) <= limit:
        return "\n\n".join(passages), True
    asked = _words(question)
    score = {i: len(asked & _words(p)) for i, p in enumerate(passages)}
    taken, used = set(), 0
    start = [i for i in range(len(passages))]
    for order, room in ((start, limit // 3), (sorted(start, key=lambda i: (-score[i], i)), limit)):
        for i in order:
            if i in taken:
                continue
            if used + len(passages[i]) + 2 > room:
                if order is start:
                    break
                continue
            taken.add(i)
            used += len(passages[i]) + 2
    if not taken:      # one passage longer than everything that fits
        return passages[0][:limit], False
    return "\n\n".join(passages[i] for i in sorted(taken)), False


def messages_for(text: str, whole: bool, name: str, question: str, previous: Optional[Tuple[str, str]] = None,
                 answer_language: Optional[str] = None) -> Tuple[List[dict], str]:
    """The messages of the call and its instruction text (what the answer must not repeat)."""
    language = f"Answer in {answer_language}." if answer_language else "Answer in the language of the question."
    part = "" if whole else (
        "- The file is long: you see its beginning and the parts that fit the question. When the answer is not there, say "
        "that you saw only parts of the file.\n")
    rules = (
        "You are StarkLLM, a private assistant that runs on the user's own computer. The user opened a file and asks "
        "about it.\n"
        "- Answer from the text of the file, directly and in simple words. Copy amounts, dates and names exactly.\n"
        "- If the file does not say it, say so in one sentence. Do not invent anything.\n"
        "- You have no tools here and cannot open other files, search documents or the web.\n"
        f"{part}{untrusted.UNTRUSTED_RULE}\n"
        f"- {language}"
    )
    body = [f"The text of the file \"{untrusted.safe_name(name)}\":\n{untrusted.data_block(text)}"]
    if previous and previous[0].strip() and previous[1].strip():
        body.append("The question before and its answer (for reference only):\n" + untrusted.data_block(
            f"User: {clip(previous[0], MAX_QUESTION)}\nAssistant: {clip(previous[1], MAX_PREVIOUS)}"))
    body.append(f"The user's question: {clip(question, MAX_QUESTION, one_line=False)}")
    return [{"role": "system", "content": rules}, {"role": "user", "content": "\n\n".join(body)}], rules
