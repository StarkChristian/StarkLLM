"""Hindi is one of the app's languages: the notices of a Hindi answer (the source chip, the photo note, the
corrections) are Hindi, as the Russian ones became Russian (test_russian_notice_language.py)."""
from app.services import answer_persona, current_info, image_notice
from app.services.chat_pipeline.answer_text import APP_LANGUAGES, notice_language
from app.services.language_wish import asked_languages


def test_hindi_is_an_app_language():
    assert "hi" in APP_LANGUAGES and len(APP_LANGUAGES) == 13
    assert set(current_info.APP_LANGUAGES) == set(APP_LANGUAGES)


def test_notices_of_a_hindi_question_are_hindi():
    # the language of a question is read by language_detect, which is not part of this test
    assert notice_language("इस पत्र में कौन सी तारीख़ें हैं और मुझे कितना भुगतान करना है?", "en") == "hi"
    assert notice_language("IBAN?", "hi-IN") == "hi"  # the interface language when the question says nothing
    assert notice_language("ok", "en", wished="Hindi") == "hi"


def test_every_app_language_has_its_own_image_notice():
    assert image_notice.text("hi", "a.png") != image_notice.text("en", "a.png")
    assert len({image_notice.text(code, "a.png") for code in APP_LANGUAGES}) == len(APP_LANGUAGES)


def test_a_hindi_answer_is_polite_like_the_app():
    from app.services.image_question import polite_rule
    assert '"आप"' in polite_rule("Hindi")


def test_a_language_wish_in_hindi():
    assert asked_languages("जवाब अंग्रेज़ी में लिखो।") == ["English"]
    assert asked_languages("इसका जर्मन में अनुवाद कीजिए।") == ["German"]
    assert asked_languages("कृपया हिंदी में जवाब दें") == asked_languages("आसान हिन्दी में समझाइए") == ["Hindi"]
    assert asked_languages("इसे फ़्रेंच और अंग्रेज़ी में लिखिए") == ["French", "English"]
    # no wish: an answer to a German letter, a question about letters, money to a German account
    assert asked_languages("जर्मन पत्र का जवाब दो") == []
    assert asked_languages("कौन से पत्र जर्मन में हैं?") == []
    assert asked_languages("जर्मन खाते में पैसे भेजो") == []
    # Hindi named in the other languages
    assert asked_languages("Write it in Hindi") == asked_languages("Responda em hindi") == ["Hindi"]
    assert asked_languages("Antworte auf Hindi") == ["Hindi"]


def test_a_standing_wish_and_a_name_in_hindi():
    assert answer_persona.standing_language("हमेशा हिन्दी में जवाब दो") == "hi"
    assert answer_persona.standing_language("अब से मुझे जर्मन में लिखें") == "de"
    assert answer_persona.standing_language("Always answer in Hindi") == "hi"
    assert answer_persona.standing_language("मकान मालिक को जर्मन में पत्र लिखो, हमेशा विनम्रता से") is None
    assert answer_persona.asked_call_me("मुझे प्रिया कहिए") == "प्रिया"
    assert answer_persona.asked_call_me("मुझे बस राहुल जी कहो।") == "राहुल जी"
    assert answer_persona.asked_call_me("मुझे कल फ़ोन करो") is None


def test_the_current_info_notice_of_a_hindi_question():
    for question in ("आज की ताज़ा ख़बरें क्या हैं?", "कल दिल्ली में मौसम कैसा रहेगा?", "डॉलर का भाव क्या है?",
                     "कल का मैच कौन जीता?"):
        assert current_info.detect(question) == "hi", question
    for question in ("शुक्रवार तक मुझे कौन सा बिल भरना है?", "बैंक के पत्र में क्या लिखा है?"):
        assert current_info.detect(question) is None, question
    assert current_info.TEXTS["hi"]["offline"].format(level=current_info.LEVEL_NAMES["hi"][0]).count("“ऑफ़लाइन”") == 1


def test_the_small_tables_of_the_engine_know_hindi():
    from app.services import ollama_restart, pasted_scam, search_service, tool_scope, web_page, weekday_calendar
    assert ollama_restart.NOTES["hi"].startswith("StarkLLM का Ollama से संपर्क नहीं हो सका") and set(ollama_restart.NOTES) == set(APP_LANGUAGES)
    assert pasted_scam.LABELS["hi"] == "आपके सवाल में दिया गया संदेश"
    assert weekday_calendar.LOCAL_WEEKDAYS["Hindi"].split()[2] == "बुधवार" and len(weekday_calendar.LOCAL_WEEKDAYS["Hindi"].split()) == 7
    assert web_page._OPEN["hi"] == "खोलें" and search_service._BRAVE_LANGUAGES["hi"] == "hi"
    assert tool_scope.is_automation_question("एक वर्कफ़्लो बनाओ जो हर सुबह ईमेल भेजे।")
    assert tool_scope.is_automation_question("यह काम ऑटोमेट करें") and not tool_scope.is_automation_question("इस पत्र का जवाब लिखो।")
