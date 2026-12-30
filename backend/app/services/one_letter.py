"""A question about one letter gets that letter's passages alone.

Test laptop, 2.8.5: a workspace with about ten letters in different languages. A question about "this letter" (the one
just added to the chat, or the one the chat was about) was answered with facts of other letters: a Portuguese answer
carried the warning of a scam picture, and a reminder named a letter in Arabic. The letter the question meant was
found and named in the prompt, but every other letter was still sent along: a small workspace goes to the local model
whole (retrieval_plan.py), and a larger one fills the places the letter leaves free with the next best passages of
the others. The warnings, the reminders and the source chips are made from what was sent.

Which letter a turn is about (prepare):

* the letter added to this chat after its last answer, when the question points at it (this_document.py); sure;
* files the question names by name (named_files.py);
* a letter added to this chat after its last answer and a short question in any language, also one this_document.py
  has no words for; from a client that names no upload (the phone apps), only one new document, or several with a
  question that points at "it" (a question about a subject keeps every letter);
* the one document the answer before used (its only source chip), for a question that points at it ("Is this letter
  real?"; sure) or continues it (follow_up.py).

A question about another letter, a kind of letter, several or all letters ("my documents", "all letters":
this_document.names_other) is never held to one letter. Where the question was not recognised word by word (not
"sure"), the letters themselves are asked (only): when another letter of the answer holds a subject word of the
question that the chosen letter does not hold, every passage stays, as before. A word counts more the fewer letters
have it (meant_letter.scores), in any language; nothing is decided by a list of words here.

Only the workspace's passages are chosen; the personal knowledge base is not touched. No model call, no new search.
"""
import logging
from typing import Callable, Dict, Iterable, List, Set

from app.services import meant_letter, named_files, this_document

logger = logging.getLogger(__name__)

MAX_QUESTION = 300  # longer than this, the question carries a text of its own (as judged_letter.py)


def pulled_away(message: str, beginnings: Dict[str, str], chosen: Iterable[str]) -> bool:
    """Another document holds more of the question's subject words than the chosen ones: the question is (also) about
    that one. beginnings: {file: its beginning} of the documents of the answer."""
    chosen = set(chosen)
    score = meant_letter.scores(message, beginnings)
    mine = max([s for f, s in score.items() if f in chosen] or [0.0])
    other = max([s for f, s in score.items() if f not in chosen] or [0.0])
    return other >= meant_letter.MIN_SCORE and other > mine


def only(results: List[Dict], message: str, chosen: Iterable[str], sure: bool, heads: Callable[[], Dict[str, str]],
         file_of: Callable[[dict], str]) -> List[Dict]:
    """The results of the chosen documents alone, or all of them. heads(): {file: its beginning}; file_of(metadata):
    the file name."""
    chosen = set(chosen or [])
    files = list(dict.fromkeys(file_of(r.get("metadata") or {}) for r in results or []))
    if not chosen or not (set(files) & chosen) or not (set(files) - chosen):
        return results
    if not sure:
        try:
            beginnings = heads()
        except Exception as e:  # never blocks the answer
            logger.warning(f"one letter skipped: {e}")
            return results
        if pulled_away(message, {f: beginnings.get(f, "") for f in files}, chosen):
            return results
    kept = [r for r in results if file_of(r.get("metadata") or {}) in chosen]
    logger.info(f"One letter: {len(kept)} of {len(results)} passages kept ({len(chosen)} document(s))")
    return kept


def narrow(ct, results: List[Dict], heads: Callable[[List[Dict]], Dict[str, str]], file_of: Callable[[dict], str]) -> List[Dict]:
    """only() for the turn's letter (prepare); ct.focus_kept: the files the answer was held to, or none."""
    kept = only(results, ct.req.message, ct.focus_names, ct.focus_sure, lambda: heads(results), file_of)
    ct.focus_kept = set(ct.focus_names) if len(kept) < len(results or []) else set()
    return kept


def dates_block(dates: List[Dict], files: Iterable[str], block: Callable[[List[Dict]], str]) -> str:
    """The dates list of the prompt with the dates of these files alone; nothing when they have none."""
    own = [d for d in dates or [] if d.get("filename") in set(files)]
    return block(own) if own else ""


def prompt_note(names: Iterable[str]) -> str:
    """The line that says whose text the answer got (in English, like the other notes of the prompt)."""
    names = sorted(n for n in set(names or []) if n)
    if not names:
        return ""
    listed = ", ".join(f"[{n}]" for n in names)
    return (f"This question is about {listed}: only its text is given below. Answer from it alone, and do not add "
            "facts, warnings or dates of other documents named earlier in this chat.")


def prepare(ct, previous: Callable[[], List[str]]) -> None:
    """Sets ct.focus_names (the files the turn is about, or none), ct.focus_sure and ct.focus_paths (files the search
    prefers). previous(): the files of the documents the answer before used."""
    ct.focus_names, ct.focus_sure, ct.focus_paths, ct.focus_kept = set(), False, [], set()
    req = ct.req
    message = req.message or ""
    if (getattr(ct, "tool_result_turn", False) or getattr(ct, "no_documents", False)
            or getattr(req, "page", None) is not None or not message.strip()):
        return
    if getattr(ct, "fresh_names", None):
        ct.focus_names, ct.focus_sure = set(ct.fresh_names), True
        return
    if len(message) > MAX_QUESTION:
        return
    from app.db import models
    try:
        by_path: Dict[str, str] = {path: name for name, path in ct.db.query(
            models.Document.filename, models.Document.filepath).filter(
            models.Document.workspace_id == req.workspace_id).all() if name and path}
        named: Set[str] = named_files.named(message, set(by_path.values()))
        if named:
            ct.focus_names = set(named)
            return
        if this_document.names_other(message):
            return
        chat_obj = getattr(ct, "chat_obj", None)
        listed = getattr(req, "fresh_document_ids", None)
        fresh = this_document.fresh_documents(ct.db, getattr(chat_obj, "id", None), req.workspace_id,
                                              ct.current_user.id, listed)
        # a client that names no upload (the phone apps): its new documents are the letter of the question only when
        # that is clear, one new document or a question about "it". Several new documents and a question about a
        # subject keep every letter: the scenario run (30 Dec 2026) asked for the notice period of the flat within ten
        # minutes of adding twenty letters, and the answer was held to the newest five, without the lease.
        if fresh and listed is None and len(fresh) > 1 and not this_document.points_at_one(message):
            fresh = []
        if fresh:
            ct.focus_names = {name for name, _ in fresh}
            ct.focus_paths = [path for _, path in fresh]
            return
        pointing = this_document.points_at_one(message)
        continued = list(getattr(ct, "matched_filepaths", None) or [])
        if chat_obj is None or not (pointing or continued):
            return
        paths = [p for p in dict.fromkeys(continued or previous()) if p in by_path]
        if len(paths) != 1:
            return
        ct.focus_names, ct.focus_sure, ct.focus_paths = {by_path[paths[0]]}, pointing, paths
    except Exception as e:  # never blocks the answer
        logger.warning(f"one letter not prepared: {e}")
        ct.focus_names, ct.focus_sure, ct.focus_paths = set(), False, []
