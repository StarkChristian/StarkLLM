"""Finding eSCL scanners on the home network, and the scanners the administrator saved (docs/design/eyes.md, 1.3).

* One mDNS question for `_uscan._tcp.local` (http) and `_uscans._tcp.local` (https), sent from a port of its own to
  224.0.0.251:5353. A responder answers such a question directly to that port (RFC 6762, 6.7), so nothing listens
  on 5353 and the system's own mDNS service is not disturbed. Answers are collected for SEARCH_SECONDS.
* The TXT record names the path of the scanner's service (`rs`, usually "eSCL"), the model (`ty`), the sources
  (`is`), two-sided scanning (`duplex`) and the device's UUID.
* Only devices with home-network addresses are kept (escl_client.check_host rules).
* The question is recorded by the network guard as feature "scanner_search" and not asked while fully offline.
Saved scanners are kept in scanners.json in StarkLLM's data folder (name, address, port, path, http/https, UUID and the
fingerprint of an https certificate); no picture, no page.
"""
import ipaddress
import json
import os
import secrets
import socket
import struct
import tempfile
import threading
import time
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from app.core import netguard
from app.core.config import settings
from app.services import escl_client
from app.services.escl_client import Scanner, ScannerError

SEARCH_FEATURE = "scanner_search"
MDNS = ("224.0.0.251", 5353)
SERVICES = {"_uscan._tcp.local": False, "_uscans._tcp.local": True}   # service -> https
SEARCH_SECONDS = 2.0
MAX_SAVED = 20
PTR, TXT, A, AAAA, SRV = 12, 16, 1, 28, 33


# ---------------------------------------------------------------------------------------------------------------
# DNS messages
# ---------------------------------------------------------------------------------------------------------------
def _name(name: str) -> bytes:
    out = b""
    for label in name.rstrip(".").split("."):
        raw = label.encode("utf-8")
        if not 0 < len(raw) < 64:
            raise ValueError("bad DNS label")
        out += bytes([len(raw)]) + raw
    return out + b"\x00"


def build_query(qid: int = 0, names: Iterable[str] = SERVICES) -> bytes:
    names = list(names)
    head = struct.pack("!HHHHHH", qid & 0xFFFF, 0, len(names), 0, 0, 0)
    return head + b"".join(_name(n) + struct.pack("!HH", PTR, 1) for n in names)


def _read_name(data: bytes, pos: int) -> Tuple[str, int]:
    labels, end, jumps = [], None, 0
    while True:
        if pos >= len(data):
            raise ValueError("name outside the message")
        size = data[pos]
        if size & 0xC0 == 0xC0:
            if pos + 1 >= len(data) or jumps > 20:
                raise ValueError("bad name pointer")
            if end is None:
                end = pos + 2
            pos = ((size & 0x3F) << 8) | data[pos + 1]
            jumps += 1
            continue
        if size == 0:
            return ".".join(labels), (end if end is not None else pos + 1)
        if size > 63 or pos + 1 + size > len(data):
            raise ValueError("bad label")
        labels.append(data[pos + 1:pos + 1 + size].decode("utf-8", "replace"))
        pos += 1 + size


def _txt(raw: bytes) -> Dict[str, str]:
    out, pos = {}, 0
    while pos < len(raw):
        size = raw[pos]
        item = raw[pos + 1:pos + 1 + size].decode("utf-8", "replace")
        pos += 1 + size
        key, _, value = item.partition("=")
        if key and key.lower() not in out:
            out[key.lower()] = value
    return out


def parse_message(data: bytes) -> List[Dict]:
    """The resource records of a DNS message (answers and additional records): name, type and the parsed data. A
    broken message gives the records read until then."""
    records: List[Dict] = []
    try:
        _qid, _flags, qd, an, ns, ar = struct.unpack("!HHHHHH", data[:12])
        pos = 12
        for _ in range(qd):
            _, pos = _read_name(data, pos)
            pos += 4
        for _ in range(an + ns + ar):
            name, pos = _read_name(data, pos)
            rtype, _rclass, _ttl, size = struct.unpack("!HHIH", data[pos:pos + 10])
            pos += 10
            raw, start = data[pos:pos + size], pos
            pos += size
            if len(raw) != size:
                break
            rec = {"name": name.lower(), "type": rtype}
            if rtype == PTR:
                rec["target"] = _read_name(data, start)[0]
            elif rtype == SRV:
                _prio, _weight, port = struct.unpack("!HHH", raw[:6])
                rec["port"], rec["target"] = port, _read_name(data, start + 6)[0].lower()
            elif rtype == TXT:
                rec["txt"] = _txt(raw)
            elif rtype == A and size == 4:
                rec["address"] = socket.inet_ntoa(raw)
            elif rtype == AAAA and size == 16:
                rec["address"] = str(ipaddress.IPv6Address(raw))
            else:
                continue
            records.append(rec)
    except (struct.error, ValueError, IndexError):
        pass
    return records


def _home(address: str) -> bool:
    try:
        escl_client.check_host(address)
        return True
    except ScannerError:
        return False


def scanners_in(records: List[Dict], source: Optional[str] = None) -> List[Scanner]:
    """The scanners the records describe; one per device (UUID, else address and port), https before http.
    source: the address the answer came from, used when the answer names no address for the host."""
    by_name: Dict[str, List[Dict]] = {}
    for r in records:
        by_name.setdefault(r["name"], []).append(r)
    found: Dict[str, Scanner] = {}
    for r in records:
        if r["type"] != PTR or r["name"] not in SERVICES:
            continue
        instance = r["target"].lower()
        srv = next((x for x in by_name.get(instance, []) if x["type"] == SRV), None)
        if srv is None:
            continue
        txt = next((x["txt"] for x in by_name.get(instance, []) if x["type"] == TXT), {})
        addresses = [x["address"] for x in by_name.get(srv["target"], []) if "address" in x]
        if source:
            addresses.append(source)
        address = next((a for a in addresses if ":" not in a and _home(a)), None) \
            or next((a for a in addresses if _home(a)), None)
        if address is None:
            continue
        label = r["target"][: -len(r["name"]) - 1] if r["target"].lower().endswith("." + r["name"]) else r["target"]
        s = Scanner(host=address, port=srv["port"], rs=(txt.get("rs") or "eSCL").strip("/"), https=SERVICES[r["name"]],
                    name=(txt.get("ty") or label)[:120], uuid=(txt.get("uuid") or "").lower()[:64])
        key = s.uuid or f"{s.host}:{s.port}"
        if key not in found or (s.https and not found[key].https):
            found[key] = s
    return list(found.values())


# ---------------------------------------------------------------------------------------------------------------
# the search
# ---------------------------------------------------------------------------------------------------------------
def search(seconds: float = SEARCH_SECONDS, sock_factory: Callable[[], socket.socket] = None) -> List[Scanner]:
    """Asks the home network once which eSCL scanners there are. Empty while fully offline."""
    if netguard.is_offline():
        netguard.record(SEARCH_FEATURE, MDNS[0], purpose="find scanners", scheme="mdns", port=MDNS[1],
                        method="QUERY", outcome="blocked", bytes_out=0, error="offline mode")
        return []
    qid = secrets.randbits(16)
    query = build_query(qid)
    netguard.record(SEARCH_FEATURE, MDNS[0], purpose="find scanners", scheme="mdns", port=MDNS[1], method="QUERY",
                    bytes_out=len(query))
    sock = sock_factory() if sock_factory else socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    found: Dict[str, Scanner] = {}
    try:
        if not sock_factory:
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
            sock.bind(("", 0))
        sock.sendto(query, MDNS)
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            sock.settimeout(left)
            try:
                data, (sender, *_rest) = sock.recvfrom(9000)
            except socket.timeout:
                break
            if len(data) < 12 or struct.unpack("!H", data[:2])[0] not in (qid, 0) or not _home(sender):
                continue
            for s in scanners_in(parse_message(data), source=sender):
                key = s.uuid or f"{s.host}:{s.port}"
                if key not in found or (s.https and not found[key].https):
                    found[key] = s
    except OSError:
        pass   # no network, or multicast not allowed here: the user can still type the address
    finally:
        sock.close()
    return sorted(found.values(), key=lambda s: (s.name.lower(), s.host))


# ---------------------------------------------------------------------------------------------------------------
# saved scanners
# ---------------------------------------------------------------------------------------------------------------
_lock = threading.Lock()


def _file() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(settings.UPLOAD_DIR)), "scanners.json")


def _load() -> List[Dict]:
    try:
        with open(_file(), encoding="utf-8") as f:
            items = json.load(f)
        return [i for i in items if isinstance(i, dict) and i.get("id") and i.get("host")] if isinstance(items, list) else []
    except (OSError, ValueError):
        return []


def _write(items: List[Dict]) -> None:
    path = _file()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(items, f)
    os.replace(tmp, path)


_FIELDS = ("host", "port", "rs", "https", "name", "uuid", "fingerprint")


def saved() -> List[Dict]:
    return _load()


def scanner_of(item: Dict) -> Scanner:
    return Scanner(**{k: item[k] for k in _FIELDS if k in item})


def get(scanner_id: str) -> Optional[Dict]:
    return next((i for i in _load() if i["id"] == scanner_id), None)


def save(scanner: Scanner) -> Dict:
    """Saves a scanner (the same device again: its entry is updated, so a new address is learnt by its UUID)."""
    with _lock:
        items = _load()
        old = next((i for i in items if (scanner.uuid and i.get("uuid") == scanner.uuid)
                    or (i["host"] == scanner.host and int(i["port"]) == int(scanner.port))), None)
        entry = {"id": old["id"] if old else secrets.token_hex(6), **scanner.as_dict(),
                 "added": old.get("added") if old else time.strftime("%Y-%m-%d")}
        if old and not scanner.fingerprint and old.get("host") == scanner.host:
            entry["fingerprint"] = old.get("fingerprint", "")
        items = [i for i in items if i is not old]
        if len(items) >= MAX_SAVED:
            raise ScannerError("bad_answer", "too many saved scanners")
        items.append(entry)
        _write(items)
        return entry


def update_fingerprint(scanner_id: str, fingerprint: str) -> None:
    with _lock:
        items = _load()
        for i in items:
            if i["id"] == scanner_id and not i.get("fingerprint"):
                i["fingerprint"] = fingerprint
                _write(items)
                return


def forget(scanner_id: str) -> bool:
    with _lock:
        items = _load()
        left = [i for i in items if i["id"] != scanner_id]
        if len(left) == len(items):
            return False
        _write(left)
        return True


def is_saved(scanner: Scanner, items: List[Dict]) -> bool:
    return any((scanner.uuid and i.get("uuid") == scanner.uuid)
               or (i["host"] == scanner.host and int(i["port"]) == int(scanner.port)) for i in items)
