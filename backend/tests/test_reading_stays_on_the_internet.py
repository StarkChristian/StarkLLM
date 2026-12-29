"""Pages the user asks to read or import: every connection, of the first address and of every redirect, goes to an
address of the internet. A name that resolves to this PC or the home network is refused. No real lookup leaves the PC:
names are resolved by a stand-in, and the "inside" page is a test server on 127.0.0.1."""
import http.server
import socket
import threading

import pytest

from app.core import netguard
from app.services import web_page

INSIDE = b"<html><title>Router</title><body>Only for this PC: settings page with plenty of text in it.</body></html>"


@pytest.fixture
def inside(monkeypatch):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(INSIDE)

        def log_message(self, *a):
            pass
    seen = []
    srv = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    real = netguard._real_getaddrinfo

    def lookup(host, *a, **k):   # every name of the test leads to this PC, the way a hostile DNS answer would
        name = host.decode() if isinstance(host, bytes) else host
        if name and name.endswith(".example"):
            return real("127.0.0.1", *a, **k)
        return real(host, *a, **k)
    monkeypatch.setattr(netguard, "_real_getaddrinfo", lookup)
    monkeypatch.setattr(netguard, "is_offline", lambda: False)
    netguard.install()
    yield srv.server_address[1], seen
    srv.shutdown()


def test_a_name_that_resolves_to_this_pc_is_not_read(inside):
    port, seen = inside
    url = f"http://rebind.example:{port}/"
    assert web_page.host_of(url) == "rebind.example", "by its name it looks like a page of the internet"
    with pytest.raises(web_page.PageProblem) as e:
        web_page.read(url)
    assert e.value.code == "address"
    with pytest.raises(netguard.FetchLimit, match="this computer or the home network"):
        netguard.fetch(url, feature="web_import")
    assert seen == [], "nothing reached the page"


def test_import_web_page_uses_the_same_check(inside, monkeypatch):
    from app.api import documents
    port, seen = inside
    called = []
    real = netguard.fetch
    monkeypatch.setattr(netguard, "fetch", lambda *a, **k: called.append(k) or real(*a, **k))
    req = documents.IngestUrlRequest(url=f"http://rebind.example:{port}/")
    ws = type("W", (), {"id": 1})()

    class Q:
        def filter(self, *a):
            return self

        def first(self):
            return ws
    db = type("DB", (), {"query": lambda self, m: Q()})()
    with pytest.raises(documents.HTTPException) as e:
        documents.ingest_url(1, req, db=db, current_user=type("U", (), {"id": 1})())
    assert e.value.status_code == 400 and "home network" in e.value.detail
    assert called and called[0].get("internet_only", True) is True and seen == []


@pytest.mark.parametrize("ip, internet", [
    ("93.184.215.14", True), ("2606:4700::6810:84e5", True),
    ("127.0.0.1", False), ("127.8.9.1", False), ("10.1.2.3", False), ("172.16.0.1", False), ("192.168.0.1", False),
    ("169.254.169.254", False), ("100.64.0.1", False), ("0.0.0.0", False), ("224.0.0.1", False), ("255.255.255.255", False),
    ("::1", False), ("::", False), ("fe80::1%3", False), ("fc00::1", False), ("fd12::1", False), ("ff02::1", False),
    ("::ffff:127.0.0.1", False), ("::ffff:192.168.1.1", False), ("::ffff:93.184.215.14", True), ("::127.0.0.1", False),
    ("64:ff9b::a00:1", False), ("2002:c0a8:101::1", False), ("[::1]", False), ("not-a-number", False)])
def test_only_numbers_of_the_internet_count(ip, internet):
    assert netguard.is_internet_ip(ip) is internet


@pytest.mark.parametrize("spelled", ["127.1", "0x7f.0.0.1", "0177.0.0.1", "2130706433", "127.0.0.1.", "[::ffff:7f00:1]"])
def test_other_spellings_of_this_pc_are_refused(inside, spelled):
    port, seen = inside
    with pytest.raises(netguard.FetchLimit, match="this computer or the home network"):
        netguard.fetch(f"http://{spelled}:{port}/", feature="web_import")
    assert seen == []


def test_the_check_is_on_the_address_the_socket_connects_to(monkeypatch):
    monkeypatch.setattr(netguard, "is_offline", lambda: False)
    refused = {}
    token = netguard._internet_only.set(refused)
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            netguard._guard_address(sock, ("93.184.215.14", 443))   # a public number passes
            with pytest.raises(netguard.NotOnTheInternet):
                netguard._guard_address(sock, ("192.168.0.1", 80))
        finally:
            sock.close()
    finally:
        netguard._internet_only.reset(token)
    assert refused["ips"] == ["192.168.0.1"]
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        netguard._guard_address(sock, ("192.168.0.1", 80))   # other features (Ollama on the home network) are not held
    finally:
        sock.close()


def test_a_redirect_to_a_name_of_this_pc_is_refused(inside, monkeypatch):
    port, seen = inside

    class Hop:
        status_code, headers = 302, {"Location": f"http://inside.example:{port}/"}

        def close(self):
            pass
    asked = []
    real = netguard.request

    def request(method, url, **k):
        asked.append(url)
        return Hop() if len(asked) == 1 else real(method, url, **k)   # the first page is "on the internet"
    monkeypatch.setattr(netguard, "request", request)
    with pytest.raises(netguard.FetchLimit, match="this computer or the home network"):
        netguard.fetch("https://start.invented.invalid/", feature="web_import")
    assert len(asked) == 2 and seen == []


@pytest.fixture
def users_proxy(monkeypatch):
    """A proxy the user set up, on this PC (the same holds for one in the home network): it answers every page itself."""
    class Proxy(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.path)
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<html><title>News</title><body>A public page read through the proxy of the user.</body></html>")

        def log_message(self, *a):
            pass
    asked = []
    srv = http.server.HTTPServer(("127.0.0.1", 0), Proxy)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    real = netguard._real_getaddrinfo

    def lookup(host, *a, **k):
        name = host.decode() if isinstance(host, bytes) else host
        if name == "news.example":
            return real("93.184.215.14", *a, **k)     # an address of the internet
        if name and name.endswith(".example"):
            return real("192.168.1.20", *a, **k)      # a device of the home network
        return real(host, *a, **k)
    monkeypatch.setattr(netguard, "_real_getaddrinfo", lookup)
    monkeypatch.setattr(netguard, "is_offline", lambda: False)
    for k in ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy", "NO_PROXY", "no_proxy"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("HTTP_PROXY", f"http://127.0.0.1:{srv.server_address[1]}")
    monkeypatch.setenv("http_proxy", f"http://127.0.0.1:{srv.server_address[1]}")
    netguard.install()
    yield asked
    srv.shutdown()


def test_a_page_is_read_through_the_users_own_proxy(users_proxy):
    page = netguard.fetch("http://news.example/today", feature="web_import")
    assert b"public page" in page.content
    assert users_proxy == ["http://news.example/today"]


def test_the_users_proxy_is_not_a_way_into_the_home_network(users_proxy):
    with pytest.raises(netguard.FetchLimit, match="this computer or the home network"):
        netguard.fetch("http://printer.example/admin", feature="web_import")
    with pytest.raises(netguard.FetchLimit, match="this computer or the home network"):
        netguard.fetch("http://192.168.1.1/", feature="web_import")
    assert users_proxy == [], "nothing was asked of the proxy"
