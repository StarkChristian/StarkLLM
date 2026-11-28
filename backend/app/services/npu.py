"""The Windows NPU for search, reranking and speech, when the PC has one (option 17, docs/npu.md).

Copilot+ PCs, Intel Core Ultra and AMD Ryzen AI PCs have a neural processing unit (NPU). When StarkLLM can use it for
the small models of document search (the embedding model and the reranker), the graphics card stays free for the chat
model. On a PC without an NPU nothing changes.

How (chosen for the least work, a small installer and all three NPU makers):
- Windows ML (Windows 11 24H2 and later) finds the NPU's execution provider for ONNX Runtime: OpenVINO for Intel,
  VitisAI for AMD Ryzen AI, QNN for Qualcomm Snapdragon X. Windows installs and updates these providers itself; the
  engine only needs Microsoft's small `windowsml` package (0.4 MB, a wrapper of the Windows ML C API) and the
  onnxruntime it already has (ChromaDB and the reranker use it). No vendor SDK is bundled.
- The provider is registered with onnxruntime (`register_execution_provider_library`), and a session is put on the NPU
  device ONNX Runtime reports (`get_ep_devices`, type NPU). Parts of a model the NPU cannot run stay on the processor
  inside the same session (ONNX Runtime does that by itself).
- NPUs want fixed tensor shapes, so the sessions get fixed sizes (`add_free_dimension_override_by_name`): BATCH x SEQ
  tokens for embeddings, MAX_CANDIDATES x MAX_TOKENS for the reranker. Inputs are padded; padding is masked, so the
  results do not change.

Search (embeddings): the same model as Ollama's `nomic-embed-text` (nomic-ai/nomic-embed-text-v1.5) in its official
ONNX export, fp16 (274 MB, Apache-2.0), pinned and checked by SHA-256, downloaded only when the user asks (Settings,
same flow and consent as the reranker). Measured against Ollama 0.40 on 5 texts in de/en/fr/tr: cosine 1.0000 for
every text, also with the fixed shapes, so the vectors already in the index stay valid and nothing is indexed again.
Ollama returns normalised vectors for passages (/api/embed) and raw mean-pooled ones for a question (/api/embeddings);
the NPU path returns exactly the same kind for each. Texts longer than SEQ tokens are left to Ollama (it reads more of
them), so they are embedded exactly as before.

Reranking: the reranker StarkLLM already has (services/reranker.py), with the same model file.

Speech (Whisper): stays on the processor. faster-whisper (CTranslate2) has no NPU backend, and Whisper on an NPU needs
a model compiled for each maker (QNN context binaries, OpenVINO IR, a Ryzen AI build); there is no single file that runs
on all three yet. Revisit when Windows ML offers one.

When it is used: the setting "Use the NPU for search and speech when available" is on by default only when the
detection is sure (the registry names an NPU, Windows ML has its provider, ONNX Runtime sees an NPU device of the same
maker) and a quick self-test passes (the NPU's results equal the processor's: cosine >= SELF_TEST_MIN_COSINE for
embeddings, a score difference <= RERANK_MAX_DIFF for the reranker). Any error, at any time, goes back to Ollama / the
processor without a message box; the status shows one calm line. Nothing here opens a network connection: the model
download and the optional Windows component download are started only by the user, go through the network layer and
are refused while fully offline.
"""
import json
import logging
import math
import os
import sys
import threading
import time
from functools import partial
from typing import Callable, Dict, List, Optional

from app.core import netguard

logger = logging.getLogger(__name__)

# ------------------------------------------------------------------------------------------------ the search model
EMBED_MODEL_ID = "nomic-embed-text-v1.5-fp16"
EMBED_MODEL_NAME = "nomic-embed-text v1.5 (ONNX, fp16) - the same model as Ollama's nomic-embed-text"
EMBED_LICENSE = "Apache-2.0"
EMBED_REVISION = "e9b6763023c676ca8431644204f50c2b100d9aab"
EMBED_URL = os.getenv("NPU_EMBED_URL", "https://huggingface.co/nomic-ai/nomic-embed-text-v1.5/resolve/"
                      + EMBED_REVISION + "/{path}")
EMBED_FILES = (
    {"name": "model.onnx", "path": "onnx/model_fp16.onnx", "size": 273859028,
     "sha256": "cf5b5a86edb00f895561803cfc04729090a958340b8ca2ad76c143f565f6bb04"},
    {"name": "tokenizer.json", "path": "tokenizer.json", "size": 711396,
     "sha256": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"},
)
EMBED_DOWNLOAD_BYTES = sum(f["size"] for f in EMBED_FILES)
# the Ollama model names this ONNX model replaces exactly (Ollama's nomic-embed-text is v1.5)
EMBED_FOR = {"nomic-embed-text", "nomic-embed-text:latest", "nomic-embed-text:v1.5"}
BATCH = 8      # passages per NPU call
SEQ = 512      # tokens per passage (a 700-character chunk is about 200); longer texts go to Ollama

SELF_TEST_MIN_COSINE = 0.999
RERANK_MAX_DIFF = 0.02
SELF_TEST_TEXTS = (
    "Rechnung der Stadtwerke vom 3. März 2026 über 148,20 EUR, fällig bis 17. März.",
    "What is the deadline for the tax return?",
    "La facture doit être payée avant le 15 avril.",
    "Kira sözleşmesi 1 Ocak 2027 tarihinde sona eriyor.",
)
# Windows ML execution providers of the three NPU makers
EP_VENDOR = {"OpenVINOExecutionProvider": "Intel", "VitisAIExecutionProvider": "AMD", "QNNExecutionProvider": "Qualcomm"}
PARTS = ("search", "rerank", "speech")
DIM_NAMES_BATCH = ("batch_size", "batch")
DIM_NAMES_SEQ = ("sequence_length", "seq_len", "sequence")


def data_dir() -> str:
    return os.path.abspath(os.getenv("STARKLLM_NPU_DATA_DIR") or "data")


def model_dir() -> str:
    return os.path.join(data_dir(), "models", EMBED_MODEL_ID)


def _settings_path() -> str:
    return os.path.join(data_dir(), "npu.json")


def embed_installed() -> bool:
    folder = model_dir()
    return all(os.path.isfile(os.path.join(folder, f["name"]))
               and os.path.getsize(os.path.join(folder, f["name"])) == f["size"] for f in EMBED_FILES)


_lock = threading.RLock()
_probe_cache: Optional[Dict] = None
_devices: List = []          # onnxruntime OrtEpDevice objects of type NPU (not JSON)
_catalog = None              # the Windows ML catalog stays open: the provider libraries stay loaded
_failed: Dict[str, Dict] = {}  # part -> {"at", "error"}: an error while running; that part is back on CPU / Ollama
_embedders: Dict[str, object] = {}
_job: Dict = {"state": "idle", "done": 0, "total": EMBED_DOWNLOAD_BYTES, "error": ""}
_component_job: Dict = {"state": "idle", "error": ""}
_self_test_running = False
_last_benchmark: Optional[Dict] = None


# ---------------------------------------------------------------------------------------------------------------
# settings (data/npu.json): the user's choice and the last self-test
# ---------------------------------------------------------------------------------------------------------------
_settings_cache: Dict = {}   # path -> settings (read once; every embedding call asks)


def _load_settings() -> Dict:
    path = _settings_path()
    with _lock:
        if path not in _settings_cache:
            try:
                with open(path, encoding="utf-8") as f:
                    raw = json.load(f)
                _settings_cache[path] = raw if isinstance(raw, dict) else {}
            except (OSError, ValueError):
                _settings_cache[path] = {}
        return dict(_settings_cache[path])


def _save_settings(values: Dict) -> None:
    os.makedirs(data_dir(), exist_ok=True)
    tmp = _settings_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(values, f, indent=2)
    os.replace(tmp, _settings_path())
    with _lock:
        _settings_cache[_settings_path()] = dict(values)


def set_choice(enabled: Optional[bool]) -> None:
    """The user's switch: True, False, or None for "decide by itself" (the default)."""
    with _lock:
        s = _load_settings()
        s["enabled"] = enabled
        _save_settings(s)
        _failed.clear()      # a new decision: try again
        _embedders.clear()
    _reset_reranker()


def _reset_reranker() -> None:
    try:
        from app.services import reranker
        reranker.reset()
    except Exception:
        pass


# ---------------------------------------------------------------------------------------------------------------
# detection
# ---------------------------------------------------------------------------------------------------------------
def _hardware_npus() -> List[Dict]:
    """The NPUs the desktop app found in the registry (data/hardware.json)."""
    try:
        from app.services import model_fit
        return list(model_fit.detect_hardware(data_dir()).get("npus") or [])
    except Exception:
        return []


def _engine_is_x64_on_arm() -> bool:
    """The engine's Python is x64 (the package is built for x64) while Windows runs on ARM64 (Snapdragon): the
    Qualcomm provider is ARM64 only, so it cannot be loaded into this process."""
    arch = (os.environ.get("PROCESSOR_ARCHITEW6432") or os.environ.get("PROCESSOR_ARCHITECTURE") or "").upper()
    import platform
    return arch == "ARM64" and platform.machine().upper() in ("AMD64", "X86_64")


def _windows_probe() -> Dict:
    """Ask Windows ML which NPU providers this PC has, register the ones that are installed with onnxruntime and list
    the NPU devices onnxruntime then sees. Downloads nothing: a provider Windows has not installed yet is only
    reported ("NotPresent"); see get_windows_component(). Returns {"reason", "eps", "devices", "error"}."""
    global _catalog
    if sys.platform != "win32":
        return {"reason": "not_windows", "eps": [], "devices": []}
    try:
        import onnxruntime as ort
        from windowsml import EpCatalog
    except Exception as e:  # not in this engine, or Windows ML cannot load (Windows older than 24H2)
        return {"reason": "runtime_missing", "eps": [], "devices": [], "error": str(e)[:200]}
    if not hasattr(ort, "register_execution_provider_library") or not hasattr(ort, "get_ep_devices"):
        return {"reason": "runtime_missing", "eps": [], "devices": [], "error": "onnxruntime too old"}
    eps = []
    try:
        if _catalog is None:
            _catalog = EpCatalog()
        for ep in _catalog.find_all_providers():
            if ep.name not in EP_VENDOR:
                continue
            state = ep.ready_state.name
            info = {"name": ep.name, "vendor": EP_VENDOR[ep.name], "state": state, "version": str(ep.version or "")}
            if state == "NotReady":
                ep.ensure_ready()  # installed on this PC: only makes it usable for this program, downloads nothing
                info["state"] = state = ep.ready_state.name
            if state == "Ready":
                try:
                    ort.register_execution_provider_library(ep.name, ep.library_path)
                except Exception as e:
                    if "already" not in str(e).lower():
                        info["error"] = str(e)[:200]
            eps.append(info)
        devices = [d for d in ort.get_ep_devices() if d.device.type == ort.OrtHardwareDeviceType.NPU]
    except Exception as e:
        return {"reason": "runtime_error", "eps": eps, "devices": [], "error": str(e)[:200]}
    return {"reason": "", "eps": eps, "devices": devices}


def _probe(refresh: bool = False) -> Dict:
    global _probe_cache, _devices
    with _lock:
        if _probe_cache is None or refresh:
            try:
                p = _windows_probe()
            except Exception as e:
                p = {"reason": "runtime_error", "eps": [], "devices": [], "error": str(e)[:200]}
            _devices = list(p.get("devices") or [])
            _probe_cache = {k: v for k, v in p.items() if k != "devices"}
            _probe_cache["device_vendors"] = [_device_vendor(d) for d in _devices]
        return _probe_cache


def _device_vendor(d) -> str:
    """The maker of an OrtEpDevice: from the provider's name, else the vendor the device reports."""
    name = getattr(d, "ep_name", "") or ""
    if name in EP_VENDOR:
        return EP_VENDOR[name]
    v = str(getattr(getattr(d, "device", None), "vendor", "") or "")
    return "Intel" if "intel" in v.lower() else "AMD" if "amd" in v.lower() else "Qualcomm" if "qualcomm" in v.lower() else v


def detect(refresh: bool = False) -> Dict:
    """{"npu": {"name", "vendor"} or None, "reason", "sure", "ep", "ep_version", "component_available"}.

    reason: "ready" | "none" (no NPU) | "not_windows" (the engine runs in Docker or not on Windows) | "arm64_needed"
    (Snapdragon with the x64 engine) | "runtime_missing" (Windows ML not available: Windows 11 24H2 is needed) |
    "component_missing" (Windows has not installed the NPU's provider yet) | "no_device" | "runtime_error"."""
    hw = _hardware_npus()
    p = _probe(refresh)
    hw_npu = hw[0] if hw else None
    ready = [e for e in p.get("eps") or [] if e.get("state") == "Ready" and not e.get("error")]
    missing = [e for e in p.get("eps") or [] if e.get("state") == "NotPresent"]
    vendors = p.get("device_vendors") or []
    npu = hw_npu or ({"name": "", "vendor": vendors[0]} if vendors else None)
    ep = ready[0] if ready else (missing[0] if missing else None)
    if p.get("reason") == "not_windows":
        reason = "not_windows" if hw_npu else "none"
    elif hw_npu and hw_npu.get("vendor") == "Qualcomm" and _engine_is_x64_on_arm():
        reason = "arm64_needed"
    elif p.get("reason") in ("runtime_missing", "runtime_error"):
        reason = p["reason"] if hw_npu else "none"
    elif vendors and ready:
        reason = "ready"
    elif missing:
        reason = "component_missing"
    elif hw_npu:
        reason = "no_device"
    else:
        reason = "none"
    # sure: the registry, Windows ML and onnxruntime agree on the same maker
    sure = (reason == "ready" and bool(hw_npu) and (not hw_npu.get("vendor") or hw_npu.get("vendor") in vendors)
            and any(e.get("vendor") in vendors for e in ready))
    return {"npu": npu, "reason": reason, "sure": bool(sure), "ep": (ep or {}).get("name", ""),
            "ep_version": (ep or {}).get("version", ""), "component_available": reason == "component_missing",
            "error": p.get("error", "")}


def _npu_device():
    """The onnxruntime device to put sessions on, or None."""
    det = detect()
    if det["reason"] != "ready":
        return None
    with _lock:
        for d in _devices:
            if not det["npu"].get("vendor") or _device_vendor(d) == det["npu"].get("vendor"):
                return d
        return _devices[0] if _devices else None


# ---------------------------------------------------------------------------------------------------------------
# sessions
# ---------------------------------------------------------------------------------------------------------------
def fixed_shape_options(batch: int, seq: int):
    """Session options with fixed tensor sizes (NPUs compile for one shape) and quiet logs."""
    import onnxruntime as ort
    so = ort.SessionOptions()
    so.log_severity_level = 3
    for name in DIM_NAMES_BATCH:
        so.add_free_dimension_override_by_name(name, batch)
    for name in DIM_NAMES_SEQ:
        so.add_free_dimension_override_by_name(name, seq)
    return so


def _make_session(path: str, so, device=None):
    """An onnxruntime session on the NPU device (parts it cannot run stay on the processor) or on the processor."""
    import onnxruntime as ort
    if device is not None:
        so.add_provider_for_devices([device], {})
        return ort.InferenceSession(path, sess_options=so)
    return ort.InferenceSession(path, so, providers=["CPUExecutionProvider"])


def rerank_session(path: str, batch: int, seq: int):
    """For services/reranker.py: a session on the NPU, or None (then the reranker uses the processor as before)."""
    if not use_for("rerank"):
        return None
    device = _npu_device()
    if device is None:
        return None
    try:
        return _make_session(path, fixed_shape_options(batch, seq), device)
    except Exception as e:
        report_failure("rerank", e)
        return None


class _Embedder:
    """nomic-embed-text v1.5 in ONNX: mean pooling over the tokens, like Ollama."""

    def __init__(self, folder: str, device=None):
        import numpy as np
        from tokenizers import Tokenizer
        self.np = np
        self.device = "npu" if device is not None else "cpu"
        self.tok = Tokenizer.from_file(os.path.join(folder, "tokenizer.json"))
        self.tok.no_truncation()
        self.tok.no_padding()
        self.session = _make_session(os.path.join(folder, "model.onnx"), fixed_shape_options(BATCH, SEQ), device)
        self.inputs = {i.name for i in self.session.get_inputs()}

    def fits(self, texts: List[str]) -> List[bool]:
        return [len(e.ids) <= SEQ for e in self.tok.encode_batch(list(texts))]

    def raw(self, texts: List[str]):
        """Mean-pooled vectors (float32, not normalised) of texts that fit; BATCH at a time, padded to SEQ."""
        np = self.np
        out = []
        for i in range(0, len(texts), BATCH):
            group = list(texts[i:i + BATCH])
            enc = self.tok.encode_batch(group + [""] * (BATCH - len(group)))
            ids = np.zeros((BATCH, SEQ), dtype=np.int64)
            mask = np.zeros((BATCH, SEQ), dtype=np.int64)
            for r, e in enumerate(enc):
                n = min(len(e.ids), SEQ)
                ids[r, :n] = e.ids[:n]
                mask[r, :n] = 1
            feed = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self.inputs:
                feed["token_type_ids"] = np.zeros_like(ids)
            hidden = np.asarray(self.session.run(None, feed)[0], dtype=np.float32)
            pooled = (hidden * mask[..., None]).sum(axis=1) / np.maximum(mask.sum(axis=1, keepdims=True), 1)
            out.extend(pooled[:len(group)])
        return out


def _embedder(device_kind: str = "npu"):
    """The NPU embedder (created once), or the processor one (self-test reference)."""
    with _lock:
        if device_kind not in _embedders:
            device = _npu_device() if device_kind == "npu" else None
            if device_kind == "npu" and device is None:
                raise RuntimeError("no NPU device")
            _embedders[device_kind] = _Embedder(model_dir(), device)
        return _embedders[device_kind]


def report_failure(part: str, error: Exception) -> None:
    """An error on the NPU: that part goes back to the processor / Ollama until the setting changes or the next start.
    One line in the log and one calm line in the status; the user's work goes on."""
    with _lock:
        first = part not in _failed
        _failed[part] = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "error": f"{type(error).__name__}: {error}"[:200]}
        if part == "search":
            _embedders.pop("npu", None)
    if first:
        logger.warning(f"NPU: {part} goes back to the processor/graphics card after an error: {error}")


# ---------------------------------------------------------------------------------------------------------------
# decisions
# ---------------------------------------------------------------------------------------------------------------
def _test_ok(part: str) -> bool:
    return bool(((_load_settings().get("self_test") or {}).get(part) or {}).get("ok"))


def default_on() -> bool:
    """On by default only when the detection is sure and the self-test passed for search or reranking."""
    return detect()["sure"] and (_test_ok("search") or _test_ok("rerank"))


def enabled() -> bool:
    choice = _load_settings().get("enabled")
    return default_on() if choice is None else bool(choice)


def use_for(part: str) -> bool:
    """Does `part` ("search", "rerank", "speech") run on the NPU now?"""
    # cheapest checks first: this runs for every embedding
    if part == "speech" or part in _failed or _probe().get("reason") == "not_windows":
        return False
    if part == "search" and not embed_installed():
        return False
    if not _test_ok(part) or not enabled():
        return False
    return detect()["reason"] == "ready"


def embed_query(model: str, text: str) -> Optional[List[float]]:
    """The vector of a question as Ollama's /api/embeddings gives it (mean-pooled, not normalised), or None: then the
    caller asks Ollama as before."""
    if model not in EMBED_FOR or not text or not use_for("search"):
        return None
    try:
        emb = _embedder("npu")
        if not emb.fits([text])[0]:
            return None
        return [float(x) for x in emb.raw([text])[0]]
    except Exception as e:
        report_failure("search", e)
        return None


def embed_batch(model: str, texts: List[str]) -> Optional[List[Optional[List[float]]]]:
    """Vectors of passages as Ollama's /api/embed gives them (normalised), None for a text that is too long for the
    NPU's fixed size; None for all when the NPU is not used (or fails): then the caller asks Ollama."""
    if model not in EMBED_FOR or not texts or not use_for("search"):
        return None
    try:
        emb = _embedder("npu")
        fits = emb.fits(texts)
        todo = [t for t, ok in zip(texts, fits) if ok]
        vectors = iter(emb.raw(todo)) if todo else iter(())
        out: List[Optional[List[float]]] = []
        for ok in fits:
            if not ok:
                out.append(None)
                continue
            v = next(vectors)
            n = float(emb.np.linalg.norm(v)) or 1.0
            out.append([float(x) / n for x in v])
        return out
    except Exception as e:
        report_failure("search", e)
        return None


# ---------------------------------------------------------------------------------------------------------------
# self-test and benchmark
# ---------------------------------------------------------------------------------------------------------------
def _cosine(a, b) -> float:
    na = math.sqrt(sum(float(x) * float(x) for x in a))
    nb = math.sqrt(sum(float(x) * float(x) for x in b))
    return sum(float(x) * float(y) for x, y in zip(a, b)) / (na * nb) if na and nb else 0.0


def _fingerprint() -> str:
    det = detect()
    from app.services import reranker
    return "|".join([str((det["npu"] or {}).get("name", "")), det["ep"], det["ep_version"], EMBED_REVISION,
                     str(reranker.REVISION), str(embed_installed()), str(reranker.installed())])


def _test_search() -> Dict:
    if not embed_installed():
        return {"ok": False, "skipped": "model_missing"}
    try:
        texts = list(SELF_TEST_TEXTS)
        cpu = _embedder("cpu")
        t0 = time.perf_counter()
        ref = cpu.raw(texts)
        cpu_ms = (time.perf_counter() - t0) * 1000
        npu = _embedder("npu")
        npu.raw(texts)  # the first call compiles the model for the NPU
        t0 = time.perf_counter()
        got = npu.raw(texts)
        npu_ms = (time.perf_counter() - t0) * 1000
        worst = min(_cosine(a, b) for a, b in zip(got, ref))
        return {"ok": worst >= SELF_TEST_MIN_COSINE, "cosine": round(worst, 5), "npu_ms": round(npu_ms),
                "cpu_ms": round(cpu_ms)}
    except Exception as e:
        with _lock:
            _embedders.pop("npu", None)
        return {"ok": False, "error": f"{type(e).__name__}: {e}"[:200]}
    finally:
        with _lock:
            _embedders.pop("cpu", None)  # only the reference; frees its memory


def _test_rerank() -> Dict:
    from app.services import reranker
    if not reranker.installed():
        return {"ok": False, "skipped": "model_missing"}
    device = _npu_device()
    if device is None:
        return {"ok": False, "error": "no NPU device"}
    try:
        query = SELF_TEST_TEXTS[1]
        passages = list(SELF_TEST_TEXTS)
        cpu = reranker.load_model("cpu")
        t0 = time.perf_counter()
        ref = cpu.scores(query, passages)
        cpu_ms = (time.perf_counter() - t0) * 1000
        npu = reranker.load_model("npu", session=_make_session(
            os.path.join(reranker.model_dir(), "model.onnx"),
            fixed_shape_options(reranker.MAX_CANDIDATES, reranker.MAX_TOKENS), device))
        npu.scores(query, passages)
        t0 = time.perf_counter()
        got = npu.scores(query, passages)
        npu_ms = (time.perf_counter() - t0) * 1000
        diff = max(abs(a - b) for a, b in zip(got, ref))
        return {"ok": diff <= RERANK_MAX_DIFF, "max_diff": round(diff, 4), "npu_ms": round(npu_ms),
                "cpu_ms": round(cpu_ms)}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"[:200]}


def run_self_test(force: bool = False) -> Dict:
    """Compare the NPU with the processor on fixed texts; the result is kept in data/npu.json and done again when the
    NPU, its provider or a model changes. Without a sure detection nothing runs and the result says why."""
    global _self_test_running
    det = detect(refresh=force)
    if det["reason"] != "ready":
        return {"ran": False, "reason": det["reason"]}
    fp = _fingerprint()
    s = _load_settings()
    old = s.get("self_test") or {}
    if not force and old.get("fingerprint") == fp:
        return old
    with _lock:
        if _self_test_running:
            return {"ran": False, "reason": "running"}
        _self_test_running = True
    try:
        result = {"ran": True, "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "fingerprint": fp,
                  "search": _test_search(), "rerank": _test_rerank()}
        with _lock:
            s = _load_settings()
            s["self_test"] = result
            _save_settings(s)
            _failed.clear()
        _reset_reranker()
        logger.info(f"NPU self-test: search {result['search']}, rerank {result['rerank']}")
        return result
    finally:
        with _lock:
            _self_test_running = False


def start_background_check() -> None:
    """At the engine's start: detect and, when the NPU is ready, run the self-test (seconds) in the background. Does
    nothing outside Windows (the engine in Docker cannot reach the NPU)."""
    if sys.platform != "win32" or os.environ.get("STARKLLM_NPU", "on") == "off":
        return

    def run():
        try:
            run_self_test()
        except Exception as e:
            logger.warning(f"NPU check failed, search runs as before: {e}")

    threading.Thread(target=run, name="npu-check", daemon=True).start()


BENCH_PASSAGES = [SELF_TEST_TEXTS[i % len(SELF_TEST_TEXTS)] + f" ({i})" for i in range(16)]


def benchmark(ollama_embed: Optional[Callable[[List[str]], List]] = None) -> Dict:
    """The benchmark button: 16 passages embedded and reranked on each available device, in milliseconds. Local
    only (the NPU, the processor and the local Ollama)."""
    global _last_benchmark
    out: Dict = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "passages": len(BENCH_PASSAGES),
                 "search": {"npu_ms": None, "ollama_ms": None}, "rerank": {"npu_ms": None, "cpu_ms": None}}

    def timed(fn):
        try:
            t0 = time.perf_counter()
            fn()
            return round((time.perf_counter() - t0) * 1000)
        except Exception as e:
            logger.info(f"NPU benchmark: one part did not run: {e}")
            return None

    det = detect()
    if det["reason"] == "ready" and embed_installed() and "search" not in _failed:
        out["search"]["npu_ms"] = timed(lambda: _embedder("npu").raw(BENCH_PASSAGES))
    if ollama_embed is not None:
        out["search"]["ollama_ms"] = timed(lambda: ollama_embed(BENCH_PASSAGES))
    from app.services import reranker
    if reranker.installed():
        query = SELF_TEST_TEXTS[1]
        out["rerank"]["cpu_ms"] = timed(lambda: reranker.load_model("cpu").scores(query, BENCH_PASSAGES))
        device = _npu_device() if det["reason"] == "ready" and "rerank" not in _failed else None
        if device is not None:
            def npu_rerank():
                m = reranker.load_model("npu", session=_make_session(
                    os.path.join(reranker.model_dir(), "model.onnx"),
                    fixed_shape_options(reranker.MAX_CANDIDATES, reranker.MAX_TOKENS), device))
                m.scores(query, BENCH_PASSAGES)
            out["rerank"]["npu_ms"] = timed(npu_rerank)
    _last_benchmark = out
    return out


# ---------------------------------------------------------------------------------------------------------------
# downloads, only when the user asks for them
# ---------------------------------------------------------------------------------------------------------------
def download(fetch: Optional[Callable] = None) -> None:
    """The NPU search model, through the network layer (feature "npu_model_download"), each file checked against its
    SHA-256 (the same code as the reranker's download)."""
    from app.services import reranker
    fetch = fetch or partial(reranker._fetch, feature="npu_model_download")
    folder = model_dir()
    with _lock:
        _job.update(state="downloading", done=0, total=EMBED_DOWNLOAD_BYTES, error="")

    def progress(n: int) -> None:
        with _lock:
            _job["done"] += n

    try:
        os.makedirs(folder, exist_ok=True)
        for f in EMBED_FILES:
            dest = os.path.join(folder, f["name"])
            if os.path.isfile(dest) and os.path.getsize(dest) == f["size"] and reranker._sha256(dest) == f["sha256"]:
                progress(f["size"])
                continue
            fetch(EMBED_URL.format(path=f["path"]), dest, f, progress)
        with _lock:
            _job.update(state="idle", done=EMBED_DOWNLOAD_BYTES)
            _embedders.clear()
        logger.info("NPU: search model installed")
    except Exception as e:
        with _lock:
            _job.update(state="failed", error=str(e)[:300])
        logger.warning(f"NPU: download failed: {e}")
        raise


def start_download() -> bool:
    with _lock:
        if _job["state"] == "downloading":
            return False
        _job.update(state="downloading", done=0, error="")

    def run():
        try:
            download()
            run_self_test(force=True)
        except Exception:
            pass  # recorded in the job state

    threading.Thread(target=run, name="npu-download", daemon=True).start()
    return True


def remove() -> None:
    import shutil
    with _lock:
        if _job["state"] == "downloading":
            raise ValueError("The model is being downloaded; remove it when the download has finished.")
        _embedders.clear()
    shutil.rmtree(model_dir(), ignore_errors=True)
    with _lock:
        _job.update(state="idle", done=0, error="")


def get_windows_component() -> None:
    """Ask Windows to install the NPU's execution provider when it is not on the PC yet ("NotPresent"). Windows
    downloads it (Windows Update / Microsoft Store), not StarkLLM; the request is recorded as feature
    "npu_runtime_download" and refused while fully offline."""
    with netguard.external("npu_runtime_download", "microsoft.com",
                           purpose="Windows installs the execution provider for this PC's NPU"):
        if _catalog is None:
            raise RuntimeError("Windows ML is not available")
        for ep in _catalog.find_all_providers():
            if ep.name in EP_VENDOR and ep.ready_state.name == "NotPresent":
                ep.ensure_ready()
    detect(refresh=True)


def start_windows_component() -> bool:
    with _lock:
        if _component_job["state"] == "downloading":
            return False
        _component_job.update(state="downloading", error="")

    def run():
        try:
            get_windows_component()
            with _lock:
                _component_job.update(state="idle", error="")
            run_self_test(force=True)
        except Exception as e:
            with _lock:
                _component_job.update(state="failed", error=str(e)[:300])

    threading.Thread(target=run, name="npu-component", daemon=True).start()
    return True


# ---------------------------------------------------------------------------------------------------------------
# status for the hardware panel
# ---------------------------------------------------------------------------------------------------------------
def devices() -> Dict[str, str]:
    """Which device runs each part now: "npu", "ollama" (Ollama decides: graphics card or processor), "cpu"."""
    from app.services import reranker
    rerank = "cpu"
    if reranker.installed():
        rerank = reranker.device()
    return {"search": "npu" if use_for("search") else "ollama", "rerank": rerank, "speech": "cpu"}


def status() -> Dict:
    s = _load_settings()
    with _lock:
        job = dict(_job)
        component = dict(_component_job)
        failed = {k: dict(v) for k, v in _failed.items()}
        running = _self_test_running
    test = s.get("self_test") or {}
    return {
        "detected": detect(),
        "choice": s.get("enabled"),
        "enabled": enabled(),
        "default_on": default_on(),
        "devices": devices(),
        "speech_on_npu_possible": False,
        "self_test": {k: test.get(k) for k in ("at", "search", "rerank")} if test.get("ran") else None,
        "self_test_running": running,
        "fallback": [{"part": k, **v} for k, v in failed.items()],
        "model": {"name": EMBED_MODEL_NAME, "license": EMBED_LICENSE, "installed": embed_installed(),
                  "download_bytes": EMBED_DOWNLOAD_BYTES, "download": job},
        "component": component,
        "benchmark": _last_benchmark,
    }


def reset_for_tests() -> None:
    global _probe_cache, _devices, _catalog, _last_benchmark, _self_test_running
    with _lock:
        _probe_cache, _devices, _catalog, _last_benchmark, _self_test_running = None, [], None, None, False
        _settings_cache.clear()
        _failed.clear()
        _embedders.clear()
        _job.update(state="idle", done=0, total=EMBED_DOWNLOAD_BYTES, error="")
        _component_job.update(state="idle", error="")
