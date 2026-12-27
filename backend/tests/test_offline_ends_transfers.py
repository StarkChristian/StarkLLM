"""Closing the privacy switch (Offline, Confidential) ends what the engine is already transferring, not only what it asks
for next: downloads, online answers, the e-mail check, imports. What was cut is never taken as complete, and the same
thing works again once the switch is open. Real connections to small servers on this PC that stand for the internet.
The servers announce no length and end an answer by closing (HTTP/1.0): a cut then looks exactly like the normal end."""
import contextlib
import datetime
import hashlib
import http.server
import json
import os
import socket
import ssl
import threading
import time

import pytest

from app.core import netguard
from app.services import llm_service as L

CLOSED = ["offline", "confidential"]
REGISTRY, CLOUD = "registry.ollama.ai", "cloud.example"


@pytest.fixture()
def net(tmp_path, monkeypatch):
    monkeypatch.setattr(netguard, "DATA_DIR", str(tmp_path / "state"))
    monkeypatch.delenv("STARKLLM_OFFLINE", raising=False)
    netguard.reset_for_tests()
    netguard.install()
    yield netguard
    netguard.reset_for_tests()


@pytest.fixture()
def outside(net, monkeypatch):
    """The servers of these tests are the internet (they stay reachable only while connected)."""
    real = netguard.classify
    monkeypatch.setattr(netguard, "classify", lambda host: "internet" if host == "127.0.0.1" else real(host))


class Server:
    """Sends piece after piece, slowly; pause: waits before the first one. Says whether the other side went away."""

    def __init__(self, piece=b'{"status": "pulling"}\n', pieces=100, pause=0.0):
        self.asked, self.sent, self.gone, self.finished, self.slow = 0, 0, threading.Event(), False, True
        me = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def answer(self):
                self.rfile.read(int(self.headers.get("Content-Length") or 0))
                me.asked += 1
                if me.slow and pause:
                    self.connection.settimeout(pause)
                    try:
                        if self.connection.recv(1) == b"":
                            me.gone.set()
                            return
                    except OSError:
                        pass
                me.start(self)
                try:
                    for i, part in enumerate(me.parts(self.path) or [piece] * pieces):
                        self.wfile.write(part)
                        self.wfile.flush()
                        me.sent += 1
                        if me.slow:
                            time.sleep(0.05)
                    me.finished = True
                except OSError:
                    me.gone.set()
            do_GET = do_POST = answer

            def do_HEAD(self):
                me.start(self)

        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def start(self, handler):
        handler.send_response(200)
        handler.end_headers()

    def parts(self, path):
        return None

    def close(self):
        self.http.shutdown()
        self.http.server_close()


@contextlib.contextmanager
def serving(**kw):
    s = Server(**kw)
    try:
        yield s
    finally:
        s.close()


class Work:
    """fn() in a thread, like a request of the page or a download job."""

    def __init__(self, fn):
        self.result = self.error = None

        def run():
            try:
                self.result = fn()
            except BaseException as e:
                self.error = e
        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()

    def ended_within(self, seconds=2.0):
        self.thread.join(seconds)
        assert not self.thread.is_alive(), "the transfer goes on after the switch closed"
        return self


def wait(condition, seconds=5.0):
    until = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < until, "waited too long"
        time.sleep(0.01)


def cut(server, work, level):
    """The transfer runs; the switch closes; it ends at once and the server sees it."""
    wait(lambda: server.sent >= 2)
    netguard.set_level(level)
    work.ended_within()
    wait(server.gone.is_set)
    assert not server.finished
    return work


def ended(work):
    assert isinstance(work.error, netguard.OfflineBlocked), repr(work.error or work.result)


# ------------------------------------------------------------------------------------------------ requests
@pytest.mark.parametrize("level", CLOSED)
def test_a_streamed_request_ends_with_an_error_not_like_a_complete_answer(outside, level):
    with serving() as s:
        def read():
            with netguard.get(s.url, feature="web_import", stream=True, timeout=30) as r:
                return b"".join(r.iter_content(10))
        ended(cut(s, Work(read), level))
        assert "was ended" in str(netguard.OfflineEnded("x")) and netguard.entries()[0]["outcome"] == "cut"


@pytest.mark.parametrize("level", CLOSED)
def test_a_request_that_is_not_streamed_ends_too(outside, level):
    with serving() as s:
        ended(cut(s, Work(lambda: netguard.post(s.url, feature="support_request", json={}, timeout=30)), level))


@pytest.mark.parametrize("level", CLOSED)
def test_a_request_that_waits_for_the_first_byte_ends_too(outside, level):
    with serving(pause=20) as s:
        work = Work(lambda: netguard.get(s.url, feature="web_import", timeout=30))
        wait(lambda: s.asked == 1)
        netguard.set_level(level)
        ended(work.ended_within())
        wait(s.gone.is_set)


@pytest.mark.parametrize("level", CLOSED)
def test_the_import_of_a_page_ends(outside, level):
    with serving() as s:
        ended(cut(s, Work(lambda: netguard.fetch(s.url, feature="web_import", timeout=30, internet_only=False)), level))


def test_the_old_switch_ends_them_too(outside):
    with serving() as s:
        work = Work(lambda: netguard.get(s.url, feature="web_import", timeout=30))
        wait(lambda: s.sent >= 2)
        netguard.set_offline(True)
        ended(work.ended_within())


def test_a_switch_opened_again_at_once_does_not_make_a_cut_answer_complete(outside):
    with serving() as s:
        work = Work(lambda: netguard.get(s.url, feature="web_import", timeout=30))
        wait(lambda: s.sent >= 2)
        netguard.set_level("offline")
        netguard.set_level("connected")
        ended(work.ended_within())
        s.slow = False
        assert netguard.get(s.url, feature="web_import", timeout=30).content.count(b"\n") == 100


@pytest.mark.parametrize("level", CLOSED)
def test_what_stays_on_this_pc_goes_on(net, level):
    with serving(pieces=20) as s:
        work = Work(lambda: netguard.get(s.url, feature="ollama", timeout=30).content)
        wait(lambda: s.sent >= 2)
        netguard.set_level(level)
        work.thread.join(10)
        assert work.error is None and work.result.count(b"\n") == 20 and s.finished


def test_opening_the_switch_ends_nothing(outside):
    netguard.set_level("offline")
    netguard.set_level("connected")
    with serving(pieces=10) as s:
        work = Work(lambda: netguard.get(s.url, feature="web_import", timeout=30).content)
        wait(lambda: s.sent >= 2)
        netguard.set_level("connected")
        work.thread.join(10)
        assert work.error is None and work.result.count(b"\n") == 10


@pytest.mark.parametrize("level", CLOSED)
def test_a_library_with_its_own_connection_is_ended(outside, level):
    with serving() as s:
        def library():
            with netguard.external("youtube_import", "127.0.0.1"):
                c = socket.create_connection(("127.0.0.1", int(s.url.rsplit(":", 1)[1])), timeout=30)
                c.sendall(b"GET / HTTP/1.0\r\n\r\n")
                out = b""
                while True:
                    part = c.recv(1000)
                    if not part:
                        return out   # it takes the cut for the end
                    out += part
        ended(cut(s, Work(library), level))


# ------------------------------------------------------------------------------------------------ answers
@pytest.mark.parametrize("level", CLOSED)
@pytest.mark.parametrize("streamed", [True, False])
def test_an_online_answer_ends_with_a_clear_message(outside, level, streamed):
    service = L.LLMService()
    with serving(piece=b'data: {"choices": [{"delta": {"content": "word "}}]}\n\n') as s:
        if streamed:
            work = Work(lambda: list(service._stream_openai_compatible(s.url, "", "m", [])))
        else:
            work = Work(lambda: service._generate_openai_compatible(s.url, "", "m", []))
        cut(s, work, level)
        assert isinstance(work.error, L.LLMBackendError) and work.error.kind == "offline", repr(work.error)
        assert "fully offline" in str(work.error)


@pytest.mark.parametrize("level", CLOSED)
def test_the_answer_of_a_cloud_model_through_the_local_ollama_ends(net, monkeypatch, level):
    monkeypatch.setattr(netguard, "model_host", lambda name, ask_now=False: CLOUD if "cloud" in name else "")
    with serving(piece=b'{"message": {"content": "word "}}\n') as s:
        from app.services import ollama_first_token
        netguard.check_model("big:cloud")
        work = Work(lambda: list(ollama_first_token.stream(f"{s.url}/api/chat", {"model": "big:cloud", "messages": []})))
        cut(s, work, level)
        assert isinstance(work.error, L.LLMBackendError) and work.error.kind == "offline", repr(work.error)


def test_the_answer_of_a_model_on_this_pc_goes_on(net, monkeypatch):
    monkeypatch.setattr(netguard, "model_host", lambda name, ask_now=False: "")
    with serving(piece=b'{"message": {"content": "word "}}\n', pieces=20) as s:
        from app.services import ollama_first_token
        netguard.check_model("small:4b")
        work = Work(lambda: list(ollama_first_token.stream(f"{s.url}/api/chat", {"model": "small:4b", "messages": []})))
        wait(lambda: s.sent >= 2)
        netguard.set_level("confidential")
        work.thread.join(10)
        assert work.error is None and len(work.result) == 20


# ------------------------------------------------------------------------------------------------ downloads
@pytest.mark.parametrize("level", CLOSED)
def test_the_download_of_a_model_ends_and_ollama_is_told(net, level):
    service = L.LLMService()
    with serving() as s:
        service.base_url = s.url
        work = cut(s, Work(lambda: list(service.pull_model_stream("qwen3:4b"))), level)
        last = json.loads(work.result[-1])
        assert "offline" in last["error"] and REGISTRY in last["error"]
        netguard.set_level("connected")
        s.slow = False
        again = list(service.pull_model_stream("qwen3:4b"))
        assert len(again) == 100 and "error" not in again[-1]


@pytest.mark.parametrize("level", CLOSED)
def test_the_download_of_the_reranker_ends_and_works_again(outside, monkeypatch, tmp_path, level):
    from app.services import reranker
    data = os.urandom(3_000_000)
    monkeypatch.setenv("STARKLLM_MULTILINGUAL_RERANKER_DIR", str(tmp_path / "model"))
    monkeypatch.setattr(reranker, "FILES", [{"name": "model.onnx", "path": "m", "size": len(data),
                                             "sha256": hashlib.sha256(data).hexdigest()}])
    with serving() as s:
        s.parts = lambda path: [data[i:i + 100_000] for i in range(0, len(data), 100_000)]
        monkeypatch.setattr(reranker, "URL", s.url + "/{path}")
        ended(cut(s, Work(reranker.download), level))
        assert not reranker.installed() and os.listdir(tmp_path / "model") == []
        assert reranker._job["state"] == "failed" and "offline" in reranker._job["error"]
        netguard.set_level("connected")
        s.slow = False
        reranker.download()
        assert reranker.installed()


@pytest.mark.parametrize("level", CLOSED)
def test_the_download_of_a_reading_language_ends_and_works_again(outside, monkeypatch, tmp_path, level):
    from app.services import ocr_languages as ocr
    data = os.urandom(ocr.MIN_PACK_BYTES * 2 + 500_000)   # already large enough to pass as a language file when it is cut
    monkeypatch.setattr(ocr, "data_dir", lambda: str(tmp_path / "ocr"))
    monkeypatch.setattr(ocr, "_manifest_file", lambda: str(tmp_path / "list.json"))
    monkeypatch.setattr(ocr, "downloaded", lambda: [])
    monkeypatch.setitem(ocr.ocr_pack_pins.PINS, "fra", (len(data), ocr.ocr_pack_pins.git_object_id(data)))
    monkeypatch.delitem(ocr.ocr_pack_pins.SHA256, "fra")
    step = len(data) // 60
    with serving() as s:
        s.parts = lambda path: [data[i:i + step] for i in range(0, len(data), step)]
        monkeypatch.setattr(ocr, "PACK_URL", s.url + "/{code}")
        work = Work(lambda: ocr.install("fra"))
        wait(lambda: s.sent * step > ocr.MIN_PACK_BYTES + step)
        netguard.set_level(level)
        ended(work.ended_within())
        assert not os.path.exists(tmp_path / "ocr" / "fra.traineddata")
        netguard.set_level("connected")
        s.slow = False
        ocr.install("fra")
        assert (tmp_path / "ocr" / "fra.traineddata").read_bytes() == data


class Hub(Server):
    """Like huggingface.co: the list of files, their size and etag."""

    def __init__(self, files):
        self.files = files
        super().__init__()

    def start(self, handler):
        name = handler.path.rsplit("/", 1)[-1].split("?")[0]
        self.body = self.files.get(name)
        self.listing = self.body is None
        if self.listing:
            files = [{"type": "file", "path": n, "size": len(b), "oid": "e" * 40} for n, b in self.files.items()]
            whole = {"id": "a/b", "sha": "c" * 40, "siblings": [{"rfilename": n} for n in self.files]}
            self.body = json.dumps(files if "/tree/" in handler.path else whole).encode()
            handler.send_response(200)
            handler.send_header("Content-Type", "application/json")
        else:
            handler.send_response(200)
            handler.send_header("ETag", '"' + hashlib.sha256(self.body).hexdigest() + '"')
            handler.send_header("X-Repo-Commit", "c" * 40)
            # what makes the library choose hf-xet, its own client past Python's connections
            handler.send_header("X-Xet-Hash", "d" * 64)
            handler.send_header("Link", f'<{self.url}/xet>; rel="xet-auth"')
        handler.send_header("Content-Length", str(len(self.body)))
        handler.end_headers()

    def parts(self, path):
        n = len(self.body) if self.listing else len(self.body) // 60
        return [self.body[i:i + n] for i in range(0, len(self.body), n)]


@pytest.mark.parametrize("level", CLOSED)
def test_the_download_of_a_speech_model_ends_and_works_again(outside, tmp_path, level, monkeypatch):
    hub = pytest.importorskip("huggingface_hub")
    from huggingface_hub import constants
    assert constants.HF_HUB_DISABLE_XET, "hf-xet connects past the network layer (app/core/config.py)"
    # the tests keep the Hub offline (conftest.py); this one downloads from its own server on this PC
    monkeypatch.setattr(constants, "HF_HUB_OFFLINE", False)
    data = os.urandom(30_000_000)
    s = Hub({"model.bin": data})

    def download():
        with netguard.external("speech_model_download", "127.0.0.1"):
            return hub.snapshot_download("a/b", endpoint=s.url, cache_dir=str(tmp_path), token=False)

    try:
        work = Work(download)
        wait(lambda: s.sent > 20, 20)
        netguard.set_level(level)
        ended(work.ended_within(15))
        assert not [p for p in tmp_path.rglob("*") if p.is_file() and p.stat().st_size > 100_000], "a part of it was kept"
        netguard.set_level("connected")
        s.slow = False
        with open(os.path.join(download(), "model.bin"), "rb") as f:
            assert f.read() == data
    finally:
        s.close()


# ------------------------------------------------------------------------------------------------ e-mail
def _certificate(folder):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "mail.example")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(1).not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=1)).sign(key, hashes.SHA256()))
    path = folder / "mail.pem"
    path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                       serialization.NoEncryption()) + cert.public_bytes(serialization.Encoding.PEM))
    return str(path)


@pytest.mark.parametrize("level", CLOSED)
def test_the_mail_check_ends_and_sends_no_further_command(outside, monkeypatch, tmp_path, level):
    """Over TLS, as always: TLS takes the connection over from the plain socket."""
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.load_cert_chain(_certificate(tmp_path))
    client = ssl.create_default_context()
    client.check_hostname, client.verify_mode = False, ssl.CERT_NONE   # a certificate made for this test
    monkeypatch.setattr(netguard, "_imap_tls_context", lambda: client)
    listener = socket.create_server(("127.0.0.1", 0))
    commands, over = [], threading.Event()

    def serve():
        with contextlib.suppress(OSError):
            c = server.wrap_socket(listener.accept()[0], server_side=True)
            c.sendall(b"* OK ready\r\n")
            for line in c.makefile("rb"):
                tag, command = line.split()[0], line.split()[1].upper()
                commands.append(command)
                c.sendall(b"* CAPABILITY IMAP4rev1\r\n" if command == b"CAPABILITY" else b"")
                c.sendall(tag + b" OK done\r\n")
        over.set()
    threading.Thread(target=serve, daemon=True).start()

    def check():
        with netguard.imap("127.0.0.1", listener.getsockname()[1], security="ssl") as box:
            while True:
                box.noop()
                time.sleep(0.02)
    try:
        work = Work(check)
        wait(lambda: commands.count(b"NOOP") > 3)
        netguard.set_level(level)
        sent = len(commands)
        ended(work.ended_within())
        assert over.wait(2) and len(commands) <= sent + 1 and b"LOGOUT" not in commands
        from app.services import mail_import
        assert mail_import._error_code(work.error, "read") == "offline"
    finally:
        listener.close()
