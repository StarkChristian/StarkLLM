# Baseline of the whole bank (26 Dec 2026)

`scored-baseline.json`: all 694 pictures read by the backend of main 8b7e7296b, unchanged, in the engine image with
**Tesseract 5.5.0** (Debian 13 package; the reading files are the pinned tessdata_fast ones, sha256 equal to those of the
Windows engine). Each row names its Tesseract version and code. Compare a change only with a run in the same image.

Older files are runs with another engine: `scored.json` (332 pictures, 20 Dec) used **Tesseract 5.4.0**, the UB Mannheim
build of the Windows engine; `scored-E6.json` (362 pictures, 25 Dec) used 5.5.0 like this file.

| | old file | this run |
|---|---|---|
| first 332 pictures (5.4.0 -> 5.5.0) | 62.4% right, 41 plausible, 284 read | 62.6%, 41, 285 (18 pictures one fact worse, 21 better) |
| 362 newer pictures (5.5.0 both times) | 65.8%, 15, 253 | 65.8%, 15, 253 (no picture changed: the run repeats) |

Whole bank (facts right where Tesseract's text is used): 64.2%, plausible but wrong 1.4%, 538 of 694 pictures read.
By language: es 82%, fr 80%, it 79%, tr 70%, de 69%, en 68%, ja 68%, fa 50%, ar 38%, zh 24%.

The engine version differs by platform: Windows 5.4.0, Mac 5.5.5, engine image 5.5.0. Between 5.4.0 and 5.5.0 single
facts move on Arabic, Persian and handwritten pages in both directions; the totals stay the same.
