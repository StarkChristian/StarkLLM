"""What the engine is transferring right now, so that closing the privacy switch (Offline, Confidential) ends it and not
only refuses what would come next. Part of the network layer: netguard.py opens every connection and calls this.

Two halves. end_all() shuts the open connections, so whoever waits for data wakes up at once. To a reader that can look
like the normal end of an answer, so everything that read something asks Transfer.check() before it believes it: a cut
download is never taken as complete."""
import ipaddress
import re
import socket
import threading
from typing import Dict, Iterator, Optional

import requests

from app.core import netguard

_lock = threading.Lock()
# The connections that leave this PC: file number -> address. TLS takes the number over from the plain socket, so the
# number is kept, not the object. Every new connection overwrites its number, and the address is compared before a
# connection is shut.
_open: Dict[int, tuple] = {}
_closings = 0   # how often the switch closed


def without_addresses(text: str) -> str:
    """The log holds hosts only: an error text of the HTTP library names the path and the query of the address."""
    text = re.sub(r"(with url: )\S+", r"\1...", text)
    return re.sub(r"(https?://[^/\s?#'\"]+)[/?#][^\s'\"]*", r"\1/...", text)


def remember(sock, address, target: str) -> bool:
    """A new connection; target: the host it is for (for the local Ollama fetching a model, where the model comes
    from). -> True when its data leaves this PC."""
    if sock.family not in (socket.AF_INET, socket.AF_INET6) or not isinstance(address, tuple):
        return False
    host = str(address[0])
    leaves = netguard.classify(host) != "this_pc" or netguard.classify(target or host) != "this_pc"
    with _lock:
        if leaves:
            _open[sock.fileno()] = address
        else:
            _open.pop(sock.fileno(), None)
    return leaves


def end_all() -> None:
    """The switch closed: every connection that leaves this PC is shut, also one through the local Ollama (Ollama stops
    a download or an answer nobody reads, and keeps the part of the model it has)."""
    global _closings
    with _lock:
        _closings += 1
        connections = list(_open.items())
        _open.clear()
    for number, address in connections:
        try:
            sock = socket.socket(fileno=number)
        except OSError:
            continue   # closed long ago
        try:
            peer = sock.getpeername()
            if peer[1] == address[1] and (peer[0] == str(address[0]) or not _is_number(address[0])):
                sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass       # not connected any more
        finally:
            sock.detach()   # it belongs to whoever opened it


def _is_number(host) -> bool:
    try:
        ipaddress.ip_address(str(host).split("%")[0])
        return True
    except ValueError:
        return False


def forget_for_tests() -> None:
    with _lock:
        _open.clear()


class Transfer:
    """One transfer, from before it is asked whether it may start until its last byte. A switch that was opened again at
    once does not hide that it was cut: the closings are counted, not only the state looked at."""

    def __init__(self, host: str, feature: str):
        self.host, self.feature = host, feature
        self.leaves = netguard.classify(host) != "this_pc"
        self.closings = _closings

    def ended(self) -> bool:
        return self.leaves and (self.closings != _closings or netguard.is_offline())

    def check(self, cause: Optional[BaseException] = None) -> None:
        if self.ended() and not isinstance(cause, netguard.OfflineBlocked):
            raise netguard.OfflineEnded(self.host, self.feature) from cause

    def outcome(self, e: BaseException) -> Dict:
        """What the network log says about a failure: "cut" is shown as "Ended by the switch"."""
        if self.ended():
            return {"outcome": "cut", "error": "offline mode"}
        return {"outcome": "error", "error": f"{type(e).__name__}: {without_addresses(str(e))}"[:200]}


def count_stream(resp, entry: Dict, transfer: Transfer) -> None:
    """A streamed answer (chat, model download) is counted while it is read; the finished entry replaces the first.
    When the switch closes meanwhile the reader gets OfflineEnded, never an answer that just stops."""
    if not isinstance(resp, requests.Response) or not transfer.leaves:
        return
    total = {"n": 0}

    def finish():
        if entry.get("id") and (entry.get("bytes_in") != total["n"] or entry.get("outcome") == "cut"):
            entry["bytes_in"] = total["n"]
            netguard._append(entry)

    def check(cause=None):
        if transfer.ended():
            entry.update(outcome="cut", error="offline mode")
            resp.close()
            transfer.check(cause)

    def wrap(name):
        orig = getattr(resp, name, None)
        if orig is None:
            return

        def counted(*a, **k):
            try:
                for chunk in orig(*a, **k):
                    check()
                    total["n"] += len(chunk)
                    yield chunk
                check()
            except Exception as e:
                check(e)
                raise
            finally:
                finish()
        setattr(resp, name, counted)

    wrap("iter_lines")
    wrap("iter_content")

    def note(n):
        total["n"] = n
        finish()
    resp.note_bytes = note   # for a reader of the raw answer (netguard.fetch)
    resp.check_running = check


def blocks(resp) -> Iterator[bytes]:
    """The body as it arrives (what is there, not whole blocks), so the time limit is seen between small pieces. The
    recorded number of bytes follows (see count_stream), like for iter_content."""
    raw = getattr(resp, "raw", None)
    if not hasattr(raw, "read1"):
        yield from resp.iter_content(65536)
        return
    check = getattr(resp, "check_running", lambda cause=None: None)
    total = 0
    try:
        while True:
            try:
                block = raw.read1(65536, decode_content=True)
            except Exception as e:
                check(e)
                raise
            check()
            if not block:
                return
            total += len(block)
            yield block
    finally:
        getattr(resp, "note_bytes", lambda n: None)(total)
