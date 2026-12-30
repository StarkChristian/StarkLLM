"""Which model is chosen and offered for the user's language (owner, 20 Dec 2026: a model that cannot write the user's
language must not be suggested). The same cases run against desktop/model-languages.js."""
import importlib.util
import json
from pathlib import Path

import pytest

from app.api import models_router
from app.services import model_choice, model_fit, model_languages
from app.services.llm_service import RECOMMENDED_MODELS

CASES = json.loads((Path(__file__).parent / "model_language_cases.json").read_text(encoding="utf-8"))
TABLE = CASES["table"]
GIB = 1024 ** 3
UI = ["en", "de", "fr", "es", "it", "tr", "ar", "fa", "zh", "ja", "pt"]
PC = {"ram_total": 32 * GIB, "ram_free": None, "gpus": [], "disk_free": None, "cpu": {}}
TIER = [{"id": "cpu", "kind": "cpu", "ram_gb": 0, "text": "alpha:8b", "text_also": ["beta:4b"], "vision": "beta:4b"}]
SIZES = {"alpha:8b": int(5e9), "beta:4b": int(3e9)}


@pytest.mark.parametrize("name,language,expected", CASES["grades"])
def test_grades(name, language, expected):
    assert model_languages.grade(name, language, TABLE) == expected


@pytest.mark.parametrize("name,language,expected", CASES["pictures"])
def test_reading_a_picture_has_its_own_grades(name, language, expected):
    assert model_languages.grade(name, language, TABLE, part="pictures") == expected


def test_the_image_model_is_chosen_by_its_grade_for_pictures():
    tier = [{**TIER[0], "vision": "beta:4b", "vision_also": ["alpha:8b"]}]
    rec = lambda language: model_fit.recommendation(PC, SIZES, tier, language, TABLE)["vision"]["name"]
    assert (rec("fa"), rec("ar")) == ("alpha:8b", "beta:4b")  # beta writes Persian well and cannot read its print


@pytest.mark.parametrize("case", CASES["best"], ids=lambda c: c["case"])
def test_best(case):
    assert model_languages.best(case["names"], case["language"], TABLE) == case["best"]


def test_the_recommendation_follows_the_language():
    rec = lambda language: model_fit.recommendation(PC, SIZES, TIER, language, TABLE)["text"]
    assert rec("de")["name"] == "alpha:8b" and "instead_of" not in rec("de")
    assert rec(None)["name"] == "alpha:8b" and rec(None)["grade"] == "unknown"
    fa = rec("fa")
    assert (fa["name"], fa["instead_of"], fa["grade"]) == ("beta:4b", "alpha:8b", "good")
    tr = rec("tr")  # nothing better: the usual one, and the app can say that it is poor
    assert (tr["name"], tr["grade"]) == ("alpha:8b", "poor") and "instead_of" not in tr


def test_a_better_model_that_does_not_fit_the_pc_is_not_recommended():
    small = {**PC, "ram_total": 8 * GIB}
    rec = model_fit.recommendation(small, {"alpha:8b": int(2e9), "beta:4b": int(30e9)}, TIER, "fa", TABLE)["text"]
    assert (rec["name"], rec["grade"]) == ("alpha:8b", "poor")


def test_the_missing_model_is_replaced_by_one_that_writes_the_language(monkeypatch):
    monkeypatch.setattr(model_languages, "_DATA", TABLE)
    installed = [{"name": "alpha:8b", "size": int(5e9), "details": {"parameter_size": "8B"}},
                 {"name": "beta:4b", "size": int(3e9), "details": {"parameter_size": "4B"}}]
    assert model_choice.for_request("gone:7b", installed, PC, "de") == "alpha:8b"
    assert model_choice.for_request("gone:7b", installed, PC, "fa") == "beta:4b"
    assert model_choice.for_request("alpha:8b", installed, PC, "fa") == "alpha:8b"  # chosen and here: never taken away
    assert model_choice.for_request("gone:7b", installed[:1], PC, "fa") == "alpha:8b"


def advice(monkeypatch, model, language, installed):
    monkeypatch.setattr(model_languages, "_DATA", TABLE)
    monkeypatch.setattr(model_fit, "detect_hardware", lambda *a, **k: PC)
    monkeypatch.setattr(model_fit, "load_tiers", lambda *a: TIER)
    monkeypatch.setattr(models_router, "_catalog_sizes", lambda: SIZES)
    monkeypatch.setattr(models_router.llm_service, "get_detailed_models", lambda: installed)
    return models_router.get_model_language(model=model, language=language)


def test_the_hint_names_an_installed_model_first_and_downloads_nothing(monkeypatch):
    alpha = {"name": "alpha:8b", "size": int(5e9), "details": {"parameter_size": "8B"}}
    beta = {"name": "beta:4b", "size": int(3e9), "details": {"parameter_size": "4B"}}
    pulled = []
    monkeypatch.setattr(models_router.llm_service, "pull_model_stream", lambda name: pulled.append(name))
    assert advice(monkeypatch, "alpha:8b", "fa", [alpha, beta]) == {"grade": "poor", "better": {"name": "beta:4b", "installed": True, "size_bytes": 0, "no_tools": False}}
    assert advice(monkeypatch, "alpha:8b", "fa", [alpha]) == {"grade": "poor", "better": {"name": "beta:4b", "installed": False, "size_bytes": int(3e9), "no_tools": False}}
    assert advice(monkeypatch, "alpha:8b", "tr", [alpha]) == {"grade": "poor", "better": None}
    assert advice(monkeypatch, "alpha:8b", "ar", [alpha]) == {"grade": "usable", "better": None}
    assert advice(monkeypatch, "never-measured:8b", "fa", [alpha]) == {"grade": "unknown", "better": None}
    assert pulled == []


# ------------------------------------------------------------------------------------------------ the real table

def test_the_table_holds_known_grades_and_languages():
    for m in model_languages.load()["models"]:
        assert set(m["grades"]) <= set(UI) and set(m["grades"].values()) <= set(model_languages.GRADES), m["family"]
        assert m["family"] == m["family"].lower() and ":" not in m["family"]


def test_every_chat_and_image_model_the_app_offers_is_in_the_table():
    for m in RECOMMENDED_MODELS:
        if m["category"] != "Embedding":
            assert model_languages.tools(m["name"]) is not None, m["name"]


def test_no_grade_without_a_reader():
    read = json.loads((Path(__file__).parents[2] / "eval" / "model-languages" / "reading.json").read_text(encoding="utf-8"))["read"]
    found = {(r["model"], r["lang"]): r["grade"] for r in read}
    table = {(f"{m['family']}:{size}", c): g for m in model_languages.load()["models"] for size in m["sizes"] for c, g in m["grades"].items()}
    assert table == found


def test_portuguese_has_a_measured_model_for_every_size_of_pc():
    """8 GB card and no card: gemma3:4b; 12 and 16 GB: gemma4:e4b; 24 GB: gemma3:27b (test laptop, 21 Dec 2026)."""
    for name in ("gemma3:4b", "gemma4:e4b", "gemma3:27b", "gemma3:27b-it-q4_K_M"):
        assert model_languages.grade(name, "pt-BR") == "usable", name
    assert model_languages.grade("gemma3:12b", "pt") == "unknown"  # not compared: neither praised nor warned about


EVAL = Path(__file__).parents[2] / "eval" / "model-languages"
SCORES = json.loads((EVAL / "score_cases.json").read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", SCORES, ids=[f"{c['lang']}-{c['id']}-{c['about'][:30]}" for c in SCORES])
def test_the_points_of_the_measurement(case):
    spec = importlib.util.spec_from_file_location("model_languages_run", EVAL / "run.py")
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)
    row = {("m", case["lang"], "app", case["id"]): {"answer": case["answer"]}}
    run.rescore(row)
    (scored,) = row.values()
    assert (scored["points"], scored["why"]) == (case["points"], case["why"])


SMALL = {"ram_total": 8 * GIB, "gpus": [], "disk_free": None}


def real(hw, language):
    sizes = {m["name"]: model_fit.parse_size(m["size"]) for m in RECOMMENDED_MODELS}
    return model_fit.recommendation(hw, sizes, language=language)["text"]


@pytest.mark.parametrize("language", ["fa", "tr"])
def test_a_small_pc_gets_the_model_that_writes_the_language_better_and_is_told_the_one_with_tools(language):
    rec = real(SMALL, language)
    assert (rec["name"], rec["grade"], rec["instead_of"]) == ("gemma3:4b", "usable", "qwen3:4b-instruct")
    assert rec["tool_model"] == {"name": "qwen3:4b-instruct", "size_bytes": 2_500_000_000} and rec["fit"] != "no"


@pytest.mark.parametrize("tier", ["cpu", "gpu_8", "unified"])
@pytest.mark.parametrize("language", ["ar", "ja", "ja-JP"])
def test_arabic_and_japanese_get_the_model_with_tools_on_a_new_small_pc(tier, language):
    """Owner's decision of 25 Dec 2026 (T2: its letters 14 to 20 points above gemma3:4b): for new installs only."""
    sizes = {m["name"]: model_fit.parse_size(m["size"]) for m in RECOMMENDED_MODELS}
    text = model_fit.recommendation(SMALL_PCS[tier], sizes, language=language)["text"]
    assert (text["name"], text["grade"]) == ("qwen3:4b-instruct", "usable")
    assert "instead_of" not in text and "tool_model" not in text


def test_whoever_has_gemma3_4b_keeps_it_for_arabic_and_japanese():
    mine = [{"name": "gemma3:4b", "size": int(3.3e9)}, {"name": "nomic-embed-text", "size": int(2.7e8)}]
    for language in ("ar", "ja"):
        assert model_choice.for_request("gemma3:4b", mine, SMALL, language) == "gemma3:4b"


def test_the_other_languages_keep_the_model_with_tools_on_a_small_pc():
    for language in ("en", "de", "es", "fr", "it", "zh", None):
        assert real(SMALL, language)["name"] == "qwen3:4b-instruct" and "tool_model" not in real(SMALL, language)


BY_LANGUAGE = {"fa": "gemma3:4b", "tr": "gemma3:4b", "pt": "gemma3:4b", "hi": "gemma3:4b", "id": "gemma3:4b",
               "ru": "gemma3:4b", "uk": "gemma3:4b"}
SMALL_PCS = {"cpu": SMALL, "gpu_8": {"ram_total": 16 * GIB, "disk_free": None, "gpus": [{"kind": "discrete", "vram_total": 8 * GIB}]},
             "unified": {"ram_total": 8 * GIB, "disk_free": None, "gpus": [{"kind": "unified", "vram_total": int(5.3 * GIB)}]}}


def test_the_small_tiers_name_the_model_measured_as_the_better_writer_and_the_larger_ones_none():
    for tier in model_fit.load_tiers():
        assert tier.get("text_by_language") == (BY_LANGUAGE if tier["id"] in SMALL_PCS else None), tier["id"]


@pytest.mark.parametrize("tier", sorted(SMALL_PCS))
@pytest.mark.parametrize("language", ["pt", "pt_BR", "hi", "hi-IN", "id", "fa", "tr", "ru", "ru-RU", "uk"])
def test_a_small_pc_gets_the_model_measured_as_the_better_writer_of_the_language(tier, language):
    sizes = {m["name"]: model_fit.parse_size(m["size"]) for m in RECOMMENDED_MODELS}
    rec = model_fit.recommendation(SMALL_PCS[tier], sizes, language=language)
    text = rec["text"]
    assert rec["tier"] == tier and (text["name"], text["instead_of"]) == ("gemma3:4b", "qwen3:4b-instruct")
    assert text["tool_model"] == {"name": "qwen3:4b-instruct", "size_bytes": 2_500_000_000} and text["fit"] != "no"
    assert text["grade"] != "poor"


def test_the_measured_model_is_only_taken_when_it_runs_here_is_not_poor_and_only_for_its_language():
    tiers = [{"id": "cpu", "kind": "cpu", "ram_gb": 0, "text": "tool:4b", "vision": "tool:4b", "text_by_language": {"de": "writer:4b"}}]
    table = lambda grade: {"models": [{"family": "tool", "sizes": ["4b"], "tools": True, "grades": {"de": "usable"}},
                                      {"family": "writer", "sizes": ["4b"], "tools": False, "grades": {"de": grade} if grade else {}}]}
    ask = lambda language, size=2 * GIB, grade="usable": model_fit.recommendation(
        SMALL, {"tool:4b": 2 * GIB, "writer:4b": size}, tiers, language, table(grade))
    text = ask("de")["text"]
    assert (text["name"], text["instead_of"], text["tool_model"]["name"], text["grade"]) == ("writer:4b", "tool:4b", "tool:4b", "usable")
    assert ask("de", grade=None)["text"]["name"] == "writer:4b"  # not graded by a reader yet: the measurement counts
    assert ask("de")["vision"]["name"] == "tool:4b"  # the image model is not touched
    for other in (ask("en"), ask(None), ask("de", size=64 * GIB), ask("de", grade="poor")):
        assert other["text"]["name"] == "tool:4b" and "instead_of" not in other["text"] and "tool_model" not in other["text"]


def test_the_model_hub_marks_the_model_of_the_language_as_recommended(monkeypatch):
    monkeypatch.setattr(model_fit, "detect_hardware", lambda *a, **k: SMALL)
    monkeypatch.setattr(models_router.ollama_version, "installed", lambda: "")
    marked = lambda language: [i["name"] for i in models_router.get_model_catalog(language=language)["catalog"] if i["recommended"] == "text"]
    assert marked("pt") == ["gemma3:4b"] and marked("ru") == ["gemma3:4b"] and marked("hi") == ["gemma3:4b"] and marked("de") == ["qwen3:4b-instruct"] and marked("en") == ["qwen3:4b-instruct"] and marked(None) == ["qwen3:4b-instruct"]


def test_whoever_has_a_model_keeps_it_in_a_language_with_a_measured_model():
    mine = [{"name": "qwen3:4b-instruct", "size": int(2.5e9)}, {"name": "gemma3:4b", "size": int(3.3e9)}]
    assert model_choice.for_request("qwen3:4b-instruct", mine, SMALL, "pt") == "qwen3:4b-instruct"
    assert models_router.get_model_language(model="qwen3:4b-instruct", language="pt") == {"grade": "unknown", "better": None}


def test_a_writer_that_is_not_usable_does_not_take_the_place_of_the_model_with_tools():
    tiers = [{"id": "cpu", "kind": "cpu", "ram_gb": 0, "text": "tool:4b", "text_also": ["writer:4b"], "vision": "writer:4b"}]
    for grade, name in (("usable", "writer:4b"), ("good", "writer:4b"), ("poor", "tool:4b"), (None, "tool:4b")):
        table = {"models": [{"family": "tool", "sizes": ["4b"], "tools": True, "grades": {"fa": "poor"}},
                            {"family": "writer", "sizes": ["4b"], "tools": False, "grades": {"fa": grade} if grade else {}}]}
        text = model_fit.recommendation(SMALL, {"tool:4b": 2 * GIB, "writer:4b": 2 * GIB}, tiers, "fa", table)["text"]
        assert text["name"] == name and ("tool_model" in text) == (name == "writer:4b"), grade


def test_the_model_for_tasks_that_need_tools(monkeypatch):
    installed = [{"name": "gemma3:4b", "size": int(3.3e9)}]
    monkeypatch.setattr(model_fit, "detect_hardware", lambda *a, **k: SMALL)
    monkeypatch.setattr(models_router.llm_service, "get_detailed_models", lambda: installed)
    ask = lambda name: models_router.get_tool_model(model=name)["tool_model"]
    assert ask("gemma3:4b") == {"name": "qwen3:4b-instruct", "installed": False, "size_bytes": 2_500_000_000}
    assert ask("qwen3:8b") is None and ask("somebody/unknown:7b") is None  # has tools, or nothing is known
    installed.append({"name": "qwen3:4b-instruct", "size": int(2.5e9)})
    assert ask("gemma3:4b") == {"name": "qwen3:4b-instruct", "installed": True, "size_bytes": 0}
    installed[1] = {"name": "qwen3:14b", "size": int(9.3e9)}  # here, but too large for this PC: not offered
    assert ask("gemma3:4b")["name"] == "qwen3:4b-instruct"


def test_larger_tiers_are_as_before():
    large = {"ram_total": 32 * GIB, "gpus": [{"kind": "discrete", "vram_total": 24 * GIB}], "disk_free": None}
    assert real(large, "fa")["name"] == "qwen3:14b" and "tool_model" not in real(large, "fa")


def test_the_hint_says_when_the_better_model_has_no_tools(monkeypatch):
    monkeypatch.setattr(model_fit, "detect_hardware", lambda *a, **k: SMALL)
    monkeypatch.setattr(models_router.llm_service, "get_detailed_models", lambda: [{"name": "qwen3:4b-instruct", "size": int(2.5e9)}])
    better = models_router.get_model_language(model="qwen3:4b-instruct", language="fa")["better"]
    assert (better["name"], better["installed"], better["no_tools"]) == ("gemma3:4b", False, True)


def test_the_old_default_model_is_kept_but_the_hint_names_a_better_one_for_persian(monkeypatch):
    """qwen2.5:7b: downloaded by older versions and still the default without the desktop app."""
    monkeypatch.setattr(model_fit, "detect_hardware", lambda *a, **k: SMALL)
    old, other = {"name": "qwen2.5:7b", "size": int(4.7e9)}, {"name": "gemma3:4b", "size": int(3.3e9)}
    assert model_choice.for_request("qwen2.5:7b", [old, other], SMALL, "fa") == "qwen2.5:7b"
    assert model_choice.best_chat_model([old, other], SMALL, "fa") == "gemma3:4b"
    monkeypatch.setattr(models_router.llm_service, "get_detailed_models", lambda: [old])
    assert models_router.get_model_language(model="qwen2.5:7b", language="fa")["better"]["name"] == "gemma3:4b"


def test_the_other_models_of_a_tier_are_in_the_model_hub_and_fit():
    sizes = {m["name"]: model_fit.parse_size(m["size"]) for m in RECOMMENDED_MODELS}
    lowest = {"cpu": (8, 0, ""), "gpu_8": (16, 6, "discrete"), "gpu_12": (16, 11, "discrete"), "gpu_24": (32, 20, "discrete"),
              "unified": (8, 0, "unified"), "unified_24": (20, 0, "unified"), "unified_32": (32, 0, "unified")}
    for tier in model_fit.load_tiers():
        ram, vram, kind = lowest[tier["id"]]
        vram = vram or (ram * 2 / 3 if kind == "unified" else 0)
        hw = {"ram_total": ram * GIB, "disk_free": None, "gpus": [{"kind": kind, "vram_total": int(vram * GIB)}] if kind else []}
        for name in tier.get("text_also", []) + tier.get("vision_also", []):
            assert name in sizes, name
            assert model_fit.assess(sizes[name], hw)["fit"] != "no", (tier["id"], name)


def test_every_offered_model_name_carries_its_size():
    """"phi3.5:mini" stood in the hub, but Ollama's library has no such tag: its install button could only fail."""
    import re
    for m in RECOMMENDED_MODELS:
        tag = m["name"].split(":")[1]
        assert re.fullmatch(r"e?\d+(\.\d+)?b(-instruct)?", tag) or (tag == "latest" and m["category"] == "Embedding"), m["name"]
