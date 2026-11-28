# The NPU for search, reranking and speech (option 17)

New Windows PCs (Copilot+ PCs with Snapdragon X, Intel Core Ultra, AMD Ryzen AI) have a neural processing unit (NPU).
When StarkLLM can run the small models of document search on it, the graphics card stays free for the chat model. On
a PC without an NPU nothing changes.

| Part | Runs on the NPU? | Otherwise |
|---|---|---|
| Search (embeddings, `nomic-embed-text`) | yes, after a one-time download (275 MB) and a passed self-test | Ollama, as before (graphics card or processor) |
| Reranker (the optional multilingual one, Settings > Document search) | yes, when the self-test passes on this PC | processor, as before |
| Speech to text (Whisper) | **no** (see below) | processor, as before |

Code: `backend/app/services/npu.py` (detection, self-test, sessions, fallback), `backend/app/api/npu.py` (the panel),
`desktop/hardware.js` (the NPU in `hardware.json`), `frontend/src/components/NpuPanel.jsx` (model picker and Settings >
Document search). Tests: `backend/tests/test_npu.py`, `desktop/test/model-picker.test.js`.

## How it works

**Windows ML** (Windows 11 24H2 and later) is used, with automatic discovery of the execution provider:

- Microsoft's `windowsml` package (PyPI, 0.4 MB, a ctypes wrapper of the Windows ML C API) lists the NPU providers
  Windows has for this PC: OpenVINO (Intel), VitisAI (AMD Ryzen AI), QNN (Qualcomm). Providers that are installed are
  registered with the onnxruntime the engine already has (`register_execution_provider_library`), and sessions are put
  on the NPU device onnxruntime reports (`get_ep_devices`, type NPU). Parts of a model the NPU cannot run stay on the
  processor inside the same session.
- Windows installs and updates the providers itself. When the provider for this PC's NPU is not installed yet, the
  panel offers "Let Windows add NPU support" (administrator; recorded as `npu_runtime_download`, refused while fully
  offline). StarkLLM never asks Windows for it on its own.
- NPUs compile for one tensor shape, so the sessions have fixed sizes (8 passages x 512 tokens for embeddings,
  20 pairs x 320 tokens for the reranker); the inputs are padded and the padding is masked.

Why this and not the vendors' own packages: one code path for all three makers, no vendor SDK in the installer
(`onnxruntime-openvino` brings the OpenVINO runtime, tens of MB; the Ryzen AI software is not on PyPI; `onnxruntime-qnn`
needs an ARM64 Python; and each of them replaces the module `onnxruntime`), and the drivers' providers are kept current by Windows. DirectML (also in Windows ML) is in maintenance mode
and mostly reaches GPUs, which is what we want to keep free. `onnxruntime-windowsml` is not installed: it ships the
module `onnxruntime` too and would clash with the `onnxruntime` that ChromaDB, faster-whisper, Piper and the reranker
depend on; the engine's onnxruntime (1.22 and later have the plugin provider API) is used instead.

## Same vectors, no new index

The NPU runs **the same embedding model** as Ollama's `nomic-embed-text`: `nomic-ai/nomic-embed-text-v1.5`, the
official ONNX export in fp16 (pinned revision, SHA-256 checked, Apache-2.0). Measured against Ollama 0.40 on texts in
German, English, French and Turkish: cosine 1.0000 for every text, with dynamic and with the NPU's fixed shapes, and
the same vector length. Ollama returns normalised vectors for passages (`/api/embed`) and raw mean-pooled ones for a
question (`/api/embeddings`); the NPU path returns the same kind for each. So the vectors already in the index stay
valid and documents are never indexed again because of the NPU. Texts longer than 512 tokens are left to Ollama.

fp16 was chosen over the int8/q4 variants of the same repository because quantization changes the vectors; the
self-test would catch that (and keep the NPU off), but it would also mean a different index. If an NPU ever needs an
int8 model, it gets its own collection and a one-time re-index in the background; that is not needed today.

## When it is on

The setting **"Use the NPU for search and speech when available"** (hardware panel) has three states: on, off, and
automatic (the default). Automatic means on only when

1. the detection is sure: the registry names an NPU (`hardware.json` from the desktop app), Windows ML has its provider
   installed, and onnxruntime sees an NPU device of the same maker; and
2. a quick self-test passes: the NPU's results equal the processor's (embeddings: cosine >= 0.999 on four fixed
   texts; reranker: score difference <= 0.02). The result is kept in `data/npu.json` and repeated when the NPU, its
   provider or a model changes.

Even when switched on by hand, a part whose self-test failed stays on the processor. Any error, during the self-test or
in the middle of a search, goes back to Ollama / the processor without interrupting the user; the panel shows one
calm line ("The NPU had a problem with search; StarkLLM went back to ..."). Changing the setting tries again.

## Speech (Whisper) stays on the processor

Voice input and recordings use faster-whisper (CTranslate2), which has no NPU backend. Whisper on an NPU today needs a
model compiled for each maker (QNN context binaries for Snapdragon, OpenVINO IR for Intel, a Ryzen AI build for AMD),
each with its own runtime and a different encoder/decoder split; there is no single ONNX file that runs on all three
through Windows ML. That is three new model downloads and three code paths for one feature, so it is not part of this
change. The panel says "Speech: processor". Revisit when Windows ML offers a common speech model or provider.

## Status and benchmark

The hardware panel (model picker, and Settings > Document search) shows the NPU's name, which device runs search,
reranking and speech, the self-test result, and a **Benchmark** button: 16 passages embedded on the NPU and in Ollama,
and reranked on the NPU and on the processor, in milliseconds. Local only.

## Privacy

No new connection happens by itself. The two downloads are started only by the administrator's click, go through the
network layer and are refused while fully offline: E7d (the model, `npu_model_download`) and E7e (Windows adding the
provider, `npu_runtime_download`) in [privacy-network.md](privacy-network.md). Detecting the NPU, the self-test, the
benchmark and searching on the NPU use no network.

## Size

The engine package grows by about 1 MB (`windowsml` 2.5.96: 0.4 MB wheel, 1.0 MB unpacked, Windows only; the Docker
image does not get it). The NPU search model (275 MB) is downloaded only when the user asks for it; the reranker uses
the model file it already has.

## Limits and what needs a real NPU PC

- **Snapdragon X**: the engine package is built for x64. Windows on ARM runs it emulated, and the QNN provider is ARM64
  only, so the panel says "needs the ARM64 engine". An ARM64 engine package (Python 3.11 ARM64 embeddable, ARM64
  wheels of every dependency) is a separate piece of work.
- Not testable on the test server (no NPU, no Windows): Windows ML discovery and registration, the providers' handling
  of the fp16 model with fixed shapes, speed, and the self-test on the real device. The tests replace Windows ML and
  the sessions with fakes (`backend/tests/test_npu.py`). A test on each of: an Intel Core Ultra (Series 1 or 2) PC, an
  AMD Ryzen AI 300 PC, and (after an ARM64 engine) a Snapdragon X PC, each with Windows 11 24H2 and current NPU
  drivers. Steps: [below](#test-on-a-pc-with-an-npu).
- The int8 reranker model was made for the processor (dynamic quantization). On some NPUs much of it may stay on the
  processor; the self-test keeps the reranker on the NPU only when the scores match, and the benchmark shows whether it
  is faster.

## Test on a PC with an NPU

1. Windows 11 24H2 or later, current NPU driver (Device Manager > Neural processors).
2. Start StarkLLM: the model picker shows "NPU: <name>". If it says Windows can add NPU support, click it (online).
3. Click "Download (275 MB)" for the NPU search model. After the download the self-test runs; the panel shows
   "Search: NPU" when it passed.
4. Upload a document, ask a question about it: the answer must cite the same passages as with the NPU switched off.
5. Click "Benchmark" and note the numbers; Task Manager > Performance > NPU shows the load during indexing.
6. Switch the setting off and on; pull the NPU driver (Device Manager > Disable) during indexing: indexing must finish
   in Ollama and the panel shows the calm line.
