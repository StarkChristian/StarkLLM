# The first reading of a grainy photo gets at most 30 seconds (E13, 31 Dec 2026)

**Problem.** On a grainy phone photo, Tesseract's first reading can stay busy for minutes and still find nothing; only
then does the second look of E9 (the reading without the grain) start. On the 62 grainy test pictures (2 cores), every
page that the first reading could read took at most 8 s; the pages it could not read took 3 to 271 s, 22 of them 27 s or
more. One page took 280 s in all.

**Change** (`ocr_service._first_reading`, `ocr_second_look.FIRST_READING_SECONDS`): only on a page that
`ocr_second_look.grainy` finds grainy, the first reading (osd and the reading itself) gets at most 30 s together. When
the time is up, Tesseract is stopped and the page goes straight to the second look, as if the first reading had found
nothing. A page that is not grainy has no limit and is read exactly as before. The second look itself has no new limit.

**Measured** in the engine image (Tesseract 5.5.0, `--network none`, one container under the lock, 2 processes): the 62
grainy pictures of E9 (the noise, grain and upside-down states of all languages). before = the branch of E9 with main of
31 Dec (measured earlier the same day, same image and machine), after = that branch with this change and the Han-script
second look of E10.

| 62 grainy pictures | before | after |
|---|---|---|
| read by Tesseract (not sent to the picture model) | 55 | **55** |
| facts right in pages the app keeps (of 356) | 281 | **281** |
| plausible but wrong, in pages the app keeps | 4 | 4 |
| pages read, same text as before | - | **55 of 55** |
| seconds in all | 2695 | **1509** |
| slowest page | 280 s | **141 s** |

- **Nothing read is lost:** the same 55 pages are read, each with the same text, so every fact is the same.
- **Time:** the pages that kept Tesseract busy are much faster: 280 -> 35 s, 254 -> 64 s, 216 -> 36 s, 125 -> 36 s,
  121 -> 35 s, 110 -> 39 s. The slowest page left (141 s, a Persian page) spends its time in the second look and goes to
  the picture model as before.
- The two runs were not made at the same moment, so the seconds are less exact than the facts; the differences above are
  far larger than the spread between runs of the same branch (a few seconds).

Every fact: `scored-E13-before.json`, `scored-E13-after.json`.
