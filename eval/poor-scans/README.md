# poor-scans-v1 - are poor scans and handwriting read and judged correctly?

Measures the **reading step alone** (the app's own OCR service, unchanged: `backend/app/services/ocr_service.py`,
`ocr_languages.py`, `garbled_ocr.py`, `picture_text.py`) on invented letters that are damaged the way real scans and phone
photos are. Nothing here changes the reading code. A second step (a real model answers questions) is prepared in `kit/`
but not run.

## Files

| file | what |
|---|---|
| `letters/*.json` | 20 invented letters (de1 de2 en1 en2 tr1 tr2 fa1 fa2 ar1 ar2 fr1 fr2 es1 es2 it1 it2 zh1 zh2 ja1 ja2): text blocks, facts (sender, amount, date, deadline, IBAN-like number, phone; zh/ja have a bank account line instead of an IBAN), five questions. Non-Latin text is stored with `\u` escapes |
| `render.py`, `shaping.py` | draws the page (A4, 300 dpi) and the 27 damaged states (the last, "hidden", strikes out every line with the amount); `shaping.py` joins Arabic/Persian letters because this Pillow has no raqm; Chinese/Japanese lines break by character |
| `receipt.py`, `receipts.json` | 8 invented shop receipts (de en fr es it tr zh ja) as an 80 mm thermal slip on a scanner lid, 9 states each |
| `hand.py` | handwriting from Windows handwriting fonts: margin note, filled form, note by hand |
| `make.py` | builds all pictures + `manifest.json` (fixed seeds; `python make.py --out DIR`) |
| `measure.py` | runs the app's OCR service on each picture and records text, confidence and what the app does with it |
| `score.py`, `report.py` | judges every fact (right / plausible-but-wrong / damaged / missing) and builds the tables |
| `make_questions.py`, `kit/` | the questions for the second step (see below) |
| `real/` | for real photos the owner may add (git-ignored) |

The pictures themselves are not in the repository (about 900 MB); `make.py` rebuilds them. The zip with a SHA-256 is on the
server (`~/starkllm-dl/2.2.0/poor-scans-v1/`).

## States (two strengths each, mild and hard)

control (sharp) - low resolution 100 / 72 dpi - blur - heavy JPEG - noise - faint print - uneven shadow - tilt 3 / 8 degrees -
phone-photo perspective - fold lines - coffee stain over text - fax look - stamp over the amount - upside down.
Handwriting (de, en, tr only): note in the margin of a printed letter (new date or amount), a form filled in by hand, a note
fully by hand; fonts Segoe Print, Segoe Script, Ink Free, Lucida Handwriting, Bradley Hand, Mistral (the last three that lack
Turkish letters are not used for Turkish).

## How a fact is judged

right = the digits are exactly those of the fact (separators and spaces may differ). **plausible** = a well-formed value of
the same kind that is not in the letter and is one or two digits away: the dangerous case, because it reads like a normal
answer. damaged = something like it, broken. missing = nothing like it. "Warned": the app only warns when it sends a picture
to the picture model, cannot read it at all, or finds less than 200 characters; a low confidence number is shown only inside
the document's health view.

## Barcodes and QR codes

Found by reading the code: documents are **not** searched for barcodes or QR codes. The desktop app only *draws* a QR code
(phone pairing, `desktop/qr.js`); the Android app reads one with ZXing, only for that pairing picture
(`PairingPicture.kt`). The backend has no barcode library. A bank QR code (girocode/EPC) on a letter is simply ignored.
Nothing was built for it.

## Second step (prepared, not run)

`kit/<lang>/questions.json` has the format of the everyday bank (`everyday-v1.1`), ids `<letter>-Q1..Q5` (sender and subject,
amount, deadline, IBAN or phone, and one question whose answer is NOT in the letter) and `-Q6-note` for the margin notes;
`kit/kit.json` lists the pictures of each letter and two tiers (tier 1: the sharp control and the hard states of the first
letter of each language, the notes and mild forms; tier 2: the rest). Run for each picture a fresh workspace with that one
picture, then ask its letter's questions in new chats (knowledge switch off, as in the 2.8.1 runs):
(A) the normal import (Tesseract text), (B) the picture given to a picture-capable model directly in the chat. Results go in the
`results.jsonl` format of the everyday bank with the picture's file name in `sources`. The everyday `score.py` reads
`<kit>/<lang>/questions.json`; whether it accepts these ids was not tried.

A struck-out amount ("hidden") is judged apart: refused (nothing read for it, the wanted outcome), invented (a well-formed
number that is not on the page) or visible (the true amount came through the marker).

## Results (26 Dec 2026, 694 pictures)

`results/bank-E6.md` (every fact of the 362 new pictures in `results/scored-E6.json`): the new languages, the struck-out amount and the receipts (a sharp receipt alone on a scanner reads
nothing; the reason is there).

## Results (20 Dec 2026)

See `results/SUMMARY.md` (headline, tables, what was not tested), `results/table.md`, `results/scored.json` (every fact of
every picture) and `results/ocr-results.jsonl` (the text Tesseract gave). `manifest.json` holds the facts of each picture.
