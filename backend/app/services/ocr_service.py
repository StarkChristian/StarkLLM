"""Local OCR for photos and scanned pages.

Everything runs on this computer with Tesseract. Photos of letters and scanned pages are read as text in English and
German, and in the other languages the user chose in Settings (ocr_languages.py); the vision model is only asked when
a picture has no readable text (a photo of a scene, a diagram).

A page in another script (Arabic, Persian, Chinese, Japanese) is read with the installed languages of that script, also
when they are not chosen: Tesseract names the script of the page (osd) before it is read. A Persian water bill on a PC
with the default English and German went to the vision model, which described it in English instead of copying it, and
its amount never reached the index (2.8.0, Windows). A Latin page whose words are plainly French, Spanish, Italian or
Turkish is read once more with that language when its reading file is installed, so that its accents and letters
(é, ñ, ı, ş) come out right.
"""
import logging
import os
import re
import tempfile
import threading
import time
from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Optional

from PIL import Image, ImageOps, ImageSequence

from app.services import garbled_ocr, ocr_contrast, ocr_languages, ocr_marks, ocr_numbers, ocr_second_look, picture_text, vault

logger = logging.getLogger(__name__)

PICTURE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}

# A page counts as read when it has this much text at this mean word confidence (0-100).
MIN_TEXT_CHARS = 50
MIN_CONFIDENCE = 45.0
# Tesseract reads best at about 300 DPI: an A4 page is then about 2500 x 3500 pixels.
PDF_DPI = 300
MIN_LONG_SIDE = 2000
MAX_LONG_SIDE = 4200
# limits for files that come from strangers: a page of a PDF is drawn at most this large (pixels on the long side), and a
# picture file has at most this many pages and pixels per page (A3 at 600 dpi has 70 million)
MAX_RENDER = 6000
# the contents decide what a picture is, not its name: only these (others start further programs or old decoders)
READ_FORMATS = ("PNG", "JPEG", "WEBP", "TIFF", "BMP", "GIF")
MAX_FRAMES = 500
MAX_PIXELS = 178_956_970     # as Pillow's own limit
FULL_PIXELS = 120_000_000     # a larger picture is read at half its size
VISION_LONG_SIDE = 1600
# Tilt of a hand-held photo that is straightened before reading (degrees).
MAX_SKEW = 10
MIN_SKEW = 0.3
# Tesseract's orientation guess is only used when it is at least this sure.
MIN_ORIENTATION_CONFIDENCE = 2.0

# The script of a page counts when Tesseract is at least this sure of it (garbled_ocr.py decides what follows from it),
MIN_SCRIPT_CONFIDENCE = 1.0
# or when it names the same one for at least so many parts of the page.
SCRIPT_PARTS = 2

# Asked of the vision model for a page OCR could not read. A description in English was taken for the letter's text
# (dates and deadlines that are not in it), so the words themselves are asked for.
# A description ("The image provided is of a document ... the text is in Arabic ... not clearly legible") came back for a
# Persian bill all the same (Windows, 2.8.0), so the prompt says what not to write, and picture_text.described_not_copied
# keeps such an answer out of the index.
TRANSCRIBE_PROMPT = (
    "You are a text recognition program. Copy the text on this page word for word, line by line, in the language and "
    "the script it is written in (Persian in Persian letters, Arabic in Arabic letters, Chinese and Japanese in their "
    "characters). Do not translate it, do not summarize it, do not describe the page, do not explain and do not add "
    "anything: never write sentences about the picture such as \"The image shows\" or \"The text is in Arabic\". "
    "Copy every name, date, amount and number exactly as it stands there, with the same digits (Persian, Arabic or "
    "Latin) and the same separators. In a form, write the filled-in value behind its label, also when it is "
    "handwritten. Where you cannot read a word or a number, write [unreadable] in its place instead of guessing, and "
    "copy everything around it that you can read. Answer with the text of the page only."
)
# the same for a picture that may be no page at all
PICTURE_PROMPT = TRANSCRIBE_PROMPT + (
    " Only if there is no writing in the picture at all, say in one or two sentences what it shows."
)
_UNREADABLE_RUN = re.compile(r"(?:\[unreadable\][\s.,;:]*){3,}", re.IGNORECASE)


@dataclass
class OcrResult:
    text: str
    confidence: float  # mean word confidence, 0-100
    rotated: int = 0  # degrees the picture was turned before reading
    script: Optional[str] = None  # what Tesseract takes the script for ("Arabic"), when it is sure enough
    box: Optional[tuple] = None  # where the words stand (left, top, right, bottom)
    languages: Optional[List[str]] = None  # the languages it was read with (None: the chosen ones)
    lines: ocr_numbers.Lines = field(default_factory=list)  # the words with their places
    unsure: List[str] = field(default_factory=list)  # the numbers that were hard to read (ocr_numbers.py)

    @property
    def readable(self) -> bool:
        return len(self.text.strip()) >= MIN_TEXT_CHARS and self.confidence >= MIN_CONFIDENCE


class PagesLeftOut(ValueError):
    """The pages read so far are not all pages of the file; the message becomes part of its text."""


@dataclass
class PageText:
    text: str
    method: str  # "ocr" or "vision"
    page: int = 0  # 0-based page within the file
    confidence: Optional[float] = None
    script: Optional[str] = None  # the script of the picture when no language that is read here is written in it
    unsure: Optional[List[str]] = None  # the numbers Tesseract read unsurely (ocr_numbers.py)


_limit = threading.local()  # the end of the time a grainy photo's first reading may take (ocr_second_look.py)


def _timed(call, *args, **kwargs):
    """A Tesseract call that ends in ocr_second_look.TooSlow when the time of a limited reading is used up."""
    deadline = getattr(_limit, "deadline", None)
    if deadline is None:
        return call(*args, **kwargs)
    left = deadline - time.monotonic()
    if left <= 0:
        raise ocr_second_look.TooSlow()
    try:
        return call(*args, timeout=left, **kwargs)
    except RuntimeError as e:
        if "timeout" in str(e).lower():
            raise ocr_second_look.TooSlow() from e
        raise


def _tesseract():
    import pytesseract

    # The engine without Docker brings its own Tesseract; the desktop app passes its path.
    cmd = os.getenv("STARKLLM_TESSERACT")
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd
    return pytesseract


def tesseract_lang(languages: List[str]) -> str:
    """The -l argument for Tesseract, with English last. Tesseract's first language is its main one, and the English
    model has no umlauts or accents: with "eng+deu" a German letter's "über" came out as "Uber" (found by the OCR
    self-test of the engine package, 2026-11-16, and reproduced with the Docker engine). With English last, German and
    English samples both read exactly. The order the user chose is kept otherwise."""
    langs = list(languages or [])
    if len(langs) > 1 and "eng" in langs:
        langs = [l for l in langs if l != "eng"] + ["eng"]
    return "+".join(langs)


# words that are frequent in letters of one Latin language and rare in English and German letters; a page is read again
# in that language when they are plainly its words (latin_language)
LATIN_WORDS: Dict[str, frozenset] = {
    "fra": frozenset("le la les des du et est pour vous votre vos une dans sur avec nous qui que pas au aux ce cette "
                     "sont par".split()),
    "spa": frozenset("el los las del por para usted una con que su sus es al como este esta se le muy le "
                     "señor señora".split()),
    "ita": frozenset("il della delle dei degli per che con gli una sono alla nel nella questo questa le si non".split()),
    "tur": frozenset("ve bir bu için ile olarak olan veya size sayın tarafından ödeme tutarı tarihi tarihinde "
                     "adresi".split()),
    "deu": frozenset("der die das und ist nicht sie wir ihr ihre den dem des mit von zu auf bitte".split()),
    "eng": frozenset("the and of to is for you your with this that on are by be please".split()),
}
LATIN_MIN_WORDS = 4      # at least so many of the language's words,
LATIN_LEAD = 2.0         # and so many times more than of any other language


def latin_language(text: str) -> Optional[str]:
    """The Latin language whose frequent words a text plainly has (a code of LATIN_WORDS), else None."""
    words = re.findall(r"[^\W\d_]+", (text or "").lower())
    hits = {code: sum(w in vocab for w in words) for code, vocab in LATIN_WORDS.items()}
    ranked = sorted(hits.items(), key=lambda kv: kv[1], reverse=True)
    (best, count), runner_up = ranked[0], ranked[1][1]
    return best if count >= LATIN_MIN_WORDS and count >= LATIN_LEAD * runner_up else None


class OcrService:
    def __init__(self, languages: Optional[str] = None):
        self._fixed = [l for l in (languages or "").split("+") if l]  # a fixed list (tests); else the user's choice
        self._status = None
        self._lock = threading.Lock()

    @property
    def wanted(self) -> List[str]:
        return self._fixed or ocr_languages.configured()

    def reset(self) -> None:
        """Look again at the languages and the installed data (after the user changed them)."""
        with self._lock:
            self._status = None

    def _config(self, base: str = "") -> str:
        """Tesseract options; with downloaded language packs they name the folder that holds them and the bundled data."""
        cmd = getattr(getattr(_tesseract(), "pytesseract", None), "tesseract_cmd", None) or "tesseract"
        folder = ocr_languages.tessdata_arg(cmd)
        return f'{base} --tessdata-dir "{folder}"'.strip() if folder else base

    def status(self) -> dict:
        """Whether OCR works here and which languages it reads. Checked once."""
        with self._lock:
            if self._status is None:
                self._status = self._check()
            return dict(self._status)

    def _check(self) -> dict:
        try:
            tess = _tesseract()
            version = str(tess.get_tesseract_version())
            installed = set(tess.get_languages(config=self._config()))
        except Exception as e:  # not installed, not runnable
            logger.warning(f"OCR: Tesseract is not available ({e}); pictures are read by the vision model only")
            return {"available": False, "version": None, "languages": [], "missing": list(self.wanted)}
        # a language's partner of the same script is read along with it (Persian with Arabic, Chinese with Japanese)
        languages = ocr_languages.with_partners([l for l in self.wanted if l in installed], installed)
        missing = [l for l in self.wanted if l not in installed]
        if missing:
            logger.warning(f"OCR: language data missing for {', '.join(missing)}; reading with {languages or ['eng']}")
        return {"available": True, "version": version, "languages": languages or ["eng"], "missing": missing,
                "installed": sorted(installed - {"osd"}), "orientation": "osd" in installed}

    @property
    def available(self) -> bool:
        return self.status()["available"]

    def prepare(self, img: Image.Image, gentle: bool = False) -> Image.Image:
        """Upright, grey, sized for Tesseract and with stretched contrast (`gentle`: ocr_contrast.py)."""
        return ocr_contrast.stretch(self._grey(img), gentle)

    @staticmethod
    def _grey(img: Image.Image) -> Image.Image:
        """Upright, grey and sized for Tesseract."""
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGBA")
            background = Image.new("RGBA", img.size, (255, 255, 255, 255))
            img = Image.alpha_composite(background, img)
        img = img.convert("L")
        long_side = max(img.size)
        if long_side > MAX_LONG_SIDE:
            scale = MAX_LONG_SIDE / long_side
        elif long_side < MIN_LONG_SIDE:
            scale = min(3.0, MIN_LONG_SIDE / long_side)
        else:
            scale = 1.0
        if scale != 1.0:
            img = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.LANCZOS)
        return img

    def _osd(self, img: Image.Image) -> dict:
        """Tesseract's guess of orientation and script, {} when there is too little text to tell."""
        if not self.status().get("orientation"):
            return {}
        try:
            tess = _tesseract()
            return _timed(tess.image_to_osd, img, config=self._config("--psm 0 -c min_characters_to_try=10"),
                          output_type=tess.Output.DICT)
        except ocr_second_look.TooSlow:
            raise
        except Exception:
            return {}

    @staticmethod
    def _turn(osd: dict) -> int:
        """Degrees to turn the picture clockwise so its text is upright (0 when unsure)."""
        if float(osd.get("orientation_conf", 0)) < MIN_ORIENTATION_CONFIDENCE:
            return 0
        return int(osd.get("rotate", 0)) % 360

    @staticmethod
    def _script(osd: dict) -> Optional[str]:
        return osd.get("script") if float(osd.get("script_conf", 0) or 0) >= MIN_SCRIPT_CONFIDENCE else None

    def script_languages(self, script: Optional[str]) -> List[str]:
        """The languages to read a page in this script with: the installed ones that are written in it (the user's chosen
        order first, then the catalog's), and English for Latin words among them; [] when nothing installed is written
        in it, or when these are the languages read with anyway. Also when the user chose one of them: German or Turkish
        beside Persian spoils the Persian page (24 pictures of letters, 20 Dec 2026: 11 of 21 facts right instead of
        16). Arabic stays before Persian whichever is chosen: the other way round both were read worse."""
        status = self.status()
        installed = set(status.get("installed") or [])
        own = [c for c in picture_text.SCRIPT_LANGUAGES.get(script or "", ()) if c in installed]
        if not own:
            return []
        pair = ("ara", "fas")
        chosen = [c for c in self.wanted if c not in pair]
        own.sort(key=lambda c: chosen.index(c) if c in chosen else len(chosen))
        own += ["eng"] if "eng" in installed else []
        return [] if tesseract_lang(own) == tesseract_lang(status.get("languages")) else own

    def _latin_again(self, text: str) -> List[str]:
        """The languages to read a Latin page with once more: its own language first, when its words are plainly of an
        installed language that is not chosen, and the chosen ones; [] otherwise."""
        status = self.status()
        code = latin_language(text)
        if not code or code in (status.get("languages") or []) or code not in set(status.get("installed") or []):
            return []
        return [code] + [c for c in status.get("languages") or [] if c != code][:ocr_languages.MAX_LANGUAGES - 1]

    def _read(self, img: Image.Image, languages: Optional[List[str]] = None, options: str = "") -> OcrResult:
        tess = _tesseract()
        data = _timed(tess.image_to_data, img, lang=tesseract_lang(languages or self.status()["languages"]),
                                  config=self._config(f"--psm 3 {options}".strip()), output_type=tess.Output.DICT)
        lines = ocr_numbers.lines_of(data)
        sure = [w for _, words in lines for w in words if w.conf >= 0]
        confidence = sum(w.conf for w in sure) / len(sure) if sure else 0.0
        boxes = [(w.left, w.top, w.right, w.bottom) for w in sure if w.left is not None]
        box = tuple(pick(b[n] for b in boxes) for n, pick in enumerate((min, min, max, max))) if boxes else None
        return OcrResult(text=ocr_numbers.text_of(lines), confidence=round(confidence, 1), box=box,
                         languages=list(languages) if languages else None, lines=lines)

    def _read_with(self, img: Image.Image, languages: Optional[List[str]], options: str) -> OcrResult:
        if options:
            return self._read(img, languages, options)
        return self._read(img, languages) if languages else self._read(img)

    def read_image(self, img: Image.Image, gentle: bool = False) -> OcrResult:
        """Read one picture. Raises if Tesseract is not available."""
        if not self.available:
            raise RuntimeError("OCR is not available: Tesseract is not installed")
        return self._read_prepared(self.prepare(img, gentle))

    def _upright(self, prepared: Image.Image, flip: bool = False) -> tuple:
        """The prepared picture turned upright and straightened, osd's guess and the degrees it was turned."""
        osd = self._osd(prepared)
        turn = (self._turn(osd) + (180 if flip else 0)) % 360
        if turn:
            prepared = prepared.rotate(-turn, expand=True)  # PIL turns counter-clockwise
        tilt = self.skew_angle(prepared)
        if tilt:
            prepared = prepared.rotate(tilt, expand=True, fillcolor=255, resample=Image.BICUBIC)
        return prepared, osd, turn

    def _read_prepared(self, prepared: Image.Image, options: str = "", flip: bool = False) -> OcrResult:
        """Read a prepared picture: turned upright, straightened, in its own script; flip turns it upside down once more."""
        prepared, osd, turn = self._upright(prepared, flip)
        script = self._script(osd)
        own = self.script_languages(script)
        result = self._read_with(prepared, own, options)
        if script is None and result.box and result.confidence < garbled_ocr.MAX_CONFIDENCE:
            script = self._script_again(prepared, result.box, osd)
            own = self.script_languages(script)
            if own:  # osd was unsure at first: the page in its own script once more
                again = self._read_with(prepared, own, options)
                if again.text.strip():
                    result = again
        elif script is None or script in picture_text.LATIN:
            latin = self._latin_again(result.text) if result.readable else []
            if latin:
                again = self._read_with(prepared, latin, options)
                if again.readable and again.confidence >= result.confidence - 2:
                    result = again
        if result.lines:  # a logo on a heading's line can hide the heading (ocr_marks.py)
            languages = result.languages
            lines = ocr_marks.lines_beside_marks(prepared, result.lines, lambda band: self._read(band, languages).lines)
            if lines is not result.lines:
                result.lines, result.text = lines, ocr_numbers.text_of(lines)
        if result.readable and result.lines:
            result.unsure = ocr_numbers.check(result.lines)
        result.rotated = turn
        result.script = script
        return result

    def _script_again(self, img: Image.Image, box: tuple, first: dict) -> Optional[str]:
        """A second look at the script where the words stand: a page that fills only a part of the photo has too few or
        too small letters for osd. The part as a whole, and its upper and lower half."""
        margin = 40
        page = img.crop((max(0, box[0] - margin), max(0, box[1] - margin),
                         min(img.width, box[2] + margin), min(img.height, box[3] + margin)))
        if min(page.size) < 40:
            return None
        scale = min(2.0, MAX_LONG_SIDE / max(page.size))
        if scale > 1.0:
            page = page.resize((round(page.width * scale), round(page.height * scale)), Image.LANCZOS)
        half = page.height // 2
        looks = [first] + [self._osd(p) for p in (page, page.crop((0, 0, page.width, half)), page.crop((0, half, page.width, page.height)))]
        sure = self._script(looks[1])
        if sure:
            return sure
        names = [look["script"] for look in looks if look.get("script")]
        best = max(sorted(set(names)), key=names.count) if names else None
        return best if best and names.count(best) >= SCRIPT_PARTS else None

    @staticmethod
    def skew_angle(img: Image.Image) -> float:
        """Small tilt of a hand-held photo, in degrees counter-clockwise to straighten it (0 when straight).

        Text lines give sharp steps in the row sums of dark pixels when they run level; the angle with the sharpest
        steps wins.
        """
        import numpy as np

        small = img.convert("L").copy()
        small.thumbnail((1000, 1000))
        ink = np.asarray(small) < 128
        if ink.mean() < 0.002:  # (nearly) blank
            return 0.0
        ink_img = Image.fromarray((ink * 255).astype("uint8"))

        def sharpness(angle):
            rows = np.asarray(ink_img.rotate(angle, resample=Image.NEAREST, expand=True)).sum(axis=1, dtype=np.float64)
            return float(np.sum(np.diff(rows) ** 2))

        coarse = max((a / 2 for a in range(-MAX_SKEW * 2, MAX_SKEW * 2 + 1)), key=sharpness)
        best = max((coarse + a / 10 for a in range(-5, 6)), key=sharpness)
        return round(best, 1) if abs(best) >= MIN_SKEW else 0.0

    def frames(self, path: str) -> Iterator[Image.Image]:
        """Every page of a picture file (a TIFF from a fax or scanner can have several), one after the other: only the
        page that is being read is in memory."""
        with Image.open(path, formats=READ_FORMATS) as img:
            for number, frame in enumerate(ImageSequence.Iterator(img)):
                if number >= MAX_FRAMES:
                    raise PagesLeftOut(f"[Only the first {MAX_FRAMES} pages of this picture were read.]")
                if frame.width * frame.height > MAX_PIXELS:
                    if number:
                        raise PagesLeftOut(f"[Only the first {number} pages of this picture were read, the next one is too large.]")
                    raise ValueError("The picture is too large.")
                if frame.width * frame.height > FULL_PIXELS:
                    yield (frame if frame.mode in ("L", "RGB") else frame.convert("L" if frame.mode == "1" else "RGB")).reduce(2)
                else:
                    yield frame.copy()

    # ---------------------------------------------------------------- used by the indexers

    def text_of_picture(self, path: str) -> List[PageText]:
        """Text of every page of a photo or scanned picture: OCR, or the vision model when OCR finds nothing."""
        pages = []
        number = 0
        try:
            for number, frame in enumerate(self.frames(path)):
                page = self._text_of_frame(frame, number, f"{os.path.basename(path)} page {number + 1}")
                if page:
                    pages.append(page)
        except PagesLeftOut as e:     # what was read stays, and the document says that something is missing
            pages.append(PageText(text=str(e), method="ocr", page=number + 1))
        return pages or self._nothing_read() or []

    def text_of_scanned_pdf_page(self, page, page_num: int) -> Optional[PageText]:
        """Text of a PDF page that has no text layer (a scan)."""
        if page.blank():
            return None     # nothing is drawn on it: not worth a picture (a small file can have very many such pages)
        if not page.may_scan():
            return page.scan_note()
        return self._text_of_frame(page.image(PDF_DPI, MAX_RENDER), page_num, f"page {page_num + 1}") or self._nothing_read()

    @staticmethod
    def _nothing_read() -> None:
        from app.services.vision_service import vision_service
        vision_service.nothing_read()

    def _judge(self, result: OcrResult):
        """Script, the languages read with, a script without a reading file, and whether the text is signs, not words."""
        script = result.script
        reading = result.languages or self.status()["languages"]  # what the page was read with
        missing = garbled_ocr.foreign_script(result.text, result.confidence, script, reading)
        garbled = result.readable and bool(missing or garbled_ocr.hardly_a_word(result.text, result.confidence))
        return script, reading, missing, garbled

    def _text_of_frame(self, img: Image.Image, number: int, label: str) -> Optional[PageText]:
        script = missing = reading = None
        garbled = False
        if self.available:
            try:
                grain = ocr_second_look.grainy(img)
                result = self._first_reading(img, label, grain)
                script, reading, missing, garbled = self._judge(result)
                if not (result.readable and not garbled) and ocr_contrast.cut_on_paper(self._grey(img)):
                    # little print on a light lid: the usual cut turned the paper black (ocr_contrast.py)
                    again = self.read_image(img, gentle=True)
                    judged = self._judge(again)
                    if again.readable and not judged[3]:
                        result, (script, reading, missing, garbled) = again, judged
                if not (result.readable and not garbled):
                    again = self._second_look(img, label, result, grain)  # in the Han script, or without the grain
                    if again:
                        result, missing, garbled = again, None, False
                if result.readable and not garbled:
                    logger.info(f"OCR: read {len(result.text)} characters from {label} "
                                f"(confidence {result.confidence:.0f}, turned {result.rotated} degrees)")
                    return PageText(text=result.text, method="ocr", page=number, confidence=result.confidence, unsure=result.unsure)
                logger.info(f"OCR: {'signs instead of text' if garbled else 'no readable text'} on {label} (confidence "
                            f"{result.confidence:.0f}, script {script}); asking the vision model")
            except Exception as e:
                logger.warning(f"OCR: reading {label} failed ({e}); asking the vision model")
        # a script Tesseract is sure of means writing: the page's words are wanted, never a description
        try:
            description = self._describe(img, TRANSCRIBE_PROMPT if script or garbled else PICTURE_PROMPT)
        except Exception as e:
            if isinstance(e, garbled_ocr.WeakPictureModel) and not missing:
                raise
            if missing or garbled:  # without a vision model the reading file is the only way to this letter
                logger.warning(f"OCR: the vision model could not read {label} either ({e})")
                raise garbled_ocr.UnreadPicture(picture_text.SCRIPT_LANGUAGES.get(missing, ())) from e
            raise
        text = _UNREADABLE_RUN.sub("[unreadable] ", description or "").strip()
        # a description instead of the page's words is not its text: nothing of it goes into the index
        described = picture_text.described_not_copied(text, script, transcribe=bool(script or garbled))
        if described:
            logger.warning(f"OCR: the vision model described {label} instead of copying its text; the page counts as "
                           f"unread (script {script})")
            text = ""
        if text:
            return PageText(text=text, method="vision", page=number, script=missing)
        if described and not missing and self.available:  # too little text for foreign_script: osd's script says it
            # the languages the page was read with (script_languages may have chosen them), and those installed: a
            # download is offered only when no reading file of the script is here
            status = self.status()
            missing = picture_text.uncovered_script(
                script, set(reading or status["languages"]) | set(status.get("installed") or []))
        if missing or garbled or described:
            raise garbled_ocr.UnreadPicture(picture_text.SCRIPT_LANGUAGES.get(missing, ()))
        return None

    def _first_reading(self, img: Image.Image, label: str, grain: bool) -> OcrResult:
        """read_image; a grainy photo's within ocr_second_look.FIRST_READING_SECONDS, else it counts as not read."""
        if not grain:
            return self.read_image(img)
        _limit.deadline = time.monotonic() + ocr_second_look.FIRST_READING_SECONDS
        try:
            return self.read_image(img)
        except ocr_second_look.TooSlow:
            logger.info(f"OCR: the grainy picture {label} took too long to read; reading it without the grain")
            return OcrResult(text="", confidence=0.0)
        finally:
            _limit.deadline = None

    def _second_look(self, img: Image.Image, label: str, first: OcrResult, grain: bool) -> Optional[OcrResult]:
        """A page that could not be read, once more (ocr_second_look.py): in the Han script when the first reading found
        many signs, in the chosen languages when osd's script chose others, without the grain when it is grainy; None
        when that does not read it either."""
        if ocr_second_look.many_signs(first.text):
            again = self._han_script(img, label, first.languages or self.status()["languages"])
            if again:
                return again
        if first.languages and ocr_second_look.many_signs(first.text):
            again = self._in_chosen_languages(img, label)
            if again:
                return again
        if not grain:
            return None
        prepared = self.prepare(ocr_second_look.without_grain(img))
        for options in ocr_second_look.OPTIONS:
            for flip in (False, True):
                result = self._read_prepared(prepared, options, flip)
                if result.readable and not self._judge(result)[3]:
                    logger.info(f"OCR: read {label} at the second look ({options or 'median'}, flip {flip}, "
                                f"confidence {result.confidence:.0f})")
                    return result
        return None

    def _in_chosen_languages(self, img: Image.Image, label: str) -> Optional[OcrResult]:
        """A page read in the script osd named, once more in the chosen languages (and then in its own Latin language,
        as any Latin page): osd takes a blurred Latin page for Arabic now and then (ocr_second_look.py). None when that
        does not count as text either."""
        prepared, _, turn = self._upright(self.prepare(img))
        result = self._read(prepared)
        latin = self._latin_again(result.text) if result.readable else []
        if latin:
            again = self._read(prepared, latin)
            if again.readable and again.confidence >= result.confidence - 2:
                result = again
        if not result.readable or self._judge(result)[3]:
            return None
        result.rotated = turn
        result.unsure = ocr_numbers.check(result.lines) if result.lines else []
        logger.info(f"OCR: read {label} in the chosen languages (confidence {result.confidence:.0f})")
        return result

    def _han_script(self, img: Image.Image, label: str, tried: List[str]) -> Optional[OcrResult]:
        """The most confident reading with an installed reading file of the Han script that counts as text and is plainly
        in that script; None when there is none."""
        installed = set(self.status().get("installed") or [])
        codes = [c for c in ocr_second_look.HAN_LANGUAGES if c in installed and c not in tried]
        if not codes:
            return None
        page, _, turn = self._upright(self.prepare(img))
        best = None
        for code in codes:
            result = self._read(page, [code] + (["eng"] if "eng" in installed else []))
            result.script = "Han"
            if (result.readable and ocr_second_look.han_letters(result.text) >= ocr_second_look.MIN_HAN
                    and not self._judge(result)[3] and (best is None or result.confidence > best.confidence)):
                best = result
        if best:
            best.rotated = turn
            best.unsure = ocr_numbers.check(best.lines) if best.lines else []
            logger.info(f"OCR: read {label} in the Han script at the second look ({best.languages[0]}, confidence "
                        f"{best.confidence:.0f})")
        return best

    def _describe(self, img: Image.Image, prompt: str) -> str:
        from app.services.vision_service import vision_service

        img = ImageOps.exif_transpose(img).convert("RGB")
        if max(img.size) > VISION_LONG_SIDE:
            img.thumbnail((VISION_LONG_SIDE, VISION_LONG_SIDE), Image.LANCZOS)
        # StarkLLM's own scratch folder (emptied at each start), not the folder all programs share
        fd, temp_path = tempfile.mkstemp(suffix=".png", dir=vault.temp_dir())
        os.close(fd)
        try:
            img.save(temp_path, format="PNG")
            return vision_service.generate_image_description(temp_path, prompt=prompt)
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)


SELF_TEST_LINES = ["Bescheid über Einkommensteuer 2025", "Nachzahlung: 1.234,56 EUR bis zum 15.12.2026", "Größe, Straße, Fälligkeit"]
SELF_TEST_FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "C:\\Windows\\Fonts\\arial.ttf",
    "C:\\Windows\\Fonts\\segoeui.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
]


def self_test() -> dict:
    """Render a German sample, read it back and say whether every line came out exactly (for CI and diagnostics)."""
    import time
    from PIL import ImageDraw, ImageFont

    status = ocr_service.status()
    if not status["available"]:
        return {"ok": False, "status": status, "missing_lines": SELF_TEST_LINES}
    font_path = next((p for p in SELF_TEST_FONTS if os.path.exists(p)), None)
    font = ImageFont.truetype(font_path, 40) if font_path else ImageFont.load_default(size=40)
    img = Image.new("L", (1600, 400), 255)
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(SELF_TEST_LINES):
        draw.text((60, 60 + i * 100), line, fill=0, font=font)
    started = time.monotonic()
    result = ocr_service.read_image(img)
    missing = [line for line in SELF_TEST_LINES if line not in result.text]
    return {"ok": not missing, "status": status, "missing_lines": missing, "text": result.text,
            "confidence": result.confidence, "seconds": round(time.monotonic() - started, 2)}


ocr_service = OcrService()


if __name__ == "__main__":  # python -m app.services.ocr_service
    import json
    import sys

    report = self_test()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(0 if report["ok"] else 1)
