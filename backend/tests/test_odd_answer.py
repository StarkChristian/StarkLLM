"""An answer of one odd word, or an instruction that slipped out, is asked for once more (services/odd_answer.py).
MSI, 20 December 2026. All examples invented."""
from types import SimpleNamespace

import pytest
from test_empty_answer import env, lines, text_of  # noqa: F401 - env is a fixture

from app.services import odd_answer

ASK = {
    "en": "How much does the new boiler cost with tax?", "de": "Wie viel kostet der neue Kessel mit Steuer?",
    "fr": "Combien co\u00fbte la nouvelle chaudi\u00e8re avec la taxe ?", "es": "\u00bfCu\u00e1nto cuesta la caldera nueva con impuestos?",
    "it": "Quanto costa la nuova caldaia con le tasse?", "tr": "Yeni kazan vergiyle ne kadar?",
    "zh": "\u65b0\u9505\u7089\u542b\u7a0e\u591a\u5c11\u94b1\uff1f", "ja": "\u65b0\u3057\u3044\u30dc\u30a4\u30e9\u30fc\u306f\u7a0e\u8fbc\u307f\u3067\u3044\u304f\u3089\u3067\u3059\u304b\uff1f",
    "ar": "\u0643\u0645 \u062b\u0645\u0646 \u0627\u0644\u0645\u0631\u062c\u0644 \u0627\u0644\u062c\u062f\u064a\u062f \u0645\u0639 \u0627\u0644\u0636\u0631\u064a\u0628\u0629\u061f",
    "fa": "\u0642\u06cc\u0645\u062a \u062f\u06cc\u06af \u062a\u0627\u0632\u0647 \u0628\u0627 \u0645\u0627\u0644\u06cc\u0627\u062a \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f"}
ODD = {"en": "Archive", "de": "Archiv", "fr": "Archives", "es": "Archivo", "it": "Archivio", "tr": "Ar\u015fiv", "zh": "\u6863\u6848", "ja": "\u66f8\u5eab",
       "ar": "\u0623\u0631\u0634\u064a\u0641", "fa": "\u0628\u0627\u06cc\u06af\u0627\u0646\u06cc"}
GOOD = {"en": "Nothing.", "de": "Im M\u00e4rz.", "fr": "Gratuit", "es": "Nada", "it": "A marzo", "tr": "Hay\u0131r.", "zh": "\u661f\u671f\u4e00", "ja": "\u6708\u66dc\u65e5",
        "ar": "\u0627\u0644\u0627\u062b\u0646\u064a\u0646", "fa": "\u062f\u0648\u0634\u0646\u0628\u0647."}


@pytest.mark.parametrize("code", sorted(ASK))
def test_one_odd_word_for_an_amount(code):
    assert odd_answer.is_odd(ODD[code], ASK[code], ASK[code])
    assert not odd_answer.is_odd(GOOD[code], ASK[code], ASK[code])
    assert not odd_answer.is_odd(ODD[code], ASK[code], f"{ASK[code]} {ODD[code]}")      # the word is from the chat
    assert not odd_answer.is_odd("4.760", ASK[code], "")


@pytest.mark.parametrize("leak", [
    "(Translate the above into Persian for the user.)", "Sun\n\n(Translate the above into Persian ...)", "(\u00dcbersetze das Obige ins Persische)",
    "(Traduis le texte ci-dessus)", "(Traduce el texto anterior al persa)", "(Traduci il testo sopra)", "(Yukar\u0131daki metni \u00e7evir)",
    "\uff08\u8bf7\u7ffb\u8bd1\u4e0a\u8ff0\u5185\u5bb9\uff09", "\uff08\u4e0a\u8a18\u3092\u65e5\u672c\u8a9e\u306b\u7ffb\u8a33\u3059\u308b\uff09", "(\u062a\u0631\u062c\u0645 \u0627\u0644\u0646\u0635 \u0623\u0639\u0644\u0627\u0647)",
    "(\u0645\u062a\u0646 \u0628\u0627\u0644\u0627 \u0631\u0627 \u062a\u0631\u062c\u0645\u0647 \u06a9\u0646)"])
def test_an_instruction_is_no_answer(leak):
    assert odd_answer.is_odd(leak, "Who looks after the garden?")
    assert not odd_answer.is_odd(leak, "Give me a prompt that asks for a translation")


@pytest.mark.parametrize("answer,question", [
    ("Boiler room", "Where is the boiler?"), ("Archive", "Write one word for a store of old papers"), ("(see the letter of the landlord)", "When is the rent due?"),
    ("Dear Ms Hale, the boiler arrives on Friday and the fitter comes with it.", "Write a short message to Ms Hale"), ("", "How much?")])
def test_short_answers_that_are_answers(answer, question):
    assert not odd_answer.is_odd(answer, question)


def _run(answers, question, tool=False):
    """(what the user sees, the requests), for the streamed answer and the one in one piece"""
    out = []
    for way in ("streamed", "whole"):
        left, asked = [list(a) for a in answers], []
        ct = SimpleNamespace(req=SimpleNamespace(message=question), model_name="m", tool_result_turn=tool)

        def ask(messages):
            asked.append(messages)
            return iter(left.pop(0)) if way == "streamed" else {"message": {"content": "".join(left.pop(0))}}
        got = getattr(odd_answer, way)(ask, ct)([{"role": "user", "content": question}])
        out.append(("".join(got) if way == "streamed" else got["message"]["content"], len(asked)))
    assert out[0] == out[1]
    return out[0]


def test_asked_once_more_and_only_once():
    assert _run([["Arch", "ive"], ["It is 4,760 ", "with tax."]], ASK["en"]) == ("It is 4,760 with tax.", 2)
    assert _run([["Archive"], ["Archive"]], ASK["en"]) == ("Archive", 2)
    assert _run([["It ", "is 4,760 ", "with the ", "tax."]], ASK["en"]) == ("It is 4,760 with the tax.", 1)
    assert _run([["Archive"]], ASK["en"], tool=True) == ("Archive", 1)


def test_thoughts_are_shown_and_do_not_hide_an_odd_answer():
    ct = SimpleNamespace(req=SimpleNamespace(message=ASK["en"]), model_name="m", tool_result_turn=False)
    left = [["<th", "ink>hm", " so</think>", "Archive"], ["It costs 4,760."]]
    assert "".join(odd_answer.streamed(lambda m: iter(left.pop(0)), ct)([])) == "<think>hm so</think>It costs 4,760."


def test_a_tool_call_is_not_held():
    ct = SimpleNamespace(req=SimpleNamespace(message=ASK["en"]), model_name="m", tool_result_turn=False)
    pieces = odd_answer.streamed(lambda m: iter(["```tool_call", "\n{}"]), ct)([])
    assert next(pieces) == "```tool_call"


@pytest.mark.parametrize("stream", [True, False])
def test_the_chat_asks_once_more(env, stream):  # noqa: F811
    ask, _, asked, replies, saved = env
    replies += [lines("Archiv"), lines("Der Kessel kostet mit Steuer 4.760 Euro.")]
    r = ask("Wie viel kostet der neue Kessel mit Steuer?", stream, tools=[])
    assert text_of(r, stream).strip() == "Der Kessel kostet mit Steuer 4.760 Euro."
    assert len(asked) == 2 and asked[1]["messages"][-1]["content"] == odd_answer.NUDGE and asked[0]["messages"] == asked[1]["messages"][:-1]
    assert saved(int(r.headers["X-Chat-ID"]) if stream else r.json()["chat_id"])[-1].strip().startswith("Der Kessel")


@pytest.mark.parametrize("question,answers", [
    ("How many days? When?", "Twelve|Fifteen|Twenty-eight|Tomorrow|Next week|Done"), ("Wie viele? Wann?", "Zw\u00f6lf|Achtundzwanzig|Drei\u00dfig|Morgen|N\u00e4chste Woche"),
    ("Quand ?", "Demain|Douze"), ("\u00bfCu\u00e1ndo?", "Ma\u00f1ana|Veintiocho"), ("Quando?", "Domani|Ventotto"), ("Ne zaman?", "Yar\u0131n|Yirmi"),
    ("\u4ec0\u4e48\u65f6\u5019?", "\u660e\u5929|\u5341\u4e8c"), ("\u3044\u3064?", "\u660e\u65e5|\u6765\u9031"),
    ("\u0645\u062a\u0649\u061f \u0643\u0645\u061f", "\u063a\u062f\u0627\u064b|\u0639\u0634\u0631\u0648\u0646"), ("\u0686\u0646\u062f \u0646\u0641\u0631\u061f \u0686\u0647 \u0648\u0642\u062a\u061f", "\u062f\u0648\u0627\u0632\u062f\u0647|\u0641\u0631\u062f\u0627|\u0628\u06cc\u0633\u062a|\u0633\u0627\u0644 \u0622\u06cc\u0646\u062f\u0647")])
def test_numbers_and_days_in_words_are_answers(question, answers):
    for answer in answers.split("|"):
        assert not odd_answer.is_odd(answer, question), answer


def test_the_second_thoughts_are_not_shown_again():
    ct = SimpleNamespace(req=SimpleNamespace(message=ASK["en"]), model_name="m", tool_result_turn=False)
    left = [["<think>hm</think>", "Archive"], ["<thi", "nk>again", "</think>It ", "costs 4,760."]]
    assert "".join(odd_answer.streamed(lambda m: iter(left.pop(0)), ct)([])) == "<think>hm</think>It costs 4,760."
