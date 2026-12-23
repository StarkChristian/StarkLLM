"""The weekday of a day the question only points to (services/asked_weekday.py). MSI, 20 December 2026: 0 of 4 right.
All examples invented."""
from datetime import date

import pytest
from test_empty_answer import env, lines, text_of  # noqa: F401 - env is a fixture

from app.services import asked_weekday, weekday_calendar, weekday_fix

TODAY = date(2026, 12, 20)
DAY = date(2027, 4, 14)        # a Wednesday, 25 Farvardin 1406
# language: (what the user wrote, the question, a wrong answer, the right word)
CHATS = {
    "en": ("The roof repair starts on 14 April 2027.", "On which day of the week does the roof repair start?", "On a Saturday.", "Wednesday"),
    "de": ("Die Dachreparatur beginnt am 14. April 2027.", "An welchem Wochentag beginnt die Dachreparatur?", "An einem Samstag.", "Mittwoch"),
    "fr": ("La r\u00e9paration du toit commence le 14 avril 2027.", "Quel jour de la semaine commence la r\u00e9paration du toit ?", "Un samedi.", "mercredi"),
    "es": ("La reparaci\u00f3n del tejado empieza el 14 de abril de 2027.", "\u00bfQu\u00e9 d\u00eda de la semana empieza la reparaci\u00f3n del tejado?", "Un s\u00e1bado.", "mi\u00e9rcoles"),
    "it": ("La riparazione del tetto inizia il 14 aprile 2027.", "In che giorno della settimana inizia la riparazione del tetto?", "Di sabato.", "mercoled\u00ec"),
    "tr": ("\u00c7at\u0131 tamiri 14 Nisan 2027 tarihinde ba\u015fl\u0131yor.", "\u00c7at\u0131 tamiri haftan\u0131n hangi g\u00fcn\u00fc ba\u015fl\u0131yor?", "Cumartesi.", "\u00c7ar\u015famba"),
    "zh": ("\u5c4b\u9876\u7ef4\u4fee\u4ece2027\u5e744\u670814\u65e5\u5f00\u59cb\u3002", "\u5c4b\u9876\u7ef4\u4fee\u5f00\u59cb\u90a3\u5929\u662f\u661f\u671f\u51e0\uff1f", "\u661f\u671f\u516d\u3002", "\u661f\u671f\u4e09"),
    "ja": ("\u5c4b\u6839\u306e\u4fee\u7406\u306f2027\u5e744\u670814\u65e5\u306b\u59cb\u307e\u308a\u307e\u3059\u3002", "\u5c4b\u6839\u306e\u4fee\u7406\u306f\u4f55\u66dc\u65e5\u306b\u59cb\u307e\u308a\u307e\u3059\u304b\uff1f", "\u571f\u66dc\u65e5\u3067\u3059\u3002", "\u6c34\u66dc\u65e5"),
    "ar": ("\u064a\u0628\u062f\u0623 \u0625\u0635\u0644\u0627\u062d \u0627\u0644\u0633\u0642\u0641 \u0641\u064a 14 \u0623\u0628\u0631\u064a\u0644 2027.", "\u0641\u064a \u0623\u064a \u064a\u0648\u0645 \u0645\u0646 \u0627\u0644\u0623\u0633\u0628\u0648\u0639 \u064a\u0628\u062f\u0623 \u0625\u0635\u0644\u0627\u062d \u0627\u0644\u0633\u0642\u0641\u061f", "\u064a\u0648\u0645 \u0627\u0644\u0633\u0628\u062a.", "\u0627\u0644\u0623\u0631\u0628\u0639\u0627\u0621"),
    "fa": ("\u062a\u0639\u0645\u06cc\u0631 \u0633\u0642\u0641 \u06f2\u06f5 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u06f1\u06f4\u06f0\u06f6 \u0634\u0631\u0648\u0639 \u0645\u06cc\u200c\u0634\u0648\u062f.", "\u062a\u0639\u0645\u06cc\u0631 \u0633\u0642\u0641 \u0686\u0646\u062f\u0634\u0646\u0628\u0647 \u0634\u0631\u0648\u0639 \u0645\u06cc\u200c\u0634\u0648\u062f\u061f", "\u0634\u0646\u0628\u0647.", "\u0686\u0647\u0627\u0631\u0634\u0646\u0628\u0647"),
}


class _Plain:
    def feed(self, chunk):
        return chunk

    def finish(self):
        return ""


@pytest.mark.parametrize("code", sorted(CHATS))
def test_the_day_is_found_listed_and_put_right(code):
    said, question, wrong, right = CHATS[code]
    meant = asked_weekday.find(question, [said, "The cat is called Minka."], TODAY)
    assert meant == asked_weekday.Meant((DAY,), DAY)
    assert right in weekday_calendar.prompt_part(TODAY, question, asked_weekday.text(meant))
    assert right not in weekday_calendar.prompt_part(TODAY, question)
    assert right in weekday_fix.fix(wrong, TODAY, code, question, meant=meant.sure)
    stream = weekday_fix.wrap(_Plain(), TODAY, code, question, meant=meant.sure)
    assert right in "".join(stream.feed(c) for c in wrong) + stream.finish()


def test_it_points_to_the_exchange_before():
    meant = asked_weekday.find("And which weekday is that?", ["Our tenant is Mr Odum.", "Until when may I object?"], TODAY, "Until 14 April 2027.")
    assert meant.sure == DAY


def test_with_a_doubt_the_answer_stays():
    q = "On which day of the week does the roof repair start?"
    told = ["The roof repair starts on 14 April 2027.", "No, they come on 16 April 2027 now."]
    meant = asked_weekday.find(q, told, TODAY)
    assert set(meant.days) == {DAY, date(2027, 4, 16)} and meant.sure is None
    assert weekday_fix.fix("On a Friday.", TODAY, "en", q, meant=meant.sure) == "On a Friday."


@pytest.mark.parametrize("question", ["What weekday is tomorrow?", "What weekday is 3 May 2027?", "When does the roof repair start?"])
def test_questions_that_need_no_help(question):
    assert asked_weekday.find(question, ["The roof repair starts on 14 April 2027."], TODAY) == asked_weekday.NONE


def test_right_answers_and_other_dates_stay():
    for answer in ("On a Wednesday.", "It is either a Monday or a Tuesday.", "The invoice of 2 May 2027 is due on a Sunday."):
        assert weekday_fix.fix(answer, TODAY, "en", "which weekday?", meant=DAY) == answer


FARVARDIN = "\u06f2\u06f5 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u06f1\u06f4\u06f0\u06f6"
WED, SAT, SUN = "\u0686\u0647\u0627\u0631\u0634\u0646\u0628\u0647", "\u0634\u0646\u0628\u0647", "\u06cc\u06a9\u0634\u0646\u0628\u0647"


@pytest.mark.parametrize("between", ["", "\u06cc\u06a9 ", "\u0645\u0637\u0627\u0628\u0642 \u0628\u0627 ", "(14 \u0622\u0648\u0631\u06cc\u0644 2027) \u06cc\u06a9 ", "\u06cc\u06a9 **"])
@pytest.mark.parametrize("day", ["\u062c\u0645\u0639\u0647", "\u0633\u0647\u200c\u0634\u0646\u0628\u0647", SUN])
def test_a_persian_weekday_behind_its_date(between, day):
    end = "**" if between.endswith("**") else ""
    text = f"{FARVARDIN} {between}%s{end} \u0627\u0633\u062a."
    assert weekday_fix.fix(text % day, TODAY, "fa") == text % WED == weekday_fix.fix(text % WED, TODAY, "fa")


def test_a_bold_saturday_behind_one_is_no_sunday():
    assert weekday_fix.fix(f"{FARVARDIN} \u06cc\u06a9 **{SAT}** \u0627\u0633\u062a.", TODAY, "fa") == f"{FARVARDIN} \u06cc\u06a9 **{WED}** \u0627\u0633\u062a."


def test_the_weekday_of_today_is_not_the_one_asked_for():
    text = "I know that today is Sunday, but I cannot say it for 14 April 2027."
    assert weekday_fix.fix(text, TODAY, "en", "Which weekday is that?", meant=DAY) == text


@pytest.mark.parametrize("stream", [True, False])
def test_the_whole_chat(env, stream):  # noqa: F811
    ask, _, asked, replies, saved = env
    replies += [lines("Notiert."), lines("An einem Samstag.")]
    chat_id = int(ask("Die Dachreparatur beginnt am 14. April 2027.", tools=[]).headers["X-Chat-ID"])
    said = text_of(ask("An welchem Wochentag beginnt die Dachreparatur?", stream, chat_id, tools=[]), stream)
    assert said.strip() == "An einem Mittwoch."
    assert "14 April 2027 = Mittwoch" in asked[1]["messages"][0]["content"]


@pytest.mark.parametrize("question,code,answer", [
    ("Which weekday is Christmas?", "en", "Friday"), ("Which weekday is the Christmas party?", "en", "On a Friday."),
    ("Welcher Wochentag ist Heiligabend?", "de", "Donnerstag"), ("\u5723\u8bde\u8282\u662f\u661f\u671f\u51e0?", "zh", "\u661f\u671f\u4e94"),
    ("\u06a9\u0631\u06cc\u0633\u0645\u0633 \u0686\u0646\u062f\u0634\u0646\u0628\u0647 \u0627\u0633\u062a\u061f", "fa", "\u062c\u0645\u0639\u0647")])
def test_a_question_about_something_else_leaves_the_answer(question, code, answer):
    """An unrelated date in the chat made "Friday" for Christmas 2026 a "Wednesday" (review, 20 December 2026)."""
    meant = asked_weekday.find(question, ["Please remind me about 5 May 2027.", "The party for Ali is on 6 May 2027."], TODAY)
    assert meant.sure is None and weekday_fix.fix(answer, TODAY, code, question, meant=meant.sure) == answer


@pytest.mark.parametrize("question", [
    "And which weekday is that?", "Und welcher Wochentag ist das?", "\u90a3\u5929\u662f\u661f\u671f\u51e0?",
    "\u305d\u308c\u306f\u4f55\u66dc\u65e5\u3067\u3059\u304b?", "\u0622\u0646 \u0631\u0648\u0632 \u0686\u0647 \u0631\u0648\u0632\u06cc \u0627\u0632 \u0647\u0641\u062a\u0647 \u0627\u0633\u062a\u061f", "\u0648\u0623\u064a \u064a\u0648\u0645 \u0645\u0646 \u0627\u0644\u0623\u0633\u0628\u0648\u0639 \u0647\u0630\u0627\u061f"])
def test_a_question_that_names_nothing_means_the_date_before(question):
    assert asked_weekday.find(question, ["The roof repair starts on 14 April 2027."], TODAY).sure == DAY
