#!/usr/bin/env python3
"""Does Ollama's library still have every model StarkLLM names, and does each still behave as noted?

    python scripts/check-model-names.py            compare with scripts/model-names.json, exit 1 on a difference
    python scripts/check-model-names.py --write    write that file anew (look at the difference before committing it)

The names come from the code: the model tiers, the list of the Model Hub and the defaults of the engine. Read from
Ollama's public registry are only the small text parts of a model (manifest, prompt template), never the model.

Noted per name: "model" (the start of the file's digest: another value is another model under the same name), "family",
"size" in bytes, "tools" (the template can offer tools) and "thinks": "no", "optional" (can be switched off, as the app
does) or "always" (the template opens a thought whatever the app asks: a long wait before the first word; such a name
must not be recommended). Models that Ollama runs with a built-in template say "built-in" where the file cannot tell.

Found in December 2026: "phi3.5:mini" is not in the library, and "qwen3:4b" has been the thinking-only version since 2025.
"""
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTED = ROOT / "scripts" / "model-names.json"
REGISTRY = "https://registry.ollama.ai/v2/"


def names() -> list:
    """Every model name the app offers, recommends or falls back to."""
    tiers = json.loads((ROOT / "backend/app/core/model_tiers.json").read_text(encoding="utf-8"))["tiers"]
    found = {t[k] for t in tiers for k in ("text", "vision")}
    for t in tiers:
        found.update(t.get("text_also", []) + t.get("vision_also", []))
        found.update(t.get("text_by_language", {}).values())
    hub = (ROOT / "backend/app/services/llm_service.py").read_text(encoding="utf-8")
    found.update(re.findall(r'"name": "([^"]+:[^"]+)"', hub))
    found.update(re.findall(r'^SMALL_MODEL = "([^"]+)"', hub, re.M))
    listed = (ROOT / "backend/app/core/model_list.json").read_text(encoding="utf-8")      # the Model Hub, uncensored ones too
    found.update(re.findall(r'"name": "([^"]+:[^"]+)"', listed))
    config = (ROOT / "backend/app/core/config.py").read_text(encoding="utf-8")
    found.update(re.findall(r'os\.getenv\("DEFAULT_(?:TEXT|VISION|EMBEDDING)_MODEL", "([^"]+)"\)', config))
    return sorted(n if ":" in n else n + ":latest" for n in found)


def thinks(template: str) -> str:
    """"always": the answer starts inside an opened thought and nothing in the template can close it."""
    if "<think>" not in template:
        return "no"
    return "optional" if re.search(r"\$?\.Think\b", template) else "always"


def get(url: str) -> bytes:
    for last in (False, False, True):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404 or last:
                raise
        except OSError:
            if last:
                raise
        time.sleep(5)
    raise OSError(url)


def facts(name: str) -> dict:
    """What the registry says about a name; {} when the library does not have it."""
    family, tag = name.split(":")
    base = REGISTRY + (family if "/" in family else f"library/{family}")
    try:
        manifest = json.loads(get(f"{base}/manifests/{tag}"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {}
        raise
    layers = {layer["mediaType"].rsplit(".", 1)[-1]: layer for layer in manifest["layers"]}
    config = json.loads(get(f"{base}/blobs/{manifest['config']['digest']}"))
    template = get(f"{base}/blobs/{layers['template']['digest']}").decode("utf-8") if "template" in layers else ""
    built_in = "renderer" in config or not template.strip() or template.strip() == "{{ .Prompt }}"
    return {"model": layers["model"]["digest"].split(":")[1][:12], "family": config.get("model_family"),
            "size": layers["model"]["size"], "tools": "built-in" if built_in else ".Tools" in template or "$.Tools" in template,
            "thinks": "built-in" if built_in else thinks(template)}


def main() -> int:
    now = {n: facts(n) for n in names()}
    if "--write" in sys.argv:
        NOTED.write_text(json.dumps(now, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(f"{len(now)} names written to {NOTED.name}")
    noted = json.loads(NOTED.read_text(encoding="utf-8"))
    bad = []
    for name, fact in now.items():
        if not fact:
            bad.append(f"{name}: Ollama's library does not have this name any more, so it cannot be installed")
            continue
        if fact["thinks"] == "always":
            bad.append(f"{name}: always thinks before it answers, so the user waits long for the first word")
        if name not in noted:
            bad.append(f"{name}: not noted yet, run with --write")
        elif noted[name] != fact:
            changes = ", ".join(f"{k} {noted[name].get(k)} -> {v}" for k, v in fact.items() if noted[name].get(k) != v)
            bad.append(f"{name}: changed in Ollama's library ({changes}); measure it again before it is recommended")
    print("\n".join(bad) or f"all {len(now)} model names are in Ollama's library and behave as noted")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
