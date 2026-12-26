# A grainy photo is read again without the grain (E9, 26 Dec 2026)

**Problem.** In the test bank (694 invented pictures, E6), two states read no fact at all: very grainy photos
(`noise_hard`, all 20 letters) and photos that are upside down, taken in poor light (`upside_hard`: turned 180 degrees,
4 degrees tilted, a shadow, slightly blurred, grainy, saved as JPEG). Tesseract found no words on them, and each one went
to the picture model. Two causes: Tesseract's one threshold for the whole page turns the grain into thousands of dots,
and its guess of the page's direction is unsure on such photos (orientation confidence 0.3 to 1.9, below the 2.0 the
app needs), so an upside-down page stays upside down.

**Change** (`backend/app/services/ocr_second_look.py`, called from `ocr_service._text_of_frame`): when a page could not
be read and the picture is grainy, it is read once more before the picture model is asked:

1. without the grain (a 5 x 5 median filter), with Tesseract's usual threshold, then turned upside down;
2. the same with Tesseract's own local threshold (Sauvola, `thresholding_method=2`), then turned upside down.

The first reading that counts as text by the usual rule (enough words, confident enough, not signs) is taken. "Grainy"
is measured on the paper: the middle difference between a pixel and the median of its neighbours (clean scans and
photos of the bank 0 to 2, grainy photos 4 to 9; limit 3).

Every page that is read today is read exactly as before: the second look only starts after the first reading failed,
and only on a grainy picture. A clean page that cannot be read goes to the picture model as before.

**Measured** in the engine image (Tesseract 5.5, `--network none`, one container under the lock). Of the 694 pictures,
157 are not read by Tesseract today; 44 of them are grainy, and only these can change. All 44 were read with the new
step (`measure.py --only`).

| facts read right (plausible but wrong) | before | after |
|---|---|---|
| the 44 pictures | 0% (0) | **69.8%** (4 of 252 facts, 1.6%) |
| very grainy (`noise_hard`, 20) | 0% | **77.6%** |
| upside down in poor light (`upside_hard`, 20) | 0% | **69.8%** |
| grainy, mild (`noise_mild`, 2 that failed) | 0% | 41.7% |
| receipt controls (2, grey slip on a white lid) | 0% | 0% (still the picture model; E7 reads them) |

"Before" means: sent to the picture model. In this test the picture model is not run, so it gives nothing; how well a
picture model reads such photos needs a download and is not measured here.

35 of the 44 are now read by Tesseract. By language: de, en, fr 100%; es 96%; tr 92%; it 79%; ja 45%; fa 40%;
ar 37%; zh 21%. The four plausible-but-wrong facts are a deadline (ar), an amount and a phone number (fa) and an IBAN
(it). Arabic and Persian read on the second look about as Tesseract reads them on every hard page of the bank (right
37/47%, plausible 4.0/3.2%), so the second look adds no new kind of error. Still sent to the picture model: 5 Chinese or
Japanese photos, 2 Arabic/Persian grainy pages and the 2 receipts.

**Cost.** The second look reads at most 4 times, about 4 to 5 seconds each after the grain is taken out, and only on a
grainy page that could not be read (one that would otherwise wait for the picture model).

Every fact: `scored-E9.json`. To repeat: `measure.py --only list.txt` (the second look is on) and
`--second-look off` (as before).

## Are the wrong values marked? (26 Dec 2026, later)

The app names a number that was hard to read under every answer that uses it (`ocr_numbers.check`: a word read with
low confidence, Arabic-Indic digits on an Arabic page, two kinds of digits in one number, an impossible date, wrong
check digits of an IBAN). The score above does not look at these marks. Measured again with the marks written down
(`measure.py` now writes `unsure`): the 44 pictures of E9 and the 46 pictures of the bank with a plausible-but-wrong
fact.

- All four plausible-but-wrong values of the second look are marked: the Arabic deadline and the Persian amount and
  phone (Arabic-script digits, low confidence) and the Italian IBAN (its check digits are wrong with an 8 for the B).
- On all 90 pictures: 39 of 54 plausible-but-wrong values are marked (72%), and 46 of 310 right values are marked too
  (15%; these are hard pages).
- Of the 15 that are not marked, most are one digit read with high confidence (an amount 312,99 for 312,90, a phone
  number 210 for 910) or a number that the score took for another fact (a phone number for an amount); nothing cheap
  tells them apart from right ones. One can be caught: a Persian deadline 1405/11/06 read as 1305/21/06. A date that
  begins with its year has its month in the middle; of the 511 such dates read in the bank, this is the only one with a
  middle number above 12 (own small change, `feat/ocr-date-month`).
