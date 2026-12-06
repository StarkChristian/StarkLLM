"""The calendar the user chose for dates (Settings > Language & Locale)."""
from datetime import date

from app.services.payments_overview import CALENDAR, format_date

DAY = date(2026, 11, 30)


def test_a_persian_answer_has_the_solar_hijri_date_until_the_user_chooses_gregorian():
    assert "1405" in format_date(DAY, "fa") and "(2026/11/30)" in format_date(DAY, "fa")
    token = CALENDAR.set("gregory")
    try:
        assert format_date(DAY, "fa") == "2026/11/30"
        assert format_date(DAY, "de") == "30.11.2026"
    finally:
        CALENDAR.reset(token)
    assert "1405" in format_date(DAY, "fa")


def test_the_header_of_the_request_sets_the_calendar():
    from fastapi.testclient import TestClient

    from app.main import app

    seen = []

    @app.get("/api/v1/test-calendar")
    def seen_calendar():
        seen.append(CALENDAR.get())
        return {}

    route = app.router.routes[-1]
    try:
        client = TestClient(app, base_url="http://localhost")
        for value in ("gregory", "persian", None):
            client.get("/api/v1/test-calendar", headers={"X-StarkLLM-Calendar": value} if value else {})
    finally:
        app.router.routes.remove(route)
    assert seen == ["gregory", "auto", "auto"]
