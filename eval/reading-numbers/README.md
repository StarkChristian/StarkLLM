# reading-numbers - numbers on scans: order, account numbers, and the ones that were hard to read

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
| Persian | 55.6 % | 70.8 % | 49.0 % | 64.6 % |
| Arabic | 41.0 % | 58.0 % | 39.9 % | 56.9 % |
| German | 91.3 % | 91.7 % | 85.4 % | 89.9 % |
| English | 91.0 % | 91.3 % | 91.3 % | 91.7 % |
| Turkish | 86.8 % | 87.8 % | 82.6 % | 86.5 % |

No fact that was right before is wrong now. Sharp pages: Persian 75 -> 100 % and 67 -> 92 %, Arabic 50 -> 67 % and 50 -> 75 %,
the others the same or better.

Numbers of three digits and more on accepted pages, named as hard to read:

| set | wrong numbers named | right numbers doubted |
|---|---|---|
| bank | 171 of 192 (89 %) | 284 of 3399 (8.4 %) |
| second set | 162 of 189 (86 %) | 212 of 2979 (7.1 %) |

Of the facts that were wrong but looked normal: 35 of 43 and 62 of 67. German, English and Turkish alone: 30 of 41 and 38 of 56
wrong numbers named, 2.7 % and 4.2 % of the right ones doubted. Extra time: 0.15 s a page on average, at most 1.3 s.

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
- A number in groups on a right-to-left page that does not show where it begins (a card number) keeps the order of Tesseract.
- Numbers of one or two digits are not looked at. Handwriting, barcodes and real photos were not part of this.
