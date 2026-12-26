"""Action cards for the letters people get most often (26 Dec 2026): an objection to a tax or Familienkasse decision
(Einspruch, § 355 AO), an objection to a decision of the job centre, a health insurance fund or another social office
(Widerspruch, § 84 SGG), and a landlord's request to agree to a higher rent (§ 558b BGB). Every day is counted so that
it can only be earlier than the law's, and every card names its day without telling the user to act."""
from datetime import date

from app.services import action_cards as ac
from app.services.action_cards import catalog, matcher, rules

D = date.fromisoformat
TODAY = D("2026-12-15")
NEW = ("de.ao.objection", "de.sgg.objection", "de.bgb.rent_increase")


def _facts(day):
    return {"letter": True, "date": {"value": day}, "sender": {"value": "Absender"}, "references": []}


def test_objection_month_counts_from_the_letter_date_and_shows_the_moved_day():
    # the law counts from the fourth day after posting (§ 122 Abs. 2 Nr. 1 AO, § 37 Abs. 2 SGB X): the letter date is
    # earlier. 1 Jan 2027 is a holiday (Friday): by law the last day moves to Monday 4 Jan
    r = rules.objection(letter_date=D("2026-12-01"))
    assert (r["due"], r["legal_due"], r["basis"]) == ("2027-01-01", "2027-01-04", "one_month")
    # no 29 Feb in 2027: the month ends on the 28th (§ 188 Abs. 3 BGB), a Sunday, moved to Monday 1 March
    r = rules.objection(letter_date=D("2027-01-29"))
    assert (r["due"], r["legal_due"]) == ("2027-02-28", "2027-03-01")
    # a typed arrival day counts only when the letter has no date: it never moves the day later
    assert rules.objection(letter_date=D("2026-12-01"), received=D("2026-12-09"))["due"] == "2027-01-01"
    r = rules.objection(received=D("2026-12-09"))
    assert (r["due"], r["basis"]) == ("2027-01-09", "one_month_received")
    assert rules.objection()["due"] is None


def test_rent_consent_runs_to_the_end_of_the_second_calendar_month():
    # § 558b Abs. 2 BGB: letter of 27 Nov 2026 -> end of January 2027 (a Sunday: by law Monday 1 Feb)
    r = rules.rent_consent(letter_date=D("2026-11-27"))
    assert (r["due"], r["legal_due"], r["basis"]) == ("2027-01-31", "2027-02-01", "two_months")
    # it arrived on 2 Dec: then the end of February
    assert rules.rent_consent(letter_date=D("2026-11-27"), received=D("2026-12-02"))["due"] == "2027-02-28"
    assert rules.rent_consent()["due"] is None


def test_each_card_names_its_day_neutrally_in_every_language():
    cards = catalog.cards()
    for cid in NEW:
        card = cards[cid]
        assert card["mode"] == "guide" and card["draft"] is None
        assert all(s["url"].startswith("https://www.gesetze-im-internet.de/") for s in card["sources"])
        for lang in catalog.LANGS:
            assert ac.labels(lang)[card["due_label"]] and ac.labels(lang)[card["due_label"] + "_today"], (cid, lang)
            assert "StarkLLM" in card["texts"][lang]["why"], (cid, lang)        # it never judges the case
    assert ac.labels("de")["tax_objection_due"].startswith("Letzter Tag für einen Einspruch (falls")
    assert ac.labels("de")["social_objection_due"].startswith("Letzter Tag für einen Widerspruch (falls")
    assert ac.labels("de")["rent_due"] == "Bedenkzeit bis"


def test_card_on_screen_carries_its_day_name_and_how_it_was_counted():
    cards = ac.build("Finanzamt Beispielstadt. Einkommensteuerbescheid 2025. Gegen diesen Bescheid ist der Einspruch "
                     "innerhalb eines Monats zulässig.", _facts("2026-12-01"), "de", TODAY)
    assert [c["id"] for c in cards] == ["de.ao.objection"]
    assert cards[0]["due_label"] == "tax_objection_due"
    assert cards[0]["deadline"]["due"] == "2027-01-01"
    assert cards[0]["deadline_text"] == catalog.text("de", "basis_one_month")
    # without a letter date the card asks for the day the letter arrived instead of guessing
    undated = ac.build("Finanzamt Beispielstadt. Einkommensteuerbescheid 2025. Gegen diesen Bescheid ist der Einspruch "
                       "zulässig.", {"letter": True}, "de", TODAY)
    assert undated[0]["missing"] == "received" and undated[0]["deadline"]["due"] is None


def test_social_offices_and_tax_offices_are_told_apart():
    social = "Beispiel Krankenkasse. Bescheid über Ihren Antrag. Gegen diesen Bescheid können Sie Widerspruch einlegen."
    assert matcher.situations(social) == ["social_decision"]
    tax_word_only = "Beispiel Krankenkasse. Bescheid über Ihren Antrag. Gegen diesen Bescheid ist der Einspruch zulässig."
    assert matcher.situations(tax_word_only) == []
    # a decision on the objection itself is the next step (court): no card
    assert matcher.situations("Jobcenter Beispielkreis. Widerspruchsbescheid. Der Widerspruch wird zurückgewiesen.") == []


def test_words_of_the_language_review():
    # Line D, 26 Dec 2026: es reclamación (Einspruch) / recurso (Widerspruch); fr recours, not opposition (that is the
    # word against a court judgment); ja 翌々月 for "the second calendar month after"
    cards = catalog.cards()
    assert "reclamación (Einspruch)" in cards["de.ao.objection"]["texts"]["es"]["do"]
    assert "un recurso (Widerspruch)" in cards["de.sgg.objection"]["texts"]["es"]["do"]
    assert "Un recours (Widerspruch)" in cards["de.sgg.objection"]["texts"]["fr"]["do"]
    assert not any("oposición" in v or "opposition" in v for c in cards.values() for lang in ("es", "fr")
                   for v in c["texts"][lang].values())
    assert "\u7FCC\u3005\u6708" in cards["de.bgb.rent_increase"]["texts"]["ja"]["do"]


def test_scope_of_the_agent_legal_check():
    # Line O, 26 Dec 2026: only offices whose decisions go to the social courts (§ 51 SGG, § 13 BEEG) get the
    # Widerspruch card; BAföG, Wohngeld and Unterhaltsvorschuss can have other rules. The rent card fits only a request
    # for consent under § 558 BGB, not an increase after modernisation (§ 559 BGB) or subsidised housing
    w = "Gegen diesen Bescheid können Sie innerhalb eines Monats Widerspruch einlegen."
    assert matcher.situations("Stadt Beispielstadt, Sozialamt. Bescheid über Hilfe zum Lebensunterhalt. " + w) == [
        "social_decision"]
    assert matcher.situations("Elterngeldstelle Beispielkreis. Bescheid über Elterngeld. " + w) == ["social_decision"]
    for other in ("Sozialamt Beispielstadt. Wohngeldbescheid. ", "Amt für Ausbildungsförderung. BAföG-Bescheid. ",
                  "Sozialamt Beispielstadt. Bescheid über Unterhaltsvorschuss. "):
        assert "social_decision" not in matcher.situations(other + w), other   # (BAföG may bring the fee card)
    up = ("Mieterhöhung auf die ortsübliche Vergleichsmiete. Wir bitten Sie, der Erhöhung zuzustimmen. ")
    assert matcher.situations(up) == ["rent_increase"]
    for other in ("Mieterhöhung nach § 559 BGB. Bitte stimmen Sie zu, die Zustimmung ist erbeten. ",
                  "Ihre Sozialwohnung: Mieterhöhung. Bitte stimmen Sie der Zustimmung zu. ",
                  "Mieterhöhung laut Staffelmiete ab 1. März. Ihre Zustimmung ist nicht nötig. ",
                  "Mieterhöhung wegen Indexmiete (Verbraucherpreisindex). Zustimmung nicht erforderlich. "):
        assert matcher.situations(other) == [], other
    cards = catalog.cards()
    for lang in catalog.LANGS:
        assert "Elterngeld" in cards["de.sgg.objection"]["texts"][lang]["do"], lang
        assert "BAföG" in cards["de.sgg.objection"]["texts"][lang]["do"], lang
        assert "§ 558 BGB" in cards["de.bgb.rent_increase"]["texts"][lang]["do"], lang
    assert "übernächsten Monats" in cards["de.bgb.rent_increase"]["texts"]["de"]["why"]
