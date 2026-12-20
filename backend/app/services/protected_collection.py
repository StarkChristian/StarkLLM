"""ChromaDB collections with protected text (B6).

The text of every indexed chunk (and every stored memory) is the content of the user's documents, so it is encrypted
before it is handed to ChromaDB and decrypted when it comes back. The rest of the engine uses this wrapper exactly
like a normal collection and never sees the difference. What stays readable in the vector store, on purpose:

* the vectors (embeddings): search needs them. They are numbers, but they reveal what a chunk is about; see
  docs/encryption-design.md ("what is not protected");
* the metadata (file name, page, chunk number, source path): filters and citations need it.
"""
import numpy as np

from app.core import chroma_clean, chroma_store, index_adding
from app.core.config import settings
from app.core.protection import protection

CONTEXT = "vectors.document"


def seal_documents(documents):
    if documents is None:
        return None
    if isinstance(documents, str):
        return protection.seal_text(documents, CONTEXT)
    return [protection.seal_text(d, CONTEXT) for d in documents]


def open_documents(documents):
    if documents is None:
        return None
    return [open_documents(d) if isinstance(d, list) else protection.open_text(d, CONTEXT) for d in documents]


class ProtectedCollection:
    """Wraps a chromadb Collection; anything not listed here is passed straight through. A collection that was rebuilt
    without its deleted passages (chroma_store.current) is followed to the one in its place."""

    def __init__(self, inner):
        self._inner = inner

    def _now(self):
        self._inner = chroma_store.current(self._inner)
        return self._inner

    def __getattr__(self, name):
        if name == "_inner":
            raise AttributeError(name)
        return getattr(self._now(), name)

    @property
    def inner(self):
        return self._now()

    def _read(self, action):
        """action(collection). A rebuild that ends meanwhile deletes the collection that is being read; then it is read
        from the one in its place."""
        while True:
            inner = self._now()
            try:
                return action(inner)
            except Exception:
                if chroma_store.current(inner) is inner:
                    raise

    def count(self):
        return self._read(lambda inner: inner.count())

    def _write(self, method, ids, embeddings, metadatas, documents, kwargs):
        sealed = seal_documents(documents)
        # "update" adds nothing to the index
        new = 0 if method == "update" else 1 if isinstance(ids, str) else len(ids)
        with index_adding.adding_to(self._now(), new) if new else chroma_store.WRITE_LOCK:
            result = getattr(self._now(), method)(ids=ids, embeddings=embeddings, metadatas=metadatas,
                                                  documents=sealed, **kwargs)
        if protection.enabled:
            # new index files can hold uncleared memory with readable text (see chroma_store)
            chroma_store.scrub_soon(settings.CHROMA_PERSIST_DIRECTORY)
        return result

    def add(self, ids, embeddings=None, metadatas=None, documents=None, **kwargs):
        return self._write("add", ids, embeddings, metadatas, documents, kwargs)

    def upsert(self, ids, embeddings=None, metadatas=None, documents=None, **kwargs):
        if self._now().get(ids=ids, include=[], limit=1).get("ids"):
            self._note_deleted()                            # it replaces text
        return self._write("upsert", ids, embeddings, metadatas, documents, kwargs)

    def update(self, ids, embeddings=None, metadatas=None, documents=None, **kwargs):
        self._note_deleted()                                # replaced text, or a replaced file name
        return self._write("update", ids, embeddings, metadatas, documents, kwargs)

    def delete(self, *args, **kwargs):
        self._note_deleted()
        with chroma_store.WRITE_LOCK:                       # not while the collection is being rebuilt
            result = self._now().delete(*args, **kwargs)
        # the index keeps the place of every deleted passage; one that is mostly such places is rebuilt soon
        chroma_store.passages_deleted(settings.CHROMA_PERSIST_DIRECTORY)
        return result

    @staticmethod
    def _note_deleted():
        """ChromaDB leaves deleted and replaced text in its files; the next start removes it (chroma_clean.py)."""
        chroma_clean.note_deleted(settings.CHROMA_PERSIST_DIRECTORY)

    def get(self, *args, **kwargs):
        result = self._read(lambda inner: inner.get(*args, **kwargs))
        if result and result.get("documents") is not None:
            result["documents"] = open_documents(result["documents"])
        return result

    def query(self, *args, **kwargs):
        result = self._read(lambda inner: search(inner, *args, **kwargs))
        if result and result.get("documents") is not None:
            result["documents"] = open_documents(result["documents"])
        return result


# --- Finding every passage ------------------------------------------------------------------------------------------
#
# ChromaDB searches a graph (HNSW). A search only follows links, so a passage no link leads to is not found. An index
# with fewer than 1000 passages is built anew at every start, by several threads, so it comes out differently each time;
# passages that were replaced, or that repeat, lose links. Comparing with every vector is exact and, for an index this
# small, quick: about 35 ms for 1000 passages of 768 numbers. Above it the graph is searched wider.
EXACT_MOST = 1000
WIDTH = 400                     # passages the graph search keeps in view (ChromaDB: 100)
DEFAULT_INCLUDE = ("metadatas", "documents", "distances")


def search(inner, query_embeddings=None, n_results=10, where=None, where_document=None, include=DEFAULT_INCLUDE, **other):
    """inner.query() that does not leave out passages. What it returns has the same shape."""
    def plain(**change):
        return inner.query(**{**dict(query_embeddings=query_embeddings, n_results=n_results, where=where,
                                     where_document=where_document, include=list(include)), **change, **other})

    if other or query_embeddings is None or len(query_embeddings) == 0 or n_results < 1 or _space(inner) != "l2":
        return plain()
    queries = np.asarray(query_embeddings, dtype=np.float32)
    if queries.ndim != 2:
        return plain()
    total = inner.count()
    if not total:
        return plain()
    if total <= EXACT_MOST:
        best = _nearest_exact(inner, queries, n_results, where, where_document)
    else:
        wide = plain(n_results=min(total, max(WIDTH, n_results)), include=["distances"])
        best = [(ids[:n_results], distances[:n_results]) for ids, distances in zip(wide["ids"], wide["distances"])]
    return plain() if best is None else _with_contents(inner, best, include)


def _space(inner) -> str:
    try:
        return ((inner.configuration_json or {}).get("hnsw") or {}).get("space") or "l2"
    except Exception:
        return "l2"


def _nearest_exact(inner, queries, n_results, where, where_document):
    """Per question the ids and distances of the nearest passages; None: it cannot be told (ChromaDB's search decides)."""
    got = inner.get(where=where, where_document=where_document, include=["embeddings"])
    ids = got["ids"]
    if not ids:
        return [([], [])] * len(queries)
    vectors = np.asarray(got["embeddings"], dtype=np.float32)
    if vectors.shape != (len(ids), queries.shape[1]):
        return None
    best = []
    for q in queries:
        away = vectors - q
        distances = np.einsum("ij,ij->i", away, away)
        order = np.argsort(distances, kind="stable")[:n_results]
        best.append(([ids[i] for i in order], [float(distances[i]) for i in order]))
    return best


def _with_contents(inner, best, include) -> dict:
    """The result of ChromaDB's query() for these ids. A passage deleted in between is left out."""
    parts = [p for p in ("metadatas", "documents", "embeddings") if p in include]
    wanted = list(dict.fromkeys(i for ids, _ in best for i in ids))
    row, got = {}, {}
    if wanted:
        got = inner.get(ids=wanted, include=parts)
        row = {id_: n for n, id_ in enumerate(got["ids"])}
    kept = [[(i, d) for i, d in zip(ids, distances) if i in row] for ids, distances in best]
    result = {"ids": [[i for i, _ in hits] for hits in kept],
              "distances": [[d for _, d in hits] for hits in kept] if "distances" in include else None,
              "included": list(include), "uris": None, "data": None}
    for part in ("metadatas", "documents", "embeddings"):
        result[part] = [[got[part][row[i]] for i, _ in hits] for hits in kept] if part in parts else None
    return result


def wrap(collection):
    from app.services.secure_index import SecureCollection
    if isinstance(collection, (ProtectedCollection, SecureCollection)):
        return collection           # the encrypted index stores everything encrypted already
    return ProtectedCollection(collection)
