# Chinese letters read as Chinese (E8, 26 Dec 2026)

**Problem** (E6: Chinese letters 57% of facts right, 10% plausible but wrong): osd takes the Chinese letters for
Japanese, and the app then reads them with the Japanese data only. Lines come out as Latin letters, 元 as "7¢", and the sender
is missing.

**Change:** a page that osd calls Japanese but that has at least 20 Han characters and under 5% kana is read again
with the installed Chinese data. The new reading is kept when its confidence is at most 2 points lower
(`picture_text.chinese_not_japanese`, `OcrService._chinese_languages`). Amounts written in formal numerals (大写,
壹仟柒佰壹拾陆元整) are also given in figures before the facts are read (`cjk_capital`). Full-width digits and ¥/元
were already read and keep their tests.

**Measured** on the 130 invented Chinese and Japanese pictures of the bank: zh1, zh2, ja1, ja2 in 27 states, plus the
Chinese and Japanese receipts in 9 states. Run in the engine image (Tesseract 5.5), `--network none`, one container under
the lock, in pieces of 20 minutes or less.

| facts right (plausible but wrong) | A: before | K: read again as Chinese | B: K + tessdata_best | C: B + psm 6, 400 dpi |
|---|---|---|---|---|
| all 130 | 69.1% (4.9) | **74.4% (2.1)** | 72.3% (2.4) | 70.1% (3.3) |
| Chinese letters | 58.3% (10.1) | **69.1% (3.6)** | 67.3% (4.7) | 60.4% (6.8) |
| Japanese letters | 81.3% (1.1) | **81.3% (1.1)** | 78.4% (0.7) | 79.1% (0.7) |
| Chinese receipts | 61.1% | 69.4% | 69.4% | 72.2% |
| Japanese receipts | 66.7% | 66.7% | 66.7% | 72.2% |
| sender right | 61 of 130 | **77** | 74 | 58 |
| amount right | 65 of 130 | **83** | 79 | 79 |
| no usable text | 24 | **3** | 4 | 10 |
| struck-out amount | 4 refused | 4 refused | 4 refused | 4 refused |
| seconds per Chinese page (median / 90%) | 3.4 / 7.6 | 3.8 / 8.6 | 4.0 / 9.3 | 5.3 / 25.5 |
| peak memory of Tesseract | 256 MB | 256 MB | 256 MB | 753 MB |

K changes only Chinese pictures: no Japanese verdict moves. The more accurate tessdata_best data (B: chi_sim 13.1 MB, jpn
14.3 MB instead of 2.5 MB each) reads fewer facts than the app's fast data on these letters. psm 6 at 400 dpi (C)
helps receipts a little, but loses on letters and is slow (one receipt took 155 s). Neither is proposed. Chinese stays
at 69%, below the Latin letters (82–88%). Another reader (RapidOCR / PP-OCRv6) would need a new download and is a
decision for the owner.

The tessdata_best files were used only inside the test container on the test machine and deleted afterwards. Every fact
of K: `scored-E8.json`. To repeat: `measure.py --japanese-once` (A), no flag (K), `TESSDATA_PREFIX=<folder with best
data>` (B), plus `--psm 6 --dpi400` (C).

## Measured again on main of 30 Dec 2026 (after the contrast step #1242 and the logo step)

Same 130 pictures, engine image (Tesseract 5.5.0), `--network none`; before (`--japanese-once`) and after in the same
run, with main merged in (971e5c69a).

| | before | after |
|---|---|---|
| facts right in a reading the app keeps (of 632) | 329 | **423** |
| right facts lost from a reading the app keeps | | **0** |
| plausible but wrong in a reading the app keeps | 3 | 3 |
| pages read by Tesseract (not sent to the picture model) | 79 | **100** |
| Chinese letters: facts right, all text (of 280) | 162 (57.9%) | **192 (68.6%)** |
| Chinese letters: plausible but wrong, all text | 28 | **10** |
| Chinese receipts: facts right (of 36) | 22 | 25 |
| Japanese letters and receipts | | identical, fact by fact |
| sender / amount / date right (of 130) | 61 / 65 / 112 | **77 / 83** / 112 |
| struck-out amount (4 pages) | refused | refused |
| seconds per Chinese page (median / 90%) | 4.3 / 9.1 | 5.3 / 10.9 |

25 pictures change, all Chinese. Counting all text read (also on pages the app does not keep), one right fact changes:
on `zh2__coffee_mild` the phone 021-5555-0168 is read as 02125555-0168. Before, that page's reading was not kept
(confidence 58, sent to the picture model), so its phone number never reached an answer; after, the page is kept with
its amount, date and deadline right. Every fact: `scored-E8-20261230-before.json`, `scored-E8-20261230-after.json`.
