"""Query bridge (StarkLLM 2.7): a question in another script than the documents is also searched in their language.

The default embedding model (nomic-embed-text) and the keyword search are both blind across scripts: an Arabic, Persian,
Chinese or Japanese question about English letters shares no word with them, and its embedding lands next to whatever
long text is in the workspace. In scenario test §49 such questions got passages of an English e-book instead of the
letters, and 9 of 12 answers were wrong.

So when the question's script differs from the documents' script, the local chat model translates the question into
the documents' language (one short call, cached), and the search runs with both texts; their results are fused
(rag_service.query_merged). The eval in eval/retrieval/README.md has the numbers.

A Latin-script question about Latin-script documents in another language (Turkish about Spanish letters) is translated
too since 2.8.1 (eval/retrieval/same_lang.py), but only when its language is sure: LATIN_MIN_HINTS common words of it
and three times as many as of the documents' language. The question itself is still searched with full weight (its names and numbers
match). A question in the documents' language takes no extra call, as before.

A workspace can hold letters in several languages. The profile then names the language of most of them, and the
question's own letter may be in the question's language: rag_service.bridge_query first looks for a passage in the
question's script that shares its words (search_words.own_language_match) and, when there is one, searches the
question as it was written, without a translation (2.7.2).

The translation goes to the chat model the user chose for the answer, which gets the question anyway. It is skipped
when that model is not a local one.
"""
import logging
import re
import threading
from collections import OrderedDict
from typing import Callable, Iterable, Optional

from app.services.language_detect import apart, language_of, main_script, script_language

logger = logging.getLogger(__name__)

ENABLED = True
MAX_QUESTION_CHARS = 600     # a longer message is no search question: no translation
MAX_TRANSLATION_FACTOR = 6   # a "translation" much longer than the question is an answer, not a translation
CACHE_SIZE = 128
LATIN_MIN_HINTS = 2         # common words a Latin question needs to count as another language than the documents'
OPTIONS = {"temperature": 0, "num_predict": 120}

_cache: "OrderedDict[tuple, Optional[str]]" = OrderedDict()
_lock = threading.Lock()

PROMPT = (
    "Translate the user's question into {target} so it can be used to search {target} documents. Keep names, "
    "company names, numbers, amounts, dates and reference numbers exactly as written. Do not answer the question. "
    "Reply with the translated question only, on one line, without quotes or explanations.\n\nQuestion: {question}"
)


def documents_profile(texts: Iterable[str]) -> Optional[dict]:
    """{"script": "Latin", "language": "English"} of a sample of passages, or None for an empty sample. The language
    is the one most passages are in (language_of per passage), English when unclear."""
    texts = [t for t in texts if t and t.strip()]
    if not texts:
        return None
    joined = " ".join(t[:800] for t in texts)
    script = main_script(joined)
    votes = {}
    for t in texts:
        lang = language_of(t[:1500])
        if lang:
            votes[lang] = votes.get(lang, 0) + 1
    language = max(votes, key=votes.get) if votes else None
    if not language and script == "Latin":
        language = "English"
    return {"script": script, "language": language}


def question_script(question: str) -> Optional[str]:
    """The question's script. A question in another language that quotes a Latin name ("Is the letter from “National
    Tax Recovery Unit” genuine?" in Arabic or Chinese) counts as written in that other script."""
    if script_language(question):
        return main_script(re.sub(r"[A-Za-zÀ-ɏ]", " ", question))
    return main_script(question)


def target_language(question: str, profile: Optional[dict]) -> Optional[str]:
    """The language to translate the question into, or None when the question needs no bridge: same script as the
    documents, no letters at all, or nothing known about the documents."""
    if not ENABLED or not profile or not question or len(question) > MAX_QUESTION_CHARS:
        return None
    q_script = question_script(question)
    if not q_script or not profile.get("script"):
        return None
    if q_script == profile["script"]:
        # same script, another language (a Turkish question about Spanish letters, 2.8.1 same_lang eval): the words
        # differ as much as across scripts. Only when both languages are known; the question is searched too
        # (rag_service: a translation in the question's own script does not replace it).
        docs = profile.get("language")
        if q_script != "Latin" or not docs:
            return None
        asked = language_of(question)
        if not asked or asked == docs:
            return None
        # sure of it: two common words of the question's language alone, and three times as many as of the documents'
        # alone ("Alice was tired?" has the German "was" and stays English; a Turkish "mi" is also a Spanish word)
        own, its = apart(question, asked, docs)
        if own >= LATIN_MIN_HINTS and own > 3 * its:
            return docs
        return None
    return profile.get("language")


def _clean(text: str, question: str) -> Optional[str]:
    lines = [l.strip() for l in (text or "").strip().splitlines() if l.strip()]
    if not lines:
        return None
    out = re.sub(r"^(translation|question|translated question)\s*:\s*", "", lines[0], flags=re.IGNORECASE)
    out = out.strip().strip("\"'“”«»「」").strip()
    if not out or len(out) > MAX_TRANSLATION_FACTOR * max(len(question), 20):
        return None
    if " ".join(out.lower().split()) == " ".join(question.strip().lower().split()):
        return None  # repeated
    if main_script(out) == question_script(question):  # the same script: a translation only into another language
        asked = language_of(question)
        if question_script(question) != "Latin" or not asked or language_of(out) in (None, asked):
            return None
    return out


def translate(question: str, target: str, model: str, chat: Callable) -> Optional[str]:
    """The question in the target language, or None when the model fails. chat(model, messages, options) returns the
    text of a non-streamed answer. Cached per (question, target, model)."""
    key = (question.strip(), target, model)
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    try:
        text = chat(model, [{"role": "user", "content": PROMPT.format(target=target, question=question.strip())}],
                    dict(OPTIONS))
        result = _clean(text, question)
    except Exception as e:
        logger.warning(f"query bridge: translation failed ({e}); searching with the question only")
        return None  # not cached: the model may be loading
    with _lock:
        _cache[key] = result
        while len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
    logger.info(f"query bridge: {len(question)}-character question also searched in {target}" if result else
                "query bridge: no usable translation")
    return result


def local_model(model: Optional[str]) -> bool:
    """A model this PC runs (Ollama, not a cloud model, also not one under another name): only those translate the
    question."""
    if not model or re.search(r"[:-]cloud\b", model):
        return False
    from app.services import llm_service
    try:
        return llm_service.runs_here(model)
    except Exception:   # Ollama does not say where it runs: not used
        return False


def reset() -> None:
    with _lock:
        _cache.clear()
