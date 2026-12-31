"""A grainy photo that Tesseract could not read is read once more without the grain before the picture model is asked
(ocr_second_look.py). Measured on the invented pictures of eval/poor-scans: very grainy photos and upside-down photos
in poor light read no word before (every one went to the picture model)."""
import numpy as np
from PIL import Image

from app.services import ocr_second_look as S
from app.services import ocr_service as O

from test_ocr_documents import letter_image

GOOD = ("Stadtwerke Beispiel\nRechnung Nr. 4711 vom 03.02.2026\nBitte zahlen Sie 84,20 EUR bis zum 15.03.2026.\n"
        "Mit freundlichen Grüßen")
SIGNS = "~ ., -"


def _grainy(img: Image.Image, sigma=75.0, speckle=0.02, seed=7) -> Image.Image:
    rng = np.random.default_rng(seed)
    a = np.asarray(img.convert("L"), dtype=np.float32) + rng.normal(0, sigma, (img.height, img.width))
    m = rng.random(a.shape)
    a[m < speckle / 2], a[m > 1 - speckle / 2] = 0, 255
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGB")


def test_grain_is_measured_on_the_paper():
    clean = letter_image()
    assert S.noise_level(clean) < S.NOISY and not S.grainy(clean)
    assert S.grainy(_grainy(clean))
    photo = letter_image(background=240)  # the paper of a photo is never pure white (white would cut half the grain off)
    assert not S.grainy(photo)
    assert S.grainy(_grainy(photo, sigma=22, speckle=0))  # a photo in poor light
    assert S.noise_level(Image.new("RGB", (600, 800), (40, 90, 160))) == 0.0  # one colour: no paper, no grain


def _service(monkeypatch, answers):
    """An OCR service whose readings are given in order (the last one again); returns it and the readings asked."""
    svc = O.OcrService()
    monkeypatch.setattr(svc, "status", lambda: {"available": True, "languages": ["deu", "eng"], "orientation": True})
    asked = []

    def read_prepared(prepared, options="", flip=False):
        asked.append((options, flip))
        text, confidence = answers[min(len(asked), len(answers)) - 1]
        return O.OcrResult(text=text, confidence=confidence)
    monkeypatch.setattr(svc, "_read_prepared", read_prepared)
    return svc, asked


def _vision(monkeypatch, answer="A street at night"):
    called = []
    monkeypatch.setattr("app.services.vision_service.vision_service.generate_image_description",
                        lambda path, prompt=None: (called.append(path), answer)[1])
    return called


def _picture(tmp_path, img, name="photo.png"):
    path = tmp_path / name
    img.save(path)
    return str(path)


def test_a_grainy_photo_is_read_again_without_the_grain(tmp_path, monkeypatch):
    svc, asked = _service(monkeypatch, [(SIGNS, 10.0)] * 4 + [(GOOD, 88.0)])
    called = _vision(monkeypatch)
    pages = svc.text_of_picture(_picture(tmp_path, _grainy(letter_image())))
    assert [(p.method, p.text) for p in pages] == [("ocr", GOOD)] and not called
    local = S.OPTIONS[1]
    # first the photo as it is, then without the grain: Tesseract's own threshold and the local one, each also upside down
    assert asked == [("", False), ("", False), ("", True), (local, False), (local, True)]


def test_the_first_reading_that_counts_is_taken(tmp_path, monkeypatch):
    svc, asked = _service(monkeypatch, [(SIGNS, 10.0), (GOOD, 91.0)])
    called = _vision(monkeypatch)
    assert [p.method for p in svc.text_of_picture(_picture(tmp_path, _grainy(letter_image())))] == ["ocr"]
    assert asked == [("", False), ("", False)] and not called


def test_a_grainy_photo_without_words_still_goes_to_the_picture_model(tmp_path, monkeypatch):
    svc, asked = _service(monkeypatch, [(SIGNS, 10.0)])
    called = _vision(monkeypatch)
    pages = svc.text_of_picture(_picture(tmp_path, _grainy(letter_image())))
    assert [(p.method, p.text) for p in pages] == [("vision", "A street at night")] and len(called) == 1
    assert len(asked) == 5


def test_a_clean_picture_that_cannot_be_read_is_not_looked_at_again(tmp_path, monkeypatch):
    svc, asked = _service(monkeypatch, [(SIGNS, 10.0)])
    called = _vision(monkeypatch)
    assert [p.method for p in svc.text_of_picture(_picture(tmp_path, letter_image()))] == ["vision"]
    assert asked == [("", False)] and len(called) == 1


def test_a_page_that_reads_at_once_is_read_once(tmp_path, monkeypatch):
    svc, asked = _service(monkeypatch, [(GOOD, 70.0)])
    called = _vision(monkeypatch)
    assert [p.method for p in svc.text_of_picture(_picture(tmp_path, _grainy(letter_image())))] == ["ocr"]
    assert asked == [("", False)] and not called


def test_the_options_reach_tesseract(monkeypatch):
    seen = []

    class FakeTess:
        class Output:
            DICT = "dict"

        @staticmethod
        def image_to_osd(img, config, output_type):
            raise RuntimeError("Too few characters")

        @staticmethod
        def image_to_data(img, lang, config, output_type):
            seen.append(config)
            return {k: [] for k in ("text", "conf", "left", "top", "width", "height", "block_num", "par_num", "line_num")}
    monkeypatch.setattr(O, "_tesseract", lambda: FakeTess)
    svc = O.OcrService()
    monkeypatch.setattr(svc, "status", lambda: {"available": True, "languages": ["eng"], "orientation": True})
    page = Image.new("L", (400, 300), 255)
    svc._read_prepared(page)
    svc._read_prepared(page, S.OPTIONS[1], flip=True)
    assert seen[0].startswith("--psm 3") and "thresholding_method" not in seen[0]
    assert "--psm 3 -c thresholding_method=2" in seen[1]



# ---------------------------------------------------------------- the first reading of a grainy photo, within a time

def _slow_first(monkeypatch, answers):
    """As _service, but the first reading takes too long (ocr_second_look.TooSlow); records whether it had a limit."""
    svc, asked = _service(monkeypatch, answers)
    read, limits = svc._read_prepared, []

    def read_prepared(prepared, options="", flip=False):
        limits.append(getattr(O._limit, "deadline", None) is not None)
        if len(limits) == 1:
            raise S.TooSlow()
        return read(prepared, options, flip)
    monkeypatch.setattr(svc, "_read_prepared", read_prepared)
    return svc, asked, limits


def test_a_grainy_photo_that_keeps_tesseract_busy_is_read_without_the_grain(tmp_path, monkeypatch):
    svc, asked, limits = _slow_first(monkeypatch, [(GOOD, 88.0)])
    called = _vision(monkeypatch)
    pages = svc.text_of_picture(_picture(tmp_path, _grainy(letter_image())))
    assert [(p.method, p.text) for p in pages] == [("ocr", GOOD)] and not called
    assert limits == [True, False]  # only the first reading has a limit; the second look has none
    assert O._limit.deadline is None


def test_a_clean_picture_has_no_time_limit(tmp_path, monkeypatch):
    svc, asked = _service(monkeypatch, [(GOOD, 88.0)])
    limits = []
    read = svc._read_prepared
    monkeypatch.setattr(svc, "_read_prepared", lambda *a, **k: (limits.append(getattr(O._limit, "deadline", None)), read(*a, **k))[1])
    assert [p.method for p in svc.text_of_picture(_picture(tmp_path, letter_image()))] == ["ocr"]
    assert limits == [None]


def test_tesseract_gets_the_time_that_is_left(monkeypatch):
    seen = []

    def call(img, timeout=None):
        seen.append(timeout)
        raise RuntimeError("Tesseract process timeout")
    assert O._timed(lambda img: "free", None) == "free"  # no limited reading: no timeout reaches Tesseract
    monkeypatch.setattr(O._limit, "deadline", O.time.monotonic() + 10, raising=False)
    try:
        O._timed(call, None)
        raise AssertionError("TooSlow expected")
    except S.TooSlow:
        pass
    assert 0 < seen[0] <= 10
    monkeypatch.setattr(O._limit, "deadline", O.time.monotonic() - 1)
    try:
        O._timed(call, None)
        raise AssertionError("TooSlow expected")
    except S.TooSlow:
        pass
    assert len(seen) == 1  # no time left: Tesseract is not started

# ---------------------------------------------------------------- a page in the Han script that osd took for another one

SIGNS_PAGE = "D zunnunsanın nun. mr Sen 64 Wann nr: BAM 31202 INTERNE GM: 2027-01 " * 3     # what eng+deu made of it
CHINESE = ("北京市朝阳区教育服务中心\n缴费通知书\n尊敬的家长：您好！本学期学费共计人民币肆仟捌佰元整（4,800.00元），"
           "请于2027年01月12日前缴纳。\n联系电话：010-5555-0168")
JAPANESE = "東京ガス株式会社\nご請求金額のお知らせ\nお支払い期限：2027/01/29\nご不明な点は、お客様センターまでお問い合わせください。"


def _han_service(monkeypatch, readings, installed=("deu", "eng", "chi_sim", "chi_tra", "jpn"), first=SIGNS_PAGE):
    """First reading: signs; then the reading of each language as given (code -> (text, confidence))."""
    svc = O.OcrService()
    monkeypatch.setattr(svc, "status", lambda: {"available": True, "languages": ["deu", "eng"], "orientation": False,
                                                "installed": list(installed)})
    monkeypatch.setattr(svc, "_read_prepared", lambda prepared, options="", flip=False: O.OcrResult(text=first, confidence=34.7))
    asked = []

    def read(img, languages=None, options=""):
        asked.append(tuple(languages or ()))
        text, confidence = readings.get(languages[0], ("", 0.0)) if languages else ("", 0.0)
        return O.OcrResult(text=text, confidence=confidence, languages=list(languages or []))
    monkeypatch.setattr(svc, "_read", read)
    return svc, asked


def test_a_page_osd_took_for_latin_is_read_in_the_han_script(tmp_path, monkeypatch):
    svc, asked = _han_service(monkeypatch, {"chi_sim": (CHINESE, 86.6), "jpn": (CHINESE[:60], 53.8), "chi_tra": (SIGNS_PAGE, 31.0)})
    called = _vision(monkeypatch)
    pages = svc.text_of_picture(_picture(tmp_path, letter_image()))
    assert [(p.method, p.text) for p in pages] == [("ocr", CHINESE)] and not called
    assert asked == [("chi_sim", "eng"), ("chi_tra", "eng"), ("jpn", "eng")]       # each installed file once, the best kept


def test_a_japanese_page_keeps_its_kana(tmp_path, monkeypatch):
    svc, _ = _han_service(monkeypatch, {"chi_sim": ("東京株式会社 " * 6 + "ご請求", 51.9), "jpn": (JAPANESE, 85.3)})
    _vision(monkeypatch)
    assert [p.text for p in svc.text_of_picture(_picture(tmp_path, letter_image()))] == [JAPANESE]


def test_signs_of_a_latin_page_stay_signs(tmp_path, monkeypatch):
    # what the Han files make of a blurred Latin page: one Han character, or none
    svc, _ = _han_service(monkeypatch, {"chi_sim": ("Sehr geehrte Frau Beispiel, bitte zahlen Sie 84,20 EUR 中", 69.5),
                                        "jpn": ("Sehr geehrte Frau Beispiel, bitte zahlen Sie 84,20 EUR", 70.0)})
    called = _vision(monkeypatch)
    assert [p.method for p in svc.text_of_picture(_picture(tmp_path, letter_image()))] == ["vision"] and len(called) == 1


def test_no_han_reading_file_no_second_reading(tmp_path, monkeypatch):
    svc, asked = _han_service(monkeypatch, {"chi_sim": (CHINESE, 86.6)}, installed=("deu", "eng"))
    _vision(monkeypatch)
    assert [p.method for p in svc.text_of_picture(_picture(tmp_path, letter_image()))] == ["vision"] and asked == []


def test_a_photo_with_a_few_signs_is_not_read_in_the_han_script(tmp_path, monkeypatch):
    svc, asked = _han_service(monkeypatch, {"chi_sim": (CHINESE, 86.6)}, first="~ ., - | 88")
    _vision(monkeypatch)
    assert [p.method for p in svc.text_of_picture(_picture(tmp_path, letter_image()))] == ["vision"] and asked == []


def test_a_file_the_first_reading_used_is_not_tried_again(tmp_path, monkeypatch):
    svc, asked = _han_service(monkeypatch, {"chi_sim": (CHINESE, 86.6)})
    monkeypatch.setattr(svc, "_read_prepared", lambda prepared, options="", flip=False: O.OcrResult(
        text=SIGNS_PAGE, confidence=40.0, languages=["jpn", "eng"]))
    _vision(monkeypatch)
    assert [p.text for p in svc.text_of_picture(_picture(tmp_path, letter_image()))] == [CHINESE]
    assert ("jpn", "eng") not in asked


# ---------------------------------------------------------------- a Latin page that osd took for another script

TURKISH = ("Örnekkent Vergi Dairesi Müdürlüğü\nSayın Ayşe Yılmaz, 2026 yılı için ödeme tutarı 1.240,00 TL olarak "
           "belirlenmiştir. Bu tutarı 19.02.2027 tarihine kadar ödeme yapınız.")


def _osd_arabic(monkeypatch, readings):
    """First reading in Arabic and Persian (osd's script), signs; then the readings as _han_service gives them."""
    svc, asked = _han_service(monkeypatch, readings, installed=("deu", "eng", "ara", "fas", "tur"))
    monkeypatch.setattr(svc, "_read_prepared", lambda prepared, options="", flip=False: O.OcrResult(
        text=SIGNS_PAGE, confidence=41.2, languages=["ara", "fas", "eng"], script="Arabic"))
    return svc, asked


def test_a_latin_page_osd_took_for_arabic_is_read_in_the_chosen_languages(tmp_path, monkeypatch):
    svc, asked = _osd_arabic(monkeypatch, {})
    monkeypatch.setattr(svc, "_read", lambda img, languages=None, options="": (asked.append(tuple(languages or ())), O.OcrResult(
        text=GOOD if not languages else "", confidence=46.3 if not languages else 0.0))[1])
    called = _vision(monkeypatch)
    assert [(p.method, p.text) for p in svc.text_of_picture(_picture(tmp_path, letter_image()))] == [("ocr", GOOD)]
    assert not called and asked == [()]  # the chosen languages, once


def test_then_in_its_own_latin_language(tmp_path, monkeypatch):
    better = TURKISH.replace("Örnekkent", "Örnekkent İli")
    svc, asked = _osd_arabic(monkeypatch, {"tur": (better, 51.5)})
    read = svc._read
    monkeypatch.setattr(svc, "_read", lambda img, languages=None, options="": read(img, languages, options) if languages else (
        asked.append(()), O.OcrResult(text=TURKISH, confidence=46.3))[1])
    _vision(monkeypatch)
    assert [p.text for p in svc.text_of_picture(_picture(tmp_path, letter_image()))] == [better]
    assert asked == [(), ("tur", "deu", "eng")]


def test_signs_in_the_chosen_languages_go_to_the_picture_model(tmp_path, monkeypatch):
    svc, asked = _osd_arabic(monkeypatch, {})
    monkeypatch.setattr(svc, "_read", lambda img, languages=None, options="": O.OcrResult(text=SIGNS_PAGE, confidence=30.0))
    called = _vision(monkeypatch)
    assert [p.method for p in svc.text_of_picture(_picture(tmp_path, letter_image()))] == ["vision"] and len(called) == 1


def test_a_page_read_in_the_chosen_languages_is_not_read_in_them_again(tmp_path, monkeypatch):
    svc, asked = _han_service(monkeypatch, {}, installed=("deu", "eng"))   # first reading: the chosen languages
    _vision(monkeypatch)
    assert [p.method for p in svc.text_of_picture(_picture(tmp_path, letter_image()))] == ["vision"] and asked == []
