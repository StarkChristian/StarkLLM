"""One reading job keeps the embedding model loaded between its requests (llm_service.generate_embeddings_batch).

Reading a long document embeds the passages page by page. Every batch used to end with "keep_alive": 0, so Ollama
unloaded the embedding model after each page and loaded it again for the next one (MSI: 7 of 9 minutes of a long
document were loading). Inside `reading()` the batches carry no keep_alive; when the outermost job ends, whichever way
(done, error, stop), the models it used are unloaded once, so a small PC does not hold the embedding model next to the
chat model longer than the job. If the unload cannot be sent, Ollama's own idle time (5 minutes) lets it go.
"""
import contextlib
import functools
import logging
import threading

logger = logging.getLogger(__name__)
_local = threading.local()


def active() -> bool:
    """True inside reading() of this thread."""
    return getattr(_local, "depth", 0) > 0


def note_model(model: str) -> None:
    """The embedding model a request of the running job used: it is unloaded at the end."""
    if active():
        _local.models.add(model)


@contextlib.contextmanager
def reading():
    depth = getattr(_local, "depth", 0)
    if depth == 0:
        _local.models = set()
    _local.depth = depth + 1
    try:
        yield
    finally:
        _local.depth -= 1
        if _local.depth == 0:
            models, _local.models = _local.models, set()
            for model in sorted(models):
                try:
                    from app.services.llm_service import llm_service
                    llm_service.release_embedding_model(model)
                except Exception as e:                        # never hides the result or the error of the job
                    logger.warning("The embedding model %s could not be released: %s", model, e)


def job(fn):
    """A function that is one reading job whoever calls it (kb_service.index_document)."""
    @functools.wraps(fn)
    def reading_job(*args, **kwargs):
        with reading():
            return fn(*args, **kwargs)
    return reading_job


def run(fn, *args, **kwargs):
    """fn(*args, **kwargs) as one reading job."""
    with reading():
        return fn(*args, **kwargs)
