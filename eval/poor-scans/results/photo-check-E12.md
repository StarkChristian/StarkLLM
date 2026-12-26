# The photo check, set with the bank (E12), measured 26 Dec 2026

What changed: `backend/app/services/photo_quality.py`, the quick look at a photo before it is read (first in draft
#946). Its limits had been set with rendered letters only. Here they are set with the poor-scans bank: a hint should come
where the reading really loses facts, and not where the page reads as well as a clean one. Two hints are new: part of
the page cut off, and a strong shadow.

## How it was measured

- The bank: 694 invented pictures, with what the reading found on each (main 8b7e7296b, Tesseract 5.5.0).
- In-between pictures made from its clean pages with `photo_check.py make` and read the same way (measure.py and
  score.py, engine image with Tesseract 5.5.0, no network):
  - 160 darker photos (15, 22, 30 and 40 % light);
  - 100 in-between strengths of the bank's own blur (sigma 2.8, 3.4, 4.0) and shadow (0.40, 0.50);
  - 136 crops: 68 that cut into the writing and 68 in the margin only (these were not read: a cut page plainly loses
    what is cut away).
- `photo_check.py look` gives the table below. The first column is #946 as it was; the second is this change with the
  shadow rule as first tuned; the third is the change now, where a photo of a page lying on a table needs a much
  stronger shadow before the hint comes.

## Result

"Read" is the share of the facts that the reading found. On the clean pages it is 83 %.

| pictures | read | #946 | first tuning | now |
|---|---|---|---|---|
| clean pages (20) | 83 % | bright 2 | none | none |
| pages at 72 dpi (20) | 84 % | small 20 | none | none |
| toner low, hard (20) | 82 % | bright 18 | none | none |
| handwritten notes (32) | 0-14 % | bright 32 | none | none |
| other bank states (blur mild, JPEG, noise, folds, stamps, fax, tilt...) | | bright 1-3 each | none | none |
| blur, sigma 2.8 (20) | 72 % | bright 1 | none | none |
| blur, sigma 3.4 (20) | 65 % | bright 1 | blurry 18 | blurry 18 |
| blur, sigma 4.0 (20) | 50 % | none | blurry 20 | blurry 20 |
| blur hard, sigma 4.6 (20) | 36 % | none | blurry 20 | blurry 20 |
| shadow mild, 0.30 (20) | 78 % | none | none | none |
| shadow 0.40 (20) | 66 % | none | shadow 20 | shadow 20 |
| shadow 0.50 (20) | 60 % | none | shadow 20 | shadow 20 |
| shadow hard, 0.62 (20) | 61 % | none | shadow 20 | shadow 20 |
| angled phone photos, mild (20) | 83 % | none | shadow 20 | none |
| angled phone photos, hard (20) | 66 % | none | shadow 20 | none |
| receipts on a table, angled (8) | 69 % | none | shadow 8 | none |
| receipts, toner low hard (8) | 0 % | none | bright 8 | bright 8 |
| clean pages at 15-40 % light (80) | 83-91 % | dark 40 | none | none |
| angled photos at 15 % light (20) | 79 % | dark 20 | dark 20 | dark 20 |
| angled photos at 22-40 % light (60) | 85-87 % | dark 40 | shadow 60 | none |
| cut into the writing (68) | | bright 5 | cut 53 (shadow 20) | cut 53 |
| cut in the margin only (68) | | bright 3 | shadow 20 | none |

Over the 694 bank pictures:
- #946: 113 pictures got a hint, 11 of them where the reading had lost facts;
- first tuning: 96 pictures, 46 of them where facts were lost;
- now: 48 pictures, 35 of them where facts were lost. Of the other 13, 8 are receipts whose clean page also reads
  nothing, and 5 are strongly blurred or shadowed Chinese and Arabic pages whose clean page itself reads few or no facts.

The clean pages, the 72 dpi pages, the toner-low letters, all handwritten notes and the angled phone photos that read
well no longer get a hint they do not need.

## What the thresholds are now, and why

- **blurry:** sharpness below 0.45. Sigma 3.4 measures 0.37-0.49 and sigma 2.8 measures 0.51-0.63. The angled photos
  (0.61-0.76) and the mild blur (0.66-0.79) read well. The hint now comes where a page has lost 15 points or more.
- **pale ("bright"):** judged on the writing itself: the 5th percentile of the pixels clearly darker than the paper. A
  fixed share of all pixels was paper on a page with little writing, which made every short or handwritten page "too
  bright". The toner-low letters measure 204-208 and read well; the hint comes from 216.
- **dark:** paper level below 35 (was 75). A page made darker reads as well as a bright one down to a paper level of 38,
  because Tesseract evens out the contrast. Facts were lost only on the angled photos at 15 % light (paper 31).
- **cut:** letter strokes that run out of the picture on the paper cover at least 0.4 % of one edge. A dark table or
  border around the page does not count. All 694 bank pictures and the 68 margin crops measure at most 0.2 %.
- **shadow:** the darkest paper of the page (5th percentile of 25-pixel cells) is below 0.835 of the lightest. The bank's
  shadow at 0.40 (0.81-0.83) already loses phone numbers and IBANs; at 0.30 (0.85-0.87) it reads nearly as well as
  without. On a photo of a page lying on a table (at least 60 % of the cells along the picture's edge are table: the
  angled photos 79-100 %, a flat page under the hardest shadow 30 %) it must be below 0.55. The light falls off
  towards the edges of such a photo anyway: the angled photos measure 0.61-0.65 and read as well as a clean page.
  The hard ones read 66 %, but the shadow is not what they lose by: their mild twins with the same fall-off read
  83 %.
- **small:** below 800 x 560 pixels (was 1000 x 600). The 72 dpi pages (595 x 842) read as well as at 300 dpi.

## Known limits

- On a photo of a page on a table, only a shadow stronger than any in the bank (below 0.55) gives the hint. The bank
  has no such photo that loses facts by its shadow, so that level is not measured against the reading. The hard angled
  photos (66 %) get no hint at all: what they lose by (the angle, softness) has no hint of its own yet.
- A crop that falls between two lines leaves no cut stroke on the edge and is not seen: 15 of the 68 crops into the
  writing, mostly on mildly shadowed pages cut at the top.
- The darker photos are made by scaling the light with a little noise. A real photo in a dim room is also noisier and
  often blurred, and then the blur hint speaks.

## Cost

About 90 ms for a 12-megapixel photo on this PC (was about 65 ms). Nothing is kept, nothing leaves the PC.
