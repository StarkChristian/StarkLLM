"""Seed and temperature of the eval build from the engine's environment, for the 3-seed gate (eval branch only).

    python3 eval/tools/seed_patch.py backend/app/core/eval_build.py

The eval build of the engine answers with temperature 0 and one fixed seed. With the chat model unloaded before every
question (cold cache) that gives the same answer every time (A/A 3, run 52765506691), so asking three times would show
nothing. The product's chat sends no temperature: the model answers at its own temperature. For the gate, every
question is asked once per seed at the product's temperatures, each seed in its own engine start:

  STARKLLM_EVAL_SEED         the seed of every model call (default: the eval build's fixed seed)
  STARKLLM_EVAL_TEMPERATURE  "0" (default, as before) or "model": keep the temperature the engine itself asks for
                             (none for the chat, so the model's own; 0.2 or 0.1 where the code sets it)

Both are read from the engine's process environment only, like STARKLLM_EVAL_BUILD. The file is changed in the
checkout the arm builds, never on main.
"""
import sys

OLD = '''    if not on():
        return options
    return {**(options or {}), "temperature": 0, "seed": SEED}
'''
NEW = '''    if not on():
        return options
    seed = int(os.environ.get("STARKLLM_EVAL_SEED") or SEED)
    if os.environ.get("STARKLLM_EVAL_TEMPERATURE", "0") == "model":
        return {**(options or {}), "seed": seed}
    return {**(options or {}), "temperature": float(os.environ.get("STARKLLM_EVAL_TEMPERATURE") or 0), "seed": seed}
'''


def apply(text):
    if NEW in text:
        return text
    if text.count(OLD) != 1:
        raise SystemExit("eval_build.model_options is not the expected one: the seed patch does not fit")
    return text.replace(OLD, NEW)


def main(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    with open(path, "w", encoding="utf-8") as f:
        f.write(apply(text))
    print("seed patch: %s" % path)


if __name__ == "__main__":
    main(sys.argv[1])
