import itertools
import requests
import json
import logging
import re
import threading
import time
from typing import Generator, List
from app.core.config import settings
from app.core import netguard
from app.services import context_budget


def uses_openai_compatible(provider: str, base_url: str = None) -> bool:
    """Same routing rule as LLMService.generate_response."""
    return provider == "openai_compatible" or bool(base_url and "ollama" not in base_url.lower() and not base_url.endswith("/api"))


def cloud_host(provider: str, base_url: str = None):
    """Host name a chat request is sent to when it leaves this PC, else None.

    LM Studio, vLLM and other servers on this PC or the local network count as local.
    """
    if not uses_openai_compatible(provider, base_url):
        return None
    import ipaddress
    from urllib.parse import urlparse
    host = (urlparse(base_url or "https://api.openai.com/v1").hostname or "").lower()
    if not host or host in ("localhost", "host.docker.internal") or host.endswith((".local", ".localhost", ".internal", ".lan")):
        return None
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local:
            return None
    except ValueError:
        pass
    return host

def on_this_pc(base_url: str) -> bool:
    """The address is this PC itself: not another device of the local network, and not the internet. For what must never
    leave the PC (the second reader); a chat may use an Ollama on another device the user configured."""
    import ipaddress
    from urllib.parse import urlparse
    host = (urlparse(base_url or "").hostname or "").lower()
    if host in ("localhost", "host.docker.internal", "ollama") or host.endswith(".localhost"):  # "ollama": a container beside it
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


logger = logging.getLogger(__name__)

# The Model Hub list. "size" is the download (the size on disk); the model picker judges from it whether a model fits
# the PC (services/model_fit.py). The models of core/model_tiers.json (one per hardware tier) must be listed here.
RECOMMENDED_MODELS = [
    {
        "name": "qwen3:4b",
        "title": "Qwen 3 (4B)",
        "tagline": "Small and fast, good answers on every PC",
        "category": "General / Fast",
        "size": "2.5 GB",
        "min_ram": "8 GB",
        "recommended_ram": "8 GB",
        "description": "Alibaba's compact Qwen 3 model: fast on the processor or a small graphics card, good with documents and many languages."
    },
    {
        "name": "qwen3:8b",
        "title": "Qwen 3 (8B)",
        "tagline": "Balanced quality and speed",
        "category": "General / RAG",
        "size": "5.2 GB",
        "min_ram": "16 GB",
        "recommended_ram": "16 GB",
        "description": "The medium Qwen 3 model: careful answers from documents, for a graphics card with 12 GB or more."
    },
    {
        "name": "qwen3:14b",
        "title": "Qwen 3 (14B)",
        "tagline": "Careful answers for a large graphics card",
        "category": "General / RAG",
        "size": "9.3 GB",
        "min_ram": "16 GB",
        "recommended_ram": "32 GB",
        "description": "The large Qwen 3 model: the most careful answers of the list, for a graphics card with 16 to 24 GB."
    },
    {
        "name": "gemma3:4b",
        "title": "Gemma 3 (4B)",
        "tagline": "Reads images, small and fast",
        "category": "Vision",
        "size": "3.3 GB",
        "min_ram": "8 GB",
        "recommended_ram": "8 GB",
        "description": "Google's small Gemma 3 model: answers questions about photos, scans and screenshots."
    },
    {
        "name": "qwen2.5vl:7b",
        "title": "Qwen 2.5 VL (7B)",
        "tagline": "Reads images and documents precisely",
        "category": "Vision",
        "size": "6.0 GB",
        "min_ram": "16 GB",
        "recommended_ram": "16 GB",
        "description": "A Qwen image model that reads text in photos and scans well, for a graphics card with 12 GB or more."
    },
    {
        "name": "gemma3:12b",
        "title": "Gemma 3 (12B)",
        "tagline": "Reads images, for a large graphics card",
        "category": "Vision",
        "size": "8.1 GB",
        "min_ram": "16 GB",
        "recommended_ram": "32 GB",
        "description": "The larger Gemma 3 model: more careful answers about photos and scans, for a graphics card with 16 GB or more."
    },
    {
        "name": "llama3.2:3b",
        "title": "Llama 3.2 (3B)",
        "tagline": "Ultra-fast & lightweight — suitable for all systems",
        "category": "General / Fast",
        "size": "2.0 GB",
        "min_ram": "4 GB",
        "recommended_ram": "8 GB",
        "description": "Meta's compact model for fast chat, email drafting, and lightweight local document analysis."
    },
    {
        "name": "deepseek-r1:8b",
        "title": "DeepSeek R1 (8B)",
        "tagline": "Advanced reasoning & step-by-step problem solving",
        "category": "Reasoning / Math",
        "size": "4.9 GB",
        "min_ram": "8 GB",
        "recommended_ram": "16 GB",
        "description": "Open-weight reasoning powerhouse, exceptional for mathematics, complex logic, and analytical tasks."
    },
    {
        "name": "qwen2.5-coder:7b",
        "title": "Qwen 2.5 Coder (7B)",
        "tagline": "Professional coding, debugging & synthesis",
        "category": "Coding",
        "size": "4.7 GB",
        "min_ram": "8 GB",
        "recommended_ram": "16 GB",
        "description": "Top-tier local model for software engineering with deep support for Python, JavaScript, Go, Rust, and more."
    },
    {
        "name": "mistral:7b",
        "title": "Mistral (7B)",
        "tagline": "Stable, precise & ideal for RAG and documents",
        "category": "General / RAG",
        "size": "4.1 GB",
        "min_ram": "8 GB",
        "recommended_ram": "16 GB",
        "description": "Popular Mistral model with deep comprehension of extended contexts and knowledge base integration."
    },
    {
        "name": "phi3.5:mini",
        "title": "Phi 3.5 Mini (3.8B)",
        "tagline": "Compact efficiency from Microsoft",
        "category": "Compact",
        "size": "2.2 GB",
        "min_ram": "4 GB",
        "recommended_ram": "8 GB",
        "description": "Dense Microsoft model delivering exceptional reasoning, writing, and fast inference."
    },
    {
        "name": "nomic-embed-text:latest",
        "title": "Nomic Embed Text",
        "tagline": "High-precision vector embedding engine",
        "category": "Embedding",
        "size": "274 MB",
        "min_ram": "2 GB",
        "recommended_ram": "4 GB",
        "description": "Official high-accuracy model for semantic chunk embeddings and knowledge base vector indexing."
    }
]

# the model an "out of memory" message names: the smallest chat model of core/model_tiers.json (Apache-2.0)
SMALL_MODEL = "qwen3:4b"


class CloudRefused(Exception):
    """What must stay on this PC was about to be given to a model that does not run on it."""


class ModelNotFoundError(Exception):
    """The requested model is not installed in Ollama."""


def describe_indexing_error(e: Exception) -> str:
    """Text shown next to a document that failed to index: what to do, not a raw connection error."""
    if isinstance(e, requests.exceptions.ConnectionError):
        return "Ollama is not reachable, so the document could not be embedded. Start Ollama (and run 'ollama pull nomic-embed-text'), then upload the file again."
    if isinstance(e, requests.exceptions.Timeout):
        return "Ollama took too long to embed this document. Try again, or use a smaller file."
    if isinstance(e, requests.exceptions.HTTPError) and getattr(e.response, "status_code", None) == 404:
        return "The embedding model is not installed in Ollama. Run 'ollama pull nomic-embed-text', then upload the file again."
    text = str(e)
    # a file that is not what its name says (N39: a text file renamed to .pdf showed
    # "Failed to open file 'data/uploads\426583b5_fake-night.pdf' as type pdf.")
    opened = re.search(r"Failed to open file .* as type (\w+)", text)
    if opened:
        kind = opened.group(1).lower()
        return (f"This file could not be opened as {kind.upper()}: it may be damaged, or another kind of file that was "
                f"renamed to .{kind}.")
    # the engine's own upload paths mean nothing to the user ("data/uploads/426583b5_letter.pdf" → "letter.pdf")
    text = re.sub(r"(?:[A-Za-z]:)?[^\s'\"]*?uploads[\\/]+[0-9a-f]{8}_", "", text)
    if _LOCKED_FILE.search(text):
        return LOCKED_FILE
    if _DAMAGED_FILE.search(text) or type(e).__name__ in _DAMAGED_TYPES:
        return DAMAGED_FILE
    return text[:500]


# What the libraries say about a file that is cut off, damaged or not what its name says: python-docx ("Package not found
# at ..."), openpyxl and the zip reader ("There is no item named ...", "Truncated File Read"), Pillow. It was shown as
# it is (test of 1 December). The app has these texts in its languages (frontend utils/indexingError.js).
DAMAGED_FILE = ("This file could not be opened: it is damaged or incomplete, or another kind of file that was renamed. "
                "Please save or download it again.")
LOCKED_FILE = ("The file is protected with a password, so StarkLLM cannot read its text. Save a copy without the password "
               "and upload it again.")
_DAMAGED_TYPES = {"PackageNotFoundError", "BadZipFile", "BadZipfile", "LargeZipFile", "UnidentifiedImageError",
                  "InvalidFileException", "XMLSyntaxError", "ParseError"}
_DAMAGED_FILE = re.compile(
    r"Package not found at|There is no item named|Truncated File Read|File is not a zip file|Bad CRC-32|"
    r"Bad magic number for|Compressed file ended before|while decompressing data|cannot identify image file|"
    r"image file is truncated|broken data stream|there is no relationship of type|not a valid workbook|"
    r"file is not a Word file|is not a zip file|not well-formed|The file is damaged or not a real", re.IGNORECASE)
_LOCKED_FILE = re.compile(r"document closed or encrypted|password[- ]protected|is encrypted", re.IGNORECASE)


def empty_answer_error(model: str, thought: bool) -> "LLMBackendError":
    """The model finished without writing any answer text. Never store or show that as an answer."""
    if thought:
        return LLMBackendError(
            f"Model '{model}' used its whole token limit for thinking and wrote no answer. Raise the token limit "
            f"(max tokens) in the settings, or choose a model without a thinking mode.",
            "empty_answer", 502,
        )
    return LLMBackendError(f"Model '{model}' returned an empty answer. Try again or choose another model.", "empty_answer", 502)


# A thinking model that wrote only thinking and no answer (2.8.1, MSI: inkling-2-mini:26b-a5b, 2 of 10 Persian
# questions with about 8.5k prompt tokens and num_ctx 24576 ended after about 110 s with empty_answer). Some models
# think even with "think": false, and then the token budget is gone before the answer begins. The question is asked
# once more with thinking switched off and this line at the end; the thinking itself is never shown.
ANSWER_NOW = ("Answer now, directly, in the language of the user's question. Do not think aloud and do not explain "
              "your reasoning; write only the answer.")


def without_thinking(payload: dict) -> dict:
    """The same request once more: thinking off, and ANSWER_NOW as the last message."""
    again = dict(payload, think=False)
    again["messages"] = list(payload.get("messages") or []) + [{"role": "system", "content": ANSWER_NOW}]
    return again


# The engine's status notes inside a streamed answer, for the page only (api/chat.py, ChatRequest.stream_status): a
# small JSON object between two ASCII record separators, which a model never writes. The page takes them out of the
# answer text (frontend utils/streamStatus.js); they are never saved with the answer.
MODEL_LOADING = "model_loading"
STATUS_MARK = "\x1e"


def status_marker(status: str) -> str:
    return f"{STATUS_MARK}{json.dumps({'status': status})}{STATUS_MARK}"


class _NoFirstWord(Exception):
    """Ollama sent nothing at all within settings.FIRST_TOKEN_TIMEOUT_SECONDS."""


def no_first_word_error(model: str, seconds: float) -> "LLMBackendError":
    return LLMBackendError(
        f"Model '{model}' did not start to answer within {int(seconds)} seconds, also on a second try. It may still be "
        f"loading, or it does not fit in the memory of this computer next to the other models. Try again in a moment, "
        f"or choose a smaller model.", "timeout", 504)


# A chat template that leaks its role header into the answer: llama3.1 through Ollama began an answer in "Compare models"
# with a line that only said "assistant" (2.6.0, test laptop). A template token ("<|im_start|>assistant",
# "<|start_header_id|>assistant<|end_header_id|>", "<|assistant|>") at the start is never text and always goes; the bare
# word ("assistant", "Assistant:", "**Assistant:**", "<assistant>") only when it is the whole first line, so a real
# first word stays: "Assistant managers should …".
_ROLE_TOKEN = (r"<\|start_header_id\|>[ \t]*assistant[ \t]*<\|end_header_id\|>|<\|im_start\|>[ \t]*assistant"
               r"|<\|assistant\|>")
_ROLE_WORD = r"<assistant>|\[assistant\]|\**[ \t]*assistant[ \t]*\**[ \t]*:?[ \t]*\**"
_LEADING_ROLE = re.compile(rf"\s*(?:(?:{_ROLE_TOKEN})[ \t]*(?:\r?\n)?|(?:{_ROLE_WORD})[ \t]*\r?\n)", re.IGNORECASE)
# what a marker looks like while it is still arriving, without spaces, lower case: "assis" can become "assistant\n"
_ROLE_FORMS = ("<|start_header_id|>assistant<|end_header_id|>", "<|im_start|>assistant", "<|assistant|>", "<assistant>",
               "[assistant]", "assistant:", "**assistant:**", "**assistant**:")


def strip_role_marker(text: str) -> str:
    """The answer without a leaked role marker at its start (see _LEADING_ROLE)."""
    if not text:
        return text
    for _ in range(2):  # "<|im_start|>assistant\nassistant\n…"
        m = _LEADING_ROLE.match(text)
        if not m:
            break
        text = text[m.end():].lstrip("\r\n")
    return text


def strip_role_marker_stream(chunks):
    """strip_role_marker for a streamed answer: the first chunks are held back only while they can still be the start
    of a marker (the marker may arrive split over several chunks), then everything is passed on unchanged."""
    held, deciding, after_marker = "", True, False
    for chunk in chunks:
        if not deciding:
            if after_marker and chunk:
                chunk = chunk.lstrip("\r\n")  # the empty line after the marker, when it comes in the next chunk
                if not chunk:
                    continue
                after_marker = False
            yield chunk
            continue
        held += chunk or ""
        head = held.lstrip()
        if not head:
            continue
        stripped = strip_role_marker(held)
        if stripped != held:
            deciding, after_marker = False, True
            stripped = stripped.lstrip("\r\n")
            if stripped:
                after_marker = False
                yield stripped
            continue
        first = head.split("\n", 1)
        form = re.sub(r"[ \t]+", "", first[0]).lower()
        if len(first) == 1 and len(form) <= 48 and (form in ("assistant", "**assistant", "**assistant**") or
                                                    any(f.startswith(form) for f in _ROLE_FORMS)):
            continue  # it can still become a marker
        deciding = False
        yield held
    if deciding and held:
        yield held  # the whole answer was "Assistant" (or less): an answer of its own, kept


# Ollama's default context window is small (2048 or 4096 tokens, depending on version and memory). A longer prompt is
# cut from the front without an error: the system prompt with the retrieved document passages is lost and the model
# answers "not found" (seen in scenario tests: "truncating input prompt limit=2050 prompt=4263"). Every request asks
# for a window that holds its prompt and the answer.
CONTEXT_MIN, CONTEXT_MAX = 4096, context_budget.DEFAULT_CONTEXT
ANSWER_TOKENS = context_budget.ANSWER_TOKENS


_context_used: dict = {}

# The model's own count and time of what it wrote in the last stream of this thread (Ollama: eval_count, eval_duration),
# without loading the model and reading the prompt: the speed line under an answer (api/chat.py, take_stream_stats).
_stream_stats = threading.local()


def take_stream_stats():
    """{"tokens", "seconds"} of the last finished stream read in this thread, once; None when the model did not say."""
    got = getattr(_stream_stats, "value", None)
    _stream_stats.value = None
    return got


def context_window(messages: list, num_predict=None, max_size: int = CONTEXT_MAX) -> int:
    """The smallest of 4096, 8192, 16384, ... that holds the prompt and the answer (context_budget's estimate), at
    most max_size: the model's window from context_budget.max_context, or 16384 when the prompt fits in that."""
    need = context_budget.needed_window(messages, num_predict)
    size = CONTEXT_MIN
    while size < need and size < max_size:
        size *= 2
    return max(1, min(size, max_size))


class LLMBackendError(requests.exceptions.RequestException):
    """Ollama could not answer. str(e) is a message the user can act on: no internal URLs, no raw HTTP text.

    kind: out_of_memory | timeout | unreachable | empty_answer | server_error;  http_status: what an API endpoint should answer with.
    """

    def __init__(self, message: str, kind: str = "server_error", http_status: int = 502):
        super().__init__(message)
        self.kind = kind
        self.http_status = http_status


_OUT_OF_MEMORY = re.compile(
    r"more system memory|out of memory|signal: killed|unable to allocate|cudamalloc|insufficient memory|failed to allocate|cannot allocate",
    re.I,
)
REQUEST_TIMEOUT_SECONDS = 150
EMBED_TIMEOUT = (10, 600)
QUERY_EMBED_TIMEOUT = (10, 90)  # one question: a busy Ollama must not hold the chat (MSI §47)  # connect, read: a big batch on a slow PC may take minutes, an absent Ollama must not
EMBED_BATCH = 64  # passages per embedding request
# Bulk embedding (indexing a document, moving to another embedding model, saving many memories) ends with
# "keep_alive": 0, so Ollama unloads the embedding model right after the last passage and the chat model keeps the
# graphics card (2.8.1, MSI: after an upload nomic-embed-text and the chat model did not both fit, Ollama swapped them
# several times before the first answer, which then took 11 to 22 s to begin). Only the last request of a batch carries
# it: with every request, the embedding model would be loaded again for each group of EMBED_BATCH passages of a book.
BULK_EMBED_KEEP_ALIVE = 0


def _ollama_error_text(response) -> str:
    """The 'error' text Ollama put in the body of a failed response (best effort, short)."""
    try:
        body = response.json()
    except ValueError:
        return (response.text or "").strip()[:300]
    if isinstance(body, dict):
        return str(body.get("error") or body)[:300]
    return str(body)[:300]


def explain_ollama_error(model: str, detail: str, status: int | None = None) -> LLMBackendError:
    if _OUT_OF_MEMORY.search(detail or ""):
        return LLMBackendError(
            f"Not enough free memory to run model '{model}'. Close other programs, or choose a smaller model"
            + (f" (for example run 'ollama pull {SMALL_MODEL}' and select it in the chat)" if model != SMALL_MODEL else "")
            + ", then try again.",
            "out_of_memory", 503,
        )
    where = f" (HTTP {status})" if status else ""
    return LLMBackendError(f"Ollama could not answer with model '{model}'{where}" + (f": {detail}" if detail else "") + ".", "server_error", 502)


def _transport_error(model: str, e: requests.exceptions.RequestException) -> LLMBackendError | None:
    if isinstance(e, netguard.CloudModelOnPhone):
        return LLMBackendError(f"Model '{model}' runs online, not on your PC. Questions from the phone are answered only by "
                               f"models on the PC. Choose another model.", "cloud_on_phone", 403)
    if isinstance(e, netguard.OfflineBlocked):
        return LLMBackendError(f"StarkLLM is fully offline, so model '{model}' (which runs online) cannot be used. Turn off the "
                               f"fully offline switch in Settings > Privacy, or choose a model on this PC.", "offline", 403)
    if isinstance(e, requests.exceptions.Timeout):
        return LLMBackendError(
            f"Model '{model}' did not answer within {REQUEST_TIMEOUT_SECONDS} seconds. It may still be loading, or this computer is too slow "
            f"for it. Try again, or choose a smaller model.", "timeout", 504,
        )
    if isinstance(e, requests.exceptions.ConnectionError):
        return LLMBackendError("Could not reach Ollama. Make sure Ollama is installed and running on this computer, then try again.", "unreachable", 502)
    return None

def _openai_compatible_error(e: requests.exceptions.RequestException) -> LLMBackendError:
    """Message for an OpenAI-compatible service (cloud API, LM Studio, vLLM) that did not answer; never includes the API key."""
    if isinstance(e, netguard.OfflineBlocked):
        return LLMBackendError("StarkLLM is fully offline: it does not contact online AI services. Turn off the fully offline "
                               "switch in Settings > Privacy, or choose a model on this PC.", "offline", 403)
    status = getattr(getattr(e, "response", None), "status_code", None)
    if status in (401, 403):
        return LLMBackendError("The service rejected the API key (HTTP %s). Check the key in the model settings." % status, "auth", 502)
    if status == 404:
        return LLMBackendError("The service does not know this model or address (HTTP 404). Check the model name and base URL.", "not_found", 502)
    if status == 429:
        return LLMBackendError("The service is rate limiting this key (HTTP 429). Wait a moment and try again.", "rate_limit", 502)
    if isinstance(e, requests.exceptions.Timeout):
        return LLMBackendError("The service did not answer in time. Try again.", "timeout", 504)
    if isinstance(e, requests.exceptions.ConnectionError):
        return LLMBackendError("Could not reach the service. Check the base URL and your internet connection.", "unreachable", 502)
    return LLMBackendError("The service could not answer" + (f" (HTTP {status})" if status else "") + ".", "server_error", 502)


def same_model(a: str, b: str) -> bool:
    """Whether two Ollama names mean the same model: a name without a tag is ":latest". Different sizes of one family
    (qwen3:4b, qwen3:14b) are different models."""
    full = lambda name: name if ":" in name.split("/")[-1] else f"{name}:latest"
    return bool(a) and bool(b) and full(a) == full(b)


def registry_of(model_name: str) -> str:
    """The host a model is downloaded from: a name can start with one ("hf.co/user/model"), else Ollama's own."""
    first, slash, _rest = str(model_name or "").strip().removeprefix("https://").removeprefix("http://").partition("/")
    return first.lower() if slash and ("." in first or ":" in first or first.lower() == "localhost") else "registry.ollama.ai"


class LLMService:
    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL
        
    def get_available_models(self) -> List[str]:
        url = f"{self.base_url}/api/tags"
        try:
            response = netguard.get(url, feature="ollama", timeout=10)
            response.raise_for_status()
            models = response.json().get("models", [])
            if netguard.is_phone_request():   # a phone is offered only models that run on this PC
                models = [m for m in models if not (netguard.is_cloud_model(m["name"]) or netguard._remote_of(m))]
            return [m["name"] for m in models]
        except Exception as e:
            logger.error(f"Error fetching Ollama models: {e}")
            return []

    def get_detailed_models(self) -> List[dict]:
        """Fetch full model metadata from Ollama (size, modified, parameters, etc.)."""
        url = f"{self.base_url}/api/tags"
        try:
            response = netguard.get(url, feature="ollama", timeout=10)
            response.raise_for_status()
            models = response.json().get("models", [])
            return models
        except Exception as e:
            logger.error(f"Error fetching detailed Ollama models: {e}")
            return []

    def get_recommended_catalog(self) -> List[dict]:
        """Return curated list of recommended models with installation status."""
        installed = set(self.get_available_models())
        catalog = []
        for item in RECOMMENDED_MODELS:
            is_installed = any(same_model(item["name"], m) for m in installed)
            catalog.append({
                **item,
                "is_installed": is_installed
            })
        return catalog

    def pull_model_stream(self, model_name: str) -> Generator[str, None, None]:
        """Stream progress of model download from Ollama."""
        url = f"{self.base_url}/api/pull"
        payload = {"name": model_name, "stream": True}
        try:
            with netguard.post(url, feature="model_download", via=registry_of(model_name), json=payload, stream=True, timeout=1800) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if line:
                        yield line.decode("utf-8") + "\n"
        except requests.exceptions.RequestException as e:
            logger.error(f"Error streaming pull for model {model_name}: {e}")
            yield json.dumps({"error": str(e)}) + "\n"

    def pull_model(self, model_name: str, timeout: int = 3600) -> None:
        """Download a model and wait until it is installed. Raises RuntimeError when the pull fails."""
        last = {}
        for line in self.pull_model_stream(model_name):
            try:
                last = json.loads(line)
            except ValueError:
                continue
            if last.get("error"):
                raise RuntimeError(f"Could not download model '{model_name}': {last['error']}")
        if last.get("status") != "success":
            raise RuntimeError(f"Download of model '{model_name}' did not finish.")

    def delete_model(self, model_name: str) -> bool:
        """Delete an installed model from Ollama."""
        url = f"{self.base_url}/api/delete"
        payload = {"name": model_name}
        try:
            response = netguard.delete(url, feature="ollama", json=payload, timeout=30)
            response.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"Error deleting Ollama model {model_name}: {e}")
            return False

    def generate_chat(
        self,
        model: str,
        messages: list[dict],
        stream: bool = False,
        options: dict = None,
        provider: str = "ollama",
        api_key: str = None,
        base_url: str = None,
        on_status=None,
    ):
        """on_status(status): called while a streamed answer of Ollama waits for its first word (MODEL_LOADING),
        from the thread that reads the stream; see _stream_response."""
        # OpenAI-Compatible endpoint (Cloud APIs or LM Studio / vLLM)
        if uses_openai_compatible(provider, base_url):
            target_base = base_url or "https://api.openai.com/v1"
            if stream:
                return strip_role_marker_stream(self._stream_openai_compatible(target_base, api_key, model, messages, options))
            else:
                return self._generate_openai_compatible(target_base, api_key, model, messages, options)

        # Default: Local Ollama
        try:
            netguard.check_model(model)  # a ":cloud" model leaves this PC: it obeys the offline switch and is logged
        except (netguard.OfflineBlocked, netguard.ModelHostUnknown) as e:
            raise _transport_error(model, e) from e
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": model,
            "messages": messages,
            "stream": stream,
            # Ollama ignores this for models without a thinking mode.
            "think": settings.OLLAMA_THINK,
        }
        
        options = dict(options or {})
        if "num_ctx" not in options:
            # a different window makes Ollama reload the model: per model it only grows, so it settles quickly
            # more than 16384 only when the prompt needs it and the model and the PC allow it (context_budget)
            limit = CONTEXT_MAX
            if context_budget.needed_window(messages, options.get("num_predict")) > CONTEXT_MAX:
                limit = context_budget.max_context(model)
            size = max(context_window(messages, options.get("num_predict"), limit), _context_used.get(model, 0))
            _context_used[model] = size
            options["num_ctx"] = size
        payload["options"] = options

        if stream:
            return strip_role_marker_stream(self._stream_response(url, payload, on_status))
        else:
            try:
                for last in (False, True):
                    response = netguard.post(url, feature="ollama", json=payload, timeout=REQUEST_TIMEOUT_SECONDS)
                    if response.status_code == 404:
                        raise ModelNotFoundError(f"Model '{payload.get('model')}' not found in Ollama. Please ensure it is pulled (e.g. ollama pull {payload.get('model')}).")
                    if response.status_code >= 400:
                        raise explain_ollama_error(payload.get("model"), _ollama_error_text(response), response.status_code)
                    data = response.json()
                    message = data.get("message") or {}
                    if message.get("content"):
                        message["content"] = strip_role_marker(message["content"])
                    if (message.get("content") or "").strip():
                        return data
                    if last or not message.get("thinking"):
                        raise empty_answer_error(model, bool(message.get("thinking")))
                    # only thinking, no answer: once more without thinking (ANSWER_NOW)
                    logger.warning(f"Model '{model}' wrote only thinking and no answer; asked once more without thinking")
                    payload = without_thinking(payload)
            except LLMBackendError as e:
                logger.error(f"LLM API Error ({e.kind}): {e}")
                raise
            except requests.exceptions.RequestException as e:
                logger.error(f"LLM API Error: {e}")
                friendly = _transport_error(payload.get("model"), e)
                if friendly:
                    raise friendly from e
                raise

    def generate_json(self, model: str, messages: list[dict], schema: dict, timeout: float = 90, cancelled=None) -> str:
        """The model's answer in the form of a JSON schema, as text, from the Ollama on this PC and nowhere else: a cloud
        model, or an Ollama address that is not this PC, is refused before anything is sent. The answer is
        streamed so that it can be given up: when cancelled() says so (the user asks a question in the chat) the
        connection is closed and Ollama stops. Raises Cancelled, TimeoutError, or the errors of generate_chat."""
        from app.services.second_reader import ANSWER_TOKENS, Cancelled, ollama_payload
        if netguard.is_cloud_model(model) or not on_this_pc(self.base_url):
            raise CloudRefused(f"'{model}' does not run on this PC.")
        size = max(context_window(messages, ANSWER_TOKENS), _context_used.get(model, 0))
        _context_used[model] = size
        payload = ollama_payload(model, messages, schema, size, stream=True)
        until = time.monotonic() + timeout
        out = []
        try:
            with netguard.post(f"{self.base_url}/api/chat", feature="ollama", json=payload, stream=True,
                               timeout=(10, max(1, timeout))) as response:
                if response.status_code == 404:
                    raise ModelNotFoundError(f"Model '{model}' not found in Ollama.")
                if response.status_code >= 400:
                    raise explain_ollama_error(model, _ollama_error_text(response), response.status_code)
                for line in response.iter_lines():
                    if cancelled is not None and cancelled():
                        raise Cancelled()
                    if time.monotonic() > until:
                        raise TimeoutError("the model took too long")
                    if not line:
                        continue
                    data = json.loads(line)
                    if data.get("error"):
                        raise explain_ollama_error(model, str(data["error"])[:300])
                    out.append((data.get("message") or {}).get("content") or "")
                    if data.get("done"):
                        break
        except requests.exceptions.Timeout as e:
            raise TimeoutError("the model took too long") from e
        return "".join(out)

    def _stream_openai_compatible(
        self,
        base_url: str,
        api_key: str,
        model: str,
        messages: list[dict],
        options: dict = None
    ) -> Generator[str, None, None]:
        url = f"{base_url.rstrip('/')}/chat/completions"
        headers = {
            "Content-Type": "application/json"
        }
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        payload = {
            "model": model,
            "messages": messages,
            "stream": True
        }
        if options:
            if "temperature" in options: payload["temperature"] = options["temperature"]
            if "top_p" in options: payload["top_p"] = options["top_p"]
            if "max_tokens" in options: payload["max_tokens"] = options["max_tokens"]

        try:
            with netguard.post(url, feature="cloud_llm", json=payload, headers=headers, stream=True, timeout=180) as response:
                response.raise_for_status()
                wrote, thought = False, False
                for line in response.iter_lines():
                    if line:
                        line_str = line.decode("utf-8").strip()
                        if line_str.startswith("data: "):
                            data_str = line_str[6:].strip()
                            if data_str == "[DONE]":
                                break
                            try:
                                chunk = json.loads(data_str)
                                choices = chunk.get("choices", [])
                                if choices:
                                    delta = choices[0].get("delta", {})
                                    thought = thought or bool(delta.get("reasoning_content"))
                                    content = delta.get("content", "")
                                    if content:
                                        wrote = wrote or bool(content.strip())
                                        yield content
                            except Exception:
                                pass
                if not wrote:
                    raise empty_answer_error(model, thought)
        except LLMBackendError:
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"OpenAI-Compatible Streaming API Error: {e}")
            raise _openai_compatible_error(e) from e

    def _generate_openai_compatible(
        self,
        base_url: str,
        api_key: str,
        model: str,
        messages: list[dict],
        options: dict = None
    ) -> dict:
        url = f"{base_url.rstrip('/')}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        payload = {
            "model": model,
            "messages": messages,
            "stream": False
        }
        if options:
            if "temperature" in options: payload["temperature"] = options["temperature"]
            if "top_p" in options: payload["top_p"] = options["top_p"]
            if "max_tokens" in options: payload["max_tokens"] = options["max_tokens"]

        try:
            response = netguard.post(url, feature="cloud_llm", json=payload, headers=headers, timeout=180)
            response.raise_for_status()
            data = response.json()
            content = strip_role_marker(data["choices"][0]["message"]["content"])
            if not (content or "").strip():
                raise empty_answer_error(model, bool(data["choices"][0]["message"].get("reasoning_content")))
            return {"message": {"content": content}}
        except LLMBackendError:
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"OpenAI-Compatible API Error: {e}")
            raise _openai_compatible_error(e) from e

    def _stream_response(self, url: str, payload: dict, on_status=None) -> Generator[str, None, None]:
        """The answer of Ollama, piece by piece. Two things are asked again once, before anything of the answer was
        shown: a request that got no word at all within settings.FIRST_TOKEN_TIMEOUT_SECONDS (a model load that hangs,
        2.8.1), and an answer that was only thinking (without_thinking). Neither ends with an empty answer: the
        second time it is an LLMBackendError the chat shows."""
        model = payload.get("model")
        waited_again, thought_again = False, False
        try:
            while True:
                try:
                    wrote, thought = yield from self._stream_once(url, payload, on_status)
                except _NoFirstWord:
                    if waited_again:
                        raise no_first_word_error(model, settings.FIRST_TOKEN_TIMEOUT_SECONDS)
                    waited_again = True
                    logger.warning(f"Model '{model}' wrote nothing within {settings.FIRST_TOKEN_TIMEOUT_SECONDS:g} s: "
                                   f"request given up, asked once more")
                    continue
                if wrote:
                    return
                if thought and not thought_again:
                    thought_again = True
                    logger.warning(f"Model '{model}' wrote only thinking and no answer; asked once more without thinking")
                    payload = without_thinking(payload)
                    continue
                raise empty_answer_error(model, thought)
        except LLMBackendError as e:
            logger.error(f"LLM Streaming API Error ({e.kind}): {e}")
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"LLM Streaming API Error: {e}")
            friendly = _transport_error(model, e)
            if friendly:
                raise friendly from e
            raise

    def _stream_once(self, url: str, payload: dict, on_status=None):
        """One request to Ollama: yields the pieces of the answer, returns (wrote, thought). Raises _NoFirstWord when
        Ollama sent nothing within the hard limit."""
        response, lines, first = self._first_line(url, payload, on_status)
        with response:
            if response.status_code == 404:
                raise ModelNotFoundError(f"Model '{payload.get('model')}' not found in Ollama. Please ensure it is pulled (e.g. ollama pull {payload.get('model')}).")
            if response.status_code >= 400:
                raise explain_ollama_error(payload.get("model"), _ollama_error_text(response), response.status_code)
            wrote, thought = False, False
            _stream_stats.value = None
            for line in (itertools.chain((first,), lines) if first is not None else ()):
                if line:
                    data = json.loads(line)
                    if data.get("error"):
                        # Ollama reports a runner crash (often out of memory) as an error line inside a 200 stream
                        raise explain_ollama_error(payload.get("model"), str(data["error"])[:300])
                    if data.get("done") and data.get("eval_count") and data.get("eval_duration"):
                        _stream_stats.value = {"tokens": int(data["eval_count"]),
                                               "seconds": float(data["eval_duration"]) / 1e9}
                    message = data.get("message") or {}
                    # thinking ("message.thinking") is only noted, never passed on: the user sees the answer alone
                    thought = thought or bool(message.get("thinking"))
                    if message.get("content"):
                        wrote = wrote or bool(message["content"].strip())
                        yield message["content"]
            return wrote, thought

    def _first_line(self, url: str, payload: dict, on_status=None):
        """(response, the iterator of its lines, its first line or None), watched until Ollama sends something.

        Ollama sends nothing, not even the HTTP header, while it loads the model and reads the prompt. A second thread
        does the request and waits for the first line; this one looks at the clock: every
        settings.MODEL_LOADING_NOTICE_SECONDS it calls on_status(MODEL_LOADING), and after
        settings.FIRST_TOKEN_TIMEOUT_SECONDS it ends the connection (Ollama sees that and drops the request) and raises
        _NoFirstWord. After the first line the stream is read here directly: a normal answer costs one short thread
        and nothing per piece. The connection is also given to whoever listened in this thread (answer_runs: Stop)."""
        notice = max(0.01, float(settings.MODEL_LOADING_NOTICE_SECONDS))
        limit = max(0.01, float(settings.FIRST_TOKEN_TIMEOUT_SECONDS))
        outer = getattr(netguard._opened, "listener", None)
        sockets, got, ready = [], {}, threading.Event()

        def opened(sock):
            sockets.append(sock)
            if outer is not None:
                outer(sock)

        def ask():
            try:
                with netguard.connections_to(opened):
                    # the socket waits longer than the watch, so that the watch decides
                    got["response"] = netguard.post(url, feature="ollama", json=payload, stream=True,
                                                    timeout=max(REQUEST_TIMEOUT_SECONDS, limit + 10))
                if got["response"].status_code < 400:
                    got["lines"] = got["response"].iter_lines()
                    got["first"] = next(got["lines"], None)
            except BaseException as e:  # given to the thread that waits
                got["error"] = e
            finally:
                ready.set()

        threading.Thread(target=ask, name="ollama-first-word", daemon=True).start()
        started = time.monotonic()
        while not ready.wait(min(notice, max(0.0, limit - (time.monotonic() - started)))):
            if time.monotonic() - started >= limit:
                for sock in sockets:
                    netguard.end_connection(sock)
                try:
                    if "response" in got:
                        got["response"].close()
                except Exception:
                    pass
                raise _NoFirstWord()
            if on_status is not None:
                try:
                    on_status(MODEL_LOADING)
                except Exception as e:  # a note for the page must never end the answer
                    logger.warning(f"status note not sent: {e}")
        if "error" in got:
            raise got["error"]
        return got["response"], got.get("lines", iter(())), got.get("first")

    @staticmethod
    def _check_embedding_model(model: str) -> None:
        # where it matters (netguard.model_host) the embedding model runs on this PC too
        if netguard.is_phone_request() or netguard.is_offline():
            netguard.check_model(model)

    def generate_embeddings(self, model: str, prompt: str, timeout=None, keep_alive=None) -> list[float]:
        """One embedding. The embedding of a question keeps Ollama's normal keep_alive (keep_alive=None): when the
        embedding model and the chat model both fit on the graphics card, both stay loaded and nothing is swapped. When
        they do not fit, loading the embedding model pushes the chat model out whatever keep_alive says, and the chat
        model is loaded again for the answer either way; "keep_alive": 0 here would only add a load of the embedding
        model to every question on the PCs where both fit."""
        self._check_embedding_model(model)
        url = f"{self.base_url}/api/embeddings"
        payload = {
            "model": model,
            "prompt": prompt
        }
        if keep_alive is not None:
            payload["keep_alive"] = keep_alive
        try:
            response = netguard.post(url, feature="ollama", json=payload, timeout=timeout or EMBED_TIMEOUT)
            response.raise_for_status()
            return response.json().get("embedding", [])
        except requests.exceptions.RequestException as e:
            logger.error(f"LLM Embeddings API Error: {e}")
            raise

    def generate_embeddings_batch(self, model: str, prompts: List[str]) -> List[List[float]]:
        """Embeddings of many passages, EMBED_BATCH per request (N27: a whole book went to Ollama in one request; in
        the MSI test of 17 Nov 2026 it answered 400 twice and every passage of the book was then embedded alone)."""
        self._check_embedding_model(model)
        out: List[List[float]] = []
        for i in range(0, len(prompts), EMBED_BATCH):
            last = i + EMBED_BATCH >= len(prompts)
            out.extend(self._embed_group(model, prompts[i:i + EMBED_BATCH],
                                         BULK_EMBED_KEEP_ALIVE if last else None))
        return out

    def _embed_group(self, model: str, group: List[str], keep_alive=None) -> List[List[float]]:
        """keep_alive: sent with the request when not None (BULK_EMBED_KEEP_ALIVE with the last group of a batch)."""
        url = f"{self.base_url}/api/embed"
        body = {"model": model, "input": group}
        if keep_alive is not None:
            body["keep_alive"] = keep_alive
        try:
            response = netguard.post(url, feature="ollama", json=body, timeout=EMBED_TIMEOUT)
            response.raise_for_status()
            embeddings = response.json().get("embeddings", [])
            if len(embeddings) != len(group):
                raise ValueError(f"Ollama returned {len(embeddings)} embeddings for {len(group)} passages")
            return embeddings
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout):
            # Ollama is not there or hangs: one request per passage would only fail the same way, once per passage
            # (a document stayed at "embedding" for hours), so the document fails now with a message that says why
            raise
        except requests.exceptions.HTTPError as e:
            status = getattr(e.response, "status_code", None)
            if status == 404:
                raise  # the embedding model is not installed: describe_indexing_error says what to do
            detail = ""
            try:
                detail = (e.response.text or "")[:300]
            except Exception:
                pass
            logger.warning(f"Ollama refused a batch of {len(group)} passage(s) ({status}): {detail}")
        except (requests.exceptions.RequestException, ValueError) as e:
            logger.warning(f"Batch embedding of {len(group)} passage(s) failed: {e}")
        # only the refused group is split (halves, down to single passages on the older single-passage API), so one
        # passage Ollama does not take costs a few requests instead of one request per passage of the whole book
        if len(group) == 1:
            return [self.generate_embeddings(model, group[0], keep_alive=keep_alive)]
        mid = len(group) // 2
        return self._embed_group(model, group[:mid]) + self._embed_group(model, group[mid:], keep_alive)

llm_service = LLMService()
