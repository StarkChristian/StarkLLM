import requests
import json
import logging
import re
import threading
import time
from typing import Generator, List
from app.core.config import settings
from app.core import eval_build, netguard
from app.services import always_thinks, embed_job, endless_answer, model_list, ollama_first_token, ollama_version, one_system, small_cpu
from app.services import model_window, question_embed
from app.services.model_window import CONTEXT_MAX, CONTEXT_MIN, _context_used, context_window, note_call, request_window  # noqa: F401
from app.services.ollama_first_token import ANSWER_NOW, MODEL_LOADING, ask_again, status_marker, without_thinking  # noqa: F401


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
RECOMMENDED_MODELS = model_list.recommended()  # the list is core/model_list.json
UNCENSORED_MODELS = model_list.uncensored()

# the model an "out of memory" message names: the smallest chat model of core/model_tiers.json (Apache-2.0)
SMALL_MODEL = "qwen3:4b-instruct"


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
    error = _empty_answer_error(model, thought)
    error.thought = thought
    return error


def _empty_answer_error(model: str, thought: bool) -> "LLMBackendError":
    if thought:
        return LLMBackendError(
            f"Model '{model}' used its whole token limit for thinking and wrote no answer. Raise the token limit "
            f"(max tokens) in the settings, or choose a model without a thinking mode.",
            "empty_answer", 502,
        )
    return LLMBackendError(f"Model '{model}' returned an empty answer. Try again or choose another model.", "empty_answer", 502)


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


# The model's own count and time of what it wrote in the last stream of this thread (Ollama: eval_count, eval_duration),
# without loading the model and reading the prompt: the speed line under an answer (api/chat.py, take_stream_stats).
_stream_stats = threading.local()


def take_stream_stats():
    """{"tokens", "seconds"} of the last finished stream read in this thread, once; None when the model did not say."""
    got = getattr(_stream_stats, "value", None)
    _stream_stats.value = None
    return got


class LLMBackendError(requests.exceptions.RequestException):
    """Ollama could not answer. str(e) is a message the user can act on: no internal URLs, no raw HTTP text.

    kind: out_of_memory | timeout | unreachable | empty_answer | server_error;  http_status: what an API endpoint should answer with.
    """

    def __init__(self, message: str, kind: str = "server_error", http_status: int = 502):
        super().__init__(message)
        self.kind = kind
        self.http_status = http_status


class CloudModelRefused(LLMBackendError):
    """The model does not run on this PC (an Ollama cloud model, also under another name made with `ollama cp`, or an
    online service), and the part of the app that asked may use only models on this PC (generate_chat allow_cloud)."""

    def __init__(self, model: str, host: str = ""):
        super().__init__(f"Model '{model}' runs online, not on your computer. This part of StarkLLM uses only models on this computer. "
                         f"Choose a model on this computer, then try again.", "cloud_refused", 403)
        self.model, self.host = model, host


class NoLocalModel(LLMBackendError):
    """Neither the model asked for nor the engine's own model runs on this PC (local_or_default)."""

    def __init__(self, model: str):
        super().__init__(f"Model '{model}' runs online, not on your computer, and no model on this computer is set up for this. "
                         f"Choose a model on this computer (in the chat's model list or in Models), then try again.",
                         "no_local_model", 409)
        self.model = model


# what this PC's Ollama said a model is local: asked once per request (generate_chat), kept a few seconds so the many
# calls of one job (a summary of a big document) do not ask before each call. A model elsewhere is never kept.
LOCAL_SECONDS = 10.0
_local_seen: dict = {}
_local_lock = threading.Lock()


def _local_key(model: str):
    return (settings.OLLAMA_BASE_URL, netguard._model_key(model))


def host_of(model: str) -> str:
    """The other computer the model runs on ("ollama.com"), "" when this PC's Ollama runs it itself. Ollama is asked
    (netguard.model_host, ask_now): a cloud model can have any name (`ollama cp`). Raises netguard.ModelHostUnknown
    when Ollama does not say."""
    if not (model or "").strip():
        return ""
    key = _local_key(model)
    with _local_lock:
        at = _local_seen.get(key)
    if at is not None and time.monotonic() - at < LOCAL_SECONDS and not netguard.is_cloud_model(model):
        return ""
    host = netguard.model_host(model, ask_now=True)
    with _local_lock:
        if host:
            _local_seen.pop(key, None)
        else:
            _local_seen[key] = time.monotonic()
    return host


def answer_host(provider: str, base_url: str = None, model: str = None):
    """The computer on the internet that writes an answer of the chat, for the line under it ("Answered by ... (cloud)"),
    else None: the online service (cloud_host), or the servers a model of this PC's Ollama runs on ("ollama.com" for
    Ollama's cloud models, host_of). None while such a model is not used at all (fully offline, a question from the
    phone), when Ollama does not say where it runs, and for a computer at home."""
    host = cloud_host(provider, base_url)
    if host or uses_openai_compatible(provider, base_url) or not (model or "").strip():
        return host
    if netguard.is_offline() or netguard.is_phone_request():
        return None
    try:
        at = host_of(model)
    except Exception:   # Ollama did not say: nothing is claimed
        return None
    return at if at and netguard.classify(at) == "internet" else None


def runs_here(model: str) -> bool:
    """Whether this PC's Ollama runs the model itself (host_of)."""
    return bool((model or "").strip()) and not host_of(model)


def require_local(model: str) -> None:
    """Raises CloudModelRefused when the model does not run on this PC, an LLMBackendError ("unreachable") when Ollama
    does not say where it runs. Nothing has been sent at that point."""
    try:
        host = host_of(model)
    except netguard.ModelHostUnknown as e:
        raise _transport_error(model, e) from e
    if not host:
        return
    if netguard.is_offline() or netguard.is_phone_request():
        try:   # the stricter rule says it in its own words (fully offline, a question from the phone)
            netguard.check_model(model)
        except (netguard.OfflineBlocked, netguard.ModelHostUnknown) as e:
            raise _transport_error(model, e) from e
    netguard.record("ollama_cloud_model", host, scheme="https", outcome="blocked", error="only models on this computer")
    raise CloudModelRefused(model, host)


def local_or_default(name: str = None) -> str:
    """The model for a part of the app that the user did not give a model in the same view (a file question, Studio,
    summaries, memories, OCR, ...): the name when it runs on this PC, else the engine's own model
    (settings.DEFAULT_TEXT_MODEL) when that runs on this PC, else NoLocalModel. Ollama not answering: LLMBackendError."""
    fallback = settings.DEFAULT_TEXT_MODEL
    name = (name or "").strip() or fallback
    unknown = None
    for candidate in dict.fromkeys(m for m in (name, fallback) if m):
        try:
            if runs_here(candidate):
                return candidate
        except netguard.ModelHostUnknown as e:
            unknown = e
    if unknown is not None:
        raise _transport_error(name, unknown) from unknown
    raise NoLocalModel(name)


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
    # the engine's own words (a template error, a stack trace) are for the engine log, not for the chat (engine_error.py)
    logger.error(f"Ollama could not answer with model '{model}'" + (f" (HTTP {status})" if status else "") + f": {detail}")
    return LLMBackendError(f"Model '{model}' stopped with an error and gave no answer. Try again, or choose another "
                           f"model. The details are in the engine log.", "server_error", 502)


def _transport_error(model: str, e: requests.exceptions.RequestException,
                     seconds: float = None) -> LLMBackendError | None:
    """seconds: the read timeout of the request that failed (a streamed answer waits longer)."""
    if isinstance(e, netguard.CloudModelOnPhone):
        return LLMBackendError(f"Model '{model}' runs online, not on your computer. Questions from the phone are answered only by "
                               f"models on the computer. Choose another model.", "cloud_on_phone", 403)
    if isinstance(e, netguard.OfflineBlocked):
        return LLMBackendError(f"StarkLLM is fully offline, so model '{model}' (which runs online) cannot be used. Turn off the "
                               f"fully offline switch in Settings > Privacy and permissions, or choose a model on this computer.", "offline", 403)
    if isinstance(e, requests.exceptions.Timeout):
        return LLMBackendError(
            f"Model '{model}' did not answer within {int(seconds or REQUEST_TIMEOUT_SECONDS)} seconds. It may still be loading, or this computer is too slow "
            f"for it. Try again, or choose a smaller model.", "timeout", 504,
        )
    if isinstance(e, requests.exceptions.ConnectionError):
        return LLMBackendError("Could not reach Ollama. Make sure Ollama is installed and running on this computer, then try again.", "unreachable", 502)
    return None

def _openai_compatible_error(e: requests.exceptions.RequestException) -> LLMBackendError:
    """Message for an OpenAI-compatible service (cloud API, LM Studio, vLLM) that did not answer; never includes the API key."""
    if isinstance(e, netguard.OfflineBlocked):
        return LLMBackendError("StarkLLM is fully offline: it does not contact online AI services. Turn off the fully offline "
                               "switch in Settings > Privacy and permissions, or choose a model on this computer.", "offline", 403)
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
        for item in model_list.all_models():  # the uncensored ones too: they carry "uncensored": true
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
                        yield ollama_version.mark_too_old(line.decode("utf-8")) + "\n"
        except requests.exceptions.RequestException as e:
            logger.error(f"Error streaming pull for model {model_name}: {e}")
            # Ollama answers 412 "requires a newer version" when it is too old for the model: the app says it in its own words
            body = getattr(getattr(e, "response", None), "text", "") or ""
            too_old = getattr(getattr(e, "response", None), "status_code", None) == 412 or ollama_version.is_too_old_message(body)
            yield json.dumps({"error": str(e), **({"code": ollama_version.TOO_OLD} if too_old else {})}) + "\n"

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
        once=None,
        allow_cloud: bool = False,
    ):
        """Local only by default: a model that does not run on this PC (an Ollama cloud model under any name, an online
        OpenAI-compatible service) is refused before anything is sent (CloudModelRefused), unless allow_cloud. Only a
        view where the user picked the model passes allow_cloud=True (the chat, its summaries, a picture
        question); every other part of the app takes local_or_default(name).
        once (empty_answer.Once): the request that follows an answer without a word after a tool. on_status(status): called while a streamed answer of Ollama waits for its first word (MODEL_LOADING),
        from the thread that reads the stream; see _stream_response."""
        options = eval_build.model_options(options)  # the eval build: temperature 0, a fixed seed (app/core/eval_build.py)
        # OpenAI-Compatible endpoint (Cloud APIs or LM Studio / vLLM)
        if uses_openai_compatible(provider, base_url):
            target_base = base_url or "https://api.openai.com/v1"
            online = None if allow_cloud else cloud_host(provider, target_base)
            if online and netguard.is_offline():   # the stricter rule says it in its own words
                raise _openai_compatible_error(netguard.OfflineBlocked(online, "cloud_llm"))
            if online:
                raise CloudModelRefused(model, online)
            if stream:
                return strip_role_marker_stream(self._stream_openai_again(once, target_base, api_key, model, messages, options))
            try:
                return self._generate_openai_compatible(target_base, api_key, model, messages, options)
            except LLMBackendError as e:
                if once is None or e.kind != "empty_answer":
                    raise
                return self._generate_openai_compatible(target_base, api_key, model, once.messages(), options)

        # Default: Local Ollama
        if not allow_cloud:
            require_local(model)
        try:
            netguard.check_model(model)  # a ":cloud" model leaves this PC: it obeys the offline switch and is logged
        except (netguard.OfflineBlocked, netguard.ModelHostUnknown) as e:
            raise _transport_error(model, e) from e
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": model,
            "messages": messages,
            "stream": stream,
            "think": settings.OLLAMA_THINK,  # Ollama ignores this for models without a thinking mode.
            **small_cpu.hold(model),  # a small PC keeps the chat model loaded between questions
        }
        options = dict(options or {})
        if "num_ctx" not in options:
            options["num_ctx"] = request_window(model, messages, options.get("num_predict"))
        payload = always_thinks.without_thought(dict(payload, options=options))

        if stream:
            return strip_role_marker_stream(self._stream_response(url, payload, on_status, once))
        else:
            # also streamed, and put together here: a limit on the whole answer would cut a long one (ollama_first_token)
            return ollama_first_token.whole(url, dict(payload, stream=True), once)

    def generate_json(self, model: str, messages: list[dict], schema: dict, timeout: float = 90, cancelled=None) -> str:
        """The model's answer in the form of a JSON schema, as text, from the Ollama on this PC and nowhere else: a cloud
        model, or an Ollama address that is not this PC, is refused before anything is sent. The answer is
        streamed so that it can be given up: when cancelled() says so (the user asks a question in the chat) the
        connection is closed and Ollama stops. Raises Cancelled, TimeoutError, or the errors of generate_chat."""
        from app.services.second_reader import ANSWER_TOKENS, Cancelled, ollama_payload
        if not on_this_pc(self.base_url):
            raise CloudRefused(f"'{model}' does not run on this computer.")
        try:
            here = runs_here(model)
        except netguard.ModelHostUnknown as e:
            raise CloudRefused(f"Ollama did not say where '{model}' runs.") from e
        if not here:
            raise CloudRefused(f"'{model}' does not run on this computer.")
        size = request_window(model, messages, ANSWER_TOKENS)
        payload = one_system.for_model(ollama_payload(model, messages, schema, size, stream=True))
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
                        note_call(payload, data)
                        break
        except requests.exceptions.Timeout as e:
            raise TimeoutError("the model took too long") from e
        return "".join(out)

    def _stream_openai_again(self, once, base_url, api_key, model, messages, options):
        """The stream of an online or LM Studio model; after a tool an answer without a word is asked for once more."""
        try:
            yield from self._stream_openai_compatible(base_url, api_key, model, messages, options)
        except LLMBackendError as e:
            if once is None or e.kind != "empty_answer":
                raise
            yield from self._stream_openai_compatible(base_url, api_key, model, once.messages(), options)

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
        payload = one_system.for_model(payload)  # several system messages at the start as one
        if options:
            if "temperature" in options: payload["temperature"] = options["temperature"]
            if "top_p" in options: payload["top_p"] = options["top_p"]
            if "max_tokens" in options: payload["max_tokens"] = options["max_tokens"]

        try:
            with netguard.post(url, feature="cloud_llm", json=payload, headers=headers, stream=True, timeout=180) as response:
                response.raise_for_status()
                wrote, thought = False, False
                watch = endless_answer.Watch(payload, window=False)
                for line in response.iter_lines():
                    if line:
                        line_str = line.decode("utf-8").strip()
                        if line_str.startswith("data: "):
                            data_str = line_str[6:].strip()
                            if data_str == "[DONE]":
                                break
                            piece = ""
                            try:
                                chunk = json.loads(data_str)
                                choices = chunk.get("choices", [])
                                if choices:
                                    delta = choices[0].get("delta", {})
                                    thought = thought or bool(delta.get("reasoning_content"))
                                    content = delta.get("content", "")
                                    piece = str(content or delta.get("reasoning_content") or "")
                                    if content:
                                        wrote = wrote or bool(content.strip())
                                        yield content
                                    thought = thought or (choices[0].get("finish_reason") == "length" and not wrote)
                            except Exception:
                                pass
                            why = watch.why(piece) if piece else None
                            if why:  # leaving closes the connection, and the provider stops writing (and counting)
                                _stream_stats.value = {"tokens": 0, "seconds": 0.0, "endless": why}
                                break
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
        payload = one_system.for_model(payload)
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
                raise empty_answer_error(model, bool(data["choices"][0]["message"].get("reasoning_content"))
                                         or data["choices"][0].get("finish_reason") == "length")
            return {"message": {"content": content}}
        except LLMBackendError:
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"OpenAI-Compatible API Error: {e}")
            raise _openai_compatible_error(e) from e

    def _stream_response(self, url: str, payload: dict, on_status=None, once=None) -> Generator[str, None, None]:
        # the watch of the first word, one more try for an answer that was only thinking (ollama_first_token.py)
        return ollama_first_token.stream(url, payload, on_status, once=once)

    @staticmethod
    def _check_embedding_model(model: str) -> None:
        # where it matters (netguard.model_host) the embedding model runs on this PC too
        if netguard.is_phone_request() or netguard.is_offline():
            netguard.check_model(model)

    @question_embed.shared     # the documents, the memories and the earlier chats share one request (question_embed.py)
    def generate_embeddings(self, model: str, prompt: str, timeout=None, keep_alive=None) -> list[float]:
        """One embedding. The embedding of a question keeps Ollama's normal keep_alive (keep_alive=None): when the
        embedding model and the chat model both fit on the graphics card, both stay loaded and nothing is swapped. When
        they do not fit, loading the embedding model pushes the chat model out whatever keep_alive says, and the chat
        model is loaded again for the answer either way; "keep_alive": 0 here would only add a load of the embedding
        model to every question on the PCs where both fit."""
        self._check_embedding_model(model)
        url = f"{self.base_url}/api/embeddings"
        payload = {"model": model, "prompt": prompt}
        if keep_alive is not None:
            payload["keep_alive"] = keep_alive
        try:
            response = netguard.post(url, feature="ollama", json=payload, timeout=timeout or EMBED_TIMEOUT)
            response.raise_for_status()
            return model_window.note_embed(model, 1, response.json()).get("embedding", [])
        except requests.exceptions.RequestException as e:
            logger.error(f"LLM Embeddings API Error: {e}")
            raise

    def generate_embeddings_batch(self, model: str, prompts: List[str]) -> List[List[float]]:
        """Embeddings of many passages, EMBED_BATCH per request (N27: a whole book went to Ollama in one request; in
        the MSI test of 17 Nov 2026 it answered 400 twice and every passage of the book was then embedded alone)."""
        self._check_embedding_model(model)
        out: List[List[float]] = []
        embed_job.note_model(model)
        for i in range(0, len(prompts), EMBED_BATCH):
            # inside a reading job (embed_job.py) the model stays loaded until the job ends; else after the last group
            last = i + EMBED_BATCH >= len(prompts) and not embed_job.active()
            out.extend(self._embed_group(model, prompts[i:i + EMBED_BATCH],
                                         BULK_EMBED_KEEP_ALIVE if last else None))
        return out

    def release_embedding_model(self, model: str) -> None:
        """Ollama unloads the embedding model now (the end of a reading job). One tiny request with "keep_alive": 0."""
        response = netguard.post(f"{self.base_url}/api/embed", feature="ollama",
                                 json={"model": model, "input": ["."], "keep_alive": BULK_EMBED_KEEP_ALIVE}, timeout=(5, 60))
        response.raise_for_status()

    def _embed_group(self, model: str, group: List[str], keep_alive=None) -> List[List[float]]:
        """keep_alive: sent with the request when not None (BULK_EMBED_KEEP_ALIVE with the last group of a batch)."""
        url = f"{self.base_url}/api/embed"
        body = {"model": model, "input": group}
        if keep_alive is not None:
            body["keep_alive"] = keep_alive
        try:
            response = netguard.post(url, feature="ollama", json=body, timeout=EMBED_TIMEOUT)
            response.raise_for_status()
            embeddings = model_window.note_embed(model, len(group), response.json(), "embed_batch").get("embeddings", [])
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
