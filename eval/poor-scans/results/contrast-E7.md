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
0.9 loses receipts), so it was checked on pictures it had not seen (below).

**Held-out check** (110 new invented pictures from the same generator with another seed, `make_holdout.py`): every
receipt in every state with its own lid, slip and ink shade (lid 232–255, slip 226–252, print 30–125). One letter per
language in hard blur, hard faint and 72 dpi on paper of 228–255. The 8 hard handwritten forms. Old and new step,
each in its own run.

| facts read right (plausible but wrong) | old | new |
|---|---|---|
| all 110 | 41.8% (3.7%) | **62.5%** (4.3%) |
| receipts (72) | 26.7% | **63.5%** |
| letters (30) and forms (8) | unchanged in every language and state | |

No group drops. Only receipts change (35 pictures). Receipts by state: sharp 31 → 88%, faint 0 → 91%, fold 38 → 88%,
JPEG 0 → 72%, tilted 0 → 59%, blur 56 → 59%. Perspective, shadow and hard faint are unchanged. By language: de 17 → 50,
en 19 → 56, es 42 → 86, fr 25 → 61, it 36 → 64, tr 22 → 58, ja 28 → 75, zh 25 → 58%. Plausible-but-wrong grows from
3.7% to 4.3%: more receipts are read, and of those some figures are wrong. Every fact: `scored-E7-holdout.json`.

Every fact of the 165 pictures with the new step: `scored-E7.json`. To repeat: `measure.py --stretch cut1|app|skip
--only list.txt` (cut1 = before, app = the app's step, skip = no stretching on pages with under 1% print).

## Measured again on main of 30 Dec 2026 (5dc2a4702, after the logo re-read #1117)

Same engine image (Tesseract 5.5.0), `--network none`, one container under the lock, before and after in the same run.
Which pictures the change can touch was worked out first with the engine's own steps (`frames`, `prepare`, then
`ocr_contrast.cut_on_paper` on the prepared picture; the stretch runs once per page, on the whole page): **42 of the 694
pictures** (40 receipts, the Arabic and the Persian page tilted 8°). On every other picture the stretch is the same as
on main, so it is read exactly as before. Those 42, plus 21 pictures close to the limits (under 1.2% print and the 1%
level at least 0.7 of the way to the paper), were read with main's step (`--stretch cut1`) and with the new one (`app`).

| 42 changed pictures | before (main) | after |
|---|---|---|
| receipts (40 pictures, 160 facts) right | 0 | **141** (88%) |
| receipts plausible but wrong | 0 | 4 (all shop phone numbers; no amount, no date) |
| read by Tesseract instead of going to the picture model | 2 | **42** |
| Arabic page, 8° tilt (6 facts) | 3 right | 3 right (IBAN now right; date now damaged, amount missing) |
| Persian page, 8° tilt | 4 right | 4 right, identical |
| the 21 pictures near the limits | 38 right, 2 plausible | identical, picture by picture |

Receipts by state (32 facts each): sharp 0 → 28, mild faint 0 → 30, mild fold 0 → 28, mild JPEG 0 → 27 (3 plausible),
tilted 3° 0 → 28 (1 plausible). By language (20 facts each): de 0 → 16, en 0 → 14, es 0 → 20, fr 0 → 16, it 0 → 20,
ja 0 → 20, tr 0 → 19, zh 0 → 16. Every fact: `scored-E7-20261230-before.json`, `scored-E7-20261230-after.json`.
