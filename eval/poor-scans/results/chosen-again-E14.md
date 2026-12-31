# A page read in the script osd named, read once more in the chosen languages (E14, 31 Dec 2026)

**Problem.** Tesseract guesses a page's script (osd) before reading it. Now and then it takes a blurred Latin page for
Arabic or another script; the page is then read in that script's languages, gives a page of signs and goes to the
picture model, although the user's own languages would have read it.

**Change** (`ocr_service._in_chosen_languages`, in the second look after the Han-script step of E10 and before the
grain step of E9): when a page could not be read, its first reading used the languages of the script osd named and found
many signs (at least 100), it is read once more, upright, in the languages the user chose. If that counts as text by the
usual rule and is not garbled, it is taken (and, as for any Latin page, read in its own Latin language when that is at
least as confident). Numbers on it are checked as usual (`ocr_numbers.check`). Every page that is read today is read
exactly as before.

**Measured** in the engine image (Tesseract 5.5.0, `--network none`, one container under the lock), in one run: the 19
of the 132 pictures of E10 that are still not read with E9 + E10 + E13 (very blurred, faxed or upside-down Chinese and
Japanese pages, receipts, a Turkish page, a handwritten note). before = the branch of E13, after = that branch with this
change. The other 113 are read before this step and cannot change.

| 19 pictures | before | after |
|---|---|---|
| read by Tesseract (not sent to the picture model) | 0 | **1** |
| seconds in all | 220.4 | 224.6 |

- **The one page:** a blurred Turkish letter that osd took for Arabic. It is now read in Turkish (confidence 51). Kept
  facts: sender and date right, the deadline a wrong date (on the list of numbers marked as hard to read), the IBAN and
  phone damaged; before, the page went to the picture model.
- **Time:** at most 1.2 s more on a page (faxed Japanese pages, where the chosen languages give signs again), 4 s in all.
- A small gain on this bank; it matters for users whose blurred Latin letters osd takes for another script.

Every fact: `scored-E14-before.json`, `scored-E14-after.json`.
