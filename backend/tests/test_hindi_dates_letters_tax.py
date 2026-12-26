"""Hindi (hi, the 13th language of the app) in the date checks of answers, the reply letters and the package for the
tax advisor: a Hindi answer, letter or package is written in Hindi, not English, and Hindi dates ("14 दिसंबर 2026"),
months, weekdays and periods are read like those of the other languages. A Hindi word ends where its script ends: the
vowel signs are no letters for \\w, and the danda "।" ends the sentence."""
import re
from datetime import date
from decimal import Decimal

from app.services import (date_check, date_facts, date_roles, letter_periods, month_covered, payment_check,
                          relative_weekday, reply_letters as rl, source_weekdays, tax_pack, user_dates)

FACTS = {"type": {"value": "invoice"}, "date": {"value": "2026-12-01"}, "amounts": [{"value": "₹9,600"}],
         "references": [{"kind": "invoice_number", "value": "2026-118", "page": 1, "text": "बिल संख्या 2026-118"}],
         "sender": None, "dates": []}
TODAY = date(2026, 12, 21)  # a Monday
HINDI = re.compile("[\u0900-\u0963]")


# ---- reply letters -----------------------------------------------------------------------------------------------

def test_a_reply_letter_in_hindi_is_a_formal_hindi_letter():
    d = rl.draft("objection", FACTS, {1: ""}, {}, "2026-12-15", language="hi")
    text = d["text"]
    assert d["language"] == "hi" and d["language_from"] == "choice"
    assert "महोदय/महोदया," in text and "सादर," in text
    assert "विषय: आपत्ति – दिनांक 1 दिसंबर 2026 का आपका पत्र" in text
    assert "दिनांक 1 दिसंबर 2026 के ₹9,600 की राशि वाले आपके बिल पर यह मेरी आपत्ति है।" in text
    assert "बिल संख्या: 2026-118" in text and "15 दिसंबर 2026" in text
    assert "[आपका नाम]" in text and "Dear Sir" not in text and not re.search(r"[{}]", text)
    assert d["ai_note"] == "AI की मदद से बनाया गया (StarkLLM)"


def test_every_kind_of_reply_letter_has_a_hindi_body():
    for kind in rl.KINDS:
        body = rl.template_body(kind, "hi", FACTS)
        assert HINDI.search(body) and not re.search(r"[{}]", body) and body.rstrip().endswith(("।", "]")), kind
        assert not re.search("[\u0958-\u095f]", body), kind  # the dot below is its own character, as the app writes it
    assert rl.template_body("correction", "hi", FACTS).startswith("दिनांक 1 दिसंबर 2026 के ₹9,600 की राशि वाले आपके बिल में एक ग़लती है:")


def test_the_hindi_body_of_the_model_keeps_no_invented_date_or_time_limit():
    checked = rl.check_body("कृपया 30 दिन के अंदर भुगतान करें। मैं 15 जनवरी 2027 तक भुगतान कर दूँगा। "
                            "आपके ध्यान के लिए धन्यवाद।", "hi", "", [], ["2026-12-01"])
    assert checked == {"text": "आपके ध्यान के लिए धन्यवाद।", "removed": 2}
    assert rl.check_body("मैं आपके 1 दिसंबर 2026 के पत्र के संदर्भ में लिख रहा हूँ।", "hi", "", [], ["2026-12-01"])["removed"] == 0
    assert rl.month_number("मार्च") == 3 and rl.month_number("मई") == 5 and rl.month_number("março") == 3
    assert rl.month_number("फ़रवरी") == rl.month_number("फरवरी") == 2 and rl.month_number("दिसम्बर") == 12


# ---- the dates of an answer --------------------------------------------------------------------------------------

def test_hindi_dates_and_periods_are_read():
    assert date_facts.dates_in("आज 15 दिसंबर 2026 है; अंतिम तारीख़ 1 मार्च 2027 है।") == [date(2026, 12, 15), date(2027, 3, 1)]
    assert date_facts.stated_today("आज मंगलवार, 15 दिसंबर 2026 है। अवधि कब ख़त्म होगी?") == date(2026, 12, 15)
    assert date_facts.periods("नोटिस अवधि दो महीने, या एक महीना, 30 दिन, 3 हफ़्ते; चौदह दिन के अंदर") == [
        (2, "months"), (1, "months"), (30, "days"), (3, "weeks"), (14, "days")]


def test_the_corrections_after_a_hindi_answer_are_hindi():
    assert date_check.line("hi", date(2027, 2, 13)) == ("\n\n**सुधार:** आपके दस्तावेज़ों की तारीख़ों के अनुसार नोटिस अवधि का "
                                                       "आख़िरी दिन शनिवार, 13 फ़रवरी 2027 है।")
    assert date_check.weekday_line("अपॉइंटमेंट सोमवार, 12 जनवरी 2027 को है।", TODAY, "hi") == (
        "\n\n**सुधार:** 12 जनवरी 2027 को मंगलवार है।")
    assert date_check.weekday_line("15 जनवरी 2027 को बुधवार है।", TODAY, "hi") == "\n\n**सुधार:** 15 जनवरी 2027 को शुक्रवार है।"
    assert date_check.weekday_line("अंतिम तारीख़ शुक्रवार, 15 जनवरी 2027 है।", TODAY, "hi") == ""
    assert date_check.missing_line("31 जून 2027 तक भुगतान करें।", TODAY, "hi") == (
        "\n\n**सुधार:** 31 जून 2027 जैसी कोई तारीख़ नहीं है; जून में 30 दिन होते हैं।")
    assert date_check.local_notes("15 Bahman 1405 (= Sunday, 31 January 2027)", "Hindi") == (
        "15 Bahman 1405 (= रविवार, 31 जनवरी 2027)")
    assert date_check.strip("टेक्स्ट।\n\n**सुधार:** 12 जनवरी 2027 को मंगलवार है।") == "टेक्स्ट।"
    assert date_check.weekday_name(2, "hi") == "बुधवार"


def test_a_wrong_result_date_of_a_hindi_answer_is_found():
    assert date_check.wrong_date("नोटिस अवधि 20 फ़रवरी 2027 को ख़त्म होती है।", date(2027, 2, 13), "", TODAY,
                                 "अगर मैं आज अनुबंध रद्द करूँ, तो नोटिस अवधि कब ख़त्म होगी?") == date(2027, 2, 20)


def test_a_hindi_date_of_the_user_comes_back_with_its_month():
    said = ["मेरा डेंटिस्ट का अपॉइंटमेंट 3 अप्रैल 2027 को है। साथ क्या ले जाऊँ?"]
    assert user_dates.UserDates(said, [], "hi").fix("आपका डेंटिस्ट का अपॉइंटमेंट 3 मई 2027 को है। अपना कार्ड साथ ले जाएँ।") == (
        "आपका डेंटिस्ट का अपॉइंटमेंट 3 अप्रैल 2027 को है। अपना कार्ड साथ ले जाएँ।")
    other = "3 मई 2027 को बैंक बंद रहेगा।"  # another matter: the date stays
    assert user_dates.UserDates(said, [], "hi").fix(other) == other


def test_a_wrong_weekday_beside_today_in_hindi():
    # only "आज": "कल" is yesterday and tomorrow, "परसों" two days either way
    text = "आज शनिवार है, दुकान 9:00 बजे खुलती है।"
    (right, start, end), = relative_weekday.wrong(text, TODAY, "hi")
    assert right == 0 and text[start:end] == "शनिवार"
    assert relative_weekday.wrong("आज सोमवार है, दुकान 9:00 बजे खुलती है।", TODAY, "hi") == []
    assert relative_weekday.wrong("अगर आज शनिवार है, तो दुकान बंद है।", TODAY, "hi") == []
    assert relative_weekday.wrong("कल शनिवार है, दुकान बंद रहेगी।", TODAY, "hi") == []


def test_hindi_weekdays_of_web_pages():
    places = source_weekdays._places("सोमवार को बंद। शनिवार को खुला।")
    assert sorted(places.values()) == [0, 5]
    assert source_weekdays._places("मंगल ग्रह पर जीवन और बुध की कक्षा।") == {}  # the planets are no days


def test_a_question_about_a_hindi_month():
    assert month_covered.asked_month("अक्टूबर में मैंने कितना किराया दिया?") == (10, None, "gregorian")
    assert month_covered.asked_month("मार्च 2026 में मैंने कितना भुगतान किया?") == (3, 2026, "gregorian")
    assert month_covered.asked_month("3 मई 2026 को मैंने कितना भुगतान किया?") is None  # a day, not a month


# ---- periods of a letter and the roles of its dates ---------------------------------------------------------------

def test_a_period_counted_from_a_hindi_letter():
    # "Date:": the date line of a letter is read by dates_service, which is not part of this test
    text = ("[Document: notice.txt]\nDate: 20.11.2026\nइस नोटिस की तारीख़ से 60 दिन के अंदर आपत्ति दर्ज की जा सकती है। अगर "
            "आख़िरी दिन शनिवार या रविवार को पड़ता है, तो अवधि अगले कार्य दिवस तक बढ़ जाती है।")
    (period,) = letter_periods.found(text)
    assert (period.n, period.unit, period.end, period.letter_moves) == (60, "days", date(2027, 1, 19), True)
    assert letter_periods.counted_periods("वापसी: हम 30 दिन के अंदर सामान वापस लेते हैं।") == {(30, "days")}


def test_the_hindi_words_of_the_date_roles():
    for rule, text in ((date_roles.SIGNED, "अनुबंध पर हस्ताक्षर किए गए"), (date_roles.TERM, "न्यूनतम अवधि 12 महीने"),
                       (date_roles.RENEWAL, "अनुबंध का अपने आप नवीनीकरण"), (date_roles.RECURRING, "हर साल"),
                       (date_roles.ACT, "आवेदन करें")):
        assert rule.search(text), text
    assert not date_roles.SIGNED.search("हस्ताक्षरकर्ता का नाम")  # a longer word is another word
    assert date_roles.RANGE_END_HINDI.search("1 जनवरी 2027 से ") and not date_roles.RANGE_END_HINDI.search("1 जनवरी 2027 तक ")


# ---- the package for the tax advisor and amounts ------------------------------------------------------------------

def test_the_tax_package_in_hindi():
    assert tax_pack.lang_code("hi-IN") == "hi"
    assert tax_pack.folder_name("health", "hi") == "Health"  # files and folders of a package in Devanagari are English
    assert tax_pack.counted("hi", "made", 1, date="x") == "x को बनाया गया। दस्तावेज़: 1।"
    assert tax_pack.counted("hi", "made", 5, date="x") == "x को बनाया गया। दस्तावेज़: 5।"
    assert tax_pack.counted("hi", "left_duplicate", 2) == "डुप्लिकेट: 2"
    assert tax_pack._local_date("2026-03-05", "hi") == "05/03/2026" and tax_pack._local_number("12.50", "hi") == "12.50"
    assert tax_pack._money(Decimal("123456.5"), "hi") == "1,23,456.50"  # lakh grouping
    assert tax_pack._money(Decimal("12345678.9"), "hi") == "1,23,45,678.90" and tax_pack._money(Decimal("950"), "hi") == "950.00"
    assert tax_pack._RULE_RES["work"].search(tax_pack._fold("नवंबर की वेतन पर्ची"))
    assert tax_pack._RULE_RES["housing"].search(tax_pack._fold("मकान का किराया"))
    assert tax_pack.RECEIPT.search(tax_pack._fold("दुकान की रसीद"))


def test_rupee_amounts_with_lakh_grouping_are_read():
    assert list(payment_check._money("कुल राशि ₹1,25,000.50 है")) == list(payment_check._money("Total: INR 125,000.50")) == [(12500050, True, True)]
    assert list(payment_check._money("1,25,000 रुपये"))[0][0] == 12500000 and list(payment_check._money("₹2,00,000"))[0][0] == 20000000
    assert 20000000 in [cents for cents, _, _ in payment_check._money("2 लाख रुपये")]
