"""The small search model that comes with StarkLLM (flashrank, ms-marco-TinyBERT-L-2-v2): it puts the found passages in a
better order. The Docker image and the engine packages for Windows and macOS bring it along and are not built without it.

Only a copy that is already on this PC is used, the engine never loads it from the network. Without it, search works
with its own order (RAGService._rerank_or_truncate) and System Status says so. A copy in data/models is used too:
whoever runs the engine from the source puts it there once (docs/settings.md, STARKLLM_RERANKER_DIR)."""
import logging
import os
from typing import Optional

from app.core import onnx_quiet

logger = logging.getLogger(__name__)

MODEL = "ms-marco-TinyBERT-L-2-v2"


def model_folder() -> Optional[str]:
    """The folder that holds the folder of the model, or None."""
    for folder in (os.environ.get("STARKLLM_RERANKER_DIR"), "./data/models"):
        if folder and os.path.isdir(os.path.join(folder, MODEL)):
            return folder
    return None


def request(query: str, passages: list):
    onnx_quiet.quiet()
    from flashrank import RerankRequest
    return RerankRequest(query=query, passages=passages)


def load():
    """flashrank's Ranker, or None when the model is not here or does not load."""
    folder = model_folder()
    if folder is None:
        logger.warning("The small search model is not on this PC: search works without re-ranking")
        return None
    try:
        onnx_quiet.quiet()
        from flashrank import Ranker

        class LocalRanker(Ranker):
            def _download_model_files(self, model_name):      # flashrank's own answer to a missing folder
                raise FileNotFoundError(f"{model_name} is not in {folder}")

        return LocalRanker(model_name=MODEL, cache_dir=folder)
    except Exception as e:
        logger.warning(f"The small search model could not be loaded, search works without re-ranking: {e}")
        return None
