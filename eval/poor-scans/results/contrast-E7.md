# A receipt alone on a scanner is read again (E7, 26 Dec 2026)

**Problem** (found with the E6 bank, `bank-E6.md`): a sharp receipt scanned alone on a flatbed scanner gave no text at
all. Before Tesseract, the reading step cut off the darkest 1% of the pixels and stretched the rest. On a page where the
print covers less than 1% (a narrow slip of grey thermal paper on a white lid: about 0.5%), the darkest 1% is the paper
itself, so the whole slip turned black, print included.

**Change** (`backend/app/services/ocr_contrast.py`, used by `ocr_service.prepare`): the dark cut-off shrinks to half the
print's share, but only where the 1% level lies close to the paper (at least 0.8 of the way from the darkest print to
the paper's median). Every other page is stretched exactly as before.

**Measured** on the whole bank of 694 invented pictures (the app's reading step in the engine image, `--network none`, one
container under the lock). The new rule changes the stretched picture of 146 pictures at most; those 165 pictures (with a
margin) were read again with the old step (all 165 gave exactly the same verdicts as the bank's scores: the reading is
repeatable) and with the new one; the other 529 are read exactly as before.

| facts read right (plausible but wrong) | before | after |
|---|---|---|
| all 694 pictures | 67.3% (2.2%) | **70.9%** (2.3%) |
| receipts (72) | 25.0% (1.0%) | **74.0%** (2.4%) |
| letters (560) | 74.0% (2.0%) | 74.0% (2.0%) |
| handwriting (62) | 42.2% (4.4%) | 42.2% (4.4%) |
| struck-out amount (20 pages) | 20 refused, 0 made up | 20 refused, 0 made up |

No letter language, letter state, handwriting state or receipt state reads fewer facts: 40 receipts and one Arabic page
changed, nothing else. Receipts by state: sharp 0 → 87.5%, faint 0 → 93.8%, fold 0 → 87.5%, JPEG 0 → 84.4% (9.4%
plausible: 3 of 32 facts), tilted 0 → 87.5%; blur, perspective and shadow unchanged (71.9 / 71.9 / 81.2%); hard faint
stays 0 (that print is too pale for Tesseract). By language: de 31 → 75, en 28 → 67, es 33 → 89, fr 28 → 72, it 22 → 78,
tr 31 → 83, ja 11 → 67, zh 17 → 61%. 40 more pictures are now read by Tesseract instead of being sent to the picture model.

**Rejected variants** (same run): shrinking the cut on every page with under 1% print gave receipts 75.3% but lost
3.4 points on hard-blurred letters, 16.7 on hard handwritten forms and 6.2 on receipts in shadow; not stretching such
pages at all lost 6.0 / 18.5 / 6.2. On those pictures the 1% level lies about halfway between print and paper, on blurred
or thin print, where the cut helps. The 0.8 limit was chosen from these results (no group drops from 0.75 to 0.85;
0.9 loses receipts), so it fits this bank; the receipts and faint pages of real use may sit elsewhere.

Every fact of the 165 pictures with the new step: `scored-E7.json`. To repeat: `measure.py --stretch cut1|app|skip
--only list.txt` (cut1 = before, app = the app's step, skip = no stretching on pages with under 1% print).
