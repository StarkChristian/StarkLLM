"""Action cards: open points of the second agent review (25 Dec 2026) moved to the safe side on 26 Dec 2026.

F1 the fee card describes who can apply instead of judging the user's own case; W13 the withdrawal card starts with
"if you want to withdraw"; D3 a referral card names the court day neutrally; F7 the fee draft is a cover letter for
the signed form; J3 a day counted back from the end of the job never moves later on screen. The points left for a lawyer are listed in docs/legal/lawyer-questions-action-cards.md.
"""
from datetime import date

from app.services import action_cards as ac
from app.services.action_cards import catalog, drafts, rules

D = date.fromisoformat
TODAY = D("2026-12-23")


def test_fee_card_says_who_can_apply_not_that_this_decision_is_enough():
    texts = catalog.cards()["de.rundfunk.exemption"]["texts"]
    assert set(texts) == set(catalog.LANGS)
    for lang, t in texts.items():
        assert "Grundsicherungsgeld" in t["do"] and "rundfunkbeitrag.de" in t["do"], lang
    assert "Mit diesem Bescheid" not in texts["de"]["do"]
    assert "Prüfen Sie auf rundfunkbeitrag.de, ob Ihre Leistung auf der Liste steht" in texts["de"]["do"]
    assert "With this benefit decision" not in texts["en"]["do"]


def test_referral_cards_have_a_neutral_name_for_the_court_day_in_every_language():
    for lang in catalog.texts():
        labels = ac.labels(lang)
        assert labels["refer_due"].strip() and labels["refer_due_today"].strip(), lang
        assert labels["refer_due"] != labels["do_by"], lang
    assert ac.labels("de")["refer_due"] == "Letzter Tag für eine Klage (falls Sie klagen wollen)"


def test_fee_draft_is_a_cover_letter_for_the_signed_form():
    text = drafts.broadcast_exemption({}, None, [], TODAY)
    assert "ausgefüllten und unterschriebenen Antrag" in text and "Formular von rundfunkbeitrag.de" in text
    assert "Anlagen: Antragsformular (unterschrieben), Kopie des Bescheids" in text
    assert "hiermit beantrage ich" not in text


def test_three_months_counted_back_never_show_a_later_day():
    # three months before Friday 2 April 2027 is Saturday 2 January 2027: whether that day moves is open, so the card
    # shows no later day, but on Monday 4 January it says "today is the last day" instead of "passed"
    r = rules.job_seeking(end=D("2027-04-02"), known=D("2026-12-01"))
    assert (r["due"], r["basis"], r["legal_due"]) == ("2027-01-02", "three_months", None)
    assert r["last_day"] == "2027-01-04"
    # the three days after learning of the end still move by § 26 Abs. 3 SGB X, shown as the later day
    r = rules.job_seeking(end=D("2027-01-31"), known=D("2026-12-23"))
    assert (r["due"], r["legal_due"]) == ("2026-12-26", "2026-12-28")


def test_withdrawal_card_starts_with_if_you_want_to_withdraw():
    # W13: the law is stated as before, but the card no longer reads like an instruction to withdraw
    texts = catalog.cards()["de.bgb.withdrawal"]["texts"]
    assert texts["de"]["do"].startswith("Wenn Sie widerrufen möchten: ")
    assert texts["en"]["do"].startswith("If you want to withdraw: ")
    assert "Es genügt, den Widerruf rechtzeitig abzusenden." in texts["de"]["do"]   # § 355 Abs. 1 Satz 5 BGB
