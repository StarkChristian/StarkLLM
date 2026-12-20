"""What time it is in another place (services/world_time.py): worked out by the program, never by the model.

19 Dec 2026, 21:59 in Berlin: "what time is it in Tehran?" was answered 23:45 with Iranian summer time. Arabic and Persian
script as escapes (docs/RULES.md, R2)."""
import json
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from app.services import current_info, world_time
from app.services.world_time import asked, read, section

from test_chat_pipeline_characterization import env  # noqa: F401 (the fixture)

BERLIN = ZoneInfo("Europe/Berlin")
EVENING = datetime(2026, 12, 19, 21, 59, tzinfo=BERLIN)
DATA = json.loads((Path(world_time.__file__).parent / "world_places.json").read_text(encoding="utf-8"))

YES = [
    "What time is it in Tehran?",
    "what's the time in new york right now",
    "What's the current time in Sydney?",
    "Wie spät ist es in Teheran?",
    "Wie viel Uhr ist es gerade in Tokio?",
    "Welche Uhrzeit haben wir in New York?",
    "Quelle heure est-il à Téhéran ?",
    "Il est quelle heure au Japon ?",
    "¿Qué hora es en Teherán?",
    "¿Qué hora es en la India ahora?",
    "Che ore sono a Teheran?",
    "Che ora è in Giappone?",
    "Tahran'da saat kaç?",
    "Şu an Tokyo'da saat kaç?",
    "\u0643\u0645 \u0627\u0644\u0633\u0627\u0639\u0629 \u0627\u0644\u0622\u0646 \u0641\u064a \u0637\u0647\u0631\u0627\u0646\u061f",
    "\u0645\u0627 \u0627\u0644\u0648\u0642\u062a \u0627\u0644\u0622\u0646 \u0641\u064a \u0627\u0644\u064a\u0627\u0628\u0627\u0646\u061f",
    "\u0627\u0644\u0627\u0646 \u062f\u0631 \u062a\u0647\u0631\u0627\u0646 \u0633\u0627\u0639\u062a \u0686\u0646\u062f\u0647\u061f",
    "\u0633\u0627\u0639\u062a \u0686\u0646\u062f \u0627\u0633\u062a \u062f\u0631 \u062a\u0648\u06a9\u06cc\u0648\u061f",
    "\u062f\u0631 \u0628\u0631\u0644\u06cc\u0646 \u0633\u0627\u0639\u062a \u0686\u0646\u062f \u0627\u0633\u062a\u061f",
    "德黑兰现在几点？",
    "东京几点了？",
    "現在、テヘランは何時ですか？",
    "今ニューヨークは何時？",
    "When it is 3 pm here, what time is it in Tokyo?",
    "If it's 15:00 in Tokyo, what time is it here?",
    "When it's 9 am in London, what time is it in Los Angeles?",
    "Wenn es hier 15 Uhr ist, wie spät ist es in Tokio?",
    "Wenn es in New York drei Uhr nachmittags ist, wie spät ist es dann hier?",
    "Quand il est 15h ici, quelle heure est-il à Tokyo ?",
    "Cuando aquí son las 3 de la tarde, ¿qué hora es en Tokio?",
    "Quando qui sono le 15, che ore sono a Tokyo?",
    "Burada saat 15:00 iken Tokyo'da saat kaç?",
    "\u0639\u0646\u062f\u0645\u0627 \u062a\u0643\u0648\u0646 \u0627\u0644\u0633\u0627\u0639\u0629 3 \u0645\u0633\u0627\u0621 \u0647\u0646\u0627\u060c \u0643\u0645 \u0627\u0644\u0633\u0627\u0639\u0629 \u0641\u064a \u0637\u0648\u0643\u064a\u0648\u061f",
    "\u0648\u0642\u062a\u06cc \u0627\u06cc\u0646\u062c\u0627 \u0633\u0627\u0639\u062a \u06f3 \u0628\u0639\u062f\u0627\u0632\u0638\u0647\u0631 \u0627\u0633\u062a\u060c \u062f\u0631 \u062a\u0648\u06a9\u06cc\u0648 \u0633\u0627\u0639\u062a \u0686\u0646\u062f \u0627\u0633\u062a\u061f",
    "这里下午三点的时候，东京是几点？",
    "ここが午後3時のとき、東京は何時ですか？",
    "How many hours ahead is Tokyo?",
    "What is the time difference between Berlin and New York?",
    "Wie groß ist der Zeitunterschied zu Teheran?",
    "Wie viele Stunden ist Tokio voraus?",
    "Quel est le décalage horaire avec Montréal ?",
    "¿Cuál es la diferencia horaria con México?",
    "Quante ore di differenza ci sono con il Brasile?",
    "Tahran ile saat farkı ne kadar?",
    "\u0643\u0645 \u0641\u0631\u0642 \u0627\u0644\u062a\u0648\u0642\u064a\u062a \u0628\u064a\u0646 \u0628\u0631\u0644\u064a\u0646 \u0648\u0637\u0647\u0631\u0627\u0646\u061f",
    "\u0627\u062e\u062a\u0644\u0627\u0641 \u0633\u0627\u0639\u062a \u0628\u0631\u0644\u06cc\u0646 \u0648 \u062a\u0647\u0631\u0627\u0646 \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f",
    "柏林和北京的时差是多少？",
    "ベルリンと東京の時差は？",
    "What time is it in the US?",
    "What time is it in Timbuktu?",
    "What time is it?",
    "Wie spät ist es?",
    "\u0633\u0627\u0639\u062a \u0686\u0646\u062f \u0627\u0633\u062a\u061f",
    "What time is it in Amman, Jordan?",
    "\u0643\u0645 \u0627\u0644\u0633\u0627\u0639\u0629 \u0641\u064a \u0639\u0645\u0627\u0646\u061f",
    "What time is it here when it is 15:00 in Tokyo?",
    "Wie spät ist es hier, wenn es in Tokio 15 Uhr ist?",
    "Quelle heure est-il ici quand il est 15h à Tokyo ?",
    "¿Qué hora es aquí cuando en Tokio son las 15:00?",
    "Che ore sono qui quando a Tokyo sono le 15?",
    "Tokyo'da saat 15:00 iken burada saat kaç?",
    "\u0643\u0645 \u0627\u0644\u0633\u0627\u0639\u0629 \u0647\u0646\u0627 \u0639\u0646\u062f\u0645\u0627 \u062a\u0643\u0648\u0646 \u0627\u0644\u0633\u0627\u0639\u0629 15:00 \u0641\u064a \u0637\u0648\u0643\u064a\u0648\u061f",
    "\u0648\u0642\u062a\u06cc \u062f\u0631 \u062a\u0648\u06a9\u06cc\u0648 \u0633\u0627\u0639\u062a \u06f1\u06f5 \u0627\u0633\u062a\u060c \u0627\u06cc\u0646\u062c\u0627 \u0633\u0627\u0639\u062a \u0686\u0646\u062f \u0627\u0633\u062a\u061f",
    "东京下午三点的时候，这里是几点？",
    "東京が午後3時のとき、ここは何時ですか？",
    "What's the time in Tehran, and what day is it there?",
    "Can you tell me the time in Berlin?",
    "do you know what time it is in LA right now",
    "Mama lebt in Teheran, wie spät ist es dort gerade?",
    "Wie viel Uhr haben die gerade in Los Angeles?",
    "Wie viel Uhr ist es in Teheran und in Tokio?",
    "Quelle est l'heure actuelle à New York ?",
    "Combien d'heures de différence entre Paris et Tokyo ?",
    "¿Cuántas horas de diferencia hay con Tokio?",
    "¿Cuántas horas más hay en Madrid?",
    "Quante ore avanti è Tokyo?",
    "Che ora fanno adesso a New York?",
    "New York'ta şu anda saat kaç acaba?",
    "İran bizden kaç saat ileride?",
    "\u0643\u0645 \u0627\u0644\u0633\u0627\u0639\u0629 \u0627\u0644\u0622\u0646 \u0628\u062a\u0648\u0642\u064a\u062a \u0627\u0644\u0631\u064a\u0627\u0636\u061f",
    "\u0643\u0645 \u0633\u0627\u0639\u0629 \u064a\u062a\u0642\u062f\u0645 \u062a\u0648\u0642\u064a\u062a \u0637\u0648\u0643\u064a\u0648 \u0639\u0644\u064a\u0646\u0627\u061f",
    "\u0633\u0627\u0639\u062a \u062f\u0631 \u062a\u0647\u0631\u0627\u0646 \u0686\u0646\u062f \u0627\u0633\u062a\u061f",
    "\u0627\u0644\u0627\u0646 \u0633\u0627\u0639\u062a \u062a\u0647\u0631\u0627\u0646 \u0686\u0646\u062f\u0647\u061f",
    "\u062a\u0647\u0631\u0627\u0646 \u0686\u0646\u062f \u0633\u0627\u0639\u062a \u062c\u0644\u0648\u062a\u0631 \u0627\u0632 \u0628\u0631\u0644\u06cc\u0646 \u0627\u0633\u062a\u061f",
    "\u0628\u0647 \u0648\u0642\u062a \u062a\u0647\u0631\u0627\u0646 \u0633\u0627\u0639\u062a \u0686\u0646\u062f \u0627\u0633\u062a\u061f",
    "东京比这里快几个小时？",
    "现在纽约时间是几点？",
    "東京はここより何時間進んでいますか？",
    "日本は今何時ですか",
    "ニューヨークの現在時刻を教えて",
    "Weißt du, wie spät es gerade in Tokio ist?",
]
NO = [
    "What time does the shop open in Paris?",
    "What time is the meeting in Paris?",
    "What time is the best time to visit Rome?",
    "What time should I leave for London?",
    "If the meeting in Paris is at 3 pm, what time should I leave?",
    "What is the best time to visit Japan?",
    "When does the train to Berlin leave?",
    "What's the time limit for my visa in Japan?",
    "Wann öffnet der Laden in Paris?",
    "Um wie viel Uhr öffnet der Laden in Paris?",
    "Um wie viel Uhr ist das Treffen in Berlin?",
    "Wie viel Uhr öffnet das Museum in Wien?",
    "Wie lange fliegt man nach Tokio?",
    "Wie viele Stunden dauert der Flug nach Tokio?",
    "À quelle heure ouvre le magasin à Paris ?",
    "À quelle heure est le vol pour Tokyo ?",
    "¿A qué hora abre la tienda en París?",
    "¿A qué hora es la reunión en Madrid?",
    "A che ora apre il negozio a Parigi?",
    "A che ora è il volo per Tokyo?",
    "Paris'te mağaza saat kaçta açılıyor?",
    "Paris uçağı saat kaçta kalkıyor?",
    "\u0645\u062a\u0649 \u064a\u0641\u062a\u062d \u0627\u0644\u0645\u062a\u062c\u0631 \u0641\u064a \u0628\u0627\u0631\u064a\u0633\u061f",
    "\u0641\u064a \u0623\u064a \u0633\u0627\u0639\u0629 \u064a\u0641\u062a\u062d \u0627\u0644\u0645\u062a\u062c\u0631 \u0641\u064a \u0628\u0627\u0631\u064a\u0633\u061f",
    "\u0645\u063a\u0627\u0632\u0647 \u062f\u0631 \u067e\u0627\u0631\u06cc\u0633 \u0633\u0627\u0639\u062a \u0686\u0646\u062f \u0628\u0627\u0632 \u0645\u06cc\u200c\u0634\u0648\u062f\u061f",
    "\u067e\u0631\u0648\u0627\u0632 \u062a\u0647\u0631\u0627\u0646 \u0633\u0627\u0639\u062a \u0686\u0646\u062f \u0627\u0633\u062a\u061f",
    "巴黎的商店几点开门？",
    "飞往东京的航班几点起飞？",
    "パリの店は何時に開きますか？",
    "東京行きの電車は何時に出ますか？",
    "会議は何時からですか？",
    "What is the capital of Iran?",
    "How much is the rent in Berlin?",
    "How many hours did I work in Berlin?",
    "Combien d'heures dure le vol pour Tokyo ?",
    "¿Cuántas horas dura el vuelo a Tokio?",
    "Quante ore dura il volo per Tokyo?",
    "Tokyo uçuşu kaç saat sürüyor?",
    "\u067e\u0631\u0648\u0627\u0632 \u0628\u0647 \u062a\u0648\u06a9\u06cc\u0648 \u0686\u0646\u062f \u0633\u0627\u0639\u062a \u0637\u0648\u0644 \u0645\u06cc\u200c\u06a9\u0634\u062f\u061f",
    "飞东京要几个小时？",
    "東京まで何時間かかりますか？",
    "Wie spät darf ich in Berlin einchecken?",
    "What time was the letter sent from Vienna?",
    "Is it time to go to Spain?",
    "Write an email: the call with Tokyo is at 15:00.",
    "Wie spät darf ich kommen, wenn ich in Wien bin?",
    "Do you have time in Berlin tomorrow?",
    "Je pars à Paris à 15h, à quelle heure dois-je me lever ?",
    "Wie spät ist zu spät für die Kündigung?",
    "巴黎的会议是几点？",
    "",
]


def facts(question, now=EVENING, here=BERLIN, language="English"):
    return section(question, language, now, here)


def at(*when, zone=BERLIN):
    return datetime(*when, tzinfo=zone)


def test_the_question_of_the_report():
    text = facts("Wie sp\u00e4t ist es in Teheran?")
    assert "- here, now: 21:59 on Saturday, 19 December 2026 (UTC+1)." in text
    assert "- Tehran (Iran), now: 00:29 on Sunday, 20 December 2026, already the next day (UTC+3:30; no summer time" in text
    assert "2 hours 30 minutes ahead of here" in text


@pytest.mark.parametrize("question", YES)
def test_a_question_about_the_time_gets_the_fact(question):
    assert facts(question).startswith(world_time.HEAD)
    assert asked(question) and current_info.detect(question) is None  # no document search, no "no live information"


@pytest.mark.parametrize("question", NO)
def test_any_other_question_adds_nothing(question):
    assert facts(question) == "" and not asked(question)


@pytest.mark.parametrize("now, offset, apart", [
    (at(2026, 7, 1, 12), "UTC+3:30", "1 hour 30 minutes ahead of here"),     # summer time here, none in Iran since 2022
    (at(2027, 3, 27, 12), "UTC+3:30", "2 hours 30 minutes ahead of here"),   # the day before the clocks change here
    (at(2027, 3, 28, 12), "UTC+3:30", "1 hour 30 minutes ahead of here"),
    (at(2026, 10, 24, 12), "UTC+3:30", "1 hour 30 minutes ahead of here"),
    (at(2026, 10, 25, 12), "UTC+3:30", "2 hours 30 minutes ahead of here"),
])
def test_tehran_has_no_summer_time(now, offset, apart):
    line = [x for x in facts("What time is it in Tehran?", now).splitlines() if x.startswith("- Tehran")][0]
    assert offset in line and "no summer time" in line and apart in line


@pytest.mark.parametrize("now, apart", [
    (at(2027, 3, 13, 12), "6 hours behind here"),
    (at(2027, 3, 14, 12), "5 hours behind here"),    # changed there (14 March), not yet here (28 March)
    (at(2027, 3, 28, 12), "6 hours behind here"),
    (at(2026, 10, 25, 12), "5 hours behind here"),   # changed here (25 October), not yet there (1 November)
    (at(2026, 11, 1, 12), "6 hours behind here"),
])
def test_the_weeks_between_the_changes_of_two_countries(now, apart):
    assert f"; {apart}." in facts("What time is it in New York?", now)


def test_the_hour_of_the_change_itself():
    before, after = datetime(2027, 3, 28, 0, 59, tzinfo=timezone.utc), datetime(2027, 3, 28, 1, 0, tzinfo=timezone.utc)
    assert "01:59 on Sunday, 28 March 2027 (UTC+1)" in facts("What time is it in Tokyo?", before)
    assert "03:00 on Sunday, 28 March 2027 (UTC+2)" in facts("What time is it in Tokyo?", after)


def test_a_time_the_clocks_jump_over_and_one_that_comes_twice():
    gone = facts("When it is 2:30 here on 28 March 2027, what time is it in Tokyo?")
    assert "02:30 does not exist here on Sunday, 28 March 2027" in gone and "When it is" not in gone
    twice = facts("When it is 2:30 here on 31 October 2027, what time is it in Tokyo?")
    assert "UTC+2 (this time comes twice that night): Tokyo (Japan) 09:30" in twice
    assert "UTC+1 (this time comes twice that night): Tokyo (Japan) 10:30" in twice


def test_how_many_hours_ahead_also_after_the_next_change():
    text = facts("How many hours is New York behind?")
    assert "6 hours behind here" in text
    assert "After the clocks are changed on Sunday, 14 March 2027, New York (United States) is 5 hours behind here." in text
    both = facts("What is the time difference between London and Tokyo?")
    assert "- Tokyo (Japan) is 9 hours ahead of London (United Kingdom)." in both


@pytest.mark.parametrize("question, line", [
    ("When it is 3 pm here, what time is it in Tokyo?", "When it is 15:00 on Saturday, 19 December 2026 here: Tokyo (Japan) 23:00 on Saturday, 19 December 2026"),
    ("If it's 15:00 in Tokyo, what time is it here?", "When it is 15:00 on Sunday, 20 December 2026 in Tokyo (Japan): here 07:00 on Sunday, 20 December 2026"),
    ("What time is it here when it is 9 pm in New York?", "When it is 21:00 on Saturday, 19 December 2026 in New York (United States): here 03:00 on Sunday, 20 December 2026, already the next day"),
    ("When it's 9 am in London, what time is it in Los Angeles?", "in London (United Kingdom): Los Angeles (United States) 01:00 on Saturday"),
    ("What time is it in Tokyo when it is noon here?", "When it is 12:00 on Saturday, 19 December 2026 here: Tokyo (Japan) 20:00"),
])
def test_a_named_time(question, line):
    assert line in facts(question)


HERE_TO_TOKYO = [
    "When it is 3 pm here, what time is it in Tokyo?",
    "Wenn es hier 15 Uhr ist, wie spät ist es in Tokio?",
    "Quand il est 15h ici, quelle heure est-il à Tokyo ?",
    "Cuando aquí son las 3 de la tarde, ¿qué hora es en Tokio?",
    "Quando qui sono le 15, che ore sono a Tokyo?",
    "Burada saat 15:00 iken Tokyo'da saat kaç?",
    "\u0639\u0646\u062f\u0645\u0627 \u062a\u0643\u0648\u0646 \u0627\u0644\u0633\u0627\u0639\u0629 3 \u0645\u0633\u0627\u0621 \u0647\u0646\u0627\u060c \u0643\u0645 \u0627\u0644\u0633\u0627\u0639\u0629 \u0641\u064a \u0637\u0648\u0643\u064a\u0648\u061f",
    "\u0648\u0642\u062a\u06cc \u0627\u06cc\u0646\u062c\u0627 \u0633\u0627\u0639\u062a \u06f3 \u0628\u0639\u062f\u0627\u0632\u0638\u0647\u0631 \u0627\u0633\u062a\u060c \u062f\u0631 \u062a\u0648\u06a9\u06cc\u0648 \u0633\u0627\u0639\u062a \u0686\u0646\u062f \u0627\u0633\u062a\u061f",
    "这里下午三点的时候，东京是几点？",
    "ここが午後3時のとき、東京は何時ですか？",
]
TOKYO_TO_HERE = [
    "What time is it here when it is 15:00 in Tokyo?",
    "Wie spät ist es hier, wenn es in Tokio 15 Uhr ist?",
    "Quelle heure est-il ici quand il est 15h à Tokyo ?",
    "¿Qué hora es aquí cuando en Tokio son las 15:00?",
    "Che ore sono qui quando a Tokyo sono le 15?",
    "Tokyo'da saat 15:00 iken burada saat kaç?",
    "\u0643\u0645 \u0627\u0644\u0633\u0627\u0639\u0629 \u0647\u0646\u0627 \u0639\u0646\u062f\u0645\u0627 \u062a\u0643\u0648\u0646 \u0627\u0644\u0633\u0627\u0639\u0629 15:00 \u0641\u064a \u0637\u0648\u0643\u064a\u0648\u061f",
    "\u0648\u0642\u062a\u06cc \u062f\u0631 \u062a\u0648\u06a9\u06cc\u0648 \u0633\u0627\u0639\u062a \u06f1\u06f5 \u0627\u0633\u062a\u060c \u0627\u06cc\u0646\u062c\u0627 \u0633\u0627\u0639\u062a \u0686\u0646\u062f \u0627\u0633\u062a\u061f",
    "东京下午三点的时候，这里是几点？",
    "東京が午後3時のとき、ここは何時ですか？",
]


def test_a_named_time_in_every_language():
    assert len(HERE_TO_TOKYO) == len(TOKYO_TO_HERE) == 10
    for question in HERE_TO_TOKYO:
        assert "When it is 15:00 on Saturday, 19 December 2026 here: Tokyo (Japan) 23:00 on Saturday" in facts(question), ascii(question)
    for question in TOKYO_TO_HERE:
        assert "When it is 15:00 on Sunday, 20 December 2026 in Tokyo (Japan): here 07:00 on Sunday" in facts(question), ascii(question)


def test_three_oclock_is_given_for_night_and_afternoon():
    text = facts("When it is 3 o'clock here, what time is it in Tokyo?")
    assert "Tokyo (Japan) 11:00" in text and "Tokyo (Japan) 23:00" in text


def test_a_country_with_several_times_names_its_cities():
    text = facts("What time is it in the US?")
    for city in ("New York", "Chicago", "Denver", "Los Angeles"):
        assert f"- {city} (United States), now: " in text
    assert "several time zones" in text
    assert "several time zones" not in facts("What time is it in Spain?")
    assert read("Can you tell us what time it is?") is None or not read("Can you tell us what time it is?").places  # "us" is no country


def test_an_unknown_place_is_never_guessed():
    assert world_time.UNKNOWN in facts("What time is it in Timbuktu?") + "\n"


def test_here_is_the_zone_of_this_pc():
    text = section("What time is it in Tokyo?", "English", EVENING)
    offset = world_time._offset(EVENING.astimezone())
    assert f"({offset})." in text.splitlines()[1]


def test_every_place_has_a_zone_with_data_and_is_found_in_every_spelling():
    for code, country in DATA["countries"].items():
        assert country["zones"] and all(ZoneInfo(z) for z in country["zones"])
    assert len(DATA["countries"]) > 230 and len(DATA["cities"]) > 220
    for city in DATA["cities"]:
        assert ZoneInfo(city["zone"])
        for name in city["names"]:
            found = read(f"time difference: {name}")
            assert found and found.places, (city["en"], ascii(name))
            places = [p for p, _ in found.places]
            assert any(p.country == city["country"] for p in places), (city["en"], ascii(name))


def test_the_time_zone_data_is_a_requirement_of_its_own():
    """pandas brings tzdata on Windows only; the packages take what requirements.txt names."""
    root = Path(__file__).resolve().parents[1]
    assert "\ntzdata==" in (root / "requirements.txt").read_text(encoding="utf-8")


def test_the_chat_gives_the_model_the_time_and_nothing_to_other_questions(env):  # noqa: F811
    env["ask"]("What time is it in Tehran?", workspace="letters")
    sent = str(env["model"].calls[-1]["messages"])
    assert "WORLD TIME (worked out by StarkLLM" in sent and "Tehran (Iran), now: " in sent and world_time.REMINDER in sent
    env["ask"]("What time does the shop open in Paris?", workspace="letters")
    assert "WORLD TIME" not in str(env["model"].calls[-1]["messages"])


# a short follow-up directly after a question about the time
FOLLOW_UPS = [
    ("What time is it in Tehran?", "And in Tokyo?"),
    ("What time is it in Tehran?", "and what about Tokyo?"),
    ("What time is it in Tehran?", "Tokyo?"),
    ("What time is it in Tehran?", "ok, and in Tokyo right now?"),
    ("Wie spät ist es in Teheran?", "Und in Tokio?"),
    ("Wie spät ist es in Teheran?", "und wie ist es in Tokio?"),
    ("Wie spät ist es in Teheran?", "Und wie sieht es in Tokio aus?"),
    ("Quelle heure est-il à Téhéran ?", "Et à Tokyo ?"),
    ("Quelle heure est-il à Téhéran ?", "et pour Tokyo alors ?"),
    ("Quelle heure est-il à Téhéran ?", "Qu'en est-il de Tokyo ?"),
    ("¿Qué hora es en Teherán?", "¿Y en Tokio?"),
    ("¿Qué hora es en Teherán?", "¿Y en Tokio ahora?"),
    ("Che ore sono a Teheran?", "E a Tokyo?"),
    ("Che ore sono a Teheran?", "E invece a Tokyo?"),
    ("Tahran'da saat kaç?", "Peki Tokyo'da?"),
    ("Tahran'da saat kaç?", "Ya Tokyo?"),
    ("Tahran'da saat kaç?", "Tokyo'da peki?"),
    ("\u0643\u0645 \u0627\u0644\u0633\u0627\u0639\u0629 \u0641\u064a \u0637\u0647\u0631\u0627\u0646\u061f", "\u0648\u0641\u064a \u0637\u0648\u0643\u064a\u0648\u061f"),
    ("\u0643\u0645 \u0627\u0644\u0633\u0627\u0639\u0629 \u0641\u064a \u0637\u0647\u0631\u0627\u0646\u061f", "\u0648\u0645\u0627\u0630\u0627 \u0639\u0646 \u0637\u0648\u0643\u064a\u0648\u061f"),
    ("\u0643\u0645 \u0627\u0644\u0633\u0627\u0639\u0629 \u0641\u064a \u0637\u0647\u0631\u0627\u0646\u061f", "\u0648 \u0641\u064a \u0637\u0648\u0643\u064a\u0648 \u0627\u0644\u0622\u0646\u061f"),
    ("\u0633\u0627\u0639\u062a \u062f\u0631 \u062a\u0647\u0631\u0627\u0646 \u0686\u0646\u062f \u0627\u0633\u062a\u061f", "\u0648 \u062f\u0631 \u062a\u0648\u06a9\u06cc\u0648\u061f"),
    ("\u0633\u0627\u0639\u062a \u062f\u0631 \u062a\u0647\u0631\u0627\u0646 \u0686\u0646\u062f \u0627\u0633\u062a\u061f", "\u062a\u0648\u06a9\u06cc\u0648 \u0686\u06cc\u061f"),
    ("\u0633\u0627\u0639\u062a \u062f\u0631 \u062a\u0647\u0631\u0627\u0646 \u0686\u0646\u062f \u0627\u0633\u062a\u061f", "\u0648 \u062a\u0648\u06cc \u062a\u0648\u06a9\u06cc\u0648 \u0686\u0637\u0648\u0631\u061f"),
    ("德黑兰现在几点？", "那东京呢？"),
    ("德黑兰现在几点？", "东京呢？"),
    ("德黑兰现在几点？", "那在东京呢？"),
    ("テヘランは今何時ですか？", "東京は？"),
    ("テヘランは今何時ですか？", "では、東京は？"),
    ("テヘランは今何時ですか？", "じゃあ東京はどうですか？"),
]


@pytest.mark.parametrize("question, follow_up", FOLLOW_UPS)
def test_a_short_follow_up_asks_for_the_time_in_another_place(question, follow_up):
    text = section(follow_up, "English", EVENING, BERLIN, before=["Hello", question])
    assert "- Tokyo (Japan), now: 05:59 on Sunday, 20 December 2026, already the next day" in text and "Tehran" not in text
    assert asked(follow_up, [question]) and current_info.detect(follow_up) is None
    assert not section(follow_up, "English", EVENING, BERLIN)
    assert not section(follow_up, "English", EVENING, BERLIN, before=[question, "Where is the cheapest flight?"])


NO_FOLLOW_UP = [
    "And in Tokyo, what can I visit?",
    "And the hotel in Tokyo?",
    "Is Tokyo big?",
    "What is Tokyo?",
    "And tomorrow in Tokyo?",
    "And why?",
    "And in the contract?",
    "Und das Wetter in Tokio?",
    "Wie ist Tokio?",
    "Et le vol pour Tokyo ?",
    "¿Y cuánto cuesta en Tokio?",
    "E il tempo a Tokyo?",
    "Peki Tokyo'da hava nasıl?",
    "\u0648 \u0647\u062a\u0644 \u062f\u0631 \u062a\u0648\u06a9\u06cc\u0648\u061f",
    "\u0648\u0627\u0644\u0641\u0646\u062f\u0642 \u0641\u064a \u0637\u0648\u0643\u064a\u0648\u061f",
    "那东京的天气呢？",
    "東京の天気は？",
]


@pytest.mark.parametrize("message", NO_FOLLOW_UP)
def test_a_new_question_after_the_time_is_no_follow_up(message):
    assert section(message, "English", EVENING, BERLIN, before=["What time is it in Tehran?"]) == ""


def test_a_follow_up_keeps_what_was_asked():
    def after(message, *before):
        return section(message, "English", EVENING, BERLIN, before=before)
    ahead = after("and in New York?", "When it is 3 pm here, what time is it in Tokyo?")
    assert "When it is 15:00 on Saturday, 19 December 2026 here: New York (United States) 09:00 on Saturday" in ahead and "Tokyo" not in ahead
    other = after("and in London?", "When it is 9 am in New York, what time is it in Tokyo?")
    assert "in New York (United States): London (United Kingdom) 14:00 on Saturday" in other
    assert "here 12:00" in after("and here?", "When it is 15:00 in Dubai, what time is it in Tokyo?")
    assert "Tokyo (Japan) is 14 hours ahead of New York (United States)" in after("and Tokyo?", "What is the time difference between New York and London?")
    row = after("and in Paris?", "What time is it in Tehran?", "and in Tokyo?", "and in Sydney?")
    assert "Paris (France), now: 21:59" in row and "Sydney" not in row
    both = after("and in Tokyo and London?", "What time is it in Tehran?")
    assert "Tokyo (Japan), now" in both and "London (United Kingdom), now" in both


def test_the_chat_knows_the_question_before_the_follow_up(env):  # noqa: F811
    chat = env["ask"]("What time is it in Tehran?", workspace="letters").json()["chat_id"]
    env["ask"]("And in Tokyo?", workspace="letters", chat_id=chat)
    sent = str(env["model"].calls[-1]["messages"])
    assert "Tokyo (Japan), now: " in sent and world_time.REMINDER in sent
    env["ask"]("Who wrote the last letter?", workspace="letters", chat_id=chat)
    env["ask"]("And in Tokyo?", workspace="letters", chat_id=chat)
    assert "WORLD TIME" not in str(env["model"].calls[-1]["messages"])
