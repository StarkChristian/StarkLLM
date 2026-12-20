# reading-numbers - numbers on scans: the ones that were hard to read or may stand in the wrong order

What `backend/app/services/ocr_numbers.py` does was measured on two sets of drawn letters, both with the 27 states of damage
of the bank `eval/poor-scans` (its generator, judge and measurement script are used):

1. the bank itself (10 letters), on which the causes were looked for;
2. `letters/` here: ten other letters in other fonts (Verdana, Georgia, Segoe UI, Arial), with other senders, numbers and
   random damage. No rule or limit was chosen on them alone.

To draw the second set: copy `letters/` over the one of a copy of `eval/poor-scans`, and add to its `render.py`
`"verdana": ("verdana.ttf", "verdanab.ttf"), "georgia": ("georgia.ttf", "georgiab.ttf")` in FONTS and
`"segoeui": ("segoeui.ttf", "segoeuib.ttf"), "arial": ("arial.ttf", "arialbd.ttf")` in FONTS_RTL. Then `make.py`, `measure.py`
(main and branch; let the rows of the branch keep `unsure`) and `compare.py` here.

## Result (20 Dec 2026, Tesseract 5.4.0 of the engine package, main 0ea2863a6 against this branch)

**The text is not read better. The gain is the warning.** Facts exactly right (sender, amount, date, deadline, account number,
phone), 24 states without noise and "upside_hard", the same before and after:

| language | bank | second set |
|---|---|---|
| Persian | 55.6 % | 49.0 % |
| Arabic | 41.0 % | 39.9 % |
| German | 91.3 % | 85.4 % |
| English | 91.0 % | 91.3 % |
| Turkish | 86.8 % | 82.6 % |

Earlier versions of this branch had more right facts (Persian up to 70.8 %, Arabic 58.0 %). They turned the groups of a number by
their looks, read the begin of a phone number once more, and corrected account numbers. Two reviews showed that each of
these also spoils right numbers: "1 250 075" became "075 250 1", "112 400 500" became "12 400 500", and a wrong account number
could become another valid one. A page does not say whether groups in a right-to-left line were printed from the left or
from the right. So nothing is changed by guessing any more.

The one order that is still set is proven: groups of four that give an account number of a known country with the right length
and right check digits from one side only, while the text has them otherwise. On both sets this never happened (all 664
page texts are those of main). On 180,000 random lines made of the pieces of both reviews every difference from main was such an
account number; without whole account numbers among the pieces there was none.

Numbers of three digits and more on accepted pages, named as uncertain:

| set | wrong numbers named | right numbers doubted | facts with their groups in the wrong order, named |
|---|---|---|---|
| bank | 243 of 257 (95 %) | 204 of 2918 (7.0 %) | 37 of 37 |
| second set | 214 of 237 (90 %) | 157 of 2368 (6.6 %) | 35 of 35 |

So 14 and 23 wrong numbers are not named. By language (missed / right ones doubted, bank and second set): Persian 5 / 52 and
6 / 42, Arabic 1 / 87 and 2 / 38, German 6 / 22 and 5 / 45, English 2 / 16 and 3 / 12, Turkish 0 / 27 and 7 / 20. Right groups of a number
that is named whole because another group or the order is wrong are counted in neither column: 480 and 610. Of the facts
that were wrong but looked normal 21 of 26 and 52 of 57 are named. The check takes about 2 ms a page.

The first readings of Tesseract were saved once and used for both sides; 36 pages were read again from the picture with both
versions, with the same text.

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

- Phone numbers, amounts and cards in groups on a right-to-left page stand in the order of Tesseract, which is the wrong one when
  they were printed from left to right. They are named, also when the order is right, and so are separate numbers with
  no more than a normal space between them.
- Groups with a wide gap between them are taken for columns and not named for their order.
- Arabic-Indic digits on an Arabic page: the Arabic reading file does not know them, the Persian one reads 4, 5 and 6 in their
  Arabic shapes wrongly. All such numbers are named. Reading the page at other sizes gained 11 facts of 1152 for a second a page,
  so it is not done.
- An account number with a wrong digit, or whose country was not read, stays as it was read; it is named.
- More than 30 doubted numbers on one page: all are kept, and the app also says that many numbers of the page are uncertain.
- An answer that writes a number in words ("1.25 million" for 1,250,000) does not get the line with the number.
- Numbers of one or two digits are not looked at. Handwriting, barcodes and real photos were not part of this.
