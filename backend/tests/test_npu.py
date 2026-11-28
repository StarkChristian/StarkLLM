"""The Windows NPU for search and reranking (option 17, services/npu.py, docs/npu.md).

The test machines have no NPU and no Windows ML, so Windows ML and onnxruntime's sessions are replaced by fakes: the
detection (which NPU, which execution provider), the choice of the device, the self-test, and every way back to the
processor / Ollama (provider missing, self-test fails, an error while running)."""
import json
import os
import types

import numpy as np
import pytest

from app.core import netguard
from app.services import npu, reranker


# ---------------------------------------------------------------------------------------------------------------
# fakes
# ---------------------------------------------------------------------------------------------------------------
class FakeDevice:
    def __init__(self, ep_name="OpenVINOExecutionProvider", vendor="Intel"):
        self.ep_name = ep_name
        self.device = types.SimpleNamespace(type="NPU", vendor=vendor)


def probe(eps=(("OpenVINOExecutionProvider", "Ready"),), devices=None, reason=""):
    """What _windows_probe returns on a PC with Windows ML."""
    devs = devices if devices is not None else [FakeDevice(n, npu.EP_VENDOR[n]) for n, s in eps if s == "Ready"]
    return lambda: {"reason": reason, "eps": [{"name": n, "vendor": npu.EP_VENDOR[n], "state": s, "version": "1.2.3"}
                                              for n, s in eps], "devices": devs}


class FakeEmbedSession:
    """Like nomic-embed-text: last_hidden_state from the token ids, deterministic; `noise` makes a broken NPU."""

    def __init__(self, noise=False, fail_after=None):
        self.noise, self.fail_after, self.calls = noise, fail_after, 0

    def get_inputs(self):
        return [types.SimpleNamespace(name=n) for n in ("input_ids", "token_type_ids", "attention_mask")]

    def run(self, _outputs, feed):
        self.calls += 1
        if self.fail_after is not None and self.calls > self.fail_after:
            raise RuntimeError("NPU driver reset")
        ids = feed["input_ids"].astype(np.float32)
        assert feed["input_ids"].shape == (npu.BATCH, npu.SEQ)   # fixed shapes for the NPU
        hidden = np.stack([np.sin(ids * (k + 1) * 0.01) for k in range(16)], axis=-1)
        if self.noise:
            hidden = hidden + np.random.default_rng(self.calls).normal(0, 1, hidden.shape).astype(np.float32)
        return [hidden]


class FakeTokenizer:
    def __init__(self, *_a, **_k):
        pass

    @classmethod
    def from_file(cls, _path):
        return cls()

    def no_truncation(self):
        pass

    def no_padding(self):
        pass

    def encode_batch(self, texts):
        return [types.SimpleNamespace(ids=[101] + [ord(c) % 500 + 1 for c in t] + [102]) for t in texts]


@pytest.fixture
def pc(tmp_path, monkeypatch):
    """A Windows PC with an Intel NPU in the registry; Windows ML and onnxruntime are fakes."""
    monkeypatch.setenv("STARKLLM_NPU_DATA_DIR", str(tmp_path))
    (tmp_path / "hardware.json").write_text(json.dumps({"ram_total": 32 << 30, "gpus": [],
                                                        "npus": [{"name": "Intel(R) AI Boost", "vendor": "Intel"}]}))
    from app.services import model_fit
    model_fit._cache.update(hw=None, key=None, at=0)
    monkeypatch.setattr(npu, "_windows_probe", probe())
    sessions = {"npu": FakeEmbedSession(), "cpu": FakeEmbedSession()}
    made = []

    def make_session(path, so, device=None):
        made.append(("npu" if device is not None else "cpu", os.path.basename(path)))
        return sessions["npu" if device is not None else "cpu"]

    monkeypatch.setattr(npu, "_make_session", make_session)
    monkeypatch.setattr(npu, "fixed_shape_options", lambda b, s: object())
    import tokenizers
    monkeypatch.setattr(tokenizers, "Tokenizer", FakeTokenizer)
    folder = tmp_path / "models" / npu.EMBED_MODEL_ID
    folder.mkdir(parents=True)
    monkeypatch.setattr(npu, "EMBED_FILES", tuple({**f, "size": 3} for f in npu.EMBED_FILES))
    for f in npu.EMBED_FILES:
        (folder / f["name"]).write_bytes(b"abc")
    monkeypatch.setattr(reranker, "installed", lambda: False)
    npu.reset_for_tests()
    yield types.SimpleNamespace(dir=tmp_path, sessions=sessions, made=made)
    npu.reset_for_tests()
    model_fit._cache.update(hw=None, key=None, at=0)


# ---------------------------------------------------------------------------------------------------------------
# detection
# ---------------------------------------------------------------------------------------------------------------
def test_outside_windows_nothing_changes(tmp_path, monkeypatch):
    monkeypatch.setenv("STARKLLM_NPU_DATA_DIR", str(tmp_path))
    npu.reset_for_tests()
    det = npu.detect()
    assert det["reason"] == "none" and det["sure"] is False and det["npu"] is None
    assert npu.use_for("search") is False and npu.use_for("rerank") is False
    assert npu.embed_query("nomic-embed-text", "hello") is None
    assert npu.embed_batch("nomic-embed-text", ["a", "b"]) is None
    assert npu.status()["devices"] == {"search": "ollama", "rerank": "cpu", "speech": "cpu"}
    assert npu.enabled() is False


def test_an_intel_npu_with_its_provider_is_sure(pc):
    det = npu.detect()
    assert det["reason"] == "ready" and det["sure"] is True
    assert det["npu"] == {"name": "Intel(R) AI Boost", "vendor": "Intel"} and det["ep"] == "OpenVINOExecutionProvider"


@pytest.mark.parametrize("ep, vendor, name", [("VitisAIExecutionProvider", "AMD", "NPU Compute Accelerator Device"),
                                              ("QNNExecutionProvider", "Qualcomm", "Qualcomm(R) Hexagon(TM) NPU")])
def test_amd_and_qualcomm_npus_are_found_too(pc, monkeypatch, ep, vendor, name):
    (pc.dir / "hardware.json").write_text(json.dumps({"npus": [{"name": name, "vendor": vendor}]}))
    from app.services import model_fit
    model_fit._cache.update(hw=None, key=None, at=0)
    monkeypatch.setattr(npu, "_windows_probe", probe(eps=((ep, "Ready"),)))
    monkeypatch.setattr(npu, "_engine_is_x64_on_arm", lambda: False)
    npu.reset_for_tests()
    det = npu.detect()
    assert det["sure"] and det["ep"] == ep and det["npu"]["vendor"] == vendor


def test_snapdragon_with_the_x64_engine_says_so(pc, monkeypatch):
    (pc.dir / "hardware.json").write_text(json.dumps({"npus": [{"name": "Qualcomm(R) Hexagon(TM) NPU", "vendor": "Qualcomm"}]}))
    from app.services import model_fit
    model_fit._cache.update(hw=None, key=None, at=0)
    monkeypatch.setattr(npu, "_windows_probe", probe(eps=()))
    monkeypatch.setattr(npu, "_engine_is_x64_on_arm", lambda: True)
    npu.reset_for_tests()
    assert npu.detect()["reason"] == "arm64_needed" and not npu.detect()["sure"]


def test_provider_missing_means_off_and_windows_can_add_it(pc, monkeypatch):
    monkeypatch.setattr(npu, "_windows_probe", probe(eps=(("OpenVINOExecutionProvider", "NotPresent"),)))
    npu.reset_for_tests()
    det = npu.detect()
    assert det["reason"] == "component_missing" and det["component_available"] and not det["sure"]
    assert npu.run_self_test() == {"ran": False, "reason": "component_missing"}
    assert npu.enabled() is False and npu.use_for("search") is False


def test_windows_ml_missing_or_broken_means_off(pc, monkeypatch):
    for reason in ("runtime_missing", "runtime_error"):
        monkeypatch.setattr(npu, "_windows_probe", probe(eps=(), reason=reason))
        npu.reset_for_tests()
        assert npu.detect()["reason"] == reason and npu.enabled() is False
    def boom():
        raise OSError("Microsoft.Windows.AI.MachineLearning.dll could not be loaded")
    monkeypatch.setattr(npu, "_windows_probe", boom)
    npu.reset_for_tests()
    assert npu.detect()["reason"] == "runtime_error" and npu.embed_query("nomic-embed-text", "x") is None


def test_an_npu_device_of_another_maker_is_not_sure(pc, monkeypatch):
    # the registry says Intel, but onnxruntime only sees a device of another provider: not sure, so not on by default
    monkeypatch.setattr(npu, "_windows_probe", probe(eps=(("QNNExecutionProvider", "Ready"),)))
    npu.reset_for_tests()
    det = npu.detect()
    assert det["reason"] == "ready" and det["sure"] is False
    npu.run_self_test()
    assert npu.default_on() is False and npu.enabled() is False


def test_the_real_probe_outside_windows_reports_not_windows():
    assert npu._windows_probe.__module__ == "app.services.npu"
    if os.name != "nt":
        assert npu._windows_probe()["reason"] == "not_windows"


# ---------------------------------------------------------------------------------------------------------------
# self-test and the default
# ---------------------------------------------------------------------------------------------------------------
def test_on_by_default_only_when_sure_and_the_self_test_passes(pc):
    assert npu.enabled() is False                          # nothing tested yet
    result = npu.run_self_test()
    assert result["search"]["ok"] and result["search"]["cosine"] >= npu.SELF_TEST_MIN_COSINE
    assert result["rerank"] == {"ok": False, "skipped": "model_missing"}
    assert npu.default_on() and npu.enabled()
    assert npu.use_for("search") and not npu.use_for("rerank") and not npu.use_for("speech")
    st = npu.status()
    assert st["devices"] == {"search": "npu", "rerank": "cpu", "speech": "cpu"} and st["fallback"] == []
    # kept: the next start does not test again
    assert npu.run_self_test()["at"] == result["at"]
    assert json.loads((pc.dir / "npu.json").read_text())["self_test"]["search"]["ok"] is True


def test_a_failed_self_test_keeps_it_off(pc):
    pc.sessions["npu"].noise = True                        # the NPU's numbers differ from the processor's
    result = npu.run_self_test()
    assert result["search"]["ok"] is False and result["search"]["cosine"] < npu.SELF_TEST_MIN_COSINE
    assert npu.enabled() is False and npu.use_for("search") is False
    assert npu.embed_query("nomic-embed-text", "hello") is None


def test_a_self_test_that_crashes_keeps_it_off(pc):
    pc.sessions["npu"].fail_after = 0
    assert npu.run_self_test()["search"]["ok"] is False
    assert npu.use_for("search") is False


def test_the_user_can_switch_it_off_and_on(pc):
    npu.run_self_test()
    npu.set_choice(False)
    assert npu.enabled() is False and npu.use_for("search") is False
    npu.set_choice(True)
    assert npu.use_for("search") is True
    npu.set_choice(None)                                   # back to "decide by itself"
    assert npu.enabled() is True


def test_switched_on_by_the_user_it_is_still_not_used_when_the_self_test_failed(pc):
    pc.sessions["npu"].noise = True
    npu.run_self_test()
    npu.set_choice(True)
    assert npu.enabled() is True and npu.use_for("search") is False


# ---------------------------------------------------------------------------------------------------------------
# embeddings: the same vectors as Ollama, and the way back
# ---------------------------------------------------------------------------------------------------------------
def test_vectors_have_ollamas_form(pc):
    npu.run_self_test()
    q = npu.embed_query("nomic-embed-text", "Wann ist die Rechnung fällig?")
    batch = npu.embed_batch("nomic-embed-text:latest", ["Rechnung", "Mietvertrag"])
    ref = npu._embedder("cpu").raw(["Wann ist die Rechnung fällig?", "Rechnung", "Mietvertrag"])
    # a question: mean-pooled, not normalised (like /api/embeddings); passages: normalised (like /api/embed)
    assert np.allclose(q, ref[0], atol=1e-6)
    assert all(abs(np.linalg.norm(v) - 1.0) < 1e-6 for v in batch)
    assert npu._cosine(batch[0], ref[1]) > 0.99999
    # another embedding model is never replaced
    assert npu.embed_query("qwen3-embedding:0.6b", "x") is None


def test_too_long_texts_are_left_to_ollama(pc):
    npu.run_self_test()
    out = npu.embed_batch("nomic-embed-text", ["short", "x" * (npu.SEQ + 5), "also short"])
    assert out[0] is not None and out[1] is None and out[2] is not None
    assert npu.embed_query("nomic-embed-text", "x" * (npu.SEQ + 5)) is None


def test_an_error_while_running_goes_back_to_ollama_with_one_calm_line(pc):
    npu.run_self_test()
    pc.sessions["npu"].fail_after = pc.sessions["npu"].calls   # the next call fails
    assert npu.embed_batch("nomic-embed-text", ["a"]) is None  # the caller asks Ollama
    assert npu.use_for("search") is False
    st = npu.status()
    assert st["devices"]["search"] == "ollama"
    assert [f["part"] for f in st["fallback"]] == ["search"] and "driver reset" in st["fallback"][0]["error"]
    npu.set_choice(None)                                   # a new decision tries again
    assert npu.use_for("search") is True


def test_llm_service_uses_the_npu_and_fills_the_rest_from_ollama(pc, monkeypatch):
    from app.services.llm_service import llm_service
    npu.run_self_test()
    asked = []
    monkeypatch.setattr(llm_service, "_embed_group", lambda model, group: asked.extend(group) or [[9.0, 9.0]] * len(group))
    long = "y" * (npu.SEQ + 1)
    out = llm_service.generate_embeddings_batch("nomic-embed-text", ["a", long, "b"])
    assert asked == [long]                                 # only the long passage went to Ollama
    assert out[1] == [9.0, 9.0] and len(out[0]) == 16 and len(out[2]) == 16
    # a question on the NPU: no request to Ollama at all
    monkeypatch.setattr(netguard, "post", lambda *a, **k: (_ for _ in ()).throw(AssertionError("Ollama asked")))
    assert len(llm_service.generate_embeddings("nomic-embed-text", "question")) == 16


def test_llm_service_without_npu_asks_ollama_as_before(tmp_path, monkeypatch):
    from app.services.llm_service import llm_service
    monkeypatch.setenv("STARKLLM_NPU_DATA_DIR", str(tmp_path))
    npu.reset_for_tests()
    monkeypatch.setattr(llm_service, "_embed_group", lambda model, group: [[1.0]] * len(group))
    assert llm_service.generate_embeddings_batch("nomic-embed-text", ["a", "b"]) == [[1.0], [1.0]]


# ---------------------------------------------------------------------------------------------------------------
# reranker on the NPU
# ---------------------------------------------------------------------------------------------------------------
class FakeRerankModel:
    def __init__(self, device, fail=False, offset=0.0):
        self.device, self.fail, self.offset = device, fail, offset

    def scores(self, query, passages):
        if self.fail:
            raise RuntimeError("VitisAI: device lost")
        return [0.5 + self.offset + 0.01 * i for i in range(len(passages))]


def test_reranker_self_test_and_an_error_mid_run_goes_back_to_the_cpu(pc, monkeypatch):
    monkeypatch.setattr(reranker, "installed", lambda: True)
    monkeypatch.setattr(reranker, "load_model", lambda device="cpu", session=None: FakeRerankModel(device))
    result = npu.run_self_test(force=True)
    assert result["rerank"]["ok"] and result["rerank"]["max_diff"] == 0
    assert npu.use_for("rerank")

    # the reranker loads its model on the NPU ...
    npu_model = FakeRerankModel("npu", fail=True)
    built = []

    def model_cls(folder, session=None, device="cpu"):
        built.append(device)
        return npu_model if device == "npu" else FakeRerankModel("cpu")

    monkeypatch.setattr(reranker, "_Model", model_cls)
    monkeypatch.setattr(npu, "rerank_session", lambda path, b, s: object() if npu.use_for("rerank") else None)
    reranker.reset()
    assert reranker.device() == "npu"
    # ... the NPU fails in the middle of a question: this question is scored on the processor, and the next ones too
    scores = reranker.score("q", ["p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8"])
    assert scores is not None and len(scores) == 8
    assert built == ["npu", "cpu"] and reranker.device() == "cpu"
    assert [f["part"] for f in npu.status()["fallback"]] == ["rerank"]
    reranker.reset()


def test_reranker_self_test_fails_when_the_npu_scores_differently(pc, monkeypatch):
    monkeypatch.setattr(reranker, "installed", lambda: True)
    monkeypatch.setattr(reranker, "load_model",
                        lambda device="cpu", session=None: FakeRerankModel(device, offset=0.1 if device == "npu" else 0))
    assert npu.run_self_test(force=True)["rerank"]["ok"] is False
    assert npu.use_for("rerank") is False


def test_reranker_model_pads_to_the_fixed_npu_batch(monkeypatch):
    """The real _Model with a fake session: on the NPU every call has MAX_CANDIDATES rows, the scores of the real
    passages come back in order."""
    shapes = []

    class Session:
        def get_inputs(self):
            return [types.SimpleNamespace(name="input_ids"), types.SimpleNamespace(name="attention_mask")]

        def run(self, _o, feed):
            shapes.append(feed["input_ids"].shape)
            return [np.arange(feed["input_ids"].shape[0], dtype=np.float32).reshape(-1, 1)]

    class Tok(FakeTokenizer):
        def enable_truncation(self, **_):
            pass

        def enable_padding(self, **k):
            self.length = k.get("length")

        def token_to_id(self, _):
            return 1

        def encode_batch(self, pairs):
            n = self.length or 4
            return [types.SimpleNamespace(ids=[1] * n, attention_mask=[1] * n, type_ids=[0] * n) for _ in pairs]

    import tokenizers
    monkeypatch.setattr(tokenizers, "Tokenizer", Tok)
    m = reranker._Model("unused", session=Session(), device="npu")
    out = m.scores("q", ["a", "b", "c"])
    assert shapes == [(reranker.MAX_CANDIDATES, reranker.MAX_TOKENS)]
    assert len(out) == 3 and out[0] < out[1] < out[2]


# ---------------------------------------------------------------------------------------------------------------
# speech, benchmark, privacy
# ---------------------------------------------------------------------------------------------------------------
def test_speech_stays_on_the_processor(pc):
    npu.run_self_test()
    npu.set_choice(True)
    assert npu.use_for("speech") is False and npu.status()["devices"]["speech"] == "cpu"
    assert npu.status()["speech_on_npu_possible"] is False


def test_benchmark_times_each_device(pc):
    npu.run_self_test()
    result = npu.benchmark(ollama_embed=lambda texts: [[0.0]] * len(texts))
    assert result["search"]["npu_ms"] is not None and result["search"]["ollama_ms"] is not None
    assert result["rerank"] == {"npu_ms": None, "cpu_ms": None}  # the reranker is not installed
    assert npu.status()["benchmark"] == result


def test_benchmark_without_npu_still_answers(tmp_path, monkeypatch):
    monkeypatch.setenv("STARKLLM_NPU_DATA_DIR", str(tmp_path))
    npu.reset_for_tests()
    result = npu.benchmark(ollama_embed=lambda texts: [[0.0]] * len(texts))
    assert result["search"]["npu_ms"] is None and result["search"]["ollama_ms"] is not None


def test_the_model_is_pinned_and_downloaded_through_the_network_layer(tmp_path, monkeypatch):
    assert len(npu.EMBED_REVISION) == 40 and npu.EMBED_REVISION in npu.EMBED_URL
    assert all(len(f["sha256"]) == 64 for f in npu.EMBED_FILES)
    assert 270_000_000 < npu.EMBED_DOWNLOAD_BYTES < 280_000_000
    monkeypatch.setenv("STARKLLM_NPU_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(netguard, "DATA_DIR", str(tmp_path))
    netguard.reset_for_tests()
    npu.reset_for_tests()
    netguard.set_offline(True)
    try:
        with pytest.raises(netguard.OfflineBlocked):
            npu.download()
        e = netguard.entries()[0]
        assert e["feature"] == "npu_model_download" and e["outcome"] == "blocked" and e["host"] == "huggingface.co"
        assert npu.status()["model"]["download"]["state"] == "failed"
        with pytest.raises(netguard.OfflineBlocked):
            npu.get_windows_component()
        assert netguard.entries()[0]["feature"] == "npu_runtime_download"
    finally:
        netguard.set_offline(False)
        netguard.reset_for_tests()
    assert not npu.embed_installed()


def test_the_download_checks_every_file(tmp_path, monkeypatch):
    import hashlib
    monkeypatch.setenv("STARKLLM_NPU_DATA_DIR", str(tmp_path))
    payloads = {"model.onnx": b"m" * 10, "tokenizer.json": b"t" * 5}
    monkeypatch.setattr(npu, "EMBED_FILES", tuple({"name": n, "path": n, "size": len(b), "sha256": hashlib.sha256(b).hexdigest()}
                                                  for n, b in payloads.items()))
    npu.reset_for_tests()

    def fetch(url, dest, expected, progress):
        assert url.startswith("https://huggingface.co/nomic-ai/nomic-embed-text-v1.5/resolve/")
        with open(dest, "wb") as f:
            f.write(payloads[expected["name"]])
        progress(expected["size"])

    npu.download(fetch=fetch)
    assert npu.embed_installed()
    npu.remove()
    assert not npu.embed_installed()


def test_nothing_in_npu_opens_a_connection_by_itself():
    src = open(npu.__file__, encoding="utf-8").read()
    for client in ("import requests", "import httpx", "urllib", "socket"):
        assert client not in src
    # the two downloads are recorded under their own features and listed in docs/privacy-network.md
    doc = open(os.path.join(os.path.dirname(npu.__file__), "..", "..", "..", "docs", "privacy-network.md"), encoding="utf-8").read()
    assert "npu_model_download" in doc and "npu_runtime_download" in doc


def test_api(pc, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.api.auth import get_current_user
    from app.api.system import require_admin
    from app.services.llm_service import llm_service
    monkeypatch.setattr(llm_service, "_embed_group", lambda model, group: [[0.0]] * len(group))
    app.dependency_overrides[get_current_user] = lambda: types.SimpleNamespace(id=1)
    app.dependency_overrides[require_admin] = lambda: types.SimpleNamespace(id=1)
    try:
        c = TestClient(app)
        st = c.get("/api/v1/npu").json()
        assert st["detected"]["npu"]["name"] == "Intel(R) AI Boost" and st["offline"] is False
        assert c.post("/api/v1/npu/self-test").json()["devices"]["search"] == "npu"
        assert c.put("/api/v1/npu", json={"enabled": False}).json()["enabled"] is False
        assert c.post("/api/v1/npu/benchmark").status_code == 200
        assert c.post("/api/v1/npu/windows-component").status_code == 400   # nothing to add on this PC
    finally:
        app.dependency_overrides.clear()
