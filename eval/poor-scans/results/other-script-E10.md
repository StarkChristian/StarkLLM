# A Chinese or Japanese page that Tesseract took for another script (E10, 26 Dec 2026)

**Problem.** Before a page is read, Tesseract guesses its script (osd). On a blurred, low-resolution, faxed or
photographed Chinese or Japanese letter the guess is often wrong: Latin, Fraktur, Arabic, Korean, Thai or Telugu (or
Japanese for a Chinese page). The page is then read with English and German (or Japanese) and gives a page of signs,
which the app throws away for the picture model. Of the bank's Chinese and Japanese letters, 38 went that way.

**Change** (`ocr_second_look.py`, `ocr_service._han_script`, part of the second look of E9): when a page could not be
read and its first reading found many signs (at least 100), it is read with each installed reading file of the Han
script that was not used yet (chi_sim, chi_tra, jpn; each with English). The most confident reading that counts as text
by the usual rule and has at least 20 Chinese or Japanese characters is taken. Without such a reading file nothing
changes. Every page that is read today is read as before.

**Probe** (25 pictures, each read with each file): Chinese pages read with chi_sim at confidence 82 to 89, Japanese ones
with jpn (50 to 85, better than chi_sim on each). On the Latin, Arabic, Persian and handwritten pages the Han files give
0 or 1 Chinese character, so none of them counts. The four faxed Chinese and Japanese pages read with no file.

**Measured** in the engine image (`--network none`, one container under the lock): the 40 pictures of the bank that are
not read today and whose first reading has at least 100 signs (33 Chinese, 5 Japanese, a Turkish page, a handwritten
note). The score counts the facts in Tesseract's text even where the app throws it away; before this change the app
threw away the text of all 40.

| 40 pictures | before | after |
|---|---|---|
| read by Tesseract (not sent to the picture model) | 0 | **31** |
| facts right in the text | 52.5% | **75.2%** |
| plausible but wrong | 28 | **7** |
| Chinese (33) | 55.2%, 0 read | **81.8%, 30 read** |
| Japanese (5) | 52.0%, 0 read | 60.0%, 1 read |
| Turkish page, handwritten note | 0 read | 0 read (unchanged) |

Four of the 7 plausible-but-wrong facts are on pages that still go to the picture model (their text is not used). Of
the three on pages now read, two are marked as hard to read (`ocr_numbers.check`); the third is an amount 200,000 the
score took from another fee on the same page.

**E8 (kana check, `feat/ocr-chinese`) on the same 33 Chinese pictures:** 72.7% right, 21 read. E8 also reads again pages
that are read today (osd says Japanese, no kana); this change only touches pages that could not be read. The two do not
exclude each other; measured together after both are in.

Every fact: `scored-E10.json`.
