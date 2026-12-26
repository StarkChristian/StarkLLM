# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "torch>=2.4",
#   "transformers>=4.51",
#   "peft>=0.13",
#   "accelerate>=1.0",
#   "safetensors",
#   "sentencepiece",
#   "protobuf",
#   "numpy",
#   "huggingface_hub>=0.34",
# ]
# ///
"""Steps 1 and 2 of export_gguf.md as one Hugging Face job on a CPU computer (no card needed).

Merges the trained adapter into the base model, converts the result to one f16 GGUF file with llama.cpp's converter
and puts it into the same private repository, folder gguf/. Shrinking to Q4_K_M happens later with
"ollama create --quantize q4_K_M" on the test PC, so no C++ build is needed here.

    hf jobs uv run --detach --flavor cpu-upgrade --timeout 2h --namespace StarkLLM --secrets HF_TOKEN \
        research/own-model/export_job.py -- --adapter StarkLLM/starkllm-letters-qwen-lora-v2
"""
import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

BASES = {"qwen": "Qwen/Qwen3-4B-Instruct-2507"}
LLAMA_CPP = "https://codeload.github.com/ggml-org/llama.cpp/tar.gz/refs/heads/master"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--adapter", required=True, help="private repository of the trained adapter")
    p.add_argument("--base", default="qwen")
    p.add_argument("--name", help="the file name without .f16.gguf (default: from the adapter, e.g. starkllm-letters-v3)")
    p.add_argument("--work", default="/tmp/export")
    args = p.parse_args()
    if not args.name:  # ...-qwen-lora-v3 gives starkllm-letters-v3; an adapter without a version, starkllm-letters
        version = args.adapter.rsplit("-lora", 1)[-1].strip("-")
        args.name = "starkllm-letters" + (f"-{version}" if version else "")

    import torch
    from huggingface_hub import HfApi, snapshot_download
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    base_id = BASES.get(args.base, args.base)

    adapter = snapshot_download(args.adapter, allow_patterns=["adapter_*", "*.json", "*.jinja"], local_dir=work / "adapter")
    print("adapter downloaded", flush=True)
    model = AutoModelForCausalLM.from_pretrained(base_id, dtype=torch.bfloat16, low_cpu_mem_usage=True)
    merged = PeftModel.from_pretrained(model, adapter).merge_and_unload()
    out = work / "merged"
    merged.save_pretrained(out, safe_serialization=True)
    AutoTokenizer.from_pretrained(base_id).save_pretrained(out)
    del model, merged
    print("merged into", out, flush=True)

    with urllib.request.urlopen(LLAMA_CPP) as r:
        tarfile.open(fileobj=io.BytesIO(r.read()), mode="r:gz").extractall(work, filter="data")
    lcpp = next(work.glob("llama.cpp-*"))
    reqs = lcpp / "requirements" / "requirements-convert_hf_to_gguf.txt"
    print("llama.cpp converter ready:", lcpp.name, flush=True)

    gguf = work / f"{args.name}.f16.gguf"
    env = {**os.environ, "PYTHONPATH": str(lcpp / "gguf-py")}
    cmd = [sys.executable, str(lcpp / "convert_hf_to_gguf.py"), str(out), "--outfile", str(gguf), "--outtype", "f16"]
    done = subprocess.run(cmd, env=env)
    if done.returncode != 0:
        sys.exit(f"convert failed ({done.returncode}); converter needs: {reqs.read_text() if reqs.exists() else '?'}")
    digest = sha256(gguf)
    size = gguf.stat().st_size
    print(f"gguf {gguf.name} {size} bytes sha256 {digest}", flush=True)

    info = work / "gguf.json"
    info.write_text(json.dumps({"file": gguf.name, "bytes": size, "sha256": digest, "base": base_id,
                                "adapter": args.adapter, "llama_cpp": lcpp.name,
                                "note": "fine-tuned by StarkLLM on invented letters; quantize with ollama create --quantize q4_K_M"}, indent=2))
    api = HfApi()
    api.upload_file(path_or_fileobj=str(info), path_in_repo="gguf/gguf.json", repo_id=args.adapter)
    api.upload_file(path_or_fileobj=str(gguf), path_in_repo=f"gguf/{gguf.name}", repo_id=args.adapter)
    print(f"pushed to the private repository {args.adapter}, folder gguf/", flush=True)


if __name__ == "__main__":
    main()
