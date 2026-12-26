"""Who is who stays in a chat's summary, and the summary is written in the language of the user."""
import pytest

from app.services import summary_check as sc
from app.services import summary_language, summary_people
from app.services import summary_sections as sec

PEOPLE = [("I have old binoculars from my grandfather Anton.", "Anton"),
          ("Ich habe ein altes Fernglas von meinem Großvater Anton.", "Anton"),
          ("J'ai de vieilles jumelles de mon grand-père Antoine.", "Antoine"),
          ("Tengo unos prismáticos de mi abuelo Antonio.", "Antonio"),
          ("Ho un binocolo di mio nonno Antonio.", "Antonio"),
          ("Eski dürbün dedem Ahmet'ten kaldı.", "Ahmet"),
          ("望远镜是我爷爷叫王建国留给我的。", "王建国"),
          ("この双眼鏡は祖父の健一からもらいました。", "健一"),
          ("\u0647\u0630\u0627 \u0627\u0644\u0645\u0646\u0638\u0627\u0631 \u0645\u0646 \u062c\u062f\u064a \u0623\u0646\u0648\u0631 \u0648\u0647\u0648 \u0642\u062f\u064a\u0645.", "\u0623\u0646\u0648\u0631"),
          ("\u06cc\u06a9 \u062f\u0648\u0631\u0628\u06cc\u0646 \u0642\u062f\u06cc\u0645\u06cc \u0627\u0632 \u067e\u062f\u0631\u0628\u0632\u0631\u06af\u0645 \u0622\u0631\u0645\u0627\u0646 \u062f\u0627\u0631\u0645.", "\u0622\u0631\u0645\u0627\u0646")]


def _turns(*texts):
    from types import SimpleNamespace as N
    return sc.turns([N(role="user" if i % 2 == 0 else "assistant", content=t, sources=None, created_at=None) for i, t in enumerate(texts)])


def _checked(summary, *texts, old=""):
    return sc.checked(summary, old, _turns(*texts), 8192, 6000, list(texts[::2]))


@pytest.mark.parametrize("sentence,name", PEOPLE)
def test_the_sentence_about_a_person_comes_back_in_ten_languages(sentence, name):
    assert summary_people.names(sentence) == [name]
    out = _checked("GOALS:\n- learn about stars", sentence, "Fine.")
    assert sentence in sec.read(out)[sec.FACTS]
    again = _checked("GOALS:\n- learn about stars", "And planets too.", "Fine.", old=out)      # a later summary forgets it again
    assert sentence in sec.read(again)[sec.FACTS]


def test_a_name_the_summary_has_is_not_repeated():
    out = _checked("FACTS THE USER GAVE:\n- binoculars 7x50, a gift of grandfather Anton", PEOPLE[0][0], "Fine.")
    assert PEOPLE[0][0] not in out


@pytest.mark.parametrize("text", ["My mother and I travel on Monday.", "Is this from my brother Piotr?", "Mein Mann geht morgen zum Arzt.",
                                  "\u0627\u0645\u0631\u0648\u0632 \u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u0628\u0631\u0627\u06cc \u0645\u0627\u062f\u0631\u0645 \u0622\u0645\u062f.", "\u0644\u0637\u0641\u0627\u064b \u0633\u0631\u06cc \u0628\u0647 \u0645\u0627\u062f\u0631\u0645 \u0628\u0632\u0646\u062f."])
def test_no_person_is_made_of_other_words(text):
    out = _checked("GOALS:\n- plan the week", text, "Fine.")
    assert text not in out


def test_the_people_of_a_pasted_letter_are_not_the_users():
    sections = {}
    letter = "Dear neighbour, my brother Viktor will collect the money on Monday."
    turn = sc.Turn(f"This letter came today.\n{letter}", True, pasted=(letter,))
    assert summary_people.keep(sections, {}, [turn]) == 0
    assert summary_people.keep(sections, {}, [sc.Turn(letter, True, scam=True)]) == 0 and not sections


def test_a_replaced_figure_does_not_come_back_with_the_person():
    out = _checked("GOALS:\n- plan the month", "My husband Elias brings home 1,485 euros a month.", "Fine.",
                   "I was wrong: he brings home not 1,485 euros a month but 1,610 euros.", "Noted.")
    assert "my husband Elias" in out.replace("My", "my") and "Elias brings home 1,485" not in out


def test_the_request_ends_in_the_language_of_the_user():
    assert len(summary_language.LAST_LINE) == 13 and "português" in summary_language.LAST_LINE["Portuguese"]
    assert "по-русски" in summary_language.LAST_LINE["Russian"]
    assert "हिन्दी में" in summary_language.LAST_LINE["Hindi"]
    for name, line in summary_language.LAST_LINE.items():
        wish = summary_language.wish(name)
        assert name in wish and (name == "English" or wish.endswith(line))
        assert "do not translate it" in wish       # a translated old line made "view" of binoculars
    assert summary_language.wish(None) == "" and "Russian" in summary_language.wish("Russian")
