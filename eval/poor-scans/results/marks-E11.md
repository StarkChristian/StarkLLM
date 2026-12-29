# Lines beside a solid logo (E11), measured 26 Dec 2026

What changed: `backend/app/services/ocr_marks.py`. The page is read as before; for each solid logo the band of rows
beside it is read once more with the logo made white, and a line from there is added only where the page has no line at
that height (mean confidence 60 or more, at least two letters).

## Which marks are taken

On the 694 pictures of the bank the mark rules (square-ish, several writing heights tall, at most 2% of the page, at
least 70% filled, dark, few holes, not at the edge) found 486 marks, all of them printed logos. No bold heading, dense
kanji, struck-out word, shadow or banner with white writing was taken.

## Result

Same bank, same engine image (Tesseract 5.5.0), compared with the 5.5.0 baseline of main:

| | baseline | with E11 |
|---|---|---|
| facts right | 64.2% | 64.7% |
| plausible but wrong | 56 | 56 |
| pages read | 538 | 538 |
| Arabic senders right (56 pictures) | 24 | 45 |
| Persian senders right (56 pictures) | 30 | 31 |
| pictures worse | | 0 |
| pictures better | | 22 |

The 22 better pictures are 21 of the Arabic water company letter (the heading next to its logo is read again) and one
Persian picture (`fa1__shadow_hard`). One more picture changed without a new right fact: on `fa2__persp_hard` the sender
went from missing to partly read. All other pictures read exactly as in the baseline.

A first try that made the logo white in the whole page was dropped: on shadowed pages it moved Tesseract's threshold and
other lines lost their last letter (IBANs damaged on four pictures).

## Cost

One more Tesseract run on a strip of the page for each logo found; pages without a solid logo are not read again.
