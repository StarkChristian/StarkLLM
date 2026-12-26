# poor-scans: more languages, shop receipts, a struck-out amount (E6, first half, 26 Dec 2026)

The bank grew from 332 to **694 pictures**. Everything new is invented (names, addresses, IBANs, amounts) and drawn by
`make.py`; no real letter or photo was used. Measured with the app's reading step unchanged (Tesseract 5.5 in the engine
image, packs ara chi_sim deu eng fas fra ita jpn osd por spa tur all present), `--network none`, one container.

| new | pictures |
|---|---|
| letters fr1 fr2 es1 es2 it1 it2 zh1 zh2 ja1 ja2, each in the 27 states of the old letters | 270 |
| the new state "hidden" (every line with the amount struck out with a marker) for all 20 letters | 20 |
| shop receipts (80 mm thermal slip) in de en fr es it tr zh ja, 9 states each | 72 |

## New letters (all states except "hidden")

| language | pictures | facts right | plausible but wrong | sharp page (control) |
|---|---|---|---|---|
| French | 54 | 85% | 1% | 100% |
| Spanish | 54 | 87% | 1% | 100% |
| Italian | 54 | 85% | 1% | 100% |
| Chinese | 54 | 57% | 10% | 60% right, 20% plausible |
| Japanese | 54 | 81% | 1% | 100% |

The old bank (de en tr fa ar) reads 63% of all facts right, 2% plausible. French, Spanish and Italian read as well as German
and English; the hard states that fail are the same as before (hard noise and the upside-down photo go to the picture
model and read nothing in this test, hard blur 50%, hard fax 59%, hard coffee 62%).

**Chinese is the weak one**, already on the sharp page: the sender (the company name in Chinese characters) and the
amount are often wrong, and 10% of the facts are well-formed but wrong values, the dangerous kind. By fact over all
states: zh/ja sender 46% right, amount 50%, date 88%, deadline 81%, phone 80%; fr/es/it 80-91% for every fact.

## Struck-out amount ("hidden")

20 of 20 pages: the amount was **refused** (nothing like a number of that kind was read), none invented, none let through
by the marker. The other facts on the same pages read 90% right. So Tesseract does not make up an amount under a black
marker; whether a language model then guesses one is the second step (not run).

## Shop receipts

| state | facts right |
|---|---|
| sharp (control), faint mild / hard, JPEG mild, fold mild, tilt 3 degrees | **0%** (no text at all) |
| blur mild | 72% |
| phone-photo perspective mild | 72% |
| shadow mild | 81% |

All receipts: 25% of the facts right, 1% plausible (sender 28%, date 31%, total 22%, phone 19%); Chinese and Japanese
receipts lowest (17% and 11%).

**Why a sharp receipt reads nothing.** The slip is a narrow strip of slightly grey paper on the scanner's white lid, and its
print covers only about 0.6% of the picture. Before Tesseract, the reading step stretches the contrast and cuts off the
darkest 1% of the pixels (`ocr_service.prepare`, `ImageOps.autocontrast(cutoff=1)`). With so little print, the darkest
1% is the slip's paper itself (grey level 244 of 255), so the whole slip turns black together with its print: 14.6% of
the picture is then a black block and Tesseract finds no text. Blur, shadow and perspective spread darker pixels over
the page, which moves the cut below the paper; that is why exactly those states read. A letter page (print about 2.6% of
the picture) is not touched by this. This is a defect of the reading step, not of the test pictures: a receipt or a small
note scanned alone on a flatbed scanner looks just like this. A fix (stretch the contrast without the cut-off when the
dark share is small, or measure it on the paper area only) is a change to how documents are read and needs its own
measured pull request; nothing was changed here.

## Not done here

The second half of E6 waits: real photos (owner decision), picture models, anything that needs a download.
