"""Hindi, second reading of the rules: number words in periods ("दस कार्य दिवस", "इक्कीस दिन"), a price that runs until
a day ("दर 31/12/2027 तक स्थिर रहेगी") and the ways of asking for an answer in a language ("क्या आप हिंदी में जवाब दे
सकते हैं?")."""
import pytest

from app.services import date_facts, date_tool
from app.services.dates_service import find_dates
from app.services.language_wish import asked_languages


@pytest.mark.parametrize("text, n", [
    ("दस कार्य दिवस", 10), ("दो कार्य दिवसों के भीतर", 2), ("एक कार्य दिवस", 1), ("पाँच कामकाजी दिन", 5),
    ("पांच कार्य दिवस", 5), ("दस वर्किंग डे", 10), ("पंद्रह कार्य दिवस", 15), ("इक्कीस कार्यदिवस", 21),
])
def test_hindi_number_words_in_working_days(text, n):
    # "दो" and "दस" have two characters: the short Latin words ("a", "un") stay out, the Hindi ones come in
    assert date_tool.working_periods(text) == [n]


@pytest.mark.parametrize("text, n", [
    ("तेरह दिन", 13), ("सोलह दिन", 16), ("उन्नीस दिन", 19), ("इक्कीस दिन", 21), ("पच्चीस दिन", 25),
    ("अट्ठाईस दिन", 28), ("उनतीस दिन", 29), ("उन्तीस दिन", 29), ("इकतीस दिन", 31), ("पैंतालीस दिन", 45),
])
def test_hindi_number_words_up_to_thirty_one(text, n):
    assert date_facts.periods(text) == [(n, "days")]


def test_latin_short_words_still_make_no_working_period():
    assert date_tool.working_periods("a working day") == []
    assert date_tool.working_periods("ten working days") == [10]


@pytest.mark.parametrize("sentence", [
    "आपकी बिजली की दर 31/12/2027 तक स्थिर रहेगी।",
    "प्रति यूनिट कीमत 31 दिसंबर 2027 तक तय है।",
    "यह मूल्य 31.12.2027 तक नहीं बदलेगा।",
    "आपका प्लान 31/12/2027 तक फ़िक्स्ड कीमत पर है।",
])
def test_a_hindi_price_lock_is_no_payment_deadline(sentence):
    assert [f.date for f in find_dates(f"ABC लिमिटेड\nदिनांक: 18.11.2026\n{sentence}")] == []


def test_a_hindi_payment_by_a_day_stays_a_deadline():
    found = find_dates("ABC लिमिटेड\nदिनांक: 18.11.2026\nकृपया ₹500 की राशि 31/12/2027 तक जमा करें।")
    assert [(f.date, f.kind) for f in found] == [("2027-12-31", "deadline")]


@pytest.mark.parametrize("message, wanted", [
    ("क्या आप हिंदी में जवाब दे सकते हैं?", ["Hindi"]),
    ("इसे अंग्रेज़ी में लिख सकते हैं?", ["English"]),
    ("मुझे जर्मन में जवाब चाहिए", ["German"]),
    ("कृपया हिंदी में जवाब दीजिए", ["Hindi"]),
    # a question about the letters in a language is no wish
    ("जर्मन में कौन से पत्र हैं, बताइए", []),
    ("मेरे पास जर्मन में कितने पत्र हैं, बताइए", []),
])
def test_hindi_ways_to_ask_for_a_language(message, wanted):
    assert asked_languages(message) == wanted
