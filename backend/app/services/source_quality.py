"""An honest "no good source" (StarkLLM 2.7, option 5).

When no retrieved passage answers the question well, the answer must not guess from whatever came back. This module
decides that from the retrieval itself, without asking a model. Two signals:

* the score: with the multilingual reranker installed (reranker.py) the best reranker score of the passages that go to
  the answer; without it the best cosine similarity between the question and those passages;
* shared words: whether any content word of the question (5+ letters, no stop word; compared by its first five
  letters, so "Urlaubstage" meets "Resturlaub", "tetkikinden" meets "tetkikten") appears in the first three passages.
  In Japanese and Chinese a word is a pair of kanji or katakana (search_words.py).

Weak is: a reranker score under RERANK_WEAK, or under RERANK_WEAK_NO_WORDS when no word is shared; without the reranker,
a similarity under VECTOR_WEAK_NO_WORDS when no word is shared.

The thresholds come from the labelled eval in eval/retrieval (48 questions with an answer and 12 without, in de, en,
fr, es, it, tr) and are set so that no answerable question of the eval is flagged: a wrong "no good source" hides a
correct answer, so the check fires only on clearly weak retrieval. That is also its limit, written down in
eval/retrieval/README.md: on the eval it catches 2 of the 12 unanswerable questions with the reranker and none without
it. A question next to a real document (household insurance when only a car insurance exists) scores like an
answerable one and is left to the model's own refusal rule and the term check of chat.py.

The chat shows the notice only for a question that is about the user's documents: the strict document mode, or a
question with a possessive or document word ("my", "mein", "ma facture", "faturam" ...). "What is the capital of
France?" in a workspace with letters is answered normally.
"""
import re
from typing import Dict, Iterable, List, Optional

RERANK_WEAK = 0.30            # lowest best score of an answerable eval question: 0.325
RERANK_WEAK_NO_WORDS = 0.36   # ... of one that shares no word with its passages: 0.379
VECTOR_WEAK_NO_WORDS = 0.45   # lowest best similarity of an answerable eval question: 0.452 (nomic-embed-text)
# The similarity scale depends on the embedding model: qwen3-embedding gives correct passages 0.31-0.37, where
# nomic-embed-text gives 0.58 (eval/retrieval/intl.py, 2.7). The same 0.45 would hide correct answers there. Per model
# a little under its lowest answerable question of that eval; a model not listed gives no "weak" from similarity alone.
VECTOR_WEAK_NO_WORDS_BY_MODEL = {
    "nomic-embed-text": VECTOR_WEAK_NO_WORDS,
    "bge-m3": 0.38,
    "snowflake-arctic-embed2": 0.25,
    "granite-embedding": 0.60,
    "embeddinggemma": 0.31,
    "qwen3-embedding": 0.29,
    "paraphrase-multilingual": 0.33,
}
SHARED_WORD_PASSAGES = 3

# possessive words: a question about the user's own things ("my rent", "ma facture"), in the six interface languages.
# Not "I" or "ich": "How do I bake bread?" is no question about the documents.
_PERSONAL = {
    "en": r"\b(my|our)\b",
    "de": r"\b(mein|meine|meinen|meinem|meiner|meines|unser|unsere|unseren|unserem|unserer)\b",
    "fr": r"\b(mon|ma|mes|notre|nos)\b",
    "es": r"\b(mi|mis|nuestro|nuestra|nuestros|nuestras)\b",
    "it": r"\b(mio|mia|miei|mie|nostro|nostra|nostri|nostre)\b",
    # benim/bizim, or a noun with a first-person possessive ending: faturam, evim, primim, pasaportumun, iznim
    "tr": r"\b(benim|bizim)\b|\b\w{3,}(?:ım|im|um|üm|m)(?:ın|in|un|ün|ı|i|u|ü)?\b",
    # 2.7: questions in other scripts about the user's letters (scenario test §49). Chinese and Japanese have no
    # spaces, so no word boundaries there.
    "ar": r"(?<!\w)(\u0644\u064a|\u0639\u0646\u062f\u064a|\u0639\u0644\u064a|\u0639\u0644\u064a\u0651)(?!\w)",
    "fa": r"(?<!\w)(\u0645\u0646|\u0645\u0627)(?!\w)|\u200c\u0627\u0645(?!\w)",
    "zh": r"我",
    "ja": r"私|僕|わたし|うち",
}
# document words; German ones also inside compounds ("Stromrechnung", "Mietvertrag")
_DOCUMENT_WORDS = (
    r"\b(document|documents|file|files|letter|letters|invoice|bill|contract|policy|payslip|statement|"
    r"dokument\w*|datei\w*|fichier|lettre|courrier|facture|contrat|bulletin|"
    r"documento|documentos|archivo|carta|factura|contrato|nómina|nomina|póliza|"
    r"documenti|lettera|fattura|bolletta|contratto|polizza|busta|"
    r"belge|belgeler|dosya|mektup|fatura|sözleşme|poliçe|bordro)\b"
    r"|(\u0631\u0633\u0627\u0644\u0629|\u0627\u0644\u0631\u0633\u0627\u0644\u0629|\u0641\u0627\u062a\u0648\u0631\u0629|\u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629|\u0639\u0642\u062f|\u0648\u062b\u064a\u0642\u0629|\u0645\u0633\u062a\u0646\u062f|\u062e\u0637\u0627\u0628|\u0646\u0627\u0645\u0647|\u0642\u0628\u0636|\u0633\u0646\u062f|\u0642\u0631\u0627\u0631\u062f\u0627\u062f|\u0628\u06cc\u0645\u0647|\u0645\u0627\u0644\u06cc\u0627\u062a"
    r"|信|账单|帳單|文件|合同|发票|發票|保险|保險|請求書|書類|手紙|契約|保険)"
    r"|(rechnung|vertrag|bescheid|schreiben|abrechnung|versicherungsschein|police\b)"
)
_TURKISH = re.compile(r"[ışğ]|\b(mı|mi|mu|mü|ne|kaç|nasıl|hangi|nerede|neden)\b")
_QUESTION = re.compile(
    r"[?？\u061f]|^\s*(what|when|where|who|which|how|why|is|are|do|does|did|can|could|should|"
    r"was|wann|wo|wer|wie|welche\w*|warum|ist|sind|muss|kann|darf|habe|hat|"
    r"que|quel\w*|quand|où|qui|comment|combien|pourquoi|est-ce|"
    r"qué|cuándo|dónde|quién|cómo|cuánt\w*|cuál\w*|por qué|"
    r"che|cosa|quando|dove|chi|come|quant\w*|qual\w*|perché|"
    r"ne|ne zaman|nerede|kim|nasıl|kaç|hangi|neden)\b",
    re.IGNORECASE,
)


def vector_threshold(embedding_model: Optional[str] = None) -> Optional[float]:
    """The similarity under which passages without a shared word are weak, for the embedding model in use; None for a
    model the eval has not measured."""
    if embedding_model is None:
        from app.services.rag_service import rag_service
        embedding_model = rag_service.embedding_model
    name = (embedding_model or "").lower().split("/")[-1].split(":")[0]
    for key, value in VECTOR_WEAK_NO_WORDS_BY_MODEL.items():
        if name == key or name.startswith(key):
            return value
    return None


def best(results: Iterable[Dict], key: str) -> Optional[float]:
    vals = [float(r[key]) for r in results or [] if isinstance(r.get(key), (int, float))]
    return max(vals) if vals else None


def content_words(message: str) -> List[str]:
    """The question's content words, folded like the keyword search folds them ("Kündigung" -> "kuendigung")."""
    from app.services.rag_service import _fold, ENGLISH_STOP_WORDS, GERMAN_STOP_WORDS, OTHER_STOP_WORDS
    stop = ENGLISH_STOP_WORDS | GERMAN_STOP_WORDS | OTHER_STOP_WORDS
    from app.services import search_words
    folded = _fold(message or "")
    words = [w for w in re.findall(r"\w+", folded) if len(w) >= 5 and w not in stop and not w.isdigit()]
    # Japanese and Chinese have no spaces: a clause is one "word" there and never met a letter. Their nouns count as
    # pairs of kanji or katakana (search_words.py), so a Japanese question about a Japanese letter shares words.
    return list(dict.fromkeys(words + search_words.strong_pairs(folded)))


def shares_words(message: str, results: List[Dict]) -> Optional[bool]:
    """Does a content word of the question appear in the first passages? None when the question has none."""
    from app.services.rag_service import _fold
    words = content_words(message)
    if not words:
        return None
    texts = [_fold(r.get("content") or "") for r in results[:SHARED_WORD_PASSAGES]]
    return any(w[:5] in t for w in words for t in texts)


def _with_bridge(message: str, results: List[Dict]) -> str:
    """The question plus its translation for the search, when it had one (query_bridge.py)."""
    bridge = next((r.get("_bridge_query") for r in results or [] if r.get("_bridge_query")), None)
    return f"{message or ''} {bridge}".strip() if bridge else (message or "")


def assess(results: List[Dict], message: str = "", embedding_model: Optional[str] = None) -> Dict:
    """{"weak": bool, "signal": "reranker" | "vector" | None, "best": float | None, "shared_words": bool | None}.
    No passages at all is not "weak" here: then the prompt already says there are none."""
    results = list(results or [])
    if not results:
        return {"weak": False, "signal": None, "best": None, "shared_words": None}
    # a question in another script was also searched in the documents' language (query_bridge.py): its words count
    shared = shares_words(_with_bridge(message, results), results)
    no_words = shared is False
    score = best(results, "_rerank_score")
    if score is not None:
        weak = score < RERANK_WEAK or (no_words and score < RERANK_WEAK_NO_WORDS)
        return {"weak": weak, "signal": "reranker", "best": round(score, 4), "shared_words": shared}
    sim = best(results, "_vector_sim")
    if sim is not None:
        limit = vector_threshold(embedding_model)
        return {"weak": bool(no_words and limit is not None and sim < limit), "signal": "vector", "best": round(sim, 4),
                "shared_words": shared}
    return {"weak": False, "signal": None, "best": None, "shared_words": shared}


def about_documents(message: str, strict_document_mode: bool) -> bool:
    """Is the message a question about the user's own documents (so "nothing found" is worth a notice)?"""
    if strict_document_mode:
        return True
    text = (message or "").strip().lower()
    if not text or not _QUESTION.search(text):
        return False
    if re.search(_DOCUMENT_WORDS, text):
        return True
    # the Turkish endings would also match English words ("system"): only for Turkish text
    turkish = bool(_TURKISH.search(text))
    return any(re.search(p, text) for lang, p in _PERSONAL.items() if lang != "tr" or turkish)


def no_good_source(results: List[Dict], message: str, *, strict_document_mode: bool, whole_document: bool = False,
                   named_files: bool = False, overview: bool = False) -> Optional[Dict]:
    """The notice for the answer (a warning of kind "no_good_source") or None. Not for questions about a whole document
    (they are answered from its summaries), a file the user named, or the list of all letters (dates and payments)."""
    if whole_document or named_files or overview or not results:
        return None
    if any(r.get("_exact_code") for r in results):
        return None  # a passage holds the code or number the question asks for (exact_codes.py)
    if not about_documents(message, strict_document_mode) and not about_documents(
            _with_bridge("", results), strict_document_mode):
        return None
    quality = assess(results, message)
    if not quality["weak"]:
        return None
    return {"kind": "no_good_source", "signal": quality["signal"], "score": quality["best"]}
