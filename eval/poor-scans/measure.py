"""Runs the app's own OCR service (backend/app/services/ocr_service.py, unchanged) on every picture of a set.

    python measure.py --pics DIR --tesseract PATH_TO_tesseract.exe --out results.jsonl [--shard 0/2] [--langs de,en]

Needs the packages of the backend (Pillow, numpy, pytesseract, pydantic-settings ...): the Python of an engine build
folder has them. It never calls a vision model: the model step is replaced by a note that it would have been asked.
One line per picture: the text Tesseract gave, its confidence, and what the app does with it:
  accepted      the text goes into the index without any warning (a confidence number is only in the document's
                health view)
  vision        the app throws the OCR text away and asks the picture model (the document is then marked "read by a model")
  unread        the model is not available or gives nothing: the document gets the "could not be read" message
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.abspath(os.path.join(HERE, "..", "..", "backend"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pics", required=True)
    ap.add_argument("--tesseract", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--langs", default="")
    ap.add_argument("--workdir", required=True, help="scratch folder (the app writes data/ below it)")
    ap.add_argument("--stretch", default="app", choices=["app", "cut1"],
                    help="contrast step: the app's own (default); cut1 = the 1%% cut only, no second reading with the "
                         "gentle stretch (main before 30 Dec 2026)")
    ap.add_argument("--only", default="", help="file with one picture name per line: measure only these")
    ap.add_argument("--second-look", default="on", choices=["on", "off"],
                    help="off = no second look at a grainy photo that could not be read (as before 26 Dec 2026, E9)")
    args = ap.parse_args()
    os.makedirs(args.workdir, exist_ok=True)
    os.chdir(args.workdir)
    os.environ["STARKLLM_TESSERACT"] = args.tesseract
    os.environ["OCR_DATA_DIR"] = os.path.join(args.workdir, "data", "tessdata")
    os.environ["OMP_THREAD_LIMIT"] = "1"
    sys.path.insert(0, BACKEND)
    from app.services import document_health, garbled_ocr
    from app.services import ocr_service as O
    from app.services import ocr_contrast
    if args.stretch == "cut1":
        ocr_contrast.cut_on_paper = lambda img: False
    only = {l.strip() for l in open(args.only, encoding="ascii") if l.strip()} if args.only else None

    svc = O.OcrService()
    if args.second_look == "off":
        svc._second_look = lambda img, label: None
    st = svc.status()
    print("status", st["available"], st["version"], st["languages"], flush=True)
    seen = {}
    real_read = svc.read_image

    def read_image(img, gentle=False):
        r = real_read(img, gentle)
        seen.setdefault("results", []).append(r)
        seen["gentle"] = seen.get("gentle") or gentle
        return r

    def describe(img, prompt):
        seen["vision"] = True
        return ""

    svc.read_image = read_image
    svc._describe = describe

    manifest = json.load(open(os.path.join(args.pics, "manifest.json"), encoding="ascii"))
    langs = [l for l in args.langs.split(",") if l]
    i, n = (int(x) for x in args.shard.split("/"))
    done = set()
    if os.path.exists(args.out):
        done = {json.loads(l)["file"] for l in open(args.out, encoding="ascii")}
    with open(args.out, "a", encoding="ascii") as out:
        for k, entry in enumerate(manifest):
            if k % n != i or entry["file"] in done or (langs and entry["lang"] not in langs) or (only and entry["file"] not in only):
                continue
            seen.clear()
            t = time.time()
            outcome, err, page, page_text = "accepted", "", None, None
            try:
                frame = next(iter(svc.frames(os.path.join(args.pics, entry["file"]))))
                page = svc._text_of_frame(frame, 0, entry["file"])
                page_text = page.text if page is not None and page.method == "ocr" else None
                if seen.get("vision"):
                    outcome = "vision"
                elif page is None:
                    outcome = "none"
            except garbled_ocr.UnreadPicture as e:
                outcome, err = "unread", str(e)[:120]
            except Exception as e:  # noqa: BLE001 - a failing picture is a result too
                outcome, err = "error", repr(e)[:200]
            results = seen.get("results") or [None]
            # the reading the app kept: the one whose text became the page, else the first
            r = next((x for x in results if page_text is not None and x is not None and x.text == page_text), results[0])
            # a page read at the second look (ocr_second_look.py) is none of them: its own text
            again = page_text is not None and (r is None or r.text != page_text)
            text = page_text if again else (r.text if r else "")
            row = {"file": entry["file"], "outcome": outcome, "error": err, "text": text, "second_look": again,
                   "unsure": list(page.unsure) if page is not None and page.method == "ocr" else [],
                   "confidence": page.confidence if again else (r.confidence if r else None), "rotated": r.rotated if r else None,
                   "script": r.script if r else None, "languages": (r.languages or st["languages"]) if r else None,
                   "readable": r.readable if r else False, "little_text": len(text.strip()) < document_health.LITTLE_TEXT_CHARS,
                   "gentle": bool(seen.get("gentle")),
                   "seconds": round(time.time() - t, 1)}
            out.write(json.dumps(row, ensure_ascii=True) + "\n")
            out.flush()
            print(k, entry["file"], outcome, row["confidence"], row["seconds"], flush=True)


if __name__ == "__main__":
    main()
