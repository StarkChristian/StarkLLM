"""A language pack download is tried again when the server is busy or the connection breaks, and never when the file
is missing or the app is fully offline (ocr_languages.fetch). No network: the network layer is replaced."""
import io

import pytest
import requests

from app.core import netguard
from app.services import ocr_languages as L

URL = "https://example.invalid/fra.traineddata"


def _answer(status, body=b"pack"):
    resp = requests.Response()
    resp.status_code = status
    resp.raw = io.BytesIO(body)
    resp.url = URL
    return resp


@pytest.fixture()
def server(monkeypatch):
    """The answers the 'server' gives, one per try: a status code or an exception to raise."""
    answers, asked = [], []

    def request(method, url, **kw):
        asked.append(url)
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return _answer(a)

    monkeypatch.setattr(L.netguard, "request", request)
    return answers, asked


def test_a_busy_server_is_asked_again_with_growing_waits(server):
    answers, asked = server
    answers += [503, requests.exceptions.ConnectionError("cut"), 502, 200]
    waits = []
    assert L.fetch(URL, sleep=waits.append) == b"pack"
    assert len(asked) == 4 and waits == [15.0, 30.0, 60.0]


def test_after_four_tries_the_last_error_is_given(server):
    answers, asked = server
    answers += [503, 503, 504, requests.exceptions.ReadTimeout("slow")]
    waits = []
    with pytest.raises(requests.exceptions.ReadTimeout):
        L.fetch(URL, sleep=waits.append)
    assert len(asked) == L.FETCH_TRIES == 4 and len(waits) == 3


@pytest.mark.parametrize("status", [404, 403, 400])
def test_a_missing_or_refused_file_is_not_asked_again(server, status):
    answers, asked = server
    answers += [status, 200]
    with pytest.raises(requests.exceptions.HTTPError):
        L.fetch(URL, sleep=lambda s: pytest.fail("waited although the file is not there"))
    assert len(asked) == 1


def test_fully_offline_is_not_asked_again(server):
    answers, asked = server
    answers += [netguard.OfflineBlocked("github.com", "ocr_language_pack"), 200]
    with pytest.raises(netguard.OfflineBlocked):
        L.fetch(URL, sleep=lambda s: pytest.fail("waited although fully offline"))
    assert len(asked) == 1


def test_one_good_answer_needs_no_wait(server):
    answers, asked = server
    answers += [200]
    assert L.fetch(URL, sleep=lambda s: pytest.fail("waited without an error")) == b"pack"
    assert asked == [URL]
