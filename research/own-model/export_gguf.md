# From the trained adapter to a model in Ollama

Not run yet. All steps happen on the rented computer; only the finished `.gguf` file (about 2.5 GB) comes home.

## 1. Merge the adapter into the base model

    hf download StarkLLM/starkllm-letters-qwen-lora --local-dir out/pilot/adapter      # the adapter of the Jobs run (private)
    python research/own-model/train_lora.py --base qwen --out out/pilot --merge     # needs the packages listed at the top of the script

For the Gemma run: `starkllm-letters-gemma-lora` and `--base gemma`, in another folder.

Writes `out/pilot/merged` (about 8 GB, safetensors). If the adapter was trained with `--four-bit`, this step still loads
the base model in full precision: a merge into a 4-bit model loses quality.

## 2. Convert to GGUF with llama.cpp

    git clone --depth 1 https://github.com/ggerganov/llama.cpp
    pip install -r llama.cpp/requirements.txt
    python llama.cpp/convert_hf_to_gguf.py out/pilot/merged --outfile out/pilot/starkllm-letters-pilot.f16.gguf --outtype f16

## 3. Shrink to Q4_K_M

    cmake -S llama.cpp -B llama.cpp/build && cmake --build llama.cpp/build --target llama-quantize -j
    llama.cpp/build/bin/llama-quantize out/pilot/starkllm-letters-pilot.f16.gguf out/pilot/starkllm-letters-pilot.Q4_K_M.gguf Q4_K_M

Q4_K_M is the usual size for small models in Ollama. Measure the quantized file, not the full one: quantizing can cost
exactly the digits we train for. If the numbers drop against the f16 file, try Q5_K_M.

## 4. Create the Ollama model

    cp research/own-model/Modelfile.template out/pilot/Modelfile
    cd out/pilot && ollama create starkllm-letters:pilot -f Modelfile

Before that, compare the chat format with the stock model and take the stock `TEMPLATE` if it differs:

    ollama show --modelfile qwen3:4b-instruct

For a Gemma base the format is another one (`<start_of_turn>`): take the whole `TEMPLATE` and the `stop` lines from
`ollama show --modelfile gemma3:4b`, keep our `SYSTEM`.

## 5. Check and measure

    ollama run starkllm-letters:pilot "Hello"      # answers, and stops
    python research/own-model/eval_model.py --model qwen3:4b-instruct --out out/base.jsonl
    python research/own-model/eval_model.py --model starkllm-letters:pilot --out out/tuned.jsonl
    python research/own-model/eval_model.py --compare out/base.jsonl out/tuned.jsonl
    # the same three lines with --mode app (other --out names), then the general chat check:
    python eval/model-languages/run.py --models qwen3:4b-instruct,starkllm-letters:pilot --mode app,bare,docs

The app sends a second system message after the question (the reminder of the language). Ask one question through
`--mode app` and read the answer by eye: a chat format that drops that message still answers, but maybe in English.

## 6. What goes next to the file

- The license of the base model (Qwen3: Apache-2.0 text; Gemma: the Gemma Terms of Use and a notice file).
- A line that says what was changed: "fine-tuned by StarkLLM on invented letters, <date>".
- `out/pilot/run.json` (base model, settings, loss) and the two result tables.
