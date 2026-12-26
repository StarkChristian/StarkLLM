"""Latin letters Tesseract makes of a script that is not read here (found on the MSI: photos in Arabic, Persian and
Japanese with only English and German installed gave "dla) 5,501 Uda! aS pis", counted as read and had no card).

The texts below are what Tesseract gave for rendered, invented letters (eng+deu) with the mean confidence it had."""
import os
import re

import pytest
from PIL import Image

from app.services import garbled_ocr as G, ocr_service as O
from app.services.kb_service import KBService

from test_picture_text import _asked, _no_reading_language, _page, CYRILLIC, needs_osd, plain_chunks  # noqa: F401

READING = ["deu", "eng"]
# (script named by osd or None, confidence, text)
NONSENSE = [
    ("Arabic", 49.4, "ers los W 58V\n\nsulk Gob Glad whoeew\n\nox ol\n\nobs Vey! wu 69 Vee\n\nJE all yas 10000 dla) 5,501 Uda! aS pis so VL W 58 Va bh el Gob jlad:shoew ox ol obs Vel ues 68 Vee JE als ure"),
    (None, 49.4, "ers los W 58V\n\nsulk Gob Glad whoeew\n\nox ol\n\nobs Vey! wu 69 Vee\n\nJE all yas 10000 dla) 5,501 Uda! aS pis so VL W 58 Va bh el Gob jlad:shoew ox ol obs Vel ues 68 Vee JE als ure"),
    ("Japanese", 45.1, "EFS IAAL\nSACRABOSHMSt - HhiAZ\nF 000-0000 i) raANHy 1-1\nDAYV-LYA- 0000-00-0000 aS pis Uda!"),
    ("Han", 50.2, "TEN ARARABR ER\nFRA RES\nERIKAENE +000 00 0000 0000\ncase /@fanxiqian-check.e aS x1 ol 38,6 pis"),
    ("Hebrew", 51.1, "ANT? oinn man\n\namminp7nn\n\n14 an aini\n\n18/11/2026 :nxn\n\n88-1204 :iavn 190n\n\nMy aN"),
    ("Cyrillic", 61.5, "Agmunuctpauna Topona Mpumepcka\n\nOTgen KOMMYHasIbHbIX NNaTe*Ken\n\nyn. CanoBasi 14, 000000 Mpumepck"),
    ("Greek", 59.0, "Etatpeia YopeuonG Mapadeiypatog\n\nTura AoyapIaouwv\n\nO6og Knrirrou 14, 000 00 Napdd 88-1204 18/11/2026"),
    (None, 59.3, "AnMNHNCTPauNa ropona Mipnmepcka\nOrTnen KoMMyHanbHbix nnaremeh\n\nyn. Canosan 14, YBaxkaeMaa rocnoxa NHHa TIpnmepcka"),
]
# bad copies of Latin letters (simulated faxes, blurred photos) and what osd took some of them for
BAD_COPIES = [
    ("Fraktur", 48.0, "NordNetz\n- Internet: Telefon TV \"=\n\nNordNetz Kommunikation GmbH\nRechnung Nr. 88-1204 vom 03.11.2026"),
    ("Cyrillic", 45.0, "bi fennel Telefon: TN.\n\nKundennummer\nNN-5508217. :\n\nMonit sehen Leistung Betrag"),
    ("Arabic", 52.9, "Valesesnple Selec tis phe anne\nCenaee des finances pebliques service des impots des particuliers"),
    ("Cyrillic", 61.6, "Meikezi\n\nAcil tahiilar hat\u0131n:-#90:500 000 09 61\n\nvergi dairesi haciz ihtarnamesi son odeme tarihi"),
    ("Arabic", 0.0, ""),
    (None, 49.6, "112 Hish'Suee Sampleron ZZ amp...\n- 91632 960 270... |\nleui ZZ x 1"),
    (None, 53.4, ". National Tax Otte .\n\nSar pleton, Aiea Self. Asse! sment\nstatement amount payable by January"),
    ("Greek", 87.4, "Pos. Menge Preis\n1 2 19,90 EUR\n2 1 5,00 EUR\nMwSt 19% 8,51\nGesamt 53,31 EUR\nDE89 3704 0044 0532 0130 00"),
]


@pytest.mark.parametrize("script,confidence,text", NONSENSE)
def test_nonsense_is_not_text(script, confidence, text):
    if script:
        assert G.foreign_script(text, confidence, script, READING) == script
    else:
        assert G.hardly_a_word(text, confidence)


@pytest.mark.parametrize("script,confidence,text", BAD_COPIES)
def test_a_bad_copy_of_a_latin_letter_stays_text(script, confidence, text):
    assert G.foreign_script(text, confidence, script, READING) is None
    assert not G.hardly_a_word(text, confidence)


def test_the_reading_language_decides():
    script, confidence, text = NONSENSE[0]
    assert G.foreign_script(text, confidence, script, ["fas", "eng"]) is None
    assert G.foreign_script(text, 80.0, script, READING) is None


def _service(monkeypatch, text, confidence, scripts):
    """scripts: what osd says, look by look (None: too little text); (name, confidence)."""
    svc = O.OcrService()
    monkeypatch.setattr(svc, "status", _no_reading_language)
    monkeypatch.setattr(svc, "_read", lambda img: O.OcrResult(text=text, confidence=confidence, box=(300, 300, 1200, 1500)))
    looks = iter(list(scripts) + [None] * 9)

    class FakeTess:
        class Output:
            DICT = "dict"

        @staticmethod
        def image_to_osd(img, config, output_type):
            look = next(looks)
            if look is None:
                raise RuntimeError("Too few characters")
            return {"rotate": 0, "orientation_conf": 9.0, "script": look[0], "script_conf": look[1]}
    monkeypatch.setattr(O, "_tesseract", lambda: FakeTess)
    return svc


@pytest.fixture()
def photo(tmp_path):
    path = tmp_path / "photo.png"
    Image.new("RGB", (1600, 2000), "white").save(path)
    return str(path)


def test_garbled_text_goes_to_the_vision_model_with_the_hint(monkeypatch, photo, plain_chunks):  # noqa: F811
    _, confidence, text = NONSENSE[0]
    prompts = _asked(monkeypatch)
    page = _service(monkeypatch, text, confidence, [("Arabic", 5.0)]).text_of_picture(photo)[0]
    assert page.method == "vision" and page.script == "Arabic" and "word for word" in prompts[0]
    chunks, metas, ids = [], [], []
    KBService._add_picture_text(chunks, metas, ids, page, {}, "x", "Image", 0)
    assert text not in chunks and metas[0]["picture_script"] == "Arabic"


def test_a_second_look_where_the_words_stand_finds_the_script(monkeypatch, photo):
    _, confidence, text = NONSENSE[0]
    _asked(monkeypatch)
    for looks, expected in (([None, ("Arabic", 3.0)], "Arabic"),                    # the part with the words
                            ([("Arabic", 0.4), None, ("Arabic", 0.5)], "Arabic"),    # twice, though unsure
                            ([None, None, ("Arabic", 0.4)], None),                   # once and unsure is nothing
                            ([("Arabic", 0.4), ("Latin", 0.2), ("Greek", 0.1)], None)):
        page = _service(monkeypatch, text, confidence, looks).text_of_picture(photo)[0]
        assert page.method == "vision" and page.script == expected, looks  # hardly a word in it: never taken as text


def test_a_readable_letter_is_not_looked_at_again(monkeypatch, photo):
    svc = _service(monkeypatch, "Sehr geehrte Frau Beispiel, bitte zahlen Sie den Betrag bis zum 15.12.2026.", 92.0, [None])
    monkeypatch.setattr(svc, "_script_again", lambda *a: pytest.fail("looked again"))
    page = svc.text_of_picture(photo)[0]
    assert page.method == "ocr" and page.script is None


@pytest.mark.parametrize("fails", (True, False))
def test_without_a_vision_model_the_document_fails_with_the_language(monkeypatch, photo, fails):
    def vision(path, prompt=None):
        if fails:
            raise RuntimeError("no model")
        return ""
    monkeypatch.setattr("app.services.vision_service.vision_service.generate_image_description", vision)
    _, confidence, text = NONSENSE[0]
    with pytest.raises(G.UnreadPicture, match=r"\[ara,fas,urd\]"):
        _service(monkeypatch, text, confidence, [("Arabic", 5.0)]).text_of_picture(photo)
    with pytest.raises(G.UnreadPicture, match="could not be read"):
        _service(monkeypatch, text, confidence, [None]).text_of_picture(photo)


@needs_osd
@pytest.mark.skipif(not os.path.exists("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), reason="no font with Cyrillic")
def test_with_tesseract_a_small_page_on_a_dark_table():
    photo = Image.new("L", (3400, 3300), 70)
    photo.paste(_page(CYRILLIC).point(lambda v: int(v * 0.85)), (700, 500))
    result = O.OcrService("deu+eng").read_image(photo.resize((2040, 1980), Image.LANCZOS))
    found = G.foreign_script(result.text, result.confidence, result.script, READING)
    if "rus" in (O.OcrService("deu+eng").status().get("installed") or []):
        # the Russian reading file comes with the program: the page is read, not called a script nobody can read here
        assert result.script == "Cyrillic" and found is None and re.search("[а-я]{4}", result.text), (result.script, result.confidence)
    else:
        assert found == "Cyrillic", (result.script, result.confidence)
