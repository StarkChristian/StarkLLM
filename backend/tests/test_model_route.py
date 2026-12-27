"""The chat model chosen by the language of the message (services/model_route.py, section 5 of
docs/design/speed-and-routing-2.10.md): only among the PC's tier models of model_tiers.json, only installed ones, never
a cloud or uncensored model, only away from the tier's own model (never one the user picked or gemma3:4b they chat
with), and a chat keeps its model."""
import re
from types import SimpleNamespace

import pytest

from app.services import chat_settings, model_fit, model_route

GB = 1_000_000_000
SMALL_PC = {"ram_total": 8 * 1024 ** 3, "gpus": []}                       # tier "cpu"
CARD_12 = {"ram_total": 32 * 1024 ** 3, "gpus": [{"kind": "dedicated", "vram_total": 12 * 1024 ** 3}]}   # tier "gpu_12"
QWEN = {"name": "qwen3:4b-instruct", "size": int(2.5 * GB)}
GEMMA = {"name": "gemma3:4b", "size": int(3.3 * GB)}


@pytest.fixture(autouse=True)
def no_chats():
    model_route._chats.clear()
    yield
    model_route._chats.clear()


def choose(model, installed, language, hw=SMALL_PC, **kw):
    return model_route.choose(model, installed, hw, language, **kw)


def test_german_menus_and_a_persian_message_get_the_better_persian_writer_when_it_is_installed():
    assert choose("qwen3:4b-instruct", [QWEN, GEMMA], "fa") == "gemma3:4b"
    assert choose("qwen3:4b-instruct", [QWEN], "fa") == "qwen3:4b-instruct"           # never downloaded
    assert choose("qwen3:4b-instruct", [QWEN, GEMMA], "de") == "qwen3:4b-instruct"


def test_whoever_chats_with_gemma3_4b_keeps_it_in_every_language():
    """Owner's decision of 25 Dec 2026: a model the user has is never changed; routing only leaves the tier's own model."""
    for code in ("en", "ar", "ja", "de", "fa"):
        assert choose("gemma3:4b", [QWEN, GEMMA], code) == "gemma3:4b", code



@pytest.mark.parametrize("code", ["ar", "ja", "ja-JP"])
def test_arabic_and_japanese_stay_on_the_model_with_tools_on_a_small_pc(code):
    """Owner's decision of 25 Dec 2026 (model_tiers.json): the tier's own model writes them, so no routing away from it."""
    assert choose("qwen3:4b-instruct", [QWEN, GEMMA], code) == "qwen3:4b-instruct"
    assert model_route.missing_better("qwen3:4b-instruct", [QWEN], SMALL_PC, code) is None


@pytest.mark.parametrize("code", ["fa", "tr", "pt", "hi", "id", "ru"])
def test_the_languages_the_tier_gives_gemma3_4b_go_to_it_when_it_is_installed(code):
    assert choose("qwen3:4b-instruct", [QWEN, GEMMA], code) == "gemma3:4b"
    assert choose("qwen3:4b-instruct", [QWEN], code) == "qwen3:4b-instruct"           # never downloaded


PC_16 = {"ram_total": 16 * 1024 ** 3, "gpus": []}                          # tier "cpu" too, with room for an 8b model
QWEN_8 = {"name": "qwen3:8b", "size": int(5.2 * GB)}


def test_persian_without_gemma3_4b_gets_another_installed_model_that_writes_it():
    """Topol, 27 Dec 2026: qwen3:4b-instruct recalled 1 of 5 facts of a long Persian chat, the other models 5 of 5."""
    assert choose("qwen3:4b-instruct", [QWEN, QWEN_8], "fa", hw=PC_16) == "qwen3:8b"
    e4b = {"name": "gemma4:e4b", "size": 3 * GB}                          # fits well: before the tight 8b one
    assert choose("qwen3:4b-instruct", [QWEN, QWEN_8, e4b], "fa", hw=PC_16) == "gemma4:e4b"
    assert choose("qwen3:4b-instruct", [QWEN, QWEN_8, GEMMA], "fa", hw=PC_16) == "gemma3:4b"   # the tier's writer first


def test_persian_with_only_the_model_with_tools_keeps_it_and_gets_the_tip_never_a_download():
    assert choose("qwen3:4b-instruct", [QWEN], "fa") == "qwen3:4b-instruct"
    assert choose("qwen3:4b-instruct", [QWEN, QWEN_8], "fa") == "qwen3:4b-instruct"        # 8 GB: the 8b does not fit
    assert model_route.missing_better("qwen3:4b-instruct", [QWEN], SMALL_PC, "fa") == "gemma3:4b"


@pytest.mark.parametrize("other", ["dolphin3:8b", "huihui_ai/qwen3-abliterated:8b", "gpt-oss:20b-cloud", "llama3.2:3b"])
def test_never_an_uncensored_a_cloud_or_an_unmeasured_model_in_its_place(other):
    assert choose("qwen3:4b-instruct", [QWEN, {"name": other, "size": 2 * GB}], "fa", hw=PC_16) == "qwen3:4b-instruct"


def test_only_where_the_tier_model_is_poor_and_not_for_a_turn_with_tools():
    assert choose("qwen3:4b-instruct", [QWEN, QWEN_8], "de", hw=PC_16) == "qwen3:4b-instruct"
    assert choose("qwen3:4b-instruct", [QWEN, QWEN_8], "ar", hw=PC_16) == "qwen3:4b-instruct"
    g12 = {"name": "gemma3:12b", "size": int(8.1 * GB)}                   # no tools
    assert choose("qwen3:4b-instruct", [QWEN, g12], "fa", hw=PC_16, tools_needed=True) == "qwen3:4b-instruct"


def test_a_turn_with_tools_never_goes_to_a_model_whose_tools_were_not_measured():
    """model_languages.json: gemma4 has tools null (not measured). Second review, 27 Dec 2026."""
    g4 = {"name": "gemma4:12b", "size": int(8.1 * GB)}
    assert choose("qwen3:4b-instruct", [QWEN, g4], "fa", hw=PC_16) == "gemma4:12b"
    assert choose("qwen3:4b-instruct", [QWEN, g4], "fa", hw=PC_16, tools_needed=True) == "qwen3:4b-instruct"
    assert choose("qwen3:4b-instruct", [QWEN, g4], "fa", hw=PC_16, chat_id=9) == "gemma4:12b"
    assert choose("qwen3:4b-instruct", [QWEN, g4], "fa", hw=PC_16, chat_id=9, tools_needed=True) == "qwen3:4b-instruct"
    assert choose("qwen3:4b-instruct", [QWEN, g4], None, hw=PC_16, chat_id=9, tools_needed=True) == "qwen3:4b-instruct"
    big = {"ram_total": 64 * 1024 ** 3, "gpus": []}                       # still tier "cpu"
    q38 = {"name": "qwen3.8:27b", "size": 17 * GB}
    assert choose("qwen3:4b-instruct", [QWEN, q38, g4], "fa", hw=big) in ("qwen3.8:27b", "gemma4:12b")
    assert choose("qwen3:4b-instruct", [QWEN, q38, g4], "fa", hw=big, tools_needed=True) == "qwen3:4b-instruct"


def test_the_notice_and_the_tip_in_russian():
    line = model_route.notice("qwen3:4b-instruct", "gemma3:4b", "ru-RU")
    assert line.startswith("\u042d\u0442\u043e\u0442 \u043e\u0442\u0432\u0435\u0442") and "gemma3:4b" in line
    assert "\u041f\u041a" not in line                       # "computer", right on a PC and on a Mac
    assert model_route.hint("qwen3:4b-instruct", "gemma3:4b", "ru").startswith("\u0421\u043e\u0432\u0435\u0442:")


def test_a_model_the_user_picked_is_never_replaced():
    llama = {"name": "llama3.1:8b", "size": int(4.9 * GB)}
    assert choose("llama3.1:8b", [llama, QWEN, GEMMA], "fa") == "llama3.1:8b"


def test_tiers_without_a_language_list_keep_their_model():
    q8 = {"name": "qwen3:8b", "size": int(5.2 * GB)}
    assert choose("qwen3:8b", [q8, GEMMA], "fa", hw=CARD_12) == "qwen3:8b"


@pytest.mark.parametrize("bad", ["huihui_ai/qwen3-abliterated:4b", "gpt-oss:20b-cloud"])
def test_never_an_uncensored_or_a_cloud_model_even_if_a_tier_named_one(bad):
    tiers = [{"id": "cpu", "kind": "cpu", "ram_gb": 0, "text": "qwen3:4b-instruct", "vision": "gemma3:4b",
              "text_by_language": {"fa": bad}}]
    assert choose("qwen3:4b-instruct", [QWEN, {"name": bad, "size": 2 * GB}], "fa", tiers=tiers) == "qwen3:4b-instruct"


def test_a_turn_with_the_users_own_tools_keeps_a_model_with_tools():
    assert choose("qwen3:4b-instruct", [QWEN, GEMMA], "fa", tools_needed=True) == "qwen3:4b-instruct"


def test_the_setting_off_keeps_the_chosen_model():
    assert choose("qwen3:4b-instruct", [QWEN, GEMMA], "fa", enabled=False) == "qwen3:4b-instruct"
    assert chat_settings.clean({})["route_by_language"] is True
    assert chat_settings.clean({"route_by_language": False})["route_by_language"] is False


def test_a_chat_keeps_its_model_for_a_message_of_unknown_language_and_one_in_another_language():
    installed = [QWEN, GEMMA]
    assert choose("qwen3:4b-instruct", installed, "fa", chat_id=7) == "gemma3:4b"
    assert choose("qwen3:4b-instruct", installed, None, chat_id=7) == "gemma3:4b"      # "ok", "7:30"
    assert choose("qwen3:4b-instruct", installed, "en", chat_id=7) == "gemma3:4b"      # one English line
    assert choose("qwen3:4b-instruct", installed, "fa", chat_id=7) == "gemma3:4b"
    assert choose("qwen3:4b-instruct", installed, "en", chat_id=7) == "gemma3:4b"
    assert choose("qwen3:4b-instruct", installed, "en", chat_id=7) == "qwen3:4b-instruct"   # two in a row
    assert choose("qwen3:4b-instruct", installed, None, chat_id=8) == "qwen3:4b-instruct"   # a new chat, unknown


def test_the_routes_follow_model_tiers_json_without_code():
    tier = model_fit.choose_tier(SMALL_PC)
    assert tier["id"] == "cpu"
    for code, model in tier["text_by_language"].items():
        assert choose(tier["text"], [QWEN, GEMMA], code) == model
    assert set(model_route.tier_models(tier)) == {"qwen3:4b-instruct", "gemma3:4b"}


def _turn(message, wanted="qwen3:4b-instruct", settings="{}"):
    return SimpleNamespace(req=SimpleNamespace(message=message, language="de"), wanted_model=wanted,
                           current_user=SimpleNamespace(chat_settings=settings), chat_obj=SimpleNamespace(id=11),
                           _chat_lang=None, ext_tools=[], tool_result_turn=False, _notice_code="de")


def test_a_chat_question_is_routed_and_its_notice_names_both_models(monkeypatch):
    monkeypatch.setattr(model_fit, "detect_hardware", lambda: SMALL_PC)
    ct = _turn("\u0633\u0644\u0627\u0645\u060c \u0644\u0637\u0641\u0627\u064b \u0628\u0631\u0627\u06cc \u0635\u0627\u062d\u0628\u200c\u062e\u0627\u0646\u0647\u200c\u0627\u0645 \u0646\u0627\u0645\u0647\u200c\u0627\u06cc \u0628\u0646\u0648\u06cc\u0633\u06cc\u062f \u06a9\u0647 \u0627\u062c\u0627\u0631\u0647 \u0631\u0627 \u062f\u06cc\u0631\u062a\u0631 \u0645\u06cc\u200c\u067e\u0631\u062f\u0627\u0632\u0645.")
    ct.model_name = model_route.for_turn(ct, [QWEN, GEMMA])
    assert ct.model_name == "gemma3:4b" and ct.routed_from == "qwen3:4b-instruct"
    line = model_route.notice_line(ct)
    assert "gemma3:4b" in line and "qwen3:4b-instruct" in line and line.startswith("Diese Antwort kommt von")
    off = _turn("\u0633\u0644\u0627\u0645\u060c \u0644\u0637\u0641\u0627\u064b \u0628\u0631\u0627\u06cc \u0635\u0627\u062d\u0628\u200c\u062e\u0627\u0646\u0647\u200c\u0627\u0645 \u0646\u0627\u0645\u0647\u200c\u0627\u06cc \u0628\u0646\u0648\u06cc\u0633\u06cc\u062f \u06a9\u0647 \u0627\u062c\u0627\u0631\u0647 \u0631\u0627 \u062f\u06cc\u0631\u062a\u0631 \u0645\u06cc\u200c\u067e\u0631\u062f\u0627\u0632\u0645.", settings='{"route_by_language": false}')
    assert model_route.for_turn(off, [QWEN, GEMMA]) == "qwen3:4b-instruct" and off.routed_from is None


def test_a_chosen_model_that_is_not_installed_gets_that_notice_and_no_second_choice(monkeypatch):
    monkeypatch.setattr(model_fit, "detect_hardware", lambda: SMALL_PC)
    ct = _turn("Bitte schreiben Sie einen Brief an meinen Vermieter.", wanted="qwen3:14b")
    ct.model_name = model_route.for_turn(ct, [QWEN, GEMMA])
    assert ct.routed_from is None and ct.model_name != "qwen3:14b"
    assert "qwen3:14b" in model_route.notice_line(ct)


def test_the_notice_in_every_language():
    for code in model_route.TEXTS:
        line = model_route.notice("qwen3:4b-instruct", "gemma3:4b", code)
        assert "gemma3:4b" in line and "qwen3:4b-instruct" in line and "{" not in line
    fa = model_route.TEXTS["fa"]
    assert "\u0631\u0627\u06cc\u0627\u0646\u0647 " in fa and not re.search("\u0631\u0627\u06cc\u0627\u0646\u0647(\u0654|\u200c\u06cc)", fa)
    assert model_route.notice("a", "b", "fa").count("\u2066") == 2


# ------------------------------------------------------------------------------------------------ the one-time tip

def _hint_turn(message, settings="{}"):
    ct = _turn(message, settings=settings)
    saved = []
    ct.db = SimpleNamespace(commit=lambda: saved.append(ct.current_user.chat_settings))
    return ct, saved


PERSIAN = ("\u0633\u0644\u0627\u0645\u060c \u0644\u0637\u0641\u0627\u064b \u0628\u0631\u0627\u06cc \u0635\u0627\u062d\u0628\u0020"
           "\u062e\u0627\u0646\u0647 \u0646\u0627\u0645\u0647\u200c\u0627\u06cc \u0628\u0646\u0648\u06cc\u0633\u06cc\u062f \u06a9\u0647 "
           "\u0627\u062c\u0627\u0631\u0647 \u0631\u0627 \u062f\u06cc\u0631\u062a\u0631 \u0645\u06cc\u200c\u067e\u0631\u062f\u0627\u0632\u0645.")


RUSSIAN = "\u041d\u0430\u043f\u0438\u0448\u0438\u0442\u0435, \u043f\u043e\u0436\u0430\u043b\u0443\u0439\u0441\u0442\u0430, \u043f\u0438\u0441\u044c\u043c\u043e \u0430\u0440\u0435\u043d\u0434\u043e\u0434\u0430\u0442\u0435\u043b\u044e \u043e \u0442\u043e\u043c, \u0447\u0442\u043e \u044f \u0437\u0430\u043f\u043b\u0430\u0447\u0443 \u043f\u043e\u0437\u0436\u0435."


def test_a_better_writer_that_is_not_installed_is_named_once_and_never_downloaded(monkeypatch):
    """Russian: the tier's model is not poor in it, so the tip comes once per language and account."""
    import json
    monkeypatch.setattr(model_fit, "detect_hardware", lambda: SMALL_PC)
    ct, saved = _hint_turn(RUSSIAN)
    assert model_route.for_turn(ct, [QWEN]) == "qwen3:4b-instruct" and ct.route_hint == "gemma3:4b"
    ct.model_name = "qwen3:4b-instruct"
    line = model_route.notice_line(ct)
    assert line.startswith("Tipp:") and "gemma3:4b" in line and "nur einmal" in line and not model_route.repeating_tip(line)
    assert json.loads(saved[-1])["route_hints"] == ["ru"]
    again, _ = _hint_turn(RUSSIAN, settings=saved[-1])
    assert model_route.for_turn(again, [QWEN]) == "qwen3:4b-instruct" and again.route_hint is None
    again.model_name = "qwen3:4b-instruct"
    assert model_route.notice_line(again) == ""


def test_in_persian_and_turkish_the_tip_comes_in_every_new_chat_until_dont_show_again(monkeypatch):
    """Topol, 27 Dec 2026: qwen3:4b-instruct recalled 1 of 5 facts of a long Persian chat. One tip per chat (api/chat.py
    leaves it out of a chat that already holds it), never a download."""
    monkeypatch.setattr(model_fit, "detect_hardware", lambda: SMALL_PC)
    assert model_route.repeats("qwen3:4b-instruct", "fa") and model_route.repeats("qwen3:4b-instruct", "tr")
    assert not model_route.repeats("qwen3:4b-instruct", "ru") and not model_route.repeats("gemma3:4b", "fa")
    for _ in range(2):                                   # a new chat, then another
        ct, saved = _hint_turn(PERSIAN)
        assert model_route.for_turn(ct, [QWEN]) == "qwen3:4b-instruct" and ct.route_hint == "gemma3:4b"
        assert saved == []                               # not remembered as given
        ct.model_name = "qwen3:4b-instruct"
        line = model_route.notice_line(ct)
        assert "gemma3:4b" in line and "nur einmal" not in line and model_route.repeating_tip(line + "Der Brief.")
    off, _ = _hint_turn(PERSIAN, settings='{"route_tips": false}')
    assert model_route.for_turn(off, [QWEN]) == "qwen3:4b-instruct" and off.route_hint is None
    shown, _ = _hint_turn(PERSIAN, settings='{"route_tips": false}')
    assert model_route.for_turn(shown, [QWEN, GEMMA]) == "gemma3:4b"      # the setting stops the tip, not the routing


def test_the_window_offers_dont_show_again_only_under_that_tip_and_the_choice_stays():
    import json
    from app.api import chat_context
    user = SimpleNamespace(id=1, chat_settings="{}")
    db = SimpleNamespace(get=lambda model, uid: user, commit=lambda: None)
    tip = model_route.hint("qwen3:4b-instruct", "gemma3:4b", "fa", once=False) + "The letter."
    once = model_route.hint("qwen3:4b-instruct", "gemma3:4b", "ru") + "The letter."
    assert chat_context.route_tip({"text": tip}, user) == {"offer": True}
    assert chat_context.route_tip({"text": once}, user) == {"offer": False}
    assert chat_context.route_tip({}, user) == {"offer": False}
    assert chat_context.route_tip({"text": "A line about a scam letter.\n\n" + tip}, user) == {"offer": True}
    assert chat_context.put_route_tips({"show": False}, db, user)["route_tips"] is False
    assert chat_context.route_tip({"text": tip}, user) == {"offer": False}
    chat_context.put_settings({"auto_summary": False}, db, user)          # the Settings page keeps the choice
    assert json.loads(user.chat_settings)["route_tips"] is False
    assert chat_context.put_route_tips({"show": True}, db, user)["route_tips"] is True

@pytest.mark.parametrize("installed, settings", [([QWEN, GEMMA], "{}"), ([QWEN], '{"route_by_language": false}')])
def test_no_tip_when_the_better_writer_is_installed_or_the_switch_is_off(monkeypatch, installed, settings):
    monkeypatch.setattr(model_fit, "detect_hardware", lambda: SMALL_PC)
    ct, saved = _hint_turn(PERSIAN, settings=settings)
    model_route.for_turn(ct, installed)
    assert ct.route_hint is None and saved == []


def test_no_tip_for_a_model_the_user_picked_or_gemma3_4b():
    for model in ("llama3.1:8b", "gemma3:4b"):
        assert model_route.missing_better(model, [{"name": model, "size": 3 * GB}], SMALL_PC, "fa") is None


@pytest.mark.parametrize("code", sorted(model_route.HINTS))
def test_the_tip_is_in_every_language_and_leaves_the_answer_before_a_model_reads_it_again(code):
    from app.services import replaced_notice
    line = model_route.hint("qwen3:4b-instruct", "gemma3:4b", code)
    assert "gemma3:4b" in line and "qwen3:4b-instruct" in line
    assert replaced_notice.strip(line + "The letter.") == "The letter."
    routed = model_route.notice("qwen3:4b-instruct", "gemma3:4b", code)
    assert replaced_notice.strip(routed + "The letter.") == "The letter."
    again = model_route.hint("qwen3:4b-instruct", "gemma3:4b", code, once=False)
    assert again.strip() and len(again) < len(line) and line.startswith(again.rstrip())
    assert replaced_notice.strip(again + "The letter.") == "The letter."
    assert model_route.repeating_tip(again + "The letter.") and not model_route.repeating_tip(line + "The letter.")
    assert not model_route.repeating_tip("The letter.")
