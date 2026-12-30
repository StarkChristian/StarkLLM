# Eyes: scans, photos of letters and pictures

Design for line L of the roadmap after 2.9.0 ("eyes"): StarkLLM takes a letter from a network scanner with one button,
helps the user make a good scan or photo, takes a multi-page photo from the phone, and reads pictures with a local
vision model that is chosen by measurement. Owner decisions of 25 Dec 2026: a scan guide now, a scan button for
network scanners without drivers (eSCL), image and video models only with the Apache-2.0 licence, and later.

Status: design. Nothing here is built yet except where a section says "exists".

## 0. What exists today

| Part | Where | What it does |
|---|---|---|
| Letters from a folder | `services/watch_service.py`, Settings > Letters from a folder | a scanner that saves to a folder ("scan to folder", "scan to network share") delivers letters into a workspace inbox with no new code |
| Upload pipeline | `api/documents.py` `store_document_bytes`, `add_file_from_disk` | stored encrypted while protection is on, same-bytes check, then reading with OCR, facts, deadlines, scam and AI-note checks |
| OCR | `services/ocr_service.py`, `ocr_languages.py` | Tesseract in the reading languages of this PC; a page Tesseract cannot read goes to the vision model |
| Vision model | `services/vision_service.py`, `picture_model.py`, `core/model_ranking.json` `vision_rank` | best installed model by measured rank; `llava` is used only as the last choice |
| Text read by a model | `services/picture_text.py`, `photo_check.py` | marked as "read by a model", no dates or amounts taken from it by the rules, figures in answers ask to be checked |
| Phone photo | Android "Photograph a letter" (`docs/android-companion.md`) | the camera app takes one photo, sent with `POST /api/v1/documents/{ws}/upload` over the paired phone link (`desktop/phonelink.js`, level "work") |
| Photo check before reading | exists, #1116 (`services/photo_quality.py`, `POST /api/v1/photo-quality/check`) | too dark, pale, blurry, small, tilted, cut off or in shadow: one line with "Use anyway" / "Choose another" or "Take again" |
| Test bank | `eval/poor-scans/` (#838) | drawn letters in de, en, tr, fa, ar, made poor (blur, noise, tilt, handwriting), questions and scoring |

The scan guide and the scan button build on these; nothing is read twice or in a second way.

## 1. Scan button: eSCL scanners on the home network

Most Wi-Fi printers with a scanner and small document scanners (HP, Canon, Epson, Brother, and others) speak eSCL
("AirScan", "Mopria Scan"): plain HTTP(S) with small XML messages, no driver. macOS uses it for its own scanning;
Windows 11 has it too, but a network device is more reliable there than USB, so StarkLLM talks to the scanner itself.

### 1.1 Where it runs

In the engine (`backend/app/services/`), not in Electron: the engine already holds the upload pipeline, Pillow and the
network guard, and the phone and the web UI reach it the same way. Layers as usual:

| File | Layer | Job |
|---|---|---|
| `services/escl_client.py` | service | capabilities, status, scan job, next page, cancel; XML in and out |
| `services/escl_discovery.py` | service | finds scanners: one mDNS question for `_uscan._tcp` / `_uscans._tcp`, the saved scanners, an address the user typed |
| `services/scan_session.py` | service | one scan: pages in memory, the photo check per page, turn, remove, order, one PDF at the end (Pillow) |
| `api/scanner.py` | api | the routes below; the finished PDF goes to `store_document_bytes` like a letter from e-mail |
| `backend/tests/escl_mock.py` | test | a small eSCL scanner on 127.0.0.1 for CI (flatbed and feeder, one- and two-sided, busy, jammed, empty feeder) |

No new third-party package: `requests` (through `netguard`), `xml.etree`, `socket` and Pillow are there already.

### 1.2 The protocol, as used

1. `GET {base}/ScannerCapabilities`: make and model, flatbed (`Platen`) and feeder (`Adf`, simplex / duplex), colour
   modes, resolutions, formats, maximum size.
2. `GET {base}/ScannerStatus`: `Idle` / `Processing` / `Stopped`; feeder `ScannerAdfLoaded`, `ScannerAdfEmpty`,
   `ScannerAdfJam`, cover open.
3. `POST {base}/ScanJobs` with `ScanSettings`: source, colour mode, resolution, region (A4 or Letter by the
   locale, in 1/300 inch), format `image/jpeg` (PDF from the scanner only as a fallback, because a JPEG page can be
   checked and turned before the PDF is made). `201 Created` with `Location` = the job.
4. `GET {job}/NextDocument` until `404` (no more pages). `503` means "not yet": wait 1 s, at most 60 s per page.
5. `DELETE {job}` on Cancel, on error and when the user closes the dialog.

`{base}` is `http(s)://host:port/<rs>`, `rs` from the TXT record (usually `eSCL`). Defaults for letters: grey,
300 dpi (what Tesseract reads best), A4/Letter. Colour for forms with stamps or coloured fields, 200 dpi for photos.
Duplex only when the feeder offers it, then blank back pages are dropped (near-white page, a check on a small copy).

### 1.3 Finding the scanner

- **mDNS question**: one PTR query for `_uscan._tcp.local` and `_uscans._tcp.local` to 224.0.0.251:5353, answers
  collected for 2 s (SRV for host and port, TXT for `rs`, `ty` model name, `is` sources, `duplex`, `UUID`, A/AAAA).
  Written with `socket` from the standard library, about 150 lines with its tests.
- **What the system offers**: macOS `dns-sd -B _uscan._tcp` (part of macOS) answers even when a firewall would stop
  our own question; on Windows the system's DNS-SD service (`DnsServiceBrowse`, Windows 10 1809 and later). Which of
  the two ways finds more scanners is measured on Topol and the Mac before the second one is added.
  First look on Topol (25 Dec 2026): a program of its own got no mDNS answers there, because the Windows firewall
  lets them through only for system services and browsers. So on Windows the own question may find nothing until the
  system's DNS-SD service is used; the Scan window then says so and points to the address field.
- **Typed address**: "192.168.1.40" or "scanner.local", for networks where mDNS does not pass (guest Wi-Fi, an engine
  in Docker, some mesh systems).
- **Saved scanners**: the chosen scanner (name, UUID, address, http/https) is kept per installation; the next scan
  starts without a search. When the address changed, the UUID finds it again.

### 1.4 Rules

- **Home network only.** An address is used only when `netguard.classify()` says `lan`; this PC, the internet,
  multicast and broadcast addresses are refused (tests: the mock runs on 127.0.0.1 with an explicit test switch).
  Redirects are not followed.
- **Through the network guard.** Every request goes through `netguard.request` with the new feature `scanner`
  (purpose "scan a letter"), the mDNS question is recorded with `netguard.record` as feature `scanner_search`. Both are
  added to `docs/privacy-network.md` (zone `lan`, off until the user presses Scan or Search). While "fully offline"
  is on, the scanner is refused like every home-network connection (as Home Assistant today); see open question 1.
- **HTTPS when offered.** `_uscans` is preferred. Scanners use certificates they made themselves, so the certificate
  is remembered at the first scan and must stay the same afterwards (a changed one asks the user once).
- **Limits.** At most 50 pages per scan, 40 MB per page, 120 s per page; XML answers at most 1 MB. Text from the
  scanner (model name, status) is shown as text only.
- **Who may scan.** Any signed-in user of this installation may scan into a workspace they own; choosing or
  forgetting a saved scanner is for the administrator (the scanner is shared, like the OCR languages).
- **Nothing kept by surprise.** Pages stay in memory until "Add"; Cancel drops them. Only the finished PDF is stored,
  through the same pipeline as an upload (encrypted while protection is on).

### 1.5 Routes (engine)

| Method and path | What |
|---|---|
| `GET /api/v1/scanner/devices` | saved scanners plus those found now (`?search=1` asks the network) |
| `POST /api/v1/scanner/devices` | add by address (checks `ScannerCapabilities`, saves name, UUID, address) |
| `DELETE /api/v1/scanner/devices/{id}` | forget a saved scanner (administrator) |
| `GET /api/v1/scanner/devices/{id}/status` | capabilities summary and status for the dialog |
| `POST /api/v1/scanner/sessions` | start a session: scanner, workspace, source, colour, two-sided |
| `POST /api/v1/scanner/sessions/{sid}/scan` | scan the next page(s) (feeder: all loaded pages) |
| `GET /api/v1/scanner/sessions/{sid}` | pages with small previews and the photo check of each |
| `PATCH /api/v1/scanner/sessions/{sid}` | order, turn, remove pages |
| `POST /api/v1/scanner/sessions/{sid}/finish` | one PDF into the workspace inbox (`store_document_bytes`), name "Scan 2026-12-25 14.30.pdf" in the user's language |
| `DELETE /api/v1/scanner/sessions/{sid}` | cancel, cancel the scanner job too |

A session belongs to its user and ends by itself after 15 minutes without a request.

## 2. Guided scanning (the scan guide)

Two parts: a help page now (no code risk), then the dialog of the scan button.

### 2.1 Help page "Scanning letters" (now)

In the Help centre and on the website: three ways, the easiest first.
1. **Scan to a folder** (exists): how to set "scan to folder" on the scanner or with its own app, then Settings >
   Letters from a folder. Pictures for the four big makers in neutral words, no logos.
2. **Scan button** (when built): scanner and PC on the same home network, then Scan.
3. **Phone photo**: the phone app (section 3).

Tips that make the reading better, in plain words: grey and 300 dpi; the whole page with a small margin; flat, no
fold over text; one letter per scan (several pages are fine); for a phone photo daylight from the side, no flash, the
phone parallel to the page, the page on a dark table.

### 2.2 The Scan dialog (PC)

| Step | Shown | Notes |
|---|---|---|
| 1 Scanner | saved scanner, else "Searching ..." with the found ones, "Type an address" | no scanner found: link to the help page and "Letters from a folder" |
| 2 Place the letter | a drawing for flatbed (face down, top edge to the corner mark) or feeder (as the scanner's icon shows); choice "one-sided / two-sided" only when the feeder can | status lines from the scanner in plain words: "The feeder is empty", "Paper jam", "The lid is open" |
| 3 Pages | small previews, "Scan next page", per page: turn, scan again, remove, drag to reorder; the photo check (#1116) under a page with a problem | "Too dark" etc. never block |
| 4 Add | workspace (the current one preselected), "Add to inbox" | the letter then appears in the inbox and is read as usual |

Keyboard: every step works without a mouse; previews have text alternatives ("Page 2 of 3"); right-to-left in fa and
ar (the page order follows the reading direction in the preview strip, the PDF keeps the scan order). All texts in
the eleven languages (R1), plain words ("scanner", "page", "two-sided"; never "eSCL" or "ADF" in the window).

### 2.3 Pages from photos (PC side)

Where a page comes from a camera (phone, or the `Camera` source of an eSCL device), the engine can straighten it:
find the bright page on a darker background, map its four corners to a rectangle (Pillow `Image.transform` with
`QUAD`), then the usual turn by Tesseract's orientation. This is phase E5 below; it is measured with the test bank
before it is turned on, and the original photo is kept when the found corners are not sure.

Rejected by the owner on 25 Dec 2026, together with making the light of a photo even: both read more facts on shadowed
or angled photos, but also more values that look right and are wrong (eval/poor-scans/results/straighten-E5.md,
even-light-E5.md). The engine keeps photos as they are; the measurement code stays in eval/poor-scans.

## 3. A photo of a letter from the phone

Line E owns the Android code and line F the iPhone; this section is the contract only.

**Today:** one photo per letter through `POST /api/v1/documents/{ws}/upload`. A three-page letter becomes three
documents.

**New engine route (this line builds it):**
`POST /api/v1/documents/{ws}/upload-pages`, multipart, fields `page` (1 to 50 pictures, JPEG, PNG or WebP, in
order), `name` (optional), `source` (optional, e.g. `phone`). The engine checks each picture (format, at most 25 MB
and 80 megapixels, at most 60 MB in all), turns it by EXIF, makes it at most A4 at 300 dpi as a new JPEG without the
camera's metadata (not straightened: E5 was rejected), writes one PDF and stores it like an upload
(`backend/app/services/page_pdf.py`, `backend/app/api/document_pages.py`). Answer: `document_id`, `filename`,
`duplicate`, and `pages[]` with `width`, `height` and `blank` of each page, so the phone can offer "Take page 2
again" before the user leaves (the photo check joins `pages[]` once it is merged). Errors: 404 workspace, 400
`page_count`, 413 `too_large`, 415 `not_a_picture`, each as `{"code", "page"}`. Allowed in `desktop/phonelink.js`
at level "work", streamed like `upload`. An older PC without the route answers 404: the phone then sends the pages
as single uploads, as today.

**What the phone does (for lines E and F to decide and build):**
- a "Letter with several pages" mode: take page, preview, "Next page" / "Done", reorder and retake before sending;
- a frame on the camera picture and the hints of 2.1 (light, flat, whole page);
- on iPhone the system document camera (VisionKit `VNDocumentCameraViewController`) finds edges and straightens
  pages on the device and is part of iOS; on Android the edge finding is done on the
  device with a library whose licence line E checks first;
- photos deleted on the phone after sending, as today.

## 4. Vision models: evaluation plan

Goal: one recommended local vision model per size of graphics card, chosen by our own measurement of letters,
invoices and forms in our languages, all Apache-2.0. The result changes `core/model_ranking.json` (`vision_rank`) and
the recommendation in `core/model_list.json`; installed models are never removed or replaced by the app.

### 4.1 Candidates

Licence as shown on the model's Hugging Face page on 25 Dec 2026 (re-read on the day of the measurement and again
before a recommendation):

| Model | Size | Licence | Why |
|---|---|---|---|
| Qwen3-VL 2B / 4B / 8B Instruct | 2.1 / 4.4 / 8.8 B | Apache-2.0 | strong general reading, many scripts; one family for three card sizes |
| Qwen3-VL 30B-A3B Instruct | 31 B (3 B active) | Apache-2.0 | large card or much memory; fast for its size |
| Ministral 3 8B Instruct (2512) | 8.9 B | Apache-2.0 | vision; Arabic listed, Persian not listed |
| Mistral Small 3.2 24B Instruct | 24 B | Apache-2.0 | vision; Persian, Arabic, Turkish listed |
| PaddleOCR-VL | 0.96 B | Apache-2.0 | page reader for documents, very small; would need its own runtime (not Ollama) |
| granite-docling 258M | 0.26 B | Apache-2.0 | page structure (tables, forms) to Markdown; English only, so for layout, not for reading fa/ar |
| granite-vision 3.3 2B | 3.0 B | Apache-2.0 | documents and forms, small |
| olmOCR-2 7B | 8.3 B | Apache-2.0 | page reader; English |

Models already in `vision_rank` (qwen4, qwen3.x, gemma4, inkling-2, gemma3) are measured again in the same run, but
are recommended only when their licence is Apache-2.0 on that day. MIT-licensed readers may be measured, marked as
such, but are not recommended without the owner's decision (open question 3). No model is downloaded for this without a "yes" from the owner; downloads on
Topol go through Geek.

### 4.2 Sizes per graphics card (to be confirmed by the measurement)

Same tiers as `core/model_tiers.json`; quantised as Ollama serves them (Q4_K_M), memory for a 4k-token page plus the
picture:

| Tier | Video memory | First candidates |
|---|---|---|
| no card / integrated | 0 to 4 GB (system memory) | Qwen3-VL 2B; PaddleOCR-VL if a second runtime is accepted |
| small | 6 to 8 GB | Qwen3-VL 4B, granite-vision 3.3 2B |
| middle | 12 GB | Qwen3-VL 8B, Ministral 3 8B, olmOCR-2 7B (English pages) |
| large | 16 to 24 GB | Mistral Small 3.2 24B, Qwen3-VL 30B-A3B |

A model that reads well but needs more than the tier allows is listed for the next tier, never squeezed in.

### 4.3 Test set

Built on `eval/poor-scans` (no new format), extended to:
- **kinds:** letters (authority, landlord, bank, insurance, school), invoices and reminders, forms (with boxes and
  ticks), receipts, handwritten notes;
- **languages:** de, en, fr, es, it, tr, fa, ar, zh, ja (the app languages), Persian and Arabic with Eastern digits
  and mixed with Latin numbers (IBAN, invoice number);
- **quality:** clean scan, phone photo (tilt, shadow, curl), poor scan (blur, noise, low resolution), fax-like;
- **facts per page:** sender, date, amount, due date, reference/IBAN, what is asked of the reader; the scoring of
  #838 (exact fact, digits normalised, Solar Hijri and Gregorian both accepted where the letter has both);
- **refusals:** the model must say "cannot read" instead of making up a figure; a made-up amount counts double.

Pages are drawn by our scripts (no real personal data); a small set of real scans is added only from documents the
owner gives for this, kept out of the repository (`eval/poor-scans/real/`, ignored by git).

### 4.4 Measurement

- Per model and page: facts right, facts invented, refused, seconds per page (first page with model load, then
  warm), peak video memory. Run on Topol (through Geek) per tier the card allows; the Mac for Apple Silicon.
- Two ways per model: the model alone, and Tesseract first with the model only for pages Tesseract cannot read (what
  the app does). The second decides the recommendation, because it is the real path.
- Report in `eval/poor-scans/results/` with a table per tier and language; the decision and the measured numbers go
  into the `_about` note of `core/model_ranking.json`.

## 5. Phases and pull requests

Small draft PRs, one topic each, each with its tests:

| Phase | PR | Depends on |
|---|---|---|
| E0 | this design | - |
| E1 | eSCL client and discovery in the engine, mock scanner, routes for devices and status; privacy table | - |
| E2 | scan sessions: pages, one PDF, into the inbox; Scan dialog in the app (eleven languages, a11y) | E1; the photo check (#1116, merged) |
| E3 | help page "Scanning letters" (app and website text) | - (can go first) |
| E4 | `upload-pages` for the phone, phone link allow-list | E2 (PDF making) |
| E5 | straightening of photographed pages, measured with the test bank: rejected by the owner (25 Dec 2026) | E4 |
| E6 | test set extension and vision model measurement | owner's "yes" for downloads; Topol and Mac through Geek |

Line C owns the PDF form explanation (#964, #969). Scans of forms end in the same inbox and are explained by that
feature; nothing here changes how a PDF form is read.

## 6. Open questions for the owner

Until the owner answers, these interim choices hold (coordinator, 25 Dec 2026): the scanner is refused while fully
offline; the Brother ADS-1800W is described only as "should work" until it is tested; MIT-licensed readers may be
measured but are marked as such in the results and not recommended; no second runtime for now.

1. **Scanner while "fully offline":** refused like every home-network device (today's rule), or allowed because the
   scanner is in the home? Proposal: keep the rule; the Scan dialog says why and how to switch.
2. **Test scanner:** the proposal named a Brother ADS-1800W; until there is one, the client is tested with the mock
   scanner only, and with any eSCL printer on Topol's network if there is one.
3. **MIT-licensed page readers** (for example DeepSeek-OCR, dots.ocr): measure them too, or Apache-2.0 only?
4. **A second runtime** for small page readers that Ollama does not serve (PaddleOCR-VL): worth the size of the
   engine package, or Ollama models only?
