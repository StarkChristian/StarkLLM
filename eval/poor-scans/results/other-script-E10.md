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

## Measured again on 31 Dec 2026, on top of the grainy-photo second look (E9) and today's main

Same engine image (Tesseract 5.5.0 with chi_sim and jpn, `--network none`, one container under the lock), in one run:
before = the branch of the grainy-photo second look (E9, with main of 31 Dec), after = that branch with this change.
Pictures: all 130 Chinese and Japanese pictures of the bank (letters, receipts, every state) and the two other pages of
the list above (a Turkish page, a handwritten note), 132 in all. A page can only change when it is not read today and its
first reading has at least 100 signs.

| 132 pictures | before | after |
|---|---|---|
| read by Tesseract (not sent to the picture model) | 82 | **113** |
| facts right in pages the app keeps (of 644) | 343 | **477** |
| right facts lost | - | **0** |
| plausible but wrong, in pages the app keeps | 3 | 6 |
| Chinese (65 pictures, 316 facts) | 27 read, 98 kept right | **57 read, 227 kept right** |
| Japanese (65 pictures, 316 facts) | 55 read, 245 kept right | 56 read, 250 kept right |
| receipts (18), Turkish page, handwritten note | 13 of 18 read, others not | unchanged |

- **Pages already read are read exactly as before:** all 82 give the same text.
- **The 3 new plausible values** are amounts: the sign for yuan after "4,800.00" or "1,716.00" was read as "7" or "7¢"
  (2 Chinese letters). All three are on the list of numbers the app marks as hard to read.
- Most of the 30 Chinese pages now read were plainly printed (control, tilt, fold, stain): osd took them for Japanese, the
  page was read with jpn and gave signs. This is the case of `feat/ocr-chinese` (E8) too; E8 reads such a page again as
  Chinese when it is read today, this change only when it could not be read. The two are measured together once both are
  in.
- **Time:** a median of 1.9 s more (at most 4.6 s) on the pages now read; at most 8 s more on the 19 pictures still sent to
  the picture model (very blurred, faxed or upside-down pages, 5 receipts); nothing on the pages already read.

Every fact: `scored-E10-20261231-before.json`, `scored-E10-20261231-after.json`.

## Measured together with E8 (`feat/ocr-chinese`), 31 Dec 2026

Same image, same 132 pictures. Two more branches, each merged locally only for this measurement: E9 + E8 (the grainy-photo
second look and the kana check, without this change) and E9 + this change + E8 (all three). The two columns before and
after are the run above.

| 132 pictures | before (E9) | after (E9 + E10) | E9 + E8 | all three |
|---|---|---|---|---|
| read by Tesseract | 82 | 113 | 104 | **114** |
| facts right in pages the app keeps (of 644) | 343 | 477 | 440 | **484** |
| Chinese kept right (of 316) | 98 | 227 | 195 | **234** |
| Japanese kept right (of 316) | 245 | 250 | 245 | 250 |
| receipts kept right | 45 | 45 | 48 | 48 |
| plausible but wrong, in pages the app keeps | 3 | 6 | 3 | 6 |
| right facts lost against before | - | 0 | 0 | **0** |
| pages read before, same text | - | 82 of 82 | 77 of 82 | 77 of 82 |
| seconds, median / in all | 2.2 / 962 | 3.4 / 1005 | 2.5 / 912 | 3.2 / 986 |

- **The two overlap a lot, and do not get in each other's way.** On these pictures this change alone gives +134 facts,
  E8 +97, both +141. Together they read one page more than this change alone and keep 7 more Chinese facts and 3 more
  receipt facts; no fact is lost and there is no new plausible-but-wrong value.
- **The 5 pages read before with a different text** are Chinese pages that E8 reads again in Chinese (osd had said
  Japanese, no kana). On 4 of them the sender is now right (before damaged or missing); the other facts are the same.
- The 3 plausible-but-wrong values of this change (the yuan sign read as "7") stay, all on the list of numbers marked as
  hard to read.

Every fact: `scored-E10-20261231-noisy-chinese.json`, `scored-E10-20261231-all-three.json`.
