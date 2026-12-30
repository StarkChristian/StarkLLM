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
    ap.add_argument("--psm", default="3", help="Tesseract page layout (the app reads with 3)")
    ap.add_argument("--dpi400", action="store_true", help="pictures a third larger, as a 400 dpi scan of a 300 dpi page")
    ap.add_argument("--japanese-once", action="store_true", help="no second reading as Chinese (before 26 Dec 2026)")
    ap.add_argument("--stretch", default="app", choices=["app", "cut1"],
                    help="contrast step: the app's own (default); cut1 = the 1%% cut only, no second reading with the "
                         "gentle stretch (main before 30 Dec 2026)")
    ap.add_argument("--only", default="", help="file with one picture name per line: measure only these")
    args = ap.parse_args()
    os.makedirs(args.workdir, exist_ok=True)
    os.chdir(args.workdir)
    os.environ["STARKLLM_TESSERACT"] = args.tesseract
    os.environ["OCR_DATA_DIR"] = os.path.join(args.workdir, "data", "tessdata")
    os.environ["OMP_THREAD_LIMIT"] = "1"
    sys.path.insert(0, BACKEND)
    from app.services import document_health, garbled_ocr
    from app.services import ocr_service as O
    from app.services import picture_text
    if args.psm != "3":
        config = O.OcrService._config
        O.OcrService._config = lambda self, base="": config(self, base.replace("--psm 3", "--psm " + args.psm))
    if args.dpi400:
        O.MAX_LONG_SIDE = 4800
        prepare = O.OcrService.prepare
        O.OcrService.prepare = lambda self, img, gentle=False: prepare(self, img.resize((img.width * 4 // 3, img.height * 4 // 3)), gentle)
    if args.japanese_once:
        picture_text.chinese_not_japanese = lambda text: False
    from app.services import ocr_contrast
    if args.stretch == "cut1":
        ocr_contrast.cut_on_paper = lambda img: False
    only = {l.strip() for l in open(args.only, encoding="ascii") if l.strip()} if args.only else None

    svc = O.OcrService()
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
            outcome, err, page_text = "accepted", "", None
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
            text = r.text if r else ""
            row = {"file": entry["file"], "outcome": outcome, "error": err, "text": text,
                   "confidence": r.confidence if r else None, "rotated": r.rotated if r else None,
                   "script": r.script if r else None, "languages": (r.languages or st["languages"]) if r else None,
                   "readable": r.readable if r else False, "little_text": len(text.strip()) < document_health.LITTLE_TEXT_CHARS,
                   "gentle": bool(seen.get("gentle")),
                   "seconds": round(time.time() - t, 1)}
            out.write(json.dumps(row, ensure_ascii=True) + "\n")
            out.flush()
            print(k, entry["file"], outcome, row["confidence"], row["seconds"], flush=True)


if __name__ == "__main__":
    main()
    import resource
    print("peak memory MB: tesseract %.0f, this process %.0f" % (resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024,
                                                         resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024), flush=True)
