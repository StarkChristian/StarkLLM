"""Parts of the network layer (netguard) that stand on their own: which address numbers belong to the internet, what an
import that reads a page (netguard.fetch) gives back or raises, and the user's own proxy. netguard re-exports them."""
import contextvars
import ipaddress
import json
import socket
import threading
from typing import Dict
from urllib.parse import urlparse

import requests


def _number_spelling(h: str):
    """The IPv4 address of a host written as a number in another way ("127.1", "0x7f.0.0.1", "0177.0.0.1",
    "2130706433"), as many systems read it; None when h is not such a number."""
    parts = h.rstrip(".").split(".")
    if not 1 <= len(parts) <= 4:
        return None
    values = []
    for part in parts:
        try:
            if part[:2] == "0x":
                values.append(int(part[2:] or "0", 16))
            elif len(part) > 1 and part[0] == "0":
                values.append(int(part, 8))
            elif part.isdigit():
                values.append(int(part))
            else:
                return None
        except ValueError:
            return None
    last = 2 ** (8 * (5 - len(values))) - 1
    if any(v > 255 for v in values[:-1]) or values[-1] > last:
        return None
    number = values[-1]
    for i, v in enumerate(values[:-1]):
        number |= v << (24 - 8 * i)
    return ipaddress.IPv4Address(number)


_NAT64 = ipaddress.ip_network("64:ff9b::/96")


_LOCAL_MULTICAST = (ipaddress.ip_network("224.0.0.0/24"), ipaddress.ip_network("ff02::/16"))


def local_multicast(ip) -> bool:
    """Multicast that routers never pass on (mDNS: 224.0.0.251, ff02::fb): it stays in the home network."""
    return ip.is_multicast and any(ip.version == n.version and ip in n for n in _LOCAL_MULTICAST)


def _host_port(url: str):
    p = urlparse(url)
    return (p.hostname or "").lower(), p.port or (443 if p.scheme == "https" else 80), p.scheme


def is_internet_ip(host: str) -> bool:
    """True only for an address number of the public internet. Loopback, the home network, link-local, carrier NAT,
    reserved, multicast and unspecified addresses are not, and neither is an IPv6 form that carries such an IPv4
    address inside (mapped, compatible, 6to4, NAT64)."""
    try:
        ip = ipaddress.ip_address(str(host or "").strip("[]").split("%")[0])
    except ValueError:
        return False
    if ip.version == 6:
        inner = ip.ipv4_mapped or ip.sixtofour
        if inner is None and int(ip) < 2 ** 32 and int(ip) > 1:
            inner = ipaddress.IPv4Address(int(ip))          # ::a.b.c.d (IPv4-compatible)
        if inner is None and ip in _NAT64:
            inner = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
        if inner is not None:
            ip = inner
        elif ip.teredo:
            return False
    return ip.is_global and not ip.is_multicast and not ip.is_reserved


class FetchLimit(requests.exceptions.RequestException):
    """An answer that is too large or takes too long; the message is shown to the user."""


NOT_ON_THE_INTERNET = "The page leads to this computer or the home network."


class NotOnTheInternet(requests.exceptions.ConnectionError):
    """A connection of a feature that may only reach the internet went to this PC or the home network."""

    def __init__(self, host: str):
        super().__init__(f"{host}: {NOT_ON_THE_INTERNET}")


class Page:
    """What :func:`fetch` read."""

    def __init__(self, url: str, status_code: int, content: bytes, encoding: str = ""):
        self.url, self.status_code, self.content, self.encoding = url, status_code, content, encoding

    def json(self):
        return json.loads(self.content.decode("utf-8", errors="replace"))


def within(seconds: float, fn):
    """fn() in a thread of its own; FetchLimit when it takes longer (the thread is left to its own time limits)."""
    done: Dict = {}
    ctx = contextvars.copy_context()

    def run():
        try:
            done["value"] = ctx.run(fn)
        except BaseException as e:
            done["error"] = e

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(seconds)
    if worker.is_alive():
        raise FetchLimit(f"The server did not finish its answer within {int(seconds)} seconds.")
    if "error" in done:
        raise done["error"]
    return done["value"]


def _proxy_for(target: str) -> str:
    """The proxy that requests uses for target: the user's own setting (environment or system), or ""."""
    try:
        return requests.utils.select_proxy(target, requests.utils.get_environ_proxies(target)) or ""
    except Exception:
        return ""


def _addresses(host: str, port: int) -> set:
    return {str(info[4][0]).split("%")[0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}


def _through_users_proxy(target: str, refused: Dict) -> None:
    """A page read through a proxy the user set up (often one in the home network or on this PC): the connection to that
    proxy is allowed. The proxy looks up the page's name itself, so the name is looked up here first and must lead only
    to the internet; else FetchLimit. Without a proxy nothing changes (the socket layer checks every address)."""
    proxy = _proxy_for(target)
    if not proxy:
        return
    p = urlparse(proxy if "://" in proxy else "http://" + proxy)
    try:
        refused.setdefault("allow", set()).update(_addresses(p.hostname or "", p.port or 8080))
    except (OSError, UnicodeError):
        return   # the proxy cannot be found: the connection fails on its own
    t = urlparse(target)
    try:
        found = _addresses(t.hostname or "", t.port or (443 if t.scheme == "https" else 80))
    except (OSError, UnicodeError):
        found = set()
    if not found or not all(is_internet_ip(ip) for ip in found):
        raise FetchLimit(NOT_ON_THE_INTERNET)
