"""A second look at a grainy photo that Tesseract could not read (E9, 26 Dec 2026).

A phone photo taken in poor light is full of grain. On such a page Tesseract finds no words at all (its one threshold for
the whole page turns the grain into thousands of dots), and the page went to the picture model. Before that, the page
is now read once more with the grain taken out: each pixel takes the middle value of the pixels around it (a median
filter). If that is not enough, it is read with Tesseract's own local threshold (Sauvola), which decides dark or light
for each small part of the page. Each of the two is also read turned upside down, because Tesseract's own guess of the
page's direction is unsure on such photos. The first reading that counts as text (the same rule as for any page) is
taken.

A grainy photo can keep Tesseract busy for minutes before it finds nothing. Its first reading now gets at most
FIRST_READING_SECONDS; after that the page goes straight to the reading without the grain (E13).

A page of writing that Tesseract took for another script (E10, below) is looked at again too, in the Han script; and
a page that was read in the languages of the script osd named, in the languages the user chose (E14): osd takes a
blurred Latin page for Arabic now and then.

Only a page that could not be read is looked at again: every page that is read today is read exactly as before, and a
clean page that is not of these two kinds goes to the picture model as before.

Measured on the invented test pictures of eval/poor-scans (results/noisy-E9.md, results/other-script-E10.md,
results/grain-time-E13.md, results/chosen-again-E14.md).
"""
import numpy as np
from PIL import Image, ImageFilter, ImageOps

from app.services.picture_text import SCRIPT_LANGUAGES, SCRIPT_LETTERS

# How grainy the paper is: the middle difference (0-255) between a pixel of the paper and the median of its 3 x 3
# neighbours, on the picture at most SAMPLE_SIDE pixels long. Clean scans and photos of the test pictures: 0-2; grainy
# photos: 4-9.
NOISY = 3.0
SAMPLE_SIDE = 1800
# the median filter of the second look (pixels)
MEDIAN = 5
# Tesseract's options for each reading of the second look, in order: its usual threshold, then Sauvola's local one
OPTIONS = ("", "-c thresholding_method=2")
# The first reading of a grainy photo, at most (seconds). On the 62 grainy test pictures (2 cores) every page that the
# first reading read took at most 8 s; the first reading of each page it did not read took 27 to 271 s, then the
# second look below was needed anyway.
FIRST_READING_SECONDS = 30


class TooSlow(Exception):
    """The first reading of a grainy photo took longer than FIRST_READING_SECONDS."""


def noise_level(img: Image.Image) -> float:
    grey = ImageOps.exif_transpose(img).convert("L")
    if max(grey.size) > SAMPLE_SIDE:
        scale = SAMPLE_SIDE / max(grey.size)
        grey = grey.resize((max(1, int(grey.width * scale)), max(1, int(grey.height * scale))))
    pixels = np.asarray(grey, dtype=np.float32)
    median = np.asarray(grey.filter(ImageFilter.MedianFilter(3)), dtype=np.float32)
    paper = median > np.percentile(median, 60)
    if not paper.any():
        return 0.0
    return float(np.median(np.abs(pixels - median)[paper]))


def grainy(img: Image.Image) -> bool:
    return noise_level(img) >= NOISY


def without_grain(img: Image.Image) -> Image.Image:
    return ImageOps.exif_transpose(img).convert("L").filter(ImageFilter.MedianFilter(MEDIAN))


# A page of writing that Tesseract took for another script: a blurred or low-resolution Chinese or Japanese letter, whose
# script osd names Latin, Fraktur, Arabic, Korean or Telugu, was read with English and German and gave only signs. Before
# the picture model is asked, such a page is read with each installed reading file of the Han script (with English), and
# the most confident reading that counts as text and is plainly in that script is taken. Only a page whose first reading
# found many signs is looked at so (a page of writing, not a photo of a scene or of grain).
MIN_SIGNS = 100     # signs of the first reading (without spaces)
MIN_HAN = 20        # Han or kana characters a reading in the Han script needs


HAN_LANGUAGES = SCRIPT_LANGUAGES["Han"]


def han_letters(text: str) -> int:
    return len(SCRIPT_LETTERS["Han"].findall(text or ""))


def many_signs(text: str) -> bool:
    return len("".join((text or "").split())) >= MIN_SIGNS
