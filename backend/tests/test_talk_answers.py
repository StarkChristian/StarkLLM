"""Talk mode answers (services/talk_answers.py): with ChatRequest.talk the prompt ends with the rule for short,
speakable answers; without it nothing changes. backend/scenarios/run.py --talk holds answers to the same form."""
import asyncio
import os
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace as NS

os.environ.setdefault("SECRET_KEY", "tests-" + "0" * 58)

from app.services import answer_persona as ap  # noqa: E402
from app.services import talk_answers  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scenarios import questions, run  # noqa: E402


class _Ct:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return ""


def _prompt(talk, message="Wann muss ich die Nachzahlung an das Finanzamt leisten?"):
    from app.api import chat
    user = NS(profile_context=None, custom_instructions=None, answer_language=None, call_me=None)
    ct = _Ct(req=NS(message=message, language="de", workspace_id=1, use_web_search=False, extra_tools=None,
                    opens_pages=False, page=None, talk=talk),
             ws=NS(system_prompt=""), warnings=[], tool_result_turn=False, _chat_lang=None, current_user=user,
             _today=date(2026, 12, 25), scam=False, _tool_question="")
    ct.custom_instructions_section = ap.section(user)
    asyncio.run(chat._fit_prompt(ct))
    return ct.system_prompt


def test_the_request_knows_talk_mode_and_it_is_off_by_default():
    from app.api.chat import ChatRequest
    assert ChatRequest(workspace_id=1, message="Hallo").talk is False
    assert ChatRequest(workspace_id=1, message="Hallo", talk=True).talk is True


def test_talk_mode_ends_the_prompt_with_the_spoken_answer_rule():
    spoken = _prompt(True)
    assert spoken.rstrip().endswith(talk_answers.rule(True, "de").rstrip())
    assert "No tables, lists, headings" in spoken and talk_answers.NOT_A_PERSON in spoken
    assert '"Nein. Ich bin StarkLLM, ein Computerprogramm."' in spoken, "also in the interface language of the request"
    assert "write it in full as usual" in spoken


def test_without_talk_mode_the_prompt_is_as_before():
    assert "SPOKEN ANSWER" not in _prompt(False) and talk_answers.rule(False) == ""


def test_the_scenarios_hold_talk_answers_to_a_speakable_form():
    assert run.spoken("Sie müssen 412 Euro bis zum 15. Dezember 2026 zahlen.") == []
    assert "not speakable: table" in run.spoken("| Betrag | Datum |\n|---|---|\n| 412 | 15.12. |")
    assert "not speakable: list" in run.spoken("Zwei Dinge:\n- zahlen\n- Einspruch")
    assert "not speakable: heading" in run.spoken("## Antwort\nSie zahlen.")
    assert any(f.startswith("too long") for f in run.spoken("wort " * (run.TALK_WORDS + 1)))
    assert run.TALK_WORDS >= talk_answers.MAX_WORDS
    letter = {"id": "x", "keep_form": True, "must": []}
    assert run.check(letter, "- a list in a letter", [], talk=True) == ([], [])
    assert run.check({"id": "y", "must": []}, "- a list", [], talk=True)[0] == ["not speakable: list"]
    assert run.check({"id": "y", "must": []}, "- a list", [])[0] == []          # without --talk as before


def test_talk_only_questions_ask_whether_a_person_answers():
    talk = [q for q in questions.QUESTIONS if q.get("talk")]
    assert {q["lang"] for q in talk} == {"de", "en"}
    assert all(q["must"] and q["must_not"] for q in talk)


def test_asked_whether_a_person_answers_the_model_says_truthfully_that_it_is_a_program():
    """EU AI Act article 50 and its guidelines: a truthful answer when asked; the wording of the AI notices."""
    assert talk_answers.NOT_A_PERSON == "No. I am StarkLLM, a computer program."
    assert "Never say or suggest that you are a person" in talk_answers.RULE
    languages = {"ar", "de", "es", "fa", "fr", "it", "ja", "pt", "ru", "tr", "zh"}
    assert set(talk_answers.NOT_A_PERSON_IN) == languages
    for code, said in talk_answers.NOT_A_PERSON_IN.items():
        assert "StarkLLM" in said and said != talk_answers.NOT_A_PERSON, code
        assert f'In the interface language: "{said}"' in talk_answers.rule(True, code), code
    assert talk_answers.rule(True, "de-AT") == talk_answers.rule(True, "de")
    assert talk_answers.rule(True, "en") == talk_answers.rule(True, None) == talk_answers.RULE
    assert talk_answers.rule(False, "de") == ""
    computer = "\u0631\u0627\u06cc\u0627\u0646\u0647"      # Persian: the plain form, never followed by U+0654 or ZWNJ
    fa = talk_answers.NOT_A_PERSON_IN["fa"]
    at = fa.index(computer)
    assert fa[at + len(computer)] not in ("\u0654", "\u200c")


def test_talk_answers_keep_numbers_exact_and_take_them_from_the_right_letter():
    """Short answers drop no facts: IBANs, amounts and dates copied as written, and only from the letter asked about."""
    rule = talk_answers.rule(True, "de")
    assert "IBAN, amount, date, deadline" in rule and "character for character" in rule
    assert "never change, round or leave out a digit" in rule
    assert "only from the letter the question is about" in rule and "if none fits, say so" in rule
    assert "name each one" not in rule
