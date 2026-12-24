"""The payments overview names a likely scam in the answer's language, in every language of the app."""
from app.services.current_info import APP_LANGUAGES
from app.services.payments_overview import FRAUD_WORDS


def test_every_app_language_has_its_own_fraud_word():
    missing = [code for code in APP_LANGUAGES if code not in FRAUD_WORDS]
    assert missing == []
    english = [code for code in APP_LANGUAGES if code != "en" and FRAUD_WORDS[code] == FRAUD_WORDS["en"]]
    assert english == []
