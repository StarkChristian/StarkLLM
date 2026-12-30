"""Which model of this PC reads pictures: photos and scans when they are added (vision_service.py) and a picture in a question
(image_question.py).

The best installed one is taken, by "vision_rank" of core/model_ranking.json (how well it read letters) and the memory of
this computer, as desktop/models.js bestPicture does at the start of the app; tests/picture_model_cases.json tests both.
A chosen model that is installed stays, except one of "hardly_reads": llava was the default and read none of 122 letters
(20 Dec 2026), also beside installed models that read nearly all of them. Nothing is downloaded or saved here.

When such a model is the only one, the user is told so and which model is recommended for this PC: in front of the answer
(notice), as the reason of a picture that could not be read (garbled_ocr.WeakPictureModel) and beside a document a model
has read (picture_text.describe).

The texts in fr, es, it, tr, ar, fa, zh and ja are drafts. Arabic script in escapes (docs/RULES.md, R2).
"""
import json
import re
import time
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from app.core import netguard, this_computer
from app.services import model_choice, model_fit, model_languages
from app.services.llm_service import RECOMMENDED_MODELS, llm_service

_RULES = json.loads((Path(__file__).resolve().parent.parent / "core" / "model_ranking.json").read_text(encoding="utf-8"))
_RANK = [(re.compile(pattern), score) for pattern, score in _RULES["vision_rank"]]
_HARDLY_READS = re.compile(_RULES["hardly_reads"])
USUAL_B = 32  # billions of parameters a usual PC can run, for a model whose size is not known

# how well a model suits this computer, worst first
MODIFIED, TOO_LARGE, HARDLY, SLOW, FITS = range(5)


def hardly_reads(name: Optional[str]) -> bool:
    """A model that can describe a photo but read no letter."""
    return bool(_HARDLY_READS.search((name or "").lower()))


def _standing(m: dict, hw: dict) -> Tuple[int, int]:
    """(one of the classes above, 1 when it fits the graphics card)."""
    name, size = m["name"], m.get("size") or 0
    if model_choice.is_modified(name):
        return MODIFIED, 0
    if hardly_reads(name):
        return HARDLY, 0
    if not size:
        tag = re.search(r"(\d+(?:\.\d+)?)b\b", name.lower())
        return (TOO_LARGE if tag and float(tag.group(1)) > USUAL_B else FITS), 0
    if model_choice.on_card(size, hw):
        return FITS, 1
    if model_choice.fits_memory(size, hw):
        return FITS, 0
    return (SLOW if model_fit.assess(size, hw, installed=True)["fit"] != "no" else TOO_LARGE), 0


def best(models: List[dict], hw: dict, sees: Callable[[str], bool], language: Optional[str] = None,
         last_resort: bool = False) -> Optional[str]:
    """The installed model that reads pictures best on this computer, or None. models: as in Ollama's /api/tags.
    last_resort: also one that is too large here, when there is no other (a picture in a question). A model whose refusals
    were removed is never taken by itself, only when the user chose it."""
    ranked = []
    for m in models or []:
        if not isinstance(m, dict) or not m.get("name") or netguard.is_cloud_model(m["name"]) or netguard._remote_of(m):
            continue
        standing, card = _standing(m, hw)
        if standing == MODIFIED or standing <= TOO_LARGE and not last_resort:
            continue
        key = f"{m['name']} {model_choice.details(m).get('family') or ''}".lower()
        score = next((s for pattern, s in _RANK if pattern.search(key)), 10)
        readable = model_languages.grade(m["name"], language, part="pictures") != "poor"
        ranked.append(((standing, readable, card, score, model_choice.params_b(m)), m["name"]))
    return next((name for _, name in sorted(ranked, key=lambda r: r[0], reverse=True) if sees(name)), None)


def _sees(name: str) -> bool:
    from app.services import image_question
    return "vision" in image_question.capabilities(name, show)


def show(model: str) -> dict:
    """Ollama's information about an installed model."""
    r = netguard.post(f"{llm_service.base_url}/api/show", feature="ollama", json={"model": model}, timeout=15)
    r.raise_for_status()
    return r.json()


def for_reading(configured: str) -> Tuple[str, bool]:
    """(the model that reads a picture now, whether Ollama named its models). The configured one is kept while it is
    installed and can read; when it is not installed and nothing else reads here, it is downloaded as before
    (vision_service._download_model)."""
    installed = [m for m in llm_service.get_detailed_models() if isinstance(m, dict) and m.get("name")]
    if not installed:
        return configured, False
    here = model_choice.installed_name(configured, [m["name"] for m in installed])
    if here and any(m["name"] == here and (netguard.is_cloud_model(here) or netguard._remote_of(m)) for m in installed):
        here = None   # it runs elsewhere: the pages of a document are read only by a model of this PC
    if here and not hardly_reads(here):
        return here, True
    other = best(installed, model_fit.detect_hardware(), _sees)
    if other and (not hardly_reads(other) or (not here and hardly_reads(configured))):
        return other, True
    return here or configured, True


def recommended(language: Optional[str] = None) -> dict:
    """The picture model the Model Hub recommends for this PC: {"name", "size_bytes", ...}."""
    sizes = {m["name"]: model_fit.parse_size(m.get("size")) for m in RECOMMENDED_MODELS}
    return model_fit.recommendation(model_fit.detect_hardware(), sizes, language=language)["vision"]


_weak = {"at": None, "found": None}
WEAK_SECONDS = 60


def weak_here(configured: str) -> Optional[dict]:
    """{"name", "better"} when the model that reads pictures on this PC hardly reads writing, else None. Asked for every
    document of a list, so it is remembered for a minute."""
    now = time.monotonic()
    if _weak["at"] is None or now - _weak["at"] > WEAK_SECONDS:
        name, known = for_reading(configured)
        _weak.update(at=now, found={"name": name, "better": recommended()["name"]} if known and hardly_reads(name) else None)
    return _weak["found"]


# ------------------------------------------------------------------------------------------------ the notice

TEXTS = {
    "en": ("Please note: the picture model {model} can describe a photo, but it can hardly read writing. Do not rely on "
           "names, dates or amounts in this answer. To have letters read, please install {better} in the Model Hub; "
           "StarkLLM recommends it for this computer."),
    "de": ("Bitte beachten Sie: Das Bildmodell {model} kann ein Foto beschreiben, aber Schrift kann es kaum lesen. "
           "Verlassen Sie sich nicht auf Namen, Daten oder Beträge in dieser Antwort. Damit Briefe gelesen werden, "
           "installieren Sie bitte {better} im Model Hub; StarkLLM empfiehlt es für diesen Computer."),
    "fr": ("À noter : le modèle d'images {model} peut décrire une photo, mais il ne sait presque pas lire l'écriture. "
           "Ne vous fiez pas aux noms, aux dates ni aux montants de cette réponse. Pour faire lire des lettres, "
           "veuillez installer {better} dans le Model Hub ; StarkLLM le recommande pour cet ordinateur."),
    "es": ("Tenga en cuenta: el modelo de imágenes {model} puede describir una foto, pero apenas puede leer texto. No "
           "se fíe de los nombres, las fechas ni los importes de esta respuesta. Para que se lean cartas, instale "
           "{better} en el Model Hub; StarkLLM lo recomienda para este ordenador."),
    "it": ("Attenzione: il modello per immagini {model} può descrivere una foto, ma non riesce quasi a leggere il "
           "testo. Non si affidi a nomi, date o importi di questa risposta. Per far leggere le lettere, installi "
           "{better} nel Model Hub; StarkLLM lo consiglia per questo computer."),
    "pt": ("Atenção: o modelo de imagens {model} consegue descrever uma foto, mas quase não consegue ler texto. Não "
           "confie nos nomes, datas e valores desta resposta. Para que cartas sejam lidas, instale o {better} no "
           "Model Hub; o StarkLLM o recomenda para este computador."),
    "ru": ("Внимание: модель для изображений {model} может описать фото, но почти не умеет читать текст. Не "
           "полагайтесь на имена, даты и суммы в этом ответе. Чтобы читать письма, установите {better} в разделе "
           "«Каталог моделей»; StarkLLM рекомендует эту модель для этого компьютера."),
    "uk": ("Увага: модель для зображень {model} може описати фото, але майже не вміє читати текст. Не "
           "покладайтеся на імена, дати й суми в цій відповіді. Щоб читати листи, встановіть {better} у Центрі "
           "моделей; StarkLLM радить цю модель для цього комп’ютера."),
    "hi": ("ध्यान दें: इमेज मॉडल {model} फ़ोटो का वर्णन कर सकता है, लेकिन लिखा हुआ टेक्स्ट लगभग नहीं पढ़ पाता। इस जवाब "
           "में दिए गए नामों, तारीख़ों और राशियों पर भरोसा न करें। पत्र पढ़ने के लिए “मॉडल हब” में {better} इंस्टॉल करें; "
           "StarkLLM इस कंप्यूटर के लिए यही मॉडल सुझाता है।"),
    "id": ("Mohon perhatikan: model gambar {model} dapat mendeskripsikan foto, tetapi hampir tidak dapat membaca tulisan. "
           "Jangan mengandalkan nama, tanggal, atau jumlah dalam jawaban ini. Agar surat dapat dibaca, instal {better} "
           "di Pusat Model; StarkLLM merekomendasikannya untuk komputer ini."),
    "tr": ("Lütfen dikkat: {model} görsel modeli bir fotoğrafı anlatabilir, ancak yazıyı neredeyse hiç okuyamaz. Bu "
           "yanıttaki adlara, tarihlere ve tutarlara güvenmeyin. Mektupların okunması için lütfen Model Hub'dan "
           "{better} modelini kurun; StarkLLM bu bilgisayar için onu öneriyor."),
    "ar": ("\u064a\u0631\u062c\u0649 \u0627\u0644\u0627\u0646\u062a\u0628\u0627\u0647: \u0646\u0645\u0648\u0630\u062c \u0627\u0644\u0635\u0648\u0631 {model} \u064a\u0633\u062a\u0637\u064a\u0639 \u0648\u0635\u0641 "
           "\u0635\u0648\u0631\u0629\u060c \u0644\u0643\u0646\u0647 \u0644\u0627 \u064a\u0643\u0627\u062f \u064a\u0633\u062a\u0637\u064a\u0639 \u0642\u0631\u0627\u0621\u0629 \u0627\u0644\u0643\u062a\u0627\u0628\u0629. \u0644\u0627 "
           "\u062a\u0639\u062a\u0645\u062f \u0639\u0644\u0649 \u0627\u0644\u0623\u0633\u0645\u0627\u0621 \u0623\u0648 \u0627\u0644\u062a\u0648\u0627\u0631\u064a\u062e \u0623\u0648 \u0627\u0644\u0645\u0628\u0627\u0644\u063a \u0641\u064a "
           "\u0647\u0630\u0647 \u0627\u0644\u0625\u062c\u0627\u0628\u0629. \u0644\u0642\u0631\u0627\u0621\u0629 \u0627\u0644\u0631\u0633\u0627\u0626\u0644\u060c \u064a\u0631\u062c\u0649 \u062a\u062b\u0628\u064a\u062a {better} \u0645\u0646 "
           "\u0645\u0631\u0643\u0632 \u0627\u0644\u0646\u0645\u0627\u0630\u062c\u061b \u064a\u0648\u0635\u064a \u0628\u0647 StarkLLM \u0644\u0647\u0630\u0627 \u0627\u0644\u0643\u0645\u0628\u064a\u0648\u062a\u0631."),
    "fa": ("\u0644\u0637\u0641\u0627\u064b \u062a\u0648\u062c\u0647 \u06a9\u0646\u06cc\u062f: \u0645\u062f\u0644 \u062a\u0635\u0648\u06cc\u0631 {model} \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u062f \u06cc\u06a9 \u0639\u06a9\u0633 "
           "\u0631\u0627 \u062a\u0648\u0635\u06cc\u0641 \u06a9\u0646\u062f\u060c \u0627\u0645\u0627 \u062a\u0642\u0631\u06cc\u0628\u0627\u064b \u0646\u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u062f \u0646\u0648\u0634\u062a\u0647 \u0631\u0627 "
           "\u0628\u062e\u0648\u0627\u0646\u062f. \u0628\u0647 \u0646\u0627\u0645\u200c\u0647\u0627\u060c \u062a\u0627\u0631\u06cc\u062e\u200c\u0647\u0627 \u0648 \u0645\u0628\u0644\u063a\u200c\u0647\u0627\u06cc \u0627\u06cc\u0646 "
           "\u067e\u0627\u0633\u062e \u062a\u06a9\u06cc\u0647 \u0646\u06a9\u0646\u06cc\u062f. \u0628\u0631\u0627\u06cc \u062e\u0648\u0627\u0646\u062f\u0646 \u0646\u0627\u0645\u0647\u200c\u0647\u0627\u060c \u0644\u0637\u0641\u0627\u064b "
           "{better} \u0631\u0627 \u062f\u0631 \u0645\u0631\u06a9\u0632 \u0645\u062f\u0644\u200c\u0647\u0627 \u0646\u0635\u0628 \u06a9\u0646\u06cc\u062f\u061b StarkLLM \u0622\u0646 \u0631\u0627 \u0628\u0631\u0627\u06cc \u0627\u06cc\u0646 "
           "\u0631\u0627\u06cc\u0627\u0646\u0647 \u067e\u06cc\u0634\u0646\u0647\u0627\u062f \u0645\u06cc\u200c\u06a9\u0646\u062f."),
    "zh": ("请注意：图像模型 {model} 可以描述照片，但几乎无法读取文字。请不要依赖此回答中的姓名、日期或金额。如需"
           "读取信件，请在模型中心安装 {better}；StarkLLM 推荐在这台电脑上使用它。"),
    "ja": ("ご注意ください：画像モデル {model} は写真の説明はできますが、文字はほとんど読み取れません。この回答の"
           "名前、日付、金額は当てにしないでください。手紙を読み取るには、モデルハブで {better} をインストールし"
           "てください。StarkLLM がこのパソコンに推奨するモデルです。"),
}
_LRI, _PDI = "\u2066", "\u2069"


def notice(model: str, better: str, language: Optional[str]) -> str:
    """The line in front of an answer about a picture that a model gave which hardly reads writing."""
    code = (language or "en").lower().split("-")[0]
    code = code if code in TEXTS else "en"
    if code in ("ar", "fa"):  # a model name keeps its direction inside the sentence
        model, better = f"{_LRI}{model}{_PDI}", f"{_LRI}{better}{_PDI}"
    return this_computer.named(TEXTS[code]).format(model=model, better=better) + "\n\n"


_NOTICE = re.compile(r"\A(?:" + "|".join(re.sub(r"\\\{\w+\\\}", r"[^\\n]+?", this_computer.either(re.escape(t))) for t in TEXTS.values())
                     + r")\s*(?:\n+|\Z)")


def strip(answer: str) -> str:
    """The answer without the notice in front of it."""
    return _NOTICE.sub("", answer or "")
