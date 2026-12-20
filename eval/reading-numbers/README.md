# reading-numbers - numbers on scans: their order, and the ones that were hard to read

What `backend/app/services/ocr_numbers.py` does was measured on two sets of drawn letters, both with the 27 states of damage
of the bank `eval/poor-scans` (its generator, judge and measurement script are used):

1. the bank itself (10 letters), on which the causes were looked for;
2. `letters/` here: ten other letters in other fonts (Verdana, Georgia, Segoe UI, Arial), with other senders, numbers and
   random damage. No rule or limit was chosen on them alone.

To draw the second set: copy `letters/` over the one of a copy of `eval/poor-scans`, and add to its `render.py`
`"verdana": ("verdana.ttf", "verdanab.ttf"), "georgia": ("georgia.ttf", "georgiab.ttf")` in FONTS and
`"segoeui": ("segoeui.ttf", "segoeuib.ttf"), "arial": ("arial.ttf", "arialbd.ttf")` in FONTS_RTL. Then `make.py`, `measure.py`
(main and branch; let the rows of the branch keep `unsure`) and `compare.py` here.

## Result (20 Dec 2026, Tesseract 5.4.0 of the engine package, main c20f870c4 against this branch)

Facts exactly right (sender, amount, date, deadline, account number, phone), 24 states without noise and "upside_hard":

| language | bank before | bank after | second set before | second set after |
|---|---|---|---|---|
| Persian | 55.6 % | 59.4 % | 49.0 % | 54.5 % |
| Arabic | 41.0 % | 49.3 % | 39.9 % | 46.5 % |
| German | 91.3 % | 91.3 % | 85.4 % | 85.4 % |
| English | 91.0 % | 91.0 % | 91.3 % | 91.3 % |
| Turkish | 86.8 % | 86.8 % | 82.6 % | 82.6 % |

No fact that was right before is wrong now. The gain is the order of phone and account numbers on right-to-left pages, and the
first group of one Arabic phone number (12 facts of the bank). Sharp pages: Persian 75 -> 83 % and 67 -> 75 %, Arabic 50 -> 58 %
and 50 -> 58 %, the others the same.

Account numbers are not corrected. A first version read an account number with wrong check digits once more and took the new
reading when its check digits were right. That gave more right facts (Persian 70.8 % and 64.6 %, Arabic 58.0 % and 56.9 %, German
89.9 % on the second set), but with three wrong digits in each reading 3 of 100 simulated numbers ended at another valid account
number, without a mark. Now the number stays as it was read and is named.

Numbers of three digits and more on accepted pages, named as hard to read:

| set | wrong numbers named | right numbers doubted |
|---|---|---|
| bank | 227 of 245 (93 %) | 240 of 2999 (8.0 %) |
| second set | 213 of 237 (90 %) | 160 of 2478 (6.5 %) |

So 18 and 24 wrong numbers are not named. Right groups of a number that is wrong in another group (an account number is named
whole) are counted in neither column: 399 and 500. Of the facts that were wrong but looked normal 21 of 27 and 63 of 68 are
named. German, English and Turkish alone: 36 of 44 and 41 of 56 wrong numbers named, 2.7 % and 3.9 % of the right ones doubted.
Every account number that was read wrongly is named, whole or in part, except where a stain or a shadow left only a piece of it. Extra time: 0.04 s a page on average, at most 0.6 s.

Of 2,700 pairs of neighbouring groups of one number at most three stood more than 1.5 heights of the words apart, so a wider gap
parts two columns (WIDE_GAP).

## Signs that were compared (half of the bank, 1437 numbers)

| sign | wrong ones caught | right ones doubted | time a page |
|---|---|---|---|
| confidence of the word below 80 | 104 of 133 | 4.4 % | none |
| confidence below 70 / 90 | 78 / 122 | 2.6 % / 10 % | none |
| the numbers cut out and read once more at another size | 110 to 114 | 13 to 14 % | 0.3 s |
| both together | 122 to 125 | 14 to 15 % | 0.3 s |

Chosen: the confidence, and what cannot be right (two kinds of digits in one number, a month 36, an account number whose check
digits are wrong).

## What stays wrong

- Arabic-Indic digits on an Arabic page: the Arabic reading file does not know them, the Persian one reads 4, 5 and 6 in their
  Arabic shapes wrongly. All such numbers are named as hard to read. Reading the page at other sizes gained 11 facts of 1152 for a second a page, so it is not done.
- An account number whose country was not read and that stands backwards stays backwards; it is named.
- The first group of a phone number on a right-to-left page is the only number that is changed (a full stop read as a digit,
  "102" for ".02"), when a second reading agrees in all other groups. It is named as hard to read all the same.
- Numbers side by side on a right-to-left page with no more than a normal space between them may be taken for one.
- An answer that gives a date in another calendar than the letter does not get the line with the date.
- A number in groups on a right-to-left page that does not show where it begins (a card number) keeps the order of Tesseract.
- Numbers of one or two digits are not looked at. Handwriting, barcodes and real photos were not part of this.
