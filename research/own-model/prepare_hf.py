"""Make the one extra file the private dataset on Hugging Face needs for training (HF_JOBS.md). Uploads nothing.

    python research/own-model/prepare_hf.py        # writes research/own-model/hf_upload/app_prompt.json (not in git)

The dataset holds data/train.jsonl and data/eval.jsonl as they are. app_prompt.json holds, per language of the
question, the instructions the app really sends for a question about a document (eval/model-languages, mode docs):
the system message with a gap for the letter, what the app adds behind the question, and the last system message;
under "chat" (v2) the same for the app's chat prompt, which a request to write a letter gets.
With it train_lora.py trains half of the rows in the app's own format without anything else of this repository;
without it only the short format is trained. tests/test_generate.py checks that both ways give the same messages.
"""
import json

from common import HERE, LANGS, app_eval

OUT = HERE / "hf_upload"
LETTER, ASK = "\u0001LETTER\u0001", "\u0001ASK\u0001"


def app_prompt() -> dict:
    out = {}
    for lang in LANGS:
        system, user, last = app_eval().messages(lang, "docs", {"id": "x", "ask": ASK, "letter": LETTER})
        assert system["content"].count(LETTER) == 1 and user["content"].startswith(ASK) and last["role"] == "system"
        before, after = system["content"].split(LETTER)
        out[lang] = {"before": before, "after": after, "behind_question": user["content"][len(ASK):], "last": last["content"]}
        # v2: the app's chat prompt, for a letter to write (a pasted letter goes under the request, in the user message)
        system, user, last = app_eval().messages(lang, "app", {"id": "x", "ask": ASK, "letter": None})
        assert user["content"].startswith(ASK) and last["role"] == "system" and LETTER not in system["content"]
        out[lang]["chat"] = {"system": system["content"], "behind_question": user["content"][len(ASK):], "last": last["content"]}
    return out


def main():
    OUT.mkdir(exist_ok=True)
    text = json.dumps(app_prompt(), ensure_ascii=False, indent=1) + "\n"
    (OUT / "app_prompt.json").write_text(text, encoding="utf-8", newline="\n")
    print(f"{OUT / 'app_prompt.json'}: {len(text.encode('utf-8')) / 1000:.0f} kB")


if __name__ == "__main__":
    main()
