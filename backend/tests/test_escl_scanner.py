"""The eSCL scanner client, the search for scanners and the scanner routes (docs/design/eyes.md, section 1).
Everything runs against the mock scanner of tests/escl_mock.py on 127.0.0.1: no network, no real device."""
import socket
import struct
import xml.etree.ElementTree as ET

import pytest

from app.core import netguard
from app.services import escl_client as C
from app.services import escl_discovery as D
from app.services.escl_client import Scanner, ScannerError
from tests.escl_mock import MockScanner


@pytest.fixture()
def net(tmp_path, monkeypatch):
    monkeypatch.setattr(netguard, "DATA_DIR", str(tmp_path / "net"))
    monkeypatch.delenv("STARKLLM_OFFLINE", raising=False)
    netguard.reset_for_tests()
    yield netguard
    netguard.reset_for_tests()


@pytest.fixture()
def mock(net, monkeypatch):
    monkeypatch.setattr(C, "ALLOW_THIS_PC", True)
    monkeypatch.setattr(C, "RETRY_SECONDS", 0.01)
    made = []

    def make(**kw):
        m = MockScanner(**kw)
        made.append(m)
        return m
    yield make
    for m in made:
        m.close()


def _settings(xml: bytes) -> dict:
    root = ET.fromstring(xml)
    out = {}
    for el in root.iter():
        tag = el.tag.split("}")[1]
        if el.text and el.text.strip():
            out[tag] = el.text.strip()
    return out


# --- addresses ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("host", ["192.168.1.40", "10.0.0.7", "172.16.3.2", "fe80::1", "[fd00::5]"])
def test_home_network_addresses_are_allowed(net, host):
    assert C.check_host(host) == host.strip("[]")


@pytest.mark.parametrize("host", ["8.8.8.8", "224.0.0.251", "0.0.0.0", "255.255.255.255", "127.0.0.1", "::1",
                                  "", "192.168.1.40/x", "user@192.168.1.4", "2001:4860::8888"])
def test_other_addresses_are_refused(net, host):
    with pytest.raises(ScannerError) as e:
        C.check_host(host)
    assert e.value.code == "not_home_network"


def test_a_name_counts_only_when_all_its_addresses_are_home_addresses(net, monkeypatch):
    monkeypatch.setattr(C, "_addresses", lambda h: {"printer": ["192.168.1.9"], "mixed.local": ["192.168.1.9", "8.8.4.4"]}.get(h, []))
    assert C.check_host("printer") == "printer"
    for name in ("mixed.local", "unknown.local"):
        with pytest.raises(ScannerError):
            C.check_host(name)


def test_this_pc_is_a_scanner_only_in_the_tests(net, monkeypatch):
    monkeypatch.setattr(C, "ALLOW_THIS_PC", True)
    assert C.check_host("127.0.0.1") == "127.0.0.1"


def test_mdns_multicast_counts_as_home_network_in_the_log(net):
    assert netguard.classify("224.0.0.251") == "lan"
    assert netguard.classify("ff02::fb") == "lan"
    assert netguard.classify("239.1.2.3") == "internet"


# --- what the scanner can do ----------------------------------------------------------------------------------
def test_capabilities_are_read(mock):
    caps = C.capabilities(mock().scanner())
    assert caps["make_and_model"] == "Mock ScanJet 1000"
    assert caps["uuid"] == "4509A320-00A0-008F-00B6-00559A327D32"
    assert set(caps["sources"]) == {"Platen", "Feeder"} and caps["duplex"] is True
    assert caps["sources"]["Platen"]["resolutions"] == [75, 200, 600]
    assert caps["sources"]["Platen"]["color_modes"] == ["BlackAndWhite1", "Grayscale8", "RGB24"]
    assert "image/jpeg" in caps["sources"]["Platen"]["formats"]


def test_settings_fit_what_the_scanner_can_do(mock):
    caps = C.capabilities(mock().scanner())
    flat = _settings(C.scan_settings(caps, dpi=300, paper="A4"))
    assert flat["InputSource"] == "Platen" and flat["ColorMode"] == "Grayscale8"
    assert flat["XResolution"] == "200"     # the nearest offered to 300 (600 is further away)
    assert (flat["Width"], flat["Height"]) == ("2480", "3508")
    assert flat["DocumentFormat"] == "image/jpeg" and "Duplex" not in flat
    feeder = _settings(C.scan_settings(caps, source="Feeder", color="Grayscale8", duplex=True, paper="Letter"))
    assert feeder["ColorMode"] == "RGB24"          # the feeder offers colour only
    assert feeder["XResolution"] == "300" and feeder["Duplex"] == "true"
    assert (feeder["Width"], feeder["Height"]) == ("2550", "3300")


def test_two_sided_only_when_the_feeder_can(mock):
    caps = C.capabilities(mock(duplex=False).scanner())
    assert _settings(C.scan_settings(caps, source="Feeder", duplex=True))["Duplex"] == "false"
    caps = C.capabilities(mock(feeder=False).scanner())
    assert _settings(C.scan_settings(caps, source="Feeder"))["InputSource"] == "Platen"


def test_status(mock):
    assert C.status(mock().scanner()) == {"state": "idle", "feeder": "loaded"}
    assert C.status(mock(feeder_state="empty").scanner())["feeder"] == "empty"


# --- scanning -------------------------------------------------------------------------------------------------
def test_one_page_from_the_flatbed(mock):
    m = mock()
    s = m.scanner()
    pages = C.scan(s, C.scan_settings(C.capabilities(s)))
    assert len(pages) == 1 and pages[0][0] == "image/jpeg" and pages[0][1][:2] == b"\xff\xd8"
    assert "<pwg:InputSource>Platen</pwg:InputSource>" in m.settings[0]


def test_all_pages_from_the_feeder_on_both_sides(mock):
    m = mock(feeder_pages=3)
    s = m.scanner()
    pages = C.scan(s, C.scan_settings(C.capabilities(s), source="Feeder", duplex=True))
    assert len(pages) == 6


def test_a_page_that_is_not_ready_yet_is_waited_for(mock):
    m = mock(busy=3)
    s = m.scanner()
    assert len(C.scan(s, C.scan_settings(C.capabilities(s)))) == 1


def test_a_page_that_never_comes_ends_and_the_job_is_cancelled(mock, monkeypatch):
    m = mock(busy=10_000)
    s = m.scanner()
    monkeypatch.setattr(C, "PAGE_SECONDS", 0.05)
    with pytest.raises(ScannerError) as e:
        C.scan(s, C.scan_settings(C.capabilities(s)))
    assert e.value.code == "timeout" and m.cancelled == ["/eSCL/ScanJobs/1"]


def test_an_empty_feeder_says_so(mock):
    m = mock(feeder_state="empty")
    s = m.scanner()
    with pytest.raises(ScannerError) as e:
        C.scan(s, C.scan_settings(C.capabilities(s), source="Feeder"))
    assert e.value.code == "empty"


def test_a_paper_jam_says_so(mock):
    m = mock(feeder_state="jam")
    s = m.scanner()
    with pytest.raises(ScannerError) as e:
        C.scan(s, C.scan_settings(C.capabilities(s), source="Feeder"))
    assert e.value.code == "jam"


def test_a_job_on_another_device_is_refused(mock):
    m = mock(job_location="http://192.168.1.99/eSCL/ScanJobs/1")
    s = m.scanner()
    with pytest.raises(ScannerError) as e:
        C.scan(s, C.scan_settings(C.capabilities(s)))
    assert e.value.code == "bad_answer"
    assert not any(p.endswith("NextDocument") for _, p in m.requests)


def test_redirects_are_not_followed(mock):
    with pytest.raises(ScannerError) as e:
        C.capabilities(mock(redirect_caps=True).scanner())
    assert e.value.code == "bad_answer"


def test_xml_with_a_document_type_is_refused(mock):
    with pytest.raises(ScannerError) as e:
        C.capabilities(mock(doctype=True).scanner())
    assert e.value.code == "bad_answer"


def test_a_page_larger_than_the_limit_is_refused(mock, monkeypatch):
    monkeypatch.setattr(C, "MAX_PAGE", 1000)
    m = mock(page_bytes=5000)
    s = m.scanner()
    with pytest.raises(ScannerError) as e:
        C.scan(s, C.scan_settings(C.capabilities(s)))
    assert e.value.code == "too_large" and m.cancelled


def test_a_scanner_that_is_not_there(net, monkeypatch):
    monkeypatch.setattr(C, "ALLOW_THIS_PC", True)
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    with pytest.raises(ScannerError) as e:
        C.capabilities(Scanner(host="127.0.0.1", port=port), timeout=2)
    assert e.value.code in ("unreachable", "timeout")   # Windows waits before it says "refused"


def test_fully_offline_refuses_the_scanner(mock, monkeypatch):
    s = mock().scanner()
    s.host = "192.168.1.40"   # a home-network address: refused while fully offline, before anything is sent
    netguard.set_offline(True)
    with pytest.raises(ScannerError) as e:
        C.capabilities(s)
    assert e.value.code == "offline"


def test_every_request_goes_through_the_network_guard(mock, monkeypatch):
    seen = []
    real = netguard.request
    monkeypatch.setattr(netguard, "request", lambda m, u, **kw: (seen.append((m, kw["feature"], kw["allow_redirects"])), real(m, u, **kw))[1])
    s = mock().scanner()
    C.scan(s, C.scan_settings(C.capabilities(s)))
    assert seen and all(f == "scanner" and r is False for _, f, r in seen)


class _Sock:
    def __init__(self, der):
        self.der, self.ended = der, False

    def getpeercert(self, binary_form=False):
        return self.der

    def shutdown(self, how):
        self.ended = True


def test_an_https_certificate_is_remembered_and_must_stay_the_same(net, monkeypatch):
    """call() looks at the certificate of each connection (netguard.connections_to); simulated here."""
    import contextlib
    import hashlib

    class Resp:
        status_code, headers = 200, {"Content-Length": "2"}

        def iter_content(self, n):
            yield b"ok"

    current = {"der": b"first certificate"}
    socks = []

    @contextlib.contextmanager
    def connections_to(listener):
        sock = _Sock(current["der"])
        socks.append(sock)
        listener(sock)
        yield

    def request(method, url, **kw):
        if socks[-1].ended:
            raise netguard.requests.exceptions.ConnectionError("closed")
        return Resp()
    monkeypatch.setattr(netguard, "connections_to", connections_to)
    monkeypatch.setattr(netguard, "request", request)
    s = Scanner(host="192.168.1.40", port=443, https=True)
    C.call(s, "GET", "ScannerStatus")
    assert s.fingerprint == hashlib.sha256(b"first certificate").hexdigest()
    C.call(s, "GET", "ScannerStatus")                  # same certificate: fine
    current["der"] = b"another certificate"
    with pytest.raises(ScannerError) as e:
        C.call(s, "GET", "ScannerStatus")
    assert e.value.code == "certificate_changed" and socks[-1].ended


# --- the search -----------------------------------------------------------------------------------------------
def _rr(name: bytes, rtype: int, data: bytes) -> bytes:
    return name + struct.pack("!HHIH", rtype, 0x8001, 120, len(data)) + data


def _answer(qid: int, address: bytes = bytes([192, 168, 1, 40]), service=b"\x07_uscans", txt_extra=b"") -> bytes:
    svc = service + b"\x04_tcp\x05local\x00"
    inst = b"\x0cMock Scanner" + b"\xc0\x0c"          # instance name: "Mock Scanner" + pointer to the service name
    host = b"\x07scanner\x05local\x00"
    txt = b"".join(bytes([len(x)]) + x for x in (b"rs=eSCL", b"ty=Mock ScanJet 1000",
                                                   b"UUID=4509a320-00a0-008f-00b6-00559a327d32", b"is=platen,adf") + ((txt_extra,) if txt_extra else ()))
    head = struct.pack("!HHHHHH", qid, 0x8400, 0, 1, 0, 3)
    body = svc[:0]
    answer = _rr(svc, D.PTR, inst)
    # names in the additional records are written out (no pointers) to keep the test simple
    inst_full = b"\x0cMock Scanner" + svc
    extra = (_rr(inst_full, D.SRV, struct.pack("!HHH", 0, 0, 443) + host) + _rr(inst_full, D.TXT, txt)
             + _rr(host, D.A, address))
    return head + body + answer + extra


def test_the_question_asks_for_both_services():
    q = D.build_query(0x1234)
    assert q[:2] == b"\x12\x34" and struct.unpack("!H", q[4:6])[0] == 2
    assert b"\x06_uscan\x04_tcp\x05local\x00" in q and b"\x07_uscans\x04_tcp\x05local\x00" in q


def test_an_answer_gives_the_scanner(net):
    found = D.scanners_in(D.parse_message(_answer(7)))
    assert len(found) == 1
    s = found[0]
    assert (s.host, s.port, s.https, s.rs, s.name) == ("192.168.1.40", 443, True, "eSCL", "Mock ScanJet 1000")
    assert s.uuid == "4509a320-00a0-008f-00b6-00559a327d32"


def test_an_answer_with_an_outside_address_is_dropped(net):
    assert D.scanners_in(D.parse_message(_answer(7, address=bytes([8, 8, 8, 8])))) == []


def test_broken_answers_do_not_break_the_search(net):
    for data in (b"", b"\x00" * 11, _answer(1)[:40], b"\x00\x01\x84\x00\x00\x00\x00\x01\x00\x00\x00\x00\xc0\x0c"):
        assert D.scanners_in(D.parse_message(data)) == []


class _FakeSock:
    def __init__(self, answers):
        self.answers, self.sent = list(answers), []

    def sendto(self, data, where):
        self.sent.append((data, where))

    def settimeout(self, t):
        pass

    def recvfrom(self, n):
        if not self.answers:
            raise socket.timeout()
        make, sender = self.answers.pop(0)
        qid = struct.unpack("!H", self.sent[0][0][:2])[0]
        return make(qid), (sender, 5353)

    def close(self):
        pass


def test_the_search_collects_answers_and_is_logged(net):
    sock = _FakeSock([(lambda q: _answer(q), "192.168.1.40"),
                      (lambda q: _answer(q, service=b"\x06_uscan"), "192.168.1.40"),
                      (lambda q: _answer(q), "8.8.8.8")])
    found = D.search(seconds=0.5, sock_factory=lambda: sock)
    assert [(s.host, s.https) for s in found] == [("192.168.1.40", True)]   # one device, https preferred
    assert sock.sent[0][1] == ("224.0.0.251", 5353)
    log = [e for e in netguard.entries() if e["feature"] == "scanner_search"]
    assert log and log[0]["zone"] == "lan"


def test_no_search_while_fully_offline(net):
    netguard.set_offline(True)
    sock = _FakeSock([(lambda q: _answer(q), "192.168.1.40")])
    assert D.search(seconds=0.2, sock_factory=lambda: sock) == [] and sock.sent == []
    assert [e["outcome"] for e in netguard.entries() if e["feature"] == "scanner_search"] == ["blocked"]


# --- saved scanners -------------------------------------------------------------------------------------------
def test_saved_scanners(tmp_path, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    a = D.save(Scanner(host="192.168.1.40", port=443, https=True, name="Mock", uuid="u1", fingerprint="f1"))
    again = D.save(Scanner(host="192.168.1.77", port=443, https=True, name="Mock", uuid="u1"))   # new address, same device
    assert again["id"] == a["id"] and [i["host"] for i in D.saved()] == ["192.168.1.77"]
    assert again["fingerprint"] == ""      # another address: the certificate is learnt again
    assert D.is_saved(Scanner(host="10.0.0.1", uuid="u1"), D.saved())
    assert D.forget(a["id"]) and D.saved() == [] and not D.forget(a["id"])


# --- routes ---------------------------------------------------------------------------------------------------
@pytest.fixture()
def api(mock, tmp_path, monkeypatch):
    import uuid
    from fastapi.testclient import TestClient
    from app.main import app
    from app.api import system
    from app.api.auth import create_access_token, get_password_hash
    from app.core.config import settings
    from app.db import models
    from app.db.session import SessionLocal

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    name = f"scan_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        db.add(models.User(username=name, hashed_password=get_password_hash("x" * 12)))
        db.commit()
    finally:
        db.close()
    admin = {"yes": True}
    monkeypatch.setattr(system, "is_admin", lambda user, db: admin["yes"])

    class Api:
        client = TestClient(app)
        headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    Api.admin = admin
    return Api


def test_add_a_scanner_by_address_and_see_its_status(api, mock):
    m = mock()
    r = api.client.post("/api/v1/scanner/devices", json={"host": "127.0.0.1", "port": m.port, "https": False}, headers=api.headers)
    assert r.status_code == 200, r.text
    sc = r.json()
    assert sc["scanner"]["name"] == "Mock ScanJet 1000"
    assert sc["abilities"] == {"make_and_model": "Mock ScanJet 1000", "flatbed": True, "feeder": True, "two_sided": True, "color": True}
    assert "fingerprint" not in sc["scanner"]
    listed = api.client.get("/api/v1/scanner/devices", headers=api.headers).json()
    assert [s["id"] for s in listed["saved"]] == [sc["scanner"]["id"]] and listed["found"] == []
    st = api.client.get(f"/api/v1/scanner/devices/{sc['scanner']['id']}/status", headers=api.headers).json()
    assert st["status"] == {"state": "idle", "feeder": "loaded"}


def test_only_the_administrator_adds_or_removes(api, mock):
    m = mock()
    api.admin["yes"] = False
    r = api.client.post("/api/v1/scanner/devices", json={"host": "127.0.0.1", "port": m.port}, headers=api.headers)
    assert r.status_code == 403


def test_an_outside_address_is_refused_by_the_route(api, monkeypatch):
    monkeypatch.setattr(C, "ALLOW_THIS_PC", False)
    r = api.client.post("/api/v1/scanner/devices", json={"host": "127.0.0.1", "port": 80}, headers=api.headers)
    assert r.status_code == 400 and r.json()["detail"] == {"code": "not_home_network"}
    r = api.client.post("/api/v1/scanner/devices", json={"host": "8.8.8.8"}, headers=api.headers)
    assert r.status_code == 400


def test_remove_a_scanner(api, mock):
    m = mock()
    sid = api.client.post("/api/v1/scanner/devices", json={"host": "127.0.0.1", "port": m.port}, headers=api.headers).json()["scanner"]["id"]
    assert api.client.delete(f"/api/v1/scanner/devices/{sid}", headers=api.headers).status_code == 200
    assert api.client.delete(f"/api/v1/scanner/devices/{sid}", headers=api.headers).status_code == 404
    assert api.client.get(f"/api/v1/scanner/devices/{sid}/status", headers=api.headers).status_code == 404


def test_the_network_features_are_documented():
    import os
    doc = open(os.path.join(os.path.dirname(__file__), "..", "..", "docs", "privacy-network.md"), encoding="utf-8").read()
    for feature in ("scanner", "scanner_search"):
        assert feature in netguard.FEATURES and f"`{feature}`" in doc


def test_the_pretend_scanner_for_hand_tests_works_with_the_client(net, monkeypatch):
    """tools/escl_mock_server.py (standard library only) is what a tester runs: the client reads it and gets PDF pages."""
    import threading
    from http.server import ThreadingHTTPServer
    from tools import escl_mock_server as T
    monkeypatch.setattr(C, "ALLOW_THIS_PC", True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), T.handler(T.Scanner(pages=2, empty=False, jam=False)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        s = Scanner(host="127.0.0.1", port=server.server_address[1])
        caps = C.capabilities(s)
        assert caps["duplex"] and caps["make_and_model"] == "Test Scanner (pretend)"
        pages = C.scan(s, C.scan_settings(caps, source="Feeder", duplex=True))
        assert len(pages) == 4 and all(kind == "application/pdf" and data.startswith(b"%PDF-") for kind, data in pages)
    finally:
        server.shutdown()
        server.server_close()


def test_a_scanner_on_this_pc_only_with_the_test_switch():
    import os
    import subprocess
    import sys
    code = "from app.services import escl_client as c; print(c.ALLOW_THIS_PC)"
    env = {**os.environ, "SECRET_KEY": os.environ.get("SECRET_KEY", "tests-" + "0" * 58)}
    env.pop("STARKLLM_SCANNER_ON_THIS_PC", None)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    off = subprocess.run([sys.executable, "-c", code], env=env, cwd=here, capture_output=True, text=True)
    on = subprocess.run([sys.executable, "-c", code], env={**env, "STARKLLM_SCANNER_ON_THIS_PC": "1"}, cwd=here,
                        capture_output=True, text=True)
    assert off.stdout.strip().endswith("False") and on.stdout.strip().endswith("True"), (off.stderr, on.stderr)
