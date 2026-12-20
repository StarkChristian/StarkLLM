"""The list of the Model Hub (core/model_list.json) and the uncensored models in it: never chosen by the program itself,
never recommended, installed only after the second question; an Ollama that is too old; the ranking of the families."""
import json
import pytest
from fastapi import HTTPException

from app.api import models_router
from app.services import image_question, llm_service, model_choice, model_fit, model_list, ollama_version

GIB = 1024 ** 3
UNCENSORED = [m["name"] for m in model_list.uncensored()]


def tags(*names, size=5):
    return [{"name": n, "size": size * GIB, "capabilities": ["completion"], "details": {"family": "x", "parameter_size": "8B"}} for n in names]


def pc(ram, vram=0):
    return {"ram_total": ram * GIB, "gpus": [{"kind": "discrete", "vram_total": vram * GIB}] if vram else []}


# ------------------------------------------------------------------ the file

def test_the_list_is_one_data_file_with_the_fields():
    models = model_list.load()
    assert len({m["name"] for m in models}) == len(models)
    for m in models:
        assert {"name", "title", "size", "gpu_class", "purpose", "licence", "maker", "uncensored", "min_ram"} <= set(m), m["name"]
        assert m["gpu_class"] in model_list.GPU_CLASSES and m["purpose"] in model_list.PURPOSES
        assert model_fit.parse_size(m["size"]) > 0
    assert llm_service.RECOMMENDED_MODELS == model_list.recommended()
    assert not any(m["uncensored"] for m in llm_service.RECOMMENDED_MODELS)


def test_one_uncensored_model_for_every_graphics_card_from_8_gb_and_none_below():
    """The small one that was tested (20 Dec 2026) gave answers that can endanger life; the page says why there is none."""
    by_class = {m["gpu_class"]: m for m in model_list.uncensored()}
    assert set(by_class) == set(model_list.GPU_CLASSES) - {"none"}
    assert [by_class[c]["name"] for c in ("8", "12", "24")] == [
        "huihui_ai/gemma-4-abliterated:E4b-qat",
        "huihui_ai/gemma-4-abliterated:12b-qat", "huihui_ai/Qwen3.8-abliterated:27b-q4_K_M"]
    assert all(m["licence"] == "Apache-2.0" for m in by_class.values())


def test_every_uncensored_name_is_caught_by_the_pattern_of_the_pickers():
    for name in UNCENSORED:
        assert model_list.MODIFIED.search(name) and model_list.is_uncensored(name)
    assert not model_list.is_uncensored("dolphin3:8b")  # the exception that stays
    assert not model_list.is_uncensored("qwen3:8b")


def test_the_models_of_the_tiers_are_never_uncensored():
    for tier in model_fit.load_tiers():
        for name in [tier["text"], tier["vision"], *tier.get("text_also", []), *tier.get("vision_also", [])]:
            assert not model_list.is_uncensored(name), name


# ------------------------------------------------------------------ never picked by the program

@pytest.mark.parametrize("hw", [pc(8), pc(16, 8), pc(32, 12), pc(64, 24), pc(128, 48)])
def test_the_best_installed_model_is_never_an_uncensored_one(hw):
    for language in (None, "en", "de", "fa"):
        assert model_choice.best_chat_model(tags(*UNCENSORED), hw, language) is None
        assert model_choice.best_chat_model(tags(*UNCENSORED, "llama3.1:8b"), hw, language) == "llama3.1:8b"


def test_after_the_chosen_model_was_deleted_the_fallback_is_not_uncensored():
    installed = tags(*UNCENSORED, "mistral:7b")
    assert model_choice.for_request("qwen3:8b", installed, pc(32, 12)) == "mistral:7b"
    # only uncensored ones left: the answer is not moved to one of them
    assert model_choice.for_request("qwen3:8b", tags(*UNCENSORED), pc(32, 12)) == "qwen3:8b"


def test_a_model_chosen_by_the_user_is_used():
    for name in UNCENSORED:
        assert model_choice.for_request(name, tags(name, "mistral:7b"), pc(64, 24)) == name


@pytest.mark.parametrize("hw", [pc(8), pc(16, 8), pc(32, 12), pc(64, 24)])
def test_the_recommendation_never_names_an_uncensored_model(hw):
    sizes = {m["name"]: model_fit.parse_size(m["size"]) for m in model_list.all_models()}
    for language in (None, "en", "de", "es", "fr", "it", "tr", "zh", "ja", "ar", "fa"):
        rec = model_fit.recommendation(hw, sizes, language=language)
        assert not model_list.is_uncensored(rec["text"]["name"]) and not model_list.is_uncensored(rec["vision"]["name"])
        assert not model_list.is_uncensored((rec["text"].get("tool_model") or {}).get("name", ""))


def test_the_pictures_of_a_question_never_go_to_an_uncensored_model():
    seeing = lambda name: {"capabilities": ["completion", "vision"]}
    assert image_question.choose_model(None, [*UNCENSORED], seeing) is None
    assert image_question.choose_model(None, [*UNCENSORED, "gemma3:4b"], seeing) == "gemma3:4b"
    assert image_question.choose_model(UNCENSORED[0], [*UNCENSORED, "gemma3:4b"], seeing) == UNCENSORED[0]


def test_the_hub_never_calls_an_uncensored_model_recommended(monkeypatch):
    monkeypatch.setattr(model_fit, "detect_hardware", lambda *a, **k: pc(64, 24))
    monkeypatch.setattr(ollama_version, "installed", lambda: "0.31.0")
    monkeypatch.setattr(models_router.llm_service, "get_available_models", lambda: [])
    out = models_router.get_model_catalog()
    by_name = {m["name"]: m for m in out["catalog"]}
    assert out["gpu_class"] == "24"
    for name in UNCENSORED:
        assert by_name[name]["uncensored"] is True and by_name[name]["recommended"] is None
    assert [n for n in UNCENSORED if by_name[n]["fits_this_pc"]] == ["huihui_ai/Qwen3.8-abliterated:27b-q4_K_M"]
    # Ollama 0.31.0 is new enough for Gemma 4 (0.30.9) and too old for Qwen 3.8 (0.32.12)
    assert by_name["huihui_ai/gemma-4-abliterated:12b-qat"]["needs_ollama"] is None
    assert by_name["huihui_ai/Qwen3.8-abliterated:27b-q4_K_M"]["needs_ollama"] == "0.32.12"
    assert by_name["qwen3:8b"]["needs_ollama"] is None


def test_the_class_of_the_graphics_card():
    assert [model_list.gpu_class(h) for h in (pc(8), pc(16, 4), pc(16, 8), pc(16, 11), pc(32, 12), pc(32, 23), pc(64, 24))] == [
        "none", "none", "8", "8", "12", "12", "24"]


@pytest.mark.parametrize("mib, expected", [(6141, "none"), (8151, "8"), (8188, "8"), (12227, "12"), (12282, "12"),
                                           (16376, "12"), (20475, "12"), (24564, "24"), (24576, "24"), (32607, "24")])
def test_real_cards_report_a_little_less_than_is_written_on_them(mib, expected):
    assert model_list.gpu_class({"ram_total": 32 * GIB, "gpus": [{"kind": "discrete", "vram_total": mib * 1024 ** 2}]}) == expected


def test_a_pc_without_8_gb_of_graphics_memory_is_offered_none(monkeypatch):
    monkeypatch.setattr(ollama_version, "installed", lambda: "0.40.0")
    monkeypatch.setattr(models_router.llm_service, "get_available_models", lambda: [])
    started = []
    monkeypatch.setattr(llm_service.llm_service, "pull_model_stream", lambda name: started.append(name) or iter([]))
    for hw, offered in ((pc(8), False), (pc(32, 4), False), (pc(16, 8), True), (pc(64, 24), True)):
        monkeypatch.setattr(model_fit, "detect_hardware", lambda *a, hw=hw, **k: hw)
        listed = {m["name"]: m for m in models_router.get_model_catalog()["catalog"]}
        assert [listed[n]["offered"] for n in UNCENSORED] == [offered] * len(UNCENSORED)
        assert all("offered" not in m for m in listed.values() if not m.get("uncensored"))
        request = models_router.PullModelRequest(model_name=UNCENSORED[0], acknowledged_uncensored=True)
        if offered:
            assert models_router.pull_model(request).status_code == 200
        else:
            with pytest.raises(HTTPException) as e:
                models_router.pull_model(request)
            assert e.value.detail["code"] == "uncensored_needs_card" and not started


# ------------------------------------------------------------------ the second question and Ollama's version

def test_an_uncensored_model_is_not_installed_without_the_second_question(monkeypatch):
    monkeypatch.setattr(model_fit, "detect_hardware", lambda *a, **k: pc(64, 24))
    monkeypatch.setattr(llm_service.llm_service, "pull_model_stream", lambda name: iter(['{"status":"success"}\n']))
    monkeypatch.setattr(ollama_version, "installed", lambda: "0.40.0")
    with pytest.raises(HTTPException) as e:
        models_router.pull_model(models_router.PullModelRequest(model_name=UNCENSORED[0]))
    assert e.value.status_code == 400 and e.value.detail["code"] == "uncensored_not_acknowledged"
    # also when the name is typed in by hand
    with pytest.raises(HTTPException):
        models_router.pull_model(models_router.PullModelRequest(model_name="someone/qwen3-abliterated:8b"))
    ok = models_router.pull_model(models_router.PullModelRequest(model_name=UNCENSORED[0], acknowledged_uncensored=True))
    assert ok.status_code == 200


def test_a_model_for_a_newer_ollama_is_not_downloaded(monkeypatch):
    monkeypatch.setattr(model_fit, "detect_hardware", lambda *a, **k: pc(64, 24))
    called = []
    monkeypatch.setattr(llm_service.llm_service, "pull_model_stream", lambda name: called.append(name) or iter([]))
    monkeypatch.setattr(ollama_version, "installed", lambda: "0.17.1")
    resp = models_router.pull_model(models_router.PullModelRequest(model_name="huihui_ai/Qwen3.8-abliterated:27b-q4_K_M", acknowledged_uncensored=True))
    import asyncio

    async def read():
        return "".join([c if isinstance(c, str) else c.decode() async for c in resp.body_iterator])
    data = json.loads(asyncio.run(read()))
    assert data["code"] == ollama_version.TOO_OLD and data["need"] == "0.32.12" and data["have"] == "0.17.1" and called == []


def test_an_unknown_ollama_version_does_not_stop_the_download():
    assert ollama_version.refusal("huihui_ai/Qwen3.8-abliterated:27b-q4_K_M", have="") is None
    assert ollama_version.refusal("huihui_ai/Qwen3.8-abliterated:27b-q4_K_M", have="dev") is None
    assert ollama_version.refusal("huihui_ai/Qwen3.8-abliterated:27b-q4_K_M", have="0.32.12") is None
    assert ollama_version.older("0.9.0", "0.30.9") and not ollama_version.older("0.31.0", "0.30.9")


def test_ollamas_own_412_gets_the_same_code(monkeypatch):
    import requests

    class Resp:
        status_code = 412
        text = '{"error":"this model requires a newer version of Ollama"}'
        def raise_for_status(self):
            raise requests.exceptions.HTTPError("412 Client Error", response=self)
        def __enter__(self): return self
        def __exit__(self, *a): return False
    monkeypatch.setattr(llm_service.netguard, "post", lambda *a, **k: Resp())
    line = json.loads(next(llm_service.llm_service.pull_model_stream("x:1")))
    assert line["code"] == ollama_version.TOO_OLD
    # an error line inside a normal stream
    marked = json.loads(ollama_version.mark_too_old('{"error":"pull model manifest: 412: The model you are attempting to pull requires a newer version of Ollama"}'))
    assert marked["code"] == ollama_version.TOO_OLD
    assert "code" not in json.loads(ollama_version.mark_too_old('{"error":"disk full"}'))


# ------------------------------------------------------------------ the ranking

def test_qwen38_ranks_above_qwen35_and_unknown_newer_families_do_not_fall_below_old_ones():
    rules = json.loads(model_choice.Path(model_choice.__file__).resolve().parent.parent.joinpath("core", "model_ranking.json").read_text())
    import re
    score = lambda key: next(s for p, s in rules["text_rank"] if re.search(p, key))
    assert score("qwen3.8:27b qwen3") > score("qwen3.5:9b qwen35") > score("qwen3:8b qwen3")
    assert score("qwen3.9:30b qwen3") > score("qwen3:8b qwen3")      # an unknown newer minor version is not taken for old qwen3
    assert score("qwen3.9:30b qwen3") < score("qwen3.8:27b qwen3")
    assert not any(re.search(p, "qwen3-embedding:8b") for p, _ in rules["text_rank"])  # embedding models do not chat
    assert not any(re.search(p, "qwen4:8b qwen4") for p, _ in rules["text_rank"])  # qwen4 is not a default (it mixes languages)
    installed = tags("qwen3:8b", "qwen3.5:9b", "qwen3.8:27b", size=5)
    assert model_choice.best_chat_model(installed, pc(64, 24)) == "qwen3.8:27b"


# ------------------------------------------------------------------ only text models, and what our own test showed

@pytest.mark.parametrize("name", ["black-forest-labs/flux-uncensored", "someone/sdxl-nsfw", "x/wan2.2-video-uncensored", "x/whisper-unfiltered", "x/tts-uncensored"])
def test_a_generator_is_not_accepted_as_an_uncensored_entry(name):
    entry_ = {"name": name, "purpose": "chat", "uncensored": True}
    assert not model_list.is_text_model(entry_)
    with pytest.raises(ValueError):
        model_list.check([entry_])
    with pytest.raises(ValueError):  # also when it claims to be a text model by another word, or has another purpose
        model_list.check([{"name": "someone/abliterated-8b", "purpose": "pictures", "uncensored": True}])


def test_every_uncensored_entry_of_the_file_is_a_text_model_and_a_normal_generator_name_is_only_refused_when_uncensored():
    assert all(model_list.is_text_model(m) for m in model_list.uncensored())
    assert model_list.check([{"name": "x/flux-dev", "purpose": "pictures", "uncensored": False}])  # not uncensored: not this rule


def test_the_cards_say_what_our_test_showed_as_plain_facts():
    things = {"chat", "chat_only", "letters", "tools", "long_texts", "languages", "pictures"}
    for m in model_list.uncensored():
        assert {"measured", "facts", "good_for", "not_for"} <= set(m), m["name"]
        assert set(m["good_for"]) <= things and set(m["not_for"]) <= {"pictures"}
        if m["measured"] is None:
            assert m["facts"] == {} and m["good_for"] == [], m["name"]   # shown as "not measured yet", nothing invented
        else:
            assert m["measured"] == "2026-12-20" and m["facts"], m["name"]
            assert all(isinstance(v, (int, bool)) and not isinstance(v, str) for v in m["facts"].values())
    by = {m["name"]: m for m in model_list.uncensored()}
    e4b = by["huihui_ai/gemma-4-abliterated:E4b-qat"]
    assert e4b["not_for"] == ["pictures"] and e4b["facts"]["hard_print"] == 42
    assert by["huihui_ai/gemma-4-abliterated:12b-qat"]["facts"]["tools_passed"] == 63


def test_a_model_that_reads_scans_badly_is_not_offered_as_a_picture_model():
    for tier in model_fit.load_tiers():
        assert not any(model_list.is_uncensored(n) for n in [tier["vision"], *tier.get("vision_also", [])])
    assert all(m["purpose"] == "chat" for m in model_list.uncensored())
