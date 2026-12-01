"""Closing the connection level ends what already runs: streams, downloads, answers that are waited for, mail. What stays
on this PC goes on. Local servers stand in for the internet."""
import json
import os
import socket
import ssl
import sys
import threading
import time

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core import netguard, netlevel  # noqa: E402
from app.services import llm_service as llm  # noqa: E402

OUTSIDE = "127.0.0.2"   # stands for an address on the internet


@pytest.fixture
def net(tmp_path, monkeypatch):
    monkeypatch.setattr(netguard, "DATA_DIR", str(tmp_path))
    monkeypatch.delenv("STARKLLM_OFFLINE", raising=False)
    monkeypatch.delenv("STARKLLM_NETWORK", raising=False)
    netguard.reset_for_tests()
    real = netguard.classify
    monkeypatch.setattr(netguard, "classify", lambda h: "internet" if h == OUTSIDE else real(h))
    netguard.install()
    yield netguard
    netguard.uninstall()
    netguard.reset_for_tests()


class Server:
    """Sends `first`, then nothing more until the other side goes away; .gone says when that was."""

    def __init__(self, first=b"", host="127.0.0.1", tls=None, then=None):
        self.sock = socket.socket()
        self.sock.bind((host, 0))
        self.sock.listen(5)
        self.port = self.sock.getsockname()[1]
        self.first, self.tls, self.then = first, tls, then
        self.gone = threading.Event()
        self.waiting = threading.Event()
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        try:
            c, _ = self.sock.accept()
            if self.tls:
                c = self.tls.wrap_socket(c, server_side=True)
            c.recv(65536)
            if self.first:
                c.sendall(self.first)
            self.waiting.set()
            if self.then is not None:
                time.sleep(1)
                c.sendall(self.then)
                c.close()
                return
            c.settimeout(20)
            try:
                while c.recv(4096):
                    pass
                self.gone.set()
            except socket.timeout:
                pass
            except OSError:
                self.gone.set()
        except OSError:
            pass


def chunked(*lines):
    body = b"".join(b"%x\r\n%s\r\n" % (len(x) + 1, x + b"\n") for x in lines)
    return b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nContent-Type: application/x-ndjson\r\n\r\n" + body


def in_thread(fn):
    out = {}

    def run():
        try:
            out["result"] = fn()
        except BaseException as e:  # noqa: BLE001
            out["error"] = e
        out["at"] = time.monotonic()
    t = threading.Thread(target=run, daemon=True)
    t.start()
    out["thread"] = t
    return out


def close_and_wait(out, server, level="confidential", read=None):
    assert server.waiting.wait(5)
    end = time.monotonic() + 10  # a slow PC: until the reader has what was sent
    while read is not None and not read and time.monotonic() < end:
        time.sleep(0.02)
    time.sleep(0.3)
    assert "at" not in out, "it still runs"
    t0 = time.monotonic()
    netguard.set_level(level)
    out["thread"].join(5)
    assert "at" in out and out["at"] - t0 < 2, "ended within two seconds"
    return out.get("error")


@pytest.mark.parametrize("level", ["home", "confidential"])
def test_a_model_download_of_the_local_ollama_is_ended(net, monkeypatch, level):
    s = Server(chunked(b'{"status":"pulling","completed":1,"total":100}'))
    service = llm.LLMService()
    monkeypatch.setattr(service, "base_url", f"http://127.0.0.1:{s.port}")
    lines = []
    out = in_thread(lambda: [lines.append(json.loads(x)) for x in service.pull_model_stream("qwen3:4b")])
    assert close_and_wait(out, s, level, read=lines) is None
    assert lines[0]["status"] == "pulling"
    assert "offline" in lines[-1]["error"].lower(), lines[-1]
    assert s.gone.wait(2), "Ollama sees that nobody waits: it stops its download"
    assert netguard.last_stopped() == ["model_download"]
    entry = netguard.entries(5)[0]
    assert (entry["feature"], entry["outcome"], entry["error"]) == ("model_download", "cut", "offline mode")


def test_an_answer_of_an_online_provider_ends_with_a_clear_message(net):
    s = Server(chunked(b'data: {"choices":[{"delta":{"content":"Hello"}}]}'), host=OUTSIDE)
    got = []

    def read():
        for x in llm.LLMService()._stream_openai_compatible(f"http://{OUTSIDE}:{s.port}/v1", "k", "m", []):
            got.append(x)
    out = in_thread(read)
    e = close_and_wait(out, s, read=got)
    assert got == ["Hello"]
    assert isinstance(e, llm.LLMBackendError) and e.kind == "offline"
    assert s.gone.wait(2)


def test_a_stream_that_ends_by_closing_is_not_taken_for_complete(net, monkeypatch):
    """Without a length the end of the connection is the end of the answer: after closing it must be an error."""
    s = Server(b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\n" + b"x" * 1023 + b"\n", host=OUTSIDE)
    got = []

    def read():
        with netguard.get(f"http://{OUTSIDE}:{s.port}/", feature="cloud_llm", stream=True, timeout=30) as r:
            for chunk in r.iter_content(256):
                got.append(chunk)
    assert isinstance(close_and_wait(in_thread(read), s, read=got), netguard.OfflineBlocked)
    assert sum(map(len, got)) == 1024, "everything had arrived: only the end came from closing"


def test_data_that_still_arrives_is_not_handed_on(net, monkeypatch):
    """Also when the connection itself could not be ended, the reader stops at the next piece."""
    monkeypatch.setattr(netguard, "_stop_refused", lambda: [])
    s = Server(chunked(b"one"), host=OUTSIDE, then=b"4\r\ntwo\n\r\n0\r\n\r\n")
    got = []

    def read():
        with netguard.get(f"http://{OUTSIDE}:{s.port}/", feature="cloud_llm", stream=True, timeout=30) as r:
            for chunk in r.iter_content(None):
                got.append(chunk)
                netguard.set_level("confidential")
    out = in_thread(read)
    out["thread"].join(5)
    assert isinstance(out.get("error"), netguard.OfflineBlocked)
    assert got == [b"one\n"]


def test_a_request_that_waits_for_its_answer_is_ended(net):
    s = Server(host=OUTSIDE)
    e = close_and_wait(in_thread(lambda: netguard.post(f"http://{OUTSIDE}:{s.port}/", feature="cloud_llm", json={}, timeout=60)), s)
    assert isinstance(e, netguard.OfflineBlocked)
    assert netguard.entries(1)[0]["outcome"] == "cut"


def make_tls(tmp_path):
    from datetime import datetime, timedelta, timezone
    x509 = pytest.importorskip("cryptography.x509")
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "test")])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(1)
            .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=1)).sign(key, hashes.SHA256()))
    pem = tmp_path / "t.pem"
    pem.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
                    + cert.public_bytes(serialization.Encoding.PEM))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(pem)
    return ctx


def test_an_encrypted_stream_is_ended(net, tmp_path):
    s = Server(chunked(b"first"), host=OUTSIDE, tls=make_tls(tmp_path))

    def read():
        with netguard.get(f"https://{OUTSIDE}:{s.port}/", feature="cloud_llm", stream=True, timeout=30, verify=False) as r:
            return list(r.iter_lines())
    assert isinstance(close_and_wait(in_thread(read), s), netguard.OfflineBlocked)
    assert s.gone.wait(2)


def test_a_library_with_its_own_connection_is_ended(net):
    s = Server(b"x", host=OUTSIDE)

    def library():
        with netguard.external("speech_model_download", "huggingface.co"):
            c = socket.create_connection((OUTSIDE, s.port))
            c.sendall(b"go")
            while True:
                if not c.recv(100):
                    raise OSError("the download is incomplete")
    assert isinstance(close_and_wait(in_thread(library), s), netguard.OfflineBlocked)
    assert netguard.last_stopped() == ["speech_model_download"]


def test_a_connection_nobody_announced_is_ended(net):
    s = Server(b"x", host=OUTSIDE)

    def raw():
        c = socket.create_connection((OUTSIDE, s.port))
        c.sendall(b"go")
        c.recv(1)
        return c.recv(1)
    out = in_thread(raw)
    assert close_and_wait(out, s) is None and out["result"] == b""
    assert netguard.last_stopped() == ["unattributed"]


def test_a_cloud_model_of_ollama_ends_and_a_model_on_this_pc_goes_on(net, monkeypatch):
    line = b'{"message":{"content":"Hi"}}'
    cloud, here = Server(chunked(line)), Server(chunked(line), then=b"%x\r\n%s\r\n0\r\n\r\n" % (len(line) + 1, line + b"\n"))
    service = llm.LLMService()
    a = in_thread(lambda: list(service._stream_response(f"http://127.0.0.1:{cloud.port}/api/chat", {"model": "big:cloud"})))
    b = in_thread(lambda: list(service._stream_response(f"http://127.0.0.1:{here.port}/api/chat", {"model": "qwen3:4b"})))
    e = close_and_wait(a, cloud)
    assert isinstance(e, llm.LLMBackendError) and e.kind == "offline"
    b["thread"].join(5)
    assert b.get("result") == ["Hi", "Hi"], b


def test_opening_ends_nothing(net):
    netguard.set_level("confidential")
    s = Server(b"x")
    c = socket.create_connection(("127.0.0.1", s.port))
    netguard.set_level("home")
    netguard.set_level("connected")
    assert netguard.last_stopped() == []
    c.sendall(b"still open")
    c.close()


def test_a_number_that_is_used_again_for_something_else_is_left_alone(net):
    s = Server(b"", host=OUTSIDE)
    c = socket.create_connection((OUTSIDE, s.port))
    (fd, entry), = netguard._connected.items()
    here = Server(b"")
    d = socket.create_connection(("127.0.0.1", here.port))
    netguard._connected[d.fileno()] = entry  # as if the number had been taken over
    netguard.set_level("confidential")
    d.sendall(b"ok")
    assert not here.gone.wait(0.5)
    assert netguard.last_stopped() == ["unattributed"], "only the real one"
    c.close()
    d.close()


def test_a_level_closed_while_connecting_is_seen(net, monkeypatch):
    s = Server(b"", host=OUTSIDE)
    real = netguard._real_connect

    def slow(sock, address):
        r = real(sock, address)
        netguard.set_level("confidential")
        return r
    monkeypatch.setattr(netguard, "_real_connect", slow)
    c = socket.socket()
    with pytest.raises(netguard.OfflineBlocked):
        c.connect((OUTSIDE, s.port))
    assert c.fileno() == -1


@pytest.mark.parametrize("level", netlevel.LEVELS)
def test_datagrams_follow_the_level(net, level):
    here, there = socket.socket(socket.AF_INET, socket.SOCK_DGRAM), socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    here.bind(("127.0.0.1", 0))
    there.bind((OUTSIDE, 0))
    here.settimeout(1)
    there.settimeout(1)
    netguard.set_level(level)
    c = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sends = [lambda a: c.sendto(b"x", a), lambda a: c.sendto(b"x", 0, a)]
    if hasattr(c, "sendmsg"):
        sends.append(lambda a: c.sendmsg([b"x"], [], 0, a))
    for send in sends:
        send(here.getsockname())
        assert here.recv(10) == b"x"
        if level == "connected":
            send(there.getsockname())
            assert there.recv(10) == b"x"
        else:
            with pytest.raises(netguard.OfflineBlocked):
                send(there.getsockname())
    c.close()


OLLAMA = [
    # name, addresses it leads to, own addresses, in a container -> on this PC?
    ("127.0.0.1", {"127.0.0.1"}, set(), False, True),
    ("localhost", set(), set(), False, True),
    ("host.docker.internal", {"192.168.65.254"}, set(), True, True),
    ("ollama", {"172.18.0.3"}, set(), True, True),
    ("ollama", {"172.18.0.3"}, set(), False, False),
    ("172.17.0.1", {"172.17.0.1"}, {"172.17.0.1"}, False, True),
    ("mypc", {"192.168.1.5"}, {"192.168.1.5"}, False, True),
    ("192.168.1.9", {"192.168.1.9"}, {"192.168.1.5"}, False, False),
    ("gamingpc", {"192.168.1.9"}, {"192.168.1.5"}, True, False),
    ("gamingpc", {"127.0.0.1", "192.168.1.9"}, set(), False, False),
    ("ollama.example.org", {"203.0.113.4"}, set(), True, False),
    ("unknown", set(), set(), False, False),
]


@pytest.mark.parametrize("name,ips,own,container,here", OLLAMA)
def test_is_the_configured_ollama_on_this_pc(net, monkeypatch, name, ips, own, container, here):
    monkeypatch.setattr(netguard.os.path, "exists", lambda p: container)
    assert netguard._here(name, ips, own) is here


def test_an_ollama_on_another_machine_counts_as_that_machine(tmp_path, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(netguard, "DATA_DIR", str(tmp_path))
    monkeypatch.delenv("STARKLLM_OFFLINE", raising=False)
    monkeypatch.delenv("STARKLLM_NETWORK", raising=False)
    lead = {"gamingpc": "192.168.1.9", "ollama.example.org": "93.184.216.34", "127.0.0.1": "127.0.0.1"}
    asked = []

    def look(name, *a, **k):
        asked.append(name)
        if name not in lead:
            raise OSError("not found")
        return [(0, 0, 0, "", (lead[name], 0))]
    monkeypatch.setattr(netguard, "_real_getaddrinfo", look)
    for host, zone in (("gamingpc", "lan"), ("192.168.1.9", "lan"), ("ollama.example.org", "internet"), ("127.0.0.1", "this_pc")):
        monkeypatch.setattr(settings, "OLLAMA_BASE_URL", f"http://{host}:11434")
        netguard.reset_for_tests()
        assert netguard.classify(host) == zone, host
        netguard.set_level("confidential")
        assert netguard.refused(host, "ollama") is (zone != "this_pc")
        asked.clear()
        netguard.reset_for_tests()  # a restart of the engine, still closed
        assert netguard.refused(host, "ollama") is (zone != "this_pc")
        assert "ollama.example.org" not in asked, "closed: a name of the internet is not looked up"
        netguard.set_level("connected")
    netguard.reset_for_tests()


def test_the_answer_of_the_switch_says_what_was_ended(net):
    from app.api import auth
    from app.api.privacy import LevelSwitch, put_level
    assert auth
    s = Server(b"", host=OUTSIDE)
    c = socket.create_connection((OUTSIDE, s.port))
    user = type("U", (), {"id": 1})()
    assert put_level(LevelSwitch(level="confidential"), current_user=user, db=None)["stopped"] == ["unattributed"]
    assert put_level(LevelSwitch(level="confidential"), current_user=user, db=None)["stopped"] == []
    c.close()
