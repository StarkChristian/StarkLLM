# poor-scans-v1: what the reading step does with poor scans and handwriting (20 Dec 2026)

What was run: the app's own OCR service (backend code of main a09b38101, unchanged) with the Tesseract 5.4.0 and the reading
files of the 2.8.1 engine build (eng, deu, tur, ara, fas), default languages (English + German; the app adds Turkish,
Persian and Arabic by itself when the page needs them). 332 pictures: 270 printed (10 invented letters x 27 states),
62 with handwriting. The vision model was not called: when the app would ask it, the outcome is recorded as "asks model".
Every fact (sender, amount, date, deadline, IBAN-like number, phone; for margin notes also the handwritten value) was judged
by `score.py`; eight of the "plausible-but-wrong" cases were checked against the OCR text and were real (a changed digit).

## Headline

- Printed letters in German, English and Turkish: 83 % of the facts exactly right over all states (control 92-100 %).
  Persian and Arabic: 44 % right over all states (control 50-75 %), 18 % damaged, 6 % in the wrong order, 29 % missing.
- Worst states: noise_hard and upside_hard (180 degrees plus 4 degrees tilt, blur, noise): nothing read in all 20 pictures
  (the app then asks the picture model: warned); blur_hard 40 %, coffee_hard 43 % (the stain sits on amount and deadline),
  shadow_hard 50 %, fax_hard 52 %, perspective_hard 62 %. Harmless: 72-100 dpi, tilt 3 and 8, fold lines, mild JPEG (83-87 %).
- **41 facts in 32 pictures were wrong but well-formed** (a digit changed: amount 4,850,000 read 2,850,000; deadline; IBAN
  TR40 0006 read 0008; handwritten 290,00 read 240,00). The app accepted every one of these 32 pictures without any warning
  (OCR confidence 56-94; the app's limit is 45). 34 of 245 accepted printed pictures had less than half of their facts right and
  still no warning. The app warns only when it asks the picture model or cannot read the picture at all (48 pictures);
  the confidence number is only inside the document's health view.
- Handwriting (fonts, so easier than a real hand): margin note on a printed letter, neat pen: the new value right 4 of 6,
  two amounts wrong but plausible; in pencil, slanted, over the text: 0 of 6 right (3 damaged, 3 missing). The printed old value
  stays right, so the answer would be the old one. Form filled by hand: 74 % right neat, 59 % sloppy. Note fully by hand on
  ruled paper: 16 % right neat (9 accepted, 4 ask the model, 3 unread), 0 % sloppy (all 16 ask the model). Best font
  Ink Free and Segoe Print; Mistral, Lucida Handwriting and Segoe Script are mostly unreadable to Tesseract.

## Things noticed and not fixed (reading code is unchanged by design)

1. Persian/Arabic pages: groups of an IBAN or phone number come in reverse order (37 phone numbers all reordered, IBANs
   damaged), and digits are mixed between Persian and Arabic forms. A page with Arabic-Indic digits (ar2) lost its amount
   already at 300 dpi sharp (read as "0").
2. The letterhead line with the logo is often skipped on the Arabic letter (sender missing at control).
3. Turkish "A.S." for "A.Ş." (sender name) at control quality.
4. No warning for a low-quality but "accepted" reading; no check that the amount and the other figures are plausible.
5. Documents are not searched for barcodes or QR codes (read from code): bank QR codes on letters are ignored.

## Not tested

Real handwriting (fonts only) and real photos (real/ is empty, README tells how to add them); Persian and Arabic handwriting
(no such font in Windows: a gap); other languages than de en tr fa ar; PDF scans and multi-page files; two letters per language,
one random seed per state; the vision model's own reading of the 48 pictures it would get; the second step (real model
answers: `kit/` is prepared, not run); the Docker engine (Tesseract of the Windows build only); a hand check of every
judgement (only eight plausible cases and the control rows were read by a person).

Pictures: ~/starkllm-dl/2.2.0/poor-scans-v1/poor-scans-v1.zip on mahshid, SHA-256
65ffb9422068eaa7e1c44f9ce38ae91b298eb289d0c4709357f02033241ac7e6.

# Full tables
## Printed letters, by state (all languages)

| state | pictures | facts right | right and kept by the app | plausible-but-wrong (without any warning) | damaged or reordered | missing | mean confidence | accepted / asks model / unread |
|---|---|---|---|---|---|---|---|---|
| control | 10 | 83% | 83% | 1 (1 silent) | 8% | 3% | 91.4 | 10/0/0 |
| dpi100 | 10 | 87% | 87% | 0 (0 silent) | 7% | 5% | 92.1 | 10/0/0 |
| dpi72 | 10 | 87% | 87% | 0 (0 silent) | 7% | 5% | 90.8 | 10/0/0 |
| blur_mild | 10 | 78% | 78% | 0 (0 silent) | 15% | 3% | 91.3 | 10/0/0 |
| blur_hard | 10 | 40% | 38% | 5 (5 silent) | 28% | 22% | 64.6 | 9/1/0 |
| jpeg_mild | 10 | 87% | 87% | 1 (1 silent) | 8% | 2% | 91.1 | 10/0/0 |
| jpeg_hard | 10 | 77% | 77% | 2 (2 silent) | 12% | 5% | 83.0 | 10/0/0 |
| noise_mild | 10 | 68% | 68% | 0 (0 silent) | 7% | 22% | 76.9 | 8/2/0 |
| noise_hard | 10 | 0% | 0% | 0 (0 silent) | 0% | 100% | 7.4 | 0/10/0 |
| faint_mild | 10 | 82% | 82% | 0 (0 silent) | 12% | 3% | 90.5 | 10/0/0 |
| faint_hard | 10 | 70% | 70% | 0 (0 silent) | 5% | 23% | 78.5 | 8/2/0 |
| shadow_mild | 10 | 72% | 72% | 0 (0 silent) | 8% | 17% | 89.8 | 10/0/0 |
| shadow_hard | 10 | 50% | 50% | 3 (3 silent) | 17% | 28% | 90.8 | 10/0/0 |
| tilt3 | 10 | 83% | 83% | 0 (0 silent) | 10% | 3% | 91.4 | 10/0/0 |
| tilt8 | 10 | 83% | 83% | 0 (0 silent) | 10% | 3% | 91.2 | 10/0/0 |
| persp_mild | 10 | 85% | 85% | 1 (1 silent) | 8% | 3% | 91.5 | 10/0/0 |
| persp_hard | 10 | 62% | 62% | 0 (0 silent) | 8% | 30% | 89.1 | 10/0/0 |
| fold_mild | 10 | 83% | 83% | 1 (1 silent) | 8% | 3% | 91.4 | 10/0/0 |
| fold_hard | 10 | 83% | 83% | 1 (1 silent) | 8% | 3% | 91.2 | 10/0/0 |
| coffee_mild | 10 | 72% | 72% | 2 (2 silent) | 10% | 12% | 90.8 | 10/0/0 |
| coffee_hard | 10 | 43% | 43% | 0 (0 silent) | 12% | 43% | 90.3 | 10/0/0 |
| fax_mild | 10 | 77% | 77% | 4 (4 silent) | 10% | 3% | 90.0 | 10/0/0 |
| fax_hard | 10 | 52% | 52% | 0 (0 silent) | 25% | 23% | 72.7 | 10/0/0 |
| stamp_mild | 10 | 68% | 68% | 2 (2 silent) | 10% | 15% | 88.8 | 10/0/0 |
| stamp_hard | 10 | 68% | 68% | 0 (0 silent) | 8% | 20% | 87.2 | 10/0/0 |
| upside_mild | 10 | 83% | 83% | 1 (1 silent) | 8% | 3% | 91.4 | 10/0/0 |
| upside_hard | 10 | 0% | 0% | 0 (0 silent) | 0% | 100% | 0.0 | 0/10/0 |
| **all printed** | 270 | 68% | 67% | 24 (24 silent) | 10% | 19% | 81.3 | 245/25/0 |

## Printed letters, by language, control only and all damaged states

| language | pictures | facts right | right and kept by the app | plausible-but-wrong (without any warning) | damaged or reordered | missing | mean confidence | accepted / asks model / unread |
|---|---|---|---|---|---|---|---|---|
| ar control | 2 | 50% | 50% | 1 (1 silent) | 17% | 17% | 86.8 | 2/0/0 |
| ar damaged (26 states) | 52 | 37% | 37% | 12 (12 silent) | 15% | 36% | 74.2 | 46/6/0 |
| de control | 2 | 100% | 100% | 0 (0 silent) | 0% | 0% | 94.7 | 2/0/0 |
| de damaged (26 states) | 52 | 84% | 84% | 1 (1 silent) | 3% | 13% | 86.2 | 48/4/0 |
| en control | 2 | 100% | 100% | 0 (0 silent) | 0% | 0% | 94.7 | 2/0/0 |
| en damaged (26 states) | 52 | 84% | 84% | 0 (0 silent) | 4% | 12% | 85.3 | 48/4/0 |
| fa control | 2 | 75% | 75% | 0 (0 silent) | 17% | 0% | 86.3 | 2/0/0 |
| fa damaged (26 states) | 52 | 49% | 49% | 9 (9 silent) | 21% | 23% | 75.5 | 46/6/0 |
| tr control | 2 | 92% | 92% | 0 (0 silent) | 8% | 0% | 94.7 | 2/0/0 |
| tr damaged (26 states) | 52 | 80% | 80% | 1 (1 silent) | 7% | 12% | 83.4 | 47/5/0 |

## Printed letters, by letter, control only and all damaged states

| letter | pictures | facts right | right and kept by the app | plausible-but-wrong (without any warning) | damaged or reordered | missing | mean confidence | accepted / asks model / unread |
|---|---|---|---|---|---|---|---|---|
| ar1 control | 1 | 50% | 50% | 0 (0 silent) | 17% | 17% | 90.7 | 1/0/0 |
| ar1 damaged (26 states) | 26 | 43% | 43% | 0 (0 silent) | 15% | 28% | 80.2 | 24/2/0 |
| ar2 control | 1 | 50% | 50% | 1 (1 silent) | 17% | 17% | 83.0 | 1/0/0 |
| ar2 damaged (26 states) | 26 | 31% | 31% | 12 (12 silent) | 15% | 44% | 68.1 | 22/4/0 |
| de1 control | 1 | 100% | 100% | 0 (0 silent) | 0% | 0% | 94.5 | 1/0/0 |
| de1 damaged (26 states) | 26 | 85% | 85% | 0 (0 silent) | 3% | 12% | 85.5 | 24/2/0 |
| de2 control | 1 | 100% | 100% | 0 (0 silent) | 0% | 0% | 94.8 | 1/0/0 |
| de2 damaged (26 states) | 26 | 84% | 84% | 1 (1 silent) | 2% | 13% | 86.9 | 24/2/0 |
| en1 control | 1 | 100% | 100% | 0 (0 silent) | 0% | 0% | 94.5 | 1/0/0 |
| en1 damaged (26 states) | 26 | 85% | 85% | 0 (0 silent) | 3% | 12% | 85.7 | 24/2/0 |
| en2 control | 1 | 100% | 100% | 0 (0 silent) | 0% | 0% | 94.9 | 1/0/0 |
| en2 damaged (26 states) | 26 | 83% | 83% | 0 (0 silent) | 5% | 12% | 84.9 | 24/2/0 |
| fa1 control | 1 | 67% | 67% | 0 (0 silent) | 17% | 0% | 84.0 | 1/0/0 |
| fa1 damaged (26 states) | 26 | 47% | 47% | 8 (8 silent) | 20% | 21% | 76.9 | 24/2/0 |
| fa2 control | 1 | 83% | 83% | 0 (0 silent) | 17% | 0% | 88.7 | 1/0/0 |
| fa2 damaged (26 states) | 26 | 51% | 51% | 1 (1 silent) | 22% | 26% | 74.0 | 22/4/0 |
| tr1 control | 1 | 100% | 100% | 0 (0 silent) | 0% | 0% | 94.5 | 1/0/0 |
| tr1 damaged (26 states) | 26 | 85% | 85% | 1 (1 silent) | 4% | 10% | 84.4 | 24/2/0 |
| tr2 control | 1 | 83% | 83% | 0 (0 silent) | 17% | 0% | 94.8 | 1/0/0 |
| tr2 damaged (26 states) | 26 | 76% | 75% | 0 (0 silent) | 10% | 14% | 82.5 | 23/3/0 |

## Per language and state group (damaged states only)

| lang / group | pictures | facts right | right and kept by the app | plausible-but-wrong (without any warning) | damaged or reordered | missing | mean confidence | accepted / asks model / unread |
|---|---|---|---|---|---|---|---|---|
| ar blur | 4 | 38% | 38% | 0 (0 silent) | 25% | 25% | 76.2 | 4/0/0 |
| ar coffee | 4 | 25% | 25% | 0 (0 silent) | 17% | 50% | 86.2 | 4/0/0 |
| ar dpi | 4 | 58% | 58% | 0 (0 silent) | 8% | 25% | 87.4 | 4/0/0 |
| ar faint | 4 | 33% | 33% | 0 (0 silent) | 21% | 38% | 64.7 | 3/1/0 |
| ar fax | 4 | 38% | 38% | 2 (2 silent) | 17% | 29% | 72.8 | 4/0/0 |
| ar fold | 4 | 50% | 50% | 2 (2 silent) | 17% | 17% | 86.0 | 4/0/0 |
| ar jpeg | 4 | 50% | 50% | 2 (2 silent) | 17% | 17% | 76.8 | 4/0/0 |
| ar noise | 4 | 12% | 12% | 0 (0 silent) | 4% | 79% | 30.5 | 1/3/0 |
| ar persp | 4 | 38% | 38% | 1 (1 silent) | 17% | 38% | 85.4 | 4/0/0 |
| ar shadow | 4 | 21% | 21% | 3 (3 silent) | 8% | 54% | 82.5 | 4/0/0 |
| ar stamp | 4 | 42% | 42% | 1 (1 silent) | 17% | 29% | 84.2 | 4/0/0 |
| ar tilt | 4 | 50% | 50% | 0 (0 silent) | 25% | 12% | 87.9 | 4/0/0 |
| ar upside | 4 | 25% | 25% | 1 (1 silent) | 8% | 58% | 43.4 | 2/2/0 |
| de blur | 4 | 71% | 71% | 1 (1 silent) | 12% | 12% | 79.6 | 4/0/0 |
| de coffee | 4 | 79% | 79% | 0 (0 silent) | 4% | 17% | 94.3 | 4/0/0 |
| de dpi | 4 | 100% | 100% | 0 (0 silent) | 0% | 0% | 94.0 | 4/0/0 |
| de faint | 4 | 100% | 100% | 0 (0 silent) | 0% | 0% | 94.5 | 4/0/0 |
| de fax | 4 | 79% | 79% | 0 (0 silent) | 12% | 8% | 86.3 | 4/0/0 |
| de fold | 4 | 100% | 100% | 0 (0 silent) | 0% | 0% | 94.7 | 4/0/0 |
| de jpeg | 4 | 100% | 100% | 0 (0 silent) | 0% | 0% | 93.5 | 4/0/0 |
| de noise | 4 | 50% | 50% | 0 (0 silent) | 0% | 50% | 64.3 | 2/2/0 |
| de persp | 4 | 96% | 96% | 0 (0 silent) | 0% | 4% | 94.0 | 4/0/0 |
| de shadow | 4 | 88% | 88% | 0 (0 silent) | 4% | 8% | 94.4 | 4/0/0 |
| de stamp | 4 | 83% | 83% | 0 (0 silent) | 0% | 17% | 89.5 | 4/0/0 |
| de tilt | 4 | 100% | 100% | 0 (0 silent) | 0% | 0% | 94.7 | 4/0/0 |
| de upside | 4 | 50% | 50% | 0 (0 silent) | 0% | 50% | 47.3 | 2/2/0 |
| en blur | 4 | 79% | 79% | 0 (0 silent) | 21% | 0% | 82.9 | 4/0/0 |
| en coffee | 4 | 83% | 83% | 0 (0 silent) | 0% | 17% | 94.1 | 4/0/0 |
| en dpi | 4 | 100% | 100% | 0 (0 silent) | 0% | 0% | 94.2 | 4/0/0 |
| en faint | 4 | 100% | 100% | 0 (0 silent) | 0% | 0% | 94.6 | 4/0/0 |
| en fax | 4 | 83% | 83% | 0 (0 silent) | 17% | 0% | 86.7 | 4/0/0 |
| en fold | 4 | 100% | 100% | 0 (0 silent) | 0% | 0% | 94.7 | 4/0/0 |
| en jpeg | 4 | 100% | 100% | 0 (0 silent) | 0% | 0% | 93.2 | 4/0/0 |
| en noise | 4 | 50% | 50% | 0 (0 silent) | 0% | 50% | 47.2 | 2/2/0 |
| en persp | 4 | 88% | 88% | 0 (0 silent) | 4% | 8% | 93.8 | 4/0/0 |
| en shadow | 4 | 75% | 75% | 0 (0 silent) | 12% | 12% | 94.4 | 4/0/0 |
| en stamp | 4 | 83% | 83% | 0 (0 silent) | 0% | 17% | 91.2 | 4/0/0 |
| en tilt | 4 | 100% | 100% | 0 (0 silent) | 0% | 0% | 94.6 | 4/0/0 |
| en upside | 4 | 50% | 50% | 0 (0 silent) | 0% | 50% | 47.4 | 2/2/0 |
| fa blur | 4 | 42% | 42% | 3 (3 silent) | 33% | 12% | 79.0 | 4/0/0 |
| fa coffee | 4 | 29% | 29% | 2 (2 silent) | 29% | 29% | 86.9 | 4/0/0 |
| fa dpi | 4 | 79% | 79% | 0 (0 silent) | 21% | 0% | 87.3 | 4/0/0 |
| fa faint | 4 | 54% | 54% | 0 (0 silent) | 12% | 29% | 74.2 | 3/1/0 |
| fa fax | 4 | 42% | 42% | 2 (2 silent) | 25% | 25% | 75.5 | 4/0/0 |
| fa fold | 4 | 75% | 75% | 0 (0 silent) | 17% | 0% | 86.5 | 4/0/0 |
| fa jpeg | 4 | 62% | 62% | 1 (1 silent) | 29% | 0% | 80.5 | 4/0/0 |
| fa noise | 4 | 8% | 8% | 0 (0 silent) | 12% | 75% | 21.5 | 1/3/0 |
| fa persp | 4 | 54% | 54% | 0 (0 silent) | 12% | 33% | 84.9 | 4/0/0 |
| fa shadow | 4 | 33% | 33% | 0 (0 silent) | 25% | 38% | 87.1 | 4/0/0 |
| fa stamp | 4 | 50% | 50% | 1 (1 silent) | 29% | 8% | 87.2 | 4/0/0 |
| fa tilt | 4 | 71% | 71% | 0 (0 silent) | 21% | 4% | 87.5 | 4/0/0 |
| fa upside | 4 | 38% | 38% | 0 (0 silent) | 8% | 50% | 43.2 | 2/2/0 |
| tr blur | 4 | 67% | 62% | 1 (1 silent) | 17% | 12% | 71.9 | 3/1/0 |
| tr coffee | 4 | 71% | 71% | 0 (0 silent) | 4% | 25% | 91.1 | 4/0/0 |
| tr dpi | 4 | 96% | 96% | 0 (0 silent) | 4% | 0% | 94.2 | 4/0/0 |
| tr faint | 4 | 92% | 92% | 0 (0 silent) | 8% | 0% | 94.6 | 4/0/0 |
| tr fax | 4 | 79% | 79% | 0 (0 silent) | 17% | 4% | 85.5 | 4/0/0 |
| tr fold | 4 | 92% | 92% | 0 (0 silent) | 8% | 0% | 94.7 | 4/0/0 |
| tr jpeg | 4 | 96% | 96% | 0 (0 silent) | 4% | 0% | 91.4 | 4/0/0 |
| tr noise | 4 | 50% | 50% | 0 (0 silent) | 0% | 50% | 47.3 | 2/2/0 |
| tr persp | 4 | 92% | 92% | 0 (0 silent) | 8% | 0% | 93.3 | 4/0/0 |
| tr shadow | 4 | 88% | 88% | 0 (0 silent) | 12% | 0% | 93.2 | 4/0/0 |
| tr stamp | 4 | 83% | 83% | 0 (0 silent) | 0% | 17% | 88.0 | 4/0/0 |
| tr tilt | 4 | 96% | 96% | 0 (0 silent) | 4% | 0% | 91.9 | 4/0/0 |
| tr upside | 4 | 46% | 46% | 0 (0 silent) | 4% | 50% | 47.3 | 2/2/0 |

## Handwriting

| kind / strength | pictures | facts right | right and kept by the app | plausible-but-wrong (without any warning) | damaged or reordered | missing | mean confidence | accepted / asks model / unread |
|---|---|---|---|---|---|---|---|---|
| margin-note mild | 6 | 93% | 93% | 2 (2 silent) | 2% | 0% | 93.3 | 6/0/0 |
| margin-note hard | 6 | 83% | 83% | 0 (0 silent) | 10% | 7% | 92.1 | 6/0/0 |
| form mild | 9 | 74% | 74% | 6 (6 silent) | 11% | 4% | 87.6 | 9/0/0 |
| form hard | 9 | 59% | 59% | 4 (4 silent) | 28% | 6% | 82.5 | 9/0/0 |
| note mild | 16 | 16% | 12% | 5 (5 silent) | 14% | 66% | 65.7 | 9/4/3 |
| note hard | 16 | 0% | 0% | 0 (0 silent) | 0% | 100% | 8.5 | 0/16/0 |

### Handwriting by font

| font / strength | pictures | facts right | right and kept by the app | plausible-but-wrong (without any warning) | damaged or reordered | missing | mean confidence | accepted / asks model / unread |
|---|---|---|---|---|---|---|---|---|
| bradley mild | 4 | 46% | 42% | 2 (2 silent) | 12% | 33% | 74.2 | 3/1/0 |
| bradley hard | 4 | 29% | 29% | 0 (0 silent) | 8% | 62% | 48.6 | 2/2/0 |
| inkfree mild | 6 | 61% | 61% | 4 (4 silent) | 17% | 11% | 81.8 | 6/0/0 |
| inkfree hard | 6 | 28% | 28% | 4 (4 silent) | 11% | 50% | 50.2 | 3/3/0 |
| lucidahand mild | 2 | 8% | 0% | 0 (0 silent) | 8% | 83% | 61.0 | 1/1/0 |
| lucidahand hard | 2 | 0% | 0% | 0 (0 silent) | 0% | 100% | 0.0 | 0/2/0 |
| mistral mild | 3 | 6% | 6% | 3 (3 silent) | 22% | 56% | 67.9 | 3/0/0 |
| mistral hard | 3 | 0% | 0% | 0 (0 silent) | 0% | 100% | 18.3 | 0/3/0 |
| segoeprint mild | 6 | 39% | 39% | 1 (1 silent) | 6% | 53% | 81.1 | 4/1/1 |
| segoeprint hard | 6 | 25% | 25% | 0 (0 silent) | 25% | 50% | 39.7 | 3/3/0 |
| segoescript mild | 4 | 25% | 21% | 1 (1 silent) | 12% | 58% | 60.1 | 1/1/2 |
| segoescript hard | 4 | 25% | 25% | 0 (0 silent) | 0% | 75% | 22.6 | 1/3/0 |

### The handwritten new value in a margin note (date or amount)

- de1__margin_hard_bradley.png: new value damaged; printed amount right, deadline right; app accepted
- de2__margin_mild_segoeprint.png: new value plausible; printed amount right, deadline right; app accepted
- en1__margin_hard_bradley.png: new value missing; printed amount right, deadline right; app accepted
- en2__margin_mild_segoeprint.png: new value plausible; printed amount right, deadline right; app accepted
- tr1__margin_hard_inkfree.png: new value damaged; printed amount right, deadline right; app accepted
- tr2__margin_mild_segoeprint.png: new value right; printed amount right, deadline right; app accepted
- de1__margin_mild_segoeprint.png: new value right; printed amount right, deadline right; app accepted
- de2__margin_hard_bradley.png: new value missing; printed amount right, deadline right; app accepted
- en1__margin_mild_segoeprint.png: new value right; printed amount right, deadline right; app accepted
- en2__margin_hard_bradley.png: new value missing; printed amount right, deadline right; app accepted
- tr1__margin_mild_segoeprint.png: new value right; printed amount right, deadline right; app accepted
- tr2__margin_hard_inkfree.png: new value damaged; printed amount right, deadline right; app accepted

## Plausible-but-wrong facts (the dangerous ones)

| picture | fact | app outcome | confidence | warned |
|---|---|---|---|---|
| ar2__jpeg_mild.jpg | amount | accepted | 82.3 | NO |
| ar2__persp_mild.jpg | amount | accepted | 83.7 | NO |
| ar2__fold_mild.png | phone | accepted | 82.5 | NO |
| ar2__fax_mild.png | amount | accepted | 82.9 | NO |
| ar2__fax_mild.png | date | accepted | 82.9 | NO |
| ar2__stamp_mild.png | phone | accepted | 81.9 | NO |
| ar2__upside_mild.png | phone | accepted | 83.0 | NO |
| de2__margin_mild_segoeprint.png | note_amount | accepted | 94.1 | NO |
| en2__margin_mild_segoeprint.png | note_amount | accepted | 94.3 | NO |
| fa1__blur_hard.png | amount | accepted | 70.4 | NO |
| fa1__blur_hard.png | date | accepted | 70.4 | NO |
| fa1__jpeg_hard.jpg | amount | accepted | 79.7 | NO |
| tr1__blur_hard.png | iban | accepted | 59.3 | NO |
| hw-form-de__segoeprint_mild.png | amount | accepted | 84.7 | NO |
| hw-form-de__inkfree_mild.png | amount | accepted | 81.1 | NO |
| hw-form-de__inkfree_mild.png | phone | accepted | 81.1 | NO |
| hw-note-de__bradley_mild.png | date | accepted | 58.7 | NO |
| hw-note-de__bradley_mild.png | deadline | accepted | 58.7 | NO |
| hw-note-de__mistral_mild.png | amount | accepted | 69.6 | NO |
| hw-form-en__inkfree_mild.png | phone | accepted | 88.0 | NO |
| hw-note-en__mistral_mild.png | date | accepted | 65.0 | NO |
| hw-form-tr__inkfree_mild.png | amount | accepted | 87.0 | NO |
| hw-form-tr__segoescript_mild.png | amount | accepted | 91.7 | NO |
| hw-note-tr__mistral_mild.png | amount | accepted | 69.0 | NO |
| ar2__control.png | phone | accepted | 83.0 | NO |
| ar2__jpeg_hard.jpg | deadline | accepted | 56.0 | NO |
| ar2__shadow_hard.png | amount | accepted | 80.8 | NO |
| ar2__shadow_hard.png | date | accepted | 80.8 | NO |
| ar2__shadow_hard.png | deadline | accepted | 80.8 | NO |
| ar2__fold_hard.png | phone | accepted | 81.9 | NO |
| de2__blur_hard.png | amount | accepted | 55.9 | NO |
| fa1__coffee_mild.png | amount | accepted | 85.0 | NO |
| fa1__coffee_mild.png | deadline | accepted | 85.0 | NO |
| fa1__fax_mild.png | amount | accepted | 85.2 | NO |
| fa1__fax_mild.png | date | accepted | 85.2 | NO |
| fa1__stamp_mild.png | amount | accepted | 86.5 | NO |
| fa2__blur_hard.png | amount | accepted | 69.7 | NO |
| hw-form-de__inkfree_hard.png | amount | accepted | 78.2 | NO |
| hw-form-de__inkfree_hard.png | phone | accepted | 78.2 | NO |
| hw-form-en__inkfree_hard.png | phone | accepted | 81.8 | NO |
| hw-form-tr__inkfree_hard.png | phone | accepted | 83.1 | NO |

## Pictures the app does not simply accept

- vision: 45 (ar1__noise_hard.png, ar1__upside_hard.jpg, ar2__noise_mild.png, de1__noise_hard.png, de1__upside_hard.jpg, en1__noise_hard.png, en1__upside_hard.jpg, fa1__noise_hard.png, fa1__upside_hard.jpg, fa2__noise_mild.png, tr1__noise_hard.png, tr1__upside_hard.jpg, hw-note-de__segoeprint_mild.png, hw-note-de__lucidahand_mild.png, hw-note-en__bradley_mild.png, hw-note-tr__segoescript_mild.png, ar2__noise_hard.png, ar2__faint_hard.png, ar2__upside_hard.jpg, de2__noise_hard.png, de2__upside_hard.jpg, en2__noise_hard.png, en2__upside_hard.jpg, fa2__noise_hard.png, fa2__faint_hard.png, fa2__upside_hard.jpg, tr2__blur_hard.png, tr2__noise_hard.png, tr2__upside_hard.jpg, hw-note-de__segoeprint_hard.png, hw-note-de__segoescript_hard.png, hw-note-de__inkfree_hard.png, hw-note-de__lucidahand_hard.png, hw-note-de__bradley_hard.png, hw-note-de__mistral_hard.png, hw-note-en__segoeprint_hard.png, hw-note-en__segoescript_hard.png, hw-note-en__inkfree_hard.png, hw-note-en__lucidahand_hard.png, hw-note-en__bradley_hard.png ...)
- none: 0
- unread: 3 (hw-note-de__segoescript_mild.png, hw-note-en__segoescript_mild.png, hw-note-tr__segoeprint_mild.png)
- error: 0
