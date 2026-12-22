"""Make the folder that becomes the private dataset on Hugging Face (HF_JOBS.md). Uploads nothing.

    python research/own-model/prepare_hf.py        # writes research/own-model/hf_upload/ (not in git)

The files are those of data/ with one field more per row, "messages_app": the same exchange with the instructions
the app really sends (common.app_messages), so the training script needs nothing else of this repository. README.md is
DATASET_CARD.md.
"""
import json
import shutil

from common import DATA, HERE, app_messages, read_rows

OUT = HERE / "hf_upload"


def main():
    OUT.mkdir(exist_ok=True)
    for name in ("train", "eval"):
        rows = read_rows(DATA / f"{name}.jsonl")
        with open(OUT / f"{name}.jsonl", "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps({**row, "messages_app": app_messages(row)}, ensure_ascii=False, sort_keys=True) + "\n")
        print(f"{name}.jsonl: {len(rows)} rows, {(OUT / f'{name}.jsonl').stat().st_size / 1e6:.1f} MB")
    shutil.copyfile(HERE / "DATASET_CARD.md", OUT / "README.md")
    print(f"ready: {OUT}")


if __name__ == "__main__":
    main()
