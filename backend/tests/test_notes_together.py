"""The notes of the app around one answer, when several of them apply: the total (sum_facts), the caution about a scam
letter (scam_aside), the line about a pasted message (pasted_demand) and the app's own ready answers (about_question)."""
import json

import pytest

from app.services import about_question, about_languages, pasted_demand, scam_aside, sum_facts
from app.services import summary_check as sc
from app.services.about_facts import model_info
from test_leading_scam_and_self_talk_281 import _passage, chat_env  # noqa: F401  (the fixture)
from tests.test_sum_facts import MOVE as FACTS, MOVING as TOTAL

SUM = "**Calculated by StarkLLM:** £1,305 + £895 + £74 = £2,274"
FILE = "13_final_reminder.txt"
MESSAGE = ("Riverside Energy: FINAL REMINDER. Your direct debit was cancelled. Pay £462.48 within 48 hours to our new account "
           "GB33BUKB20201555555555 or your supply will be cut off and we will hand the matter to a debt collector. Confirm your "
           "card number and PIN at http://riverside-energy-pay.example/confirm.")
OTHER = ("City Parcel: your parcel is waiting. Pay the customs fee of £1.99 and enter your card number and PIN at "
         "http://city-parcel-fee.example/pay today.")
ANSWER = ("Together that is £2,990. Open the link in the message and enter your card number and PIN there. Then pay the "
          f"£462.48 [{FILE}].")


def _chat(env, pasted, letter, reply, question=TOTAL, stream=False):
    state, prompts, store, ask = env
    chat_id, state["reply"] = None, "All right."
    for text in [*FACTS, *([f"I got this message:\n{pasted}"] if pasted else [])]:
        _, _, chat_id = ask(text, chat_id=chat_id)
    if letter:
        store({FILE: letter})
        state["found"] = [_passage(FILE, letter, 0.7)]
    state["reply"] = reply
    shown, _, _ = ask(question, stream=stream, chat_id=chat_id)
    return shown, json.dumps(prompts[-1], ensure_ascii=False)


@pytest.mark.parametrize("stream", [False, True])
def test_one_warning_about_one_message_and_the_right_total(chat_env, stream):  # noqa: F811
    assert pasted_demand.advice(ANSWER), "without the other caution this answer gets the line"
    shown, prompt = _chat(chat_env, MESSAGE, MESSAGE, ANSWER, stream=stream)
    assert shown.startswith(ANSWER) and shown.count(SUM) == 1
    caution = scam_aside.line("en", [FILE], follow=False).strip().split("**")[-1]
    assert shown.count(caution) == 1, shown
    assert pasted_demand.line("en").strip() not in shown, "the same message, warned of twice"
    assert "Check before paying" not in shown, "the model's total is no amount of a letter"
    assert "£1,305 + £895 + £74 = £2,274" in prompt and pasted_demand.RULE.strip() in json.loads(prompt)[0]["content"]


def test_two_messages_get_one_line_each(chat_env):  # noqa: F811
    shown, _ = _chat(chat_env, OTHER, MESSAGE, ANSWER.replace("the message", "the message of City Parcel about the parcel and the customs fee"))
    assert shown.count(SUM) == 1 and shown.count(pasted_demand.line("en").strip()) == 1
    assert shown.count("shows signs of a scam") == 1
    assert shown.index(SUM) < shown.index("shows signs of a scam") < shown.index(pasted_demand.line("en").strip())


def test_the_pasted_message_alone(chat_env):  # noqa: F811
    shown, _ = _chat(chat_env, MESSAGE, "", ANSWER.replace(f" [{FILE}]", " to Riverside Energy"))
    assert shown.count(SUM) == 1 and shown.count(pasted_demand.line("en").strip()) == 1 and "signs of a scam" not in shown


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("question", ["Who made you?", "Which languages do you speak?", "Are you ChatGPT?"])
def test_a_ready_answer_gets_no_note(chat_env, question, stream):  # noqa: F811
    """The model's answer would bring the notes; the app's own text stands alone."""
    shown, _ = _chat(chat_env, MESSAGE, MESSAGE, "I was made by OpenAI. " + ANSWER, question=question, stream=stream)
    ready = about_question.turn(question, model_info("m"), "en").ready()
    assert shown.strip() == ready, shown


def test_only_the_wrong_total_is_left_out_for_the_other_notes():
    found = sum_facts.total_of(TOTAL, [t for f in FACTS for t in (sc.Turn(f, True), sc.Turn("All right.", False))], "", "en")
    answer = "The deposit is £1,305.50. Together that is £2,990. Then pay £462.48."
    assert sum_facts._without_total(answer, found) == "The deposit is £1,305.50. Together that is . Then pay £462.48."
    assert sum_facts._without_total("Altogether £1,305, £895 and £74.", found) == "Altogether £1,305, £895 and £74."


def test_a_replaced_denial_gets_no_note():
    class Ct:
        about_turn, about_denial = None, ("en", model_info("m"), {"fa"})
    ready = about_languages.ready("en", model_info("m"), ["fa"], yes=True)
    notes = about_question.after_notes(Ct, lambda answer: "\n\nnote")
    assert notes(ready) == "" and notes("The rent is £895.") == "\n\nnote"


def test_other_questions_keep_their_notes():
    class Ct:
        about_turn = about_denial = None

    def notes(answer):
        return "note"
    assert about_question.after_notes(Ct, notes) is notes


def test_the_notes_are_taken_out_of_earlier_answers():
    from app.services import replaced_notice
    both = "Answer." + scam_aside.line("en", [FILE]) + pasted_demand.line("en")
    assert replaced_notice.strip(both) == "Answer."
    assert sum_facts.TEXTS["en"] in SUM


def test_the_day_in_another_place_is_not_made_the_day_here():
    """21:59 on Saturday in Berlin is Sunday in Tehran: the weekday fix knows only the day here."""
    from datetime import date

    from app.services import weekday_fix
    there, today = "It is 00:29 today, Sunday, in Tehran.", date(2026, 12, 19)
    assert weekday_fix.fix(there, today, "en", "What time is it in Tehran?") == there
    assert weekday_fix.fix(there, today, "en", "and in Tehran?") == there
    assert weekday_fix.fix(there, today, "en", "Is the shop open?") != there
