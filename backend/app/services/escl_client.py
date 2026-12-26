"""Scanners on the home network that speak eSCL ("AirScan", "Mopria Scan"): what a scanner can do, its state, a scan
job and its pages (docs/design/eyes.md, section 1).

eSCL is plain HTTP(S) with small XML messages, no driver:
* GET  <base>/ScannerCapabilities   what it can do (flatbed, feeder, two-sided, colour modes, resolutions, formats)
* GET  <base>/ScannerStatus         Idle / Processing / Stopped, and the feeder's state (loaded, empty, jam, open)
* POST <base>/ScanJobs              ScanSettings; 201 Created with the job's address in Location
* GET  <job>/NextDocument           one page; 404 when there are no more, 503 while the page is not ready
* DELETE <job>                      cancel

Rules (section 1.4): only addresses of the home network (netguard.classify "lan"), every request through the network
guard as feature "scanner", no redirects, size and time limits, XML without a document type declaration. A scanner on
https uses a certificate it made itself: its SHA-256 is remembered at the first contact (Scanner.fingerprint) and must
stay the same afterwards.
Nothing is stored here: the pages are returned to the caller.
"""
import hashlib
import ipaddress
import os
import socket
import time
import warnings
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from typing import Callable, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import requests
import urllib3

from app.core import netguard

FEATURE = "scanner"
PURPOSE = "scan a letter"
NS = {"scan": "http://schemas.hp.com/imaging/escl/2011/05/03", "pwg": "http://www.pwg.org/schemas/2010/12/sm"}

TIMEOUT = 10                  # seconds for one answer of the scanner
MAX_XML = 1024 * 1024         # capabilities and status are a few KB
MAX_PAGE = 40 * 1024 * 1024   # one page as JPEG or PDF
PAGE_SECONDS = 120            # one page may take this long, retries for "not ready" included
MAX_PAGES = 50                # pages of one scan
RETRY_SECONDS = 1.0           # wait after "not ready" (503)

# page sizes in 1/300 inch, as eSCL counts them
PAPER = {"A4": (2480, 3508), "Letter": (2550, 3300)}
SOURCES = {"Platen": "scan:Platen/scan:PlatenInputCaps", "Feeder": "scan:Adf/scan:AdfSimplexInputCaps",
           "Camera": "scan:Camera/scan:CameraInputCaps"}
COLOR_MODES = ("Grayscale8", "RGB24", "BlackAndWhite1")

# The tests, and a tester with the pretend scanner of tools/escl_mock_server.py, run a scanner on this PC; otherwise the
# engine never talks to this PC as if it were a scanner.
ALLOW_THIS_PC = os.getenv("STARKLLM_SCANNER_ON_THIS_PC") == "1"


class ScannerError(Exception):
    """code: not_home_network, offline, unreachable, timeout, busy, jam, empty, open, no_pages, too_large, bad_answer,
    certificate_changed. The app shows its own text for each code; detail is for the log."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


@dataclass
class Scanner:
    host: str
    port: int = 80
    rs: str = "eSCL"
    https: bool = False
    name: str = ""
    uuid: str = ""
    fingerprint: str = ""     # sha256 of the certificate (https only), remembered at the first contact

    @property
    def base(self) -> str:
        host = f"[{self.host}]" if ":" in self.host else self.host
        path = (self.rs or "").strip("/")
        return f"{'https' if self.https else 'http'}://{host}:{int(self.port)}" + (f"/{path}" if path else "")

    def as_dict(self) -> Dict:
        return asdict(self)


# ---------------------------------------------------------------------------------------------------------------
# addresses
# ---------------------------------------------------------------------------------------------------------------
def _ip_allowed(ip) -> bool:
    if ip.is_multicast or ip.is_unspecified or ip.is_reserved:
        return False
    if isinstance(ip, ipaddress.IPv4Address) and (ip == ipaddress.IPv4Address("255.255.255.255")
                                                   or str(ip).startswith("0.")):
        return False
    zone = netguard.classify(str(ip))
    return zone == "lan" or (ALLOW_THIS_PC and zone == "this_pc")


def _addresses(host: str) -> List[str]:
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except (OSError, UnicodeError):
        return []
    return sorted({info[4][0].split("%")[0] for info in infos})


def check_host(host: str) -> str:
    """The host if it is a device of the home network, else ScannerError("not_home_network"). A name ("scanner.local")
    counts only when every address it stands for is one."""
    h = (host or "").strip().strip("[]")
    if not h or len(h) > 253 or any(c in h for c in "/?#@ \\"):
        raise ScannerError("not_home_network", "no valid address")
    try:
        ip = ipaddress.ip_address(h.split("%")[0])
    except ValueError:
        ip = None
    if ip is not None:
        if not _ip_allowed(ip):
            raise ScannerError("not_home_network", h)
        return h
    found = _addresses(h)   # "scanner.local", or the bare name a home router gives its devices ("printer")
    if not found or not all(_ip_allowed(ipaddress.ip_address(a)) for a in found):
        raise ScannerError("not_home_network", h)
    return h


def _same_device(scanner: Scanner, url: str) -> bool:
    u = urlparse(url)
    port = u.port or (443 if u.scheme == "https" else 80)
    return ((u.hostname or "").lower() == scanner.host.strip("[]").lower() and port == int(scanner.port)
            and u.scheme == ("https" if scanner.https else "http"))


# ---------------------------------------------------------------------------------------------------------------
# requests
# ---------------------------------------------------------------------------------------------------------------
def _read(resp, limit: int) -> bytes:
    size = resp.headers.get("Content-Length")
    if size and size.isdigit() and int(size) > limit:
        resp.close()
        raise ScannerError("too_large", f"{size} bytes")
    chunks, total = [], 0
    for chunk in resp.iter_content(64 * 1024):
        total += len(chunk)
        if total > limit:
            resp.close()
            raise ScannerError("too_large", f"more than {limit} bytes")
        chunks.append(chunk)
    return b"".join(chunks)


def call(scanner: Scanner, method: str, where: str, *, data: Optional[bytes] = None, timeout: float = TIMEOUT,
         limit: int = MAX_XML) -> Tuple[int, Dict[str, str], bytes]:
    """One request to the scanner: (status, headers, body). where: a path below the scanner's base, or the absolute
    address of a job on the same device."""
    url = where if where.startswith(("http://", "https://")) else f"{scanner.base}/{where.lstrip('/')}"
    if not _same_device(scanner, url):
        raise ScannerError("bad_answer", "address of another device")
    check_host(scanner.host)
    seen: Dict[str, object] = {}

    def look(sock) -> None:
        peer = getattr(sock, "getpeercert", None)
        if not scanner.https or peer is None:
            return
        der = peer(binary_form=True) or b""
        seen["fingerprint"] = hashlib.sha256(der).hexdigest()
        if scanner.fingerprint and seen["fingerprint"] != scanner.fingerprint:
            seen["changed"] = True
            netguard.end_connection(sock)

    headers = {"Content-Type": "text/xml"} if data is not None else {}
    try:
        with warnings.catch_warnings():
            # the certificate is checked by its fingerprint (look), not by a certificate authority
            warnings.simplefilter("ignore", urllib3.exceptions.InsecureRequestWarning)
            with netguard.connections_to(look):
                resp = netguard.request(method, url, feature=FEATURE, purpose=PURPOSE, data=data, headers=headers,
                                        timeout=timeout, stream=True, allow_redirects=False, verify=False)
                body = _read(resp, limit)
    except netguard.OfflineBlocked as e:
        raise ScannerError("offline", str(e)) from None
    except requests.exceptions.Timeout as e:
        raise ScannerError("timeout", str(e)) from None
    except requests.exceptions.RequestException as e:
        if seen.get("changed"):
            raise ScannerError("certificate_changed", scanner.host) from None
        raise ScannerError("unreachable", str(e)) from None
    if seen.get("changed"):
        raise ScannerError("certificate_changed", scanner.host)
    if scanner.https and not scanner.fingerprint and seen.get("fingerprint"):
        scanner.fingerprint = str(seen["fingerprint"])
    return resp.status_code, dict(resp.headers), body


# ---------------------------------------------------------------------------------------------------------------
# XML
# ---------------------------------------------------------------------------------------------------------------
def _xml(data: bytes) -> ET.Element:
    head = data[:4096].lower()
    if b"<!doctype" in head or b"<!entity" in data.lower():
        raise ScannerError("bad_answer", "document type declaration")
    try:
        return ET.fromstring(data)
    except ET.ParseError as e:
        raise ScannerError("bad_answer", f"XML: {e}") from None


def _text(el: Optional[ET.Element], path: str, default: str = "") -> str:
    found = el.find(path, NS) if el is not None else None
    return (found.text or "").strip() if found is not None and found.text else default


def _int(el: ET.Element, path: str) -> Optional[int]:
    value = _text(el, path)
    return int(value) if value.isdigit() else None


def _unique(values) -> List[str]:
    out = []
    for v in values:
        v = (v or "").strip()
        if v and v not in out:
            out.append(v)
    return out


def _input_caps(el: ET.Element) -> Dict:
    resolutions = set()
    for r in el.iterfind(".//scan:DiscreteResolution", NS):
        x, y = _int(r, "scan:XResolution"), _int(r, "scan:YResolution")
        if x and (y is None or y == x):
            resolutions.add(x)
    return {
        "max_width": _int(el, "scan:MaxWidth"),
        "max_height": _int(el, "scan:MaxHeight"),
        "color_modes": _unique(m.text for m in el.iterfind(".//scan:ColorMode", NS)),
        "formats": _unique([f.text for f in el.iterfind(".//pwg:DocumentFormat", NS)]
                           + [f.text for f in el.iterfind(".//scan:DocumentFormatExt", NS)]),
        "resolutions": sorted(resolutions),
    }


def parse_capabilities(data: bytes) -> Dict:
    root = _xml(data)
    sources = {}
    for name, path in SOURCES.items():
        el = root.find(path, NS)
        if el is not None:
            sources[name] = _input_caps(el)
    return {
        "version": _text(root, "pwg:Version", "2.0"),
        "make_and_model": _text(root, "pwg:MakeAndModel"),
        "uuid": _text(root, "scan:UUID"),
        "sources": sources,
        "duplex": root.find("scan:Adf/scan:AdfDuplexInputCaps", NS) is not None,
    }


_STATE = {"Idle": "idle", "Processing": "busy", "Testing": "busy", "Stopped": "stopped", "Down": "stopped"}
_FEEDER = {"ScannerAdfLoaded": "loaded", "ScannerAdfEmpty": "empty", "ScannerAdfJam": "jam",
           "ScannerAdfHatchOpen": "open", "ScannerAdfMispick": "jam", "ScannerAdfDuplexPageTooShort": "jam",
           "ScannerAdfDuplexPageTooLong": "jam", "ScannerAdfMultipickDetected": "jam", "ScannerAdfInputTrayFailed": "jam",
           "ScannerAdfInputTrayOverloaded": "jam", "ScannerAdfProcessing": "loaded"}


def parse_status(data: bytes) -> Dict:
    root = _xml(data)
    state = _text(root, "pwg:State")
    feeder = _text(root, "scan:AdfState")
    return {"state": _STATE.get(state, "unknown"), "feeder": _FEEDER.get(feeder, "unknown") if feeder else None}


def _nearest(value: int, choices: List[int]) -> int:
    return min(choices, key=lambda c: (abs(c - value), -c)) if choices else value


def scan_settings(caps: Dict, *, source: str = "Platen", color: str = "Grayscale8", dpi: int = 300,
                  paper: str = "A4", duplex: bool = False) -> bytes:
    """The ScanSettings for one job, fitted to what the scanner said it can do: a source it has, a colour mode and
    resolution it offers (the nearest), the page clipped to its largest size, JPEG when it can (a JPEG page can be
    checked and turned before the PDF is made), else PDF."""
    sources = caps.get("sources") or {}
    if source not in sources:
        source = "Platen" if "Platen" in sources else next(iter(sources), "Platen")
    sc = sources.get(source) or {}
    modes = sc.get("color_modes") or list(COLOR_MODES)
    if color not in modes:
        color = next((m for m in COLOR_MODES if m in modes), modes[0])
    dpi = _nearest(int(dpi), sc.get("resolutions") or [])
    width, height = PAPER.get(paper, PAPER["A4"])
    width = min(width, sc.get("max_width") or width)
    height = min(height, sc.get("max_height") or height)
    formats = sc.get("formats") or ["image/jpeg"]
    fmt = "image/jpeg" if "image/jpeg" in formats else ("application/pdf" if "application/pdf" in formats else formats[0])
    two_sided = bool(duplex and source == "Feeder" and caps.get("duplex"))

    ET.register_namespace("scan", NS["scan"])
    ET.register_namespace("pwg", NS["pwg"])
    s, p = "{%s}" % NS["scan"], "{%s}" % NS["pwg"]
    root = ET.Element(s + "ScanSettings")
    ET.SubElement(root, p + "Version").text = caps.get("version") or "2.0"
    region = ET.SubElement(ET.SubElement(root, p + "ScanRegions"), p + "ScanRegion")
    ET.SubElement(region, p + "Height").text = str(height)
    ET.SubElement(region, p + "ContentRegionUnits").text = "escl:ThreeHundredthsOfInches"
    ET.SubElement(region, p + "Width").text = str(width)
    ET.SubElement(region, p + "XOffset").text = "0"
    ET.SubElement(region, p + "YOffset").text = "0"
    ET.SubElement(root, p + "InputSource").text = source
    if source == "Feeder":
        ET.SubElement(root, s + "Duplex").text = "true" if two_sided else "false"
    ET.SubElement(root, s + "ColorMode").text = color
    ET.SubElement(root, s + "XResolution").text = str(dpi)
    ET.SubElement(root, s + "YResolution").text = str(dpi)
    ET.SubElement(root, p + "DocumentFormat").text = fmt
    ET.SubElement(root, s + "DocumentFormatExt").text = fmt
    return b'<?xml version="1.0" encoding="UTF-8"?>' + ET.tostring(root)


# ---------------------------------------------------------------------------------------------------------------
# the scanner
# ---------------------------------------------------------------------------------------------------------------
def capabilities(scanner: Scanner, timeout: float = TIMEOUT) -> Dict:
    status, _, body = call(scanner, "GET", "ScannerCapabilities", timeout=timeout)
    if status != 200:
        raise ScannerError("bad_answer", f"capabilities: HTTP {status}")
    caps = parse_capabilities(body)
    if not caps["sources"]:
        raise ScannerError("bad_answer", "no flatbed, feeder or camera")
    return caps


def status(scanner: Scanner) -> Dict:
    code, _, body = call(scanner, "GET", "ScannerStatus")
    if code != 200:
        raise ScannerError("bad_answer", f"status: HTTP {code}")
    return parse_status(body)


def _feeder_problem(scanner: Scanner) -> Optional[str]:
    try:
        feeder = status(scanner).get("feeder")
    except ScannerError:
        return None
    return feeder if feeder in ("empty", "jam", "open") else None


def start_job(scanner: Scanner, settings: bytes) -> str:
    code, headers, _ = call(scanner, "POST", "ScanJobs", data=settings)
    if code in (503, 409):
        raise ScannerError(_feeder_problem(scanner) or "busy", f"HTTP {code}")
    if code != 201:
        raise ScannerError(_feeder_problem(scanner) or "bad_answer", f"scan job: HTTP {code}")
    location = next((v for k, v in headers.items() if k.lower() == "location"), "")
    if not location:
        raise ScannerError("bad_answer", "scan job without an address")
    job = urljoin(scanner.base + "/", location)
    if not _same_device(scanner, job):
        raise ScannerError("bad_answer", "scan job on another device")
    return job.rstrip("/")


def next_page(scanner: Scanner, job: str, *, seconds: Optional[float] = None,
              sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic
              ) -> Optional[Tuple[str, bytes]]:
    """(content type, bytes) of the next page, or None when the job has no more pages."""
    end = clock() + (PAGE_SECONDS if seconds is None else seconds)
    while True:
        code, headers, body = call(scanner, "GET", f"{job}/NextDocument", timeout=max(TIMEOUT, 60), limit=MAX_PAGE)
        if code == 200 and body:
            kind = next((v for k, v in headers.items() if k.lower() == "content-type"), "image/jpeg")
            return kind.split(";")[0].strip().lower(), body
        if code in (404, 410):
            return None
        if code != 503:
            raise ScannerError(_feeder_problem(scanner) or "bad_answer", f"page: HTTP {code}")
        if clock() + RETRY_SECONDS > end:
            raise ScannerError("timeout", "page not ready")
        sleep(RETRY_SECONDS)


def cancel(scanner: Scanner, job: str) -> None:
    try:
        call(scanner, "DELETE", job, timeout=5)
    except ScannerError:
        pass


def scan(scanner: Scanner, settings: bytes, *, max_pages: int = MAX_PAGES,
         sleep: Callable[[float], None] = time.sleep) -> List[Tuple[str, bytes]]:
    """All pages of one job: one from the flatbed, all loaded ones from the feeder. On any error the job is cancelled
    on the scanner and the pages are dropped."""
    job = start_job(scanner, settings)
    pages: List[Tuple[str, bytes]] = []
    try:
        while len(pages) < max_pages:
            page = next_page(scanner, job, sleep=sleep)
            if page is None:
                break
            pages.append(page)
        else:
            cancel(scanner, job)
    except BaseException:
        cancel(scanner, job)
        raise
    if not pages:
        raise ScannerError(_feeder_problem(scanner) or "no_pages", "the scanner sent no page")
    return pages
