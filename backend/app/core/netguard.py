"""The one place where StarkLLM's engine may reach the network (roadmap phase 3, "provable privacy").

Every outgoing connection of the engine goes through this module:

* it is recorded locally (time, destination host, purpose, bytes, feature) in ``data/network_log.jsonl``, so Settings can
  show it and the user can export it. The log holds hosts only, never a path, a query or a body: a search term or a
  file name never lands in it;
* the "fully offline" switch (``data/privacy.json`` or ``STARKLLM_OFFLINE=1``) makes every connection except the ones
  to this PC (the local Ollama, the engine itself) fail before anything is sent.

Code must not use ``requests``, ``httpx``, ``urllib`` or a socket directly: a test greps the code for that
(``backend/tests/test_network_layer.py``). Libraries that bring their own client (web search, the YouTube transcript
library, model downloads of faster-whisper) are wrapped in :func:`external`, which records and blocks the same way.
As a second line of defence :func:`install` puts a check into ``socket`` itself: in offline mode no Python code can
open a connection or resolve a name outside this PC, and in online mode a connection that did not come through this
module is recorded as "unattributed" so it is visible. Clients written in other languages (the search library uses a
Rust client) do not pass through ``socket``; for them the guard in :func:`external` is the barrier, and the Docker run
without network (docs/verify-privacy.md) is the proof.
"""
import contextlib
import contextvars
import imaplib
import ipaddress
import json
import logging
import os
import socket
import ssl
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Dict, Iterator, List, Optional
from urllib.parse import urlparse

import requests

from app.core import netlevel

logger = logging.getLogger(__name__)

DATA_DIR = "data"
LOG_FILE = "network_log.jsonl"
STATE_FILE = "privacy.json"
MAX_LOG_BYTES = 4 * 1024 * 1024  # the log is trimmed to its newest MAX_KEEP lines when it grows past this
MAX_KEEP = 5000

# Feature keys the panel shows (the UI translates them); the text is the English default of the purpose.
FEATURES: Dict[str, str] = {
    "model_download": "Download of an AI model by the local Ollama",
    "ollama_cloud_model": "A cloud model of Ollama (it runs on Ollama's servers, not on this PC)",
    "web_search": "Web search the user switched on for a question",
    "web_import": "Import of a web page the user entered",
    "youtube_import": "Import of a YouTube transcript the user entered",
    "github_import": "Import of a GitHub repository the user entered",
    "market_prices": "Live prices in the dashboard widget the user switched on",
    "cloud_llm": "Chat with the online AI provider the user configured",
    "speech_model_download": "One-time download of the speech recognition model",
    "ocr_language_pack": "Download of one OCR language file the user asked for in Settings",
    "reranker_model_download": "One-time download of the search reranker model the user asked for in Settings",
    "mail_import": "Check of the e-mail account the user added for letters (attachments only, read-only)",
    "ollama": "The AI engine (Ollama) on another device, as set in the engine's configuration",
    "unattributed": "A connection that did not go through StarkLLM's network layer",
}


class OfflineBlocked(requests.exceptions.ConnectionError):
    """Raised instead of connecting while the fully offline switch is on. It is a ConnectionError (and so an OSError)
    on purpose: every caller that already handles an unreachable server handles this too."""

    def __init__(self, host: str, feature: str = ""):
        self.host = host
        self.feature = feature
        super().__init__(f"Fully offline mode is on: the connection to {host or 'the internet'} was blocked.")


# ---------------------------------------------------------------------------------------------------------------
# state: the connection level (netlevel.py); "offline" means any level but "connected"
# ---------------------------------------------------------------------------------------------------------------
_lock = threading.RLock()
_state: Optional[Dict] = None
_last_stopped: List[str] = []


def _state_path() -> str:
    return os.path.join(DATA_DIR, STATE_FILE)


def _log_path() -> str:
    return os.path.join(DATA_DIR, LOG_FILE)


def _load_state() -> Dict:
    global _state
    with _lock:
        if _state is None:
            try:
                with open(_state_path(), encoding="utf-8") as f:
                    text = f.read()
            except FileNotFoundError:
                text = None   # nothing saved yet
            except (OSError, ValueError):
                text = ""     # there is a state, and it cannot be read: the safe reading
            data = netlevel.read_state(text)
            level = data["level"]
            who = lambda key: data[key] if level != "connected" and isinstance(data.get(key), int) else None  # noqa: E731
            _state = {"level": level, "set_by": who("set_by"),
                      "confidential_by": who("confidential_by") if "confidential_by" in data else who("set_by")}
            wanted = netlevel.from_env(os.environ)
            if netlevel.rank(wanted) > netlevel.rank(level):
                # the desktop app starts the engine with the level the user left: that sticks. Nobody signed in did
                # it, so nobody is kept for it (only the administrator or the desktop app open it again).
                _state.update(level=wanted, confidential_by=None)
                _save_state()
        return _state


def _save_state() -> None:
    try:
        os.makedirs(DATA_DIR or ".", exist_ok=True)
        tmp = _state_path() + ".tmp"
        level = _state["level"]
        saved = {"offline": level != "connected"}
        if level == "home":
            saved["level"] = level
        if level != "connected" and _state["set_by"] is not None:
            saved["set_by"] = _state["set_by"]
        if level == "confidential" and _state["confidential_by"] != _state["set_by"]:
            saved["confidential_by"] = _state["confidential_by"]
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(saved, f)
        os.replace(tmp, _state_path())
    except OSError as e:
        logger.warning("could not save the offline switch: %s", e)


def is_offline() -> bool:
    return _load_state()["level"] != "connected"


def level() -> str:
    """The connection level of the engine: "connected", "home" or "confidential"."""
    return _load_state()["level"]


def set_level(value: str, set_by: Optional[int] = None, only_tighter: bool = False) -> str:
    """Sets the connection level and returns the level that is in force. set_by is the account that does it (None: the
    desktop app or the environment). Who closed it first stays the one who did (a second account cannot take it over
    and then open it); going from home to confidential keeps its own account, see may_open."""
    if value not in netlevel.LEVELS:
        raise ValueError(f"unknown connection level: {value!r}")
    with _lock:
        state = _load_state()
        old, new = netlevel.rank(state["level"]), netlevel.rank(value)
        if only_tighter and new <= old:
            return state["level"]
        if old == 0 and new > 0:
            state["set_by"] = set_by
        if new == 2 and old < 2:
            state["confidential_by"] = set_by
        if new < 2:
            state["confidential_by"] = None
        if new == 0:
            state["set_by"] = None
        state["level"] = value
        _save_state()
        _last_stopped[:] = _stop_refused() if new > old else []
        return value


def last_stopped() -> List[str]:
    """The features whose running transfers the last change of the level ended."""
    return list(_last_stopped)


def may_open(value: str, account: int) -> bool:
    """May this account (not the administrator, who always may) go from the level in force to this more open one? Only
    when it closed every step in between itself."""
    state = _load_state()
    old, new = netlevel.rank(state["level"]), netlevel.rank(value)
    steps = [state["set_by"]] if old >= 1 > new else []
    if old == 2 > new:
        steps.append(state["confidential_by"])
    return all(by is not None and by == account for by in steps)


def offline_set_by() -> Optional[int]:
    """The id of the account that turned the switch on; None when it is off, or when it came from STARKLLM_OFFLINE or
    the desktop app on this PC."""
    state = _load_state()
    return state["set_by"] if state["level"] != "connected" else None


def set_offline(value: bool, set_by: Optional[int] = None) -> bool:
    """Turns the fully offline switch on (level "confidential") or off and returns the new state. STARKLLM_OFFLINE=1 at
    start turns it on.
    set_by is the account that turns it on (None: the desktop app or the environment). Turning on a switch that is
    already on keeps who turned it on first, so a second account cannot take it over and then turn it off."""
    set_level("confidential" if value else "connected", set_by=set_by)
    return is_offline()


def reset_for_tests() -> None:
    global _state, _local_counts
    with _lock:
        _state = None
        _local_counts = {}
        _last_stopped.clear()
        _connected.clear()
        _home.update(nets=[], until=0.0)
        _names.clear()
        _this_pc_cache.update(ips=set(), at=0.0)
        _ollama_cache.update(name=None)


# ---------------------------------------------------------------------------------------------------------------
# where a connection goes
# ---------------------------------------------------------------------------------------------------------------
_real_getaddrinfo = socket.getaddrinfo
_real_connect = socket.socket.connect
_real_connect_ex = socket.socket.connect_ex
_real_sendto = socket.socket.sendto
_real_sendmsg = getattr(socket.socket, "sendmsg", None)  # not on Windows
_this_pc_cache: Dict = {"ips": set(), "at": 0.0}
_names: Dict[str, str] = {}  # ip -> the name it was resolved from, to say a host instead of a number in the log


def _ollama_host() -> str:
    try:
        from app.core.config import settings
        return (urlparse(settings.OLLAMA_BASE_URL).hostname or "").lower()
    except Exception:  # never fail a request because of the log
        return ""


FIXED_NAMES = frozenset({"localhost", "host.docker.internal", "ip6-localhost", "127.0.0.1", "::1", "0.0.0.0", ""})
LOCAL_NAMES = (".local", ".lan", ".internal", ".home.arpa")
_ollama_cache: Dict = {"name": None, "at": 0.0, "ips": set(), "here": True}


def _own_ips() -> set:
    """The addresses of this PC's network cards, as far as its name tells them."""
    try:
        return {info[4][0] for info in _real_getaddrinfo(socket.gethostname(), None)}
    except OSError:
        return set()


def _here(name: str, ips: set, own: set) -> bool:
    """Is the configured Ollama on this PC? Yes for loopback, the Docker host, an address of this PC, and for an
    engine in a container a neighbour on Docker's own network (an Ollama container, the bridge to the PC)."""
    if name in FIXED_NAMES or name.endswith(".localhost"):
        return True

    def here(ip: str) -> bool:
        try:
            a = ipaddress.ip_address(ip.split("%")[0])
        except ValueError:
            return False
        return a.is_loopback or ip in own or (a.version == 4 and a in _DOCKER_NET and os.path.exists("/.dockerenv"))
    return bool(ips) and all(here(ip) for ip in ips)


_DOCKER_NET = ipaddress.ip_network("172.16.0.0/12")


def _internet_name(name: str) -> bool:
    return "." in name and not _is_number(name) and not name.endswith(LOCAL_NAMES)


def _ollama_place() -> Dict:
    """Where the configured Ollama is: {"here": on this PC, "ips": the addresses its name leads to}; kept for a minute."""
    name, now = _ollama_host(), time.monotonic()
    if _ollama_cache.get("name") != name or now - _ollama_cache["at"] > 60:
        ips = set()
        # a name of the internet is not on this PC, and while closed it is not even looked up
        if name and name not in FIXED_NAMES and not (is_offline() and _internet_name(name)):
            try:
                ips = {info[4][0] for info in _real_getaddrinfo(name, None)}
            except OSError:
                pass
        _ollama_cache.update(name=name, at=now, ips=ips, here=_here(name, ips, _own_ips() if ips else set()))
    return _ollama_cache


def _this_pc_names() -> set:
    names = set(FIXED_NAMES)
    try:
        names.add(socket.gethostname().lower())
    except OSError:
        pass
    return names


def _this_pc_ips() -> set:
    """Addresses of this PC as the engine sees them: loopback and what the local Ollama name resolves to (inside Docker,
    host.docker.internal is the PC)."""
    now = time.monotonic()
    if now - _this_pc_cache["at"] < 60 and _this_pc_cache["ips"]:
        return _this_pc_cache["ips"]
    ips = set()
    try:
        ips = {info[4][0] for info in _real_getaddrinfo("host.docker.internal", None)}
    except OSError:
        pass
    if _ollama_place()["here"]:
        ips |= _ollama_place()["ips"]
    _this_pc_cache.update(ips=ips, at=now)
    return ips


def classify(host: str) -> str:
    """"this_pc" (never counted as outgoing), "lan" (another device on the local network) or "internet"."""
    h = (host or "").strip("[]").lower()
    if h in FIXED_NAMES or h in _this_pc_names() or h.endswith(".localhost"):
        return "this_pc"
    if h == _ollama_host():
        place = _ollama_place()
        if place["here"]:
            return "this_pc"
        h = next(iter(sorted(place["ips"])), h)  # on another machine: where its name leads
    try:
        ip = ipaddress.ip_address(h.split("%")[0])
    except ValueError:
        return "lan" if h.endswith(LOCAL_NAMES) else "internet"
    if ip.is_loopback or h in _this_pc_ips():
        return "this_pc"
    if ip.is_private or ip.is_link_local:
        return "lan"
    return "internet"


HOME_KEPT_S = 150   # the desktop app says every minute where home is; without it the engine is nowhere at home
_home: Dict = {"nets": [], "until": 0.0}


def set_home(subnets: List[str]) -> None:
    """The ranges of the confirmed home networks the PC is in (desktop/home-network.js). Only private IPv4 ranges of at
    most 65536 addresses; anything else is left out. Transfers to what is no home any more end."""
    nets = []
    for s in subnets[:8]:
        try:
            net = ipaddress.IPv4Network(s)
        except ValueError:
            continue
        if net.prefixlen >= 16 and any(net.subnet_of(p) for p in _PRIVATE):
            nets.append(net)
    with _lock:
        _home.update(nets=nets, until=time.monotonic() + HOME_KEPT_S)
        if level() != "connected":
            _stop_refused()


_PRIVATE = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]


def at_home() -> bool:
    return bool(_home["nets"]) and time.monotonic() < _home["until"]


def _at_home(host: str) -> bool:
    """Is this device (by its number, never by a name) in a home network the user confirmed?"""
    if not at_home():
        return False
    try:
        ip = ipaddress.ip_address((host or "").strip("[]"))
    except ValueError:
        return False
    return ip.version == 4 and any(ip in net for net in _home["nets"])


def refused(host: str, feature: str = "") -> bool:
    """Does the connection level refuse this feature this host?"""
    current = level()
    if current == "connected":
        return False
    zone = classify(host)
    if zone == "lan" and _at_home(host):
        zone = "home"
    return not netlevel.allows(current, zone, feature)


# ---------------------------------------------------------------------------------------------------------------
# the log
# ---------------------------------------------------------------------------------------------------------------
_local_counts: Dict[str, int] = {}
_ctx: contextvars.ContextVar = contextvars.ContextVar("starkllm_network_ctx", default=None)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _append(entry: Dict) -> None:
    with _lock:
        try:
            os.makedirs(DATA_DIR or ".", exist_ok=True)
            path = _log_path()
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            if os.path.getsize(path) > MAX_LOG_BYTES:
                keep = _read_lines(path)[-MAX_KEEP:]
                with open(path, "w", encoding="utf-8") as f:
                    f.write("\n".join(json.dumps(e, ensure_ascii=False) for e in keep) + "\n")
        except OSError as e:
            logger.warning("could not write the network log: %s", e)


def _read_lines(path: str) -> List[Dict]:
    out = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return out


def record(feature: str, host: str, *, purpose: str = "", scheme: str = "", port: Optional[int] = None, method: str = "",
           outcome: str = "ok", bytes_out: Optional[int] = 0, bytes_in: Optional[int] = None, status: Optional[int] = None,
           error: str = "", via: str = "", entry_id: str = "") -> Dict:
    """Writes one line of the log and returns the entry. Connections to this PC are only counted, not listed."""
    zone = classify(host)
    if zone == "this_pc":
        with _lock:
            _local_counts[feature] = _local_counts.get(feature, 0) + 1
        return {"id": "", "local": True}
    entry = {
        "id": entry_id or uuid.uuid4().hex[:12], "time": _now(), "source": "engine", "feature": feature,
        "purpose": purpose or FEATURES.get(feature, ""), "host": host, "port": port, "scheme": scheme, "method": method,
        "zone": zone, "outcome": outcome, "bytes_out": bytes_out, "bytes_in": bytes_in, "status": status,
        "error": error[:200], "via": via,
    }
    _append(entry)
    return entry


def entries(limit: int = 1000) -> List[Dict]:
    """The newest entries first. A line that is written again later with the same id (a stream that finished) replaces
    the earlier one."""
    with _lock:
        by_id: Dict[str, Dict] = {}
        order: List[str] = []
        for e in _read_lines(_log_path()):
            if e.get("id") not in by_id:
                order.append(e.get("id"))
            by_id[e.get("id")] = e
    return [by_id[i] for i in reversed(order)][:limit]


def clear_log() -> None:
    with _lock:
        try:
            open(_log_path(), "w").close()
        except OSError:
            pass
        _local_counts.clear()


def local_counts() -> Dict[str, int]:
    with _lock:
        return dict(_local_counts)


def status() -> Dict:
    return {"offline": is_offline(), "level": level(), "at_home": at_home(), "set_by": offline_set_by(), "local_requests": local_counts(),
            "log_entries": len(entries(100000))}


# ---------------------------------------------------------------------------------------------------------------
# the wrapper
# ---------------------------------------------------------------------------------------------------------------
def _host_port(url: str):
    p = urlparse(url)
    return (p.hostname or "").lower(), p.port or (443 if p.scheme == "https" else 80), p.scheme


def _body_size(kw: Dict) -> int:
    try:
        if kw.get("json") is not None:
            return len(json.dumps(kw["json"]))
        data = kw.get("data")
        if data is not None:
            return len(data) if hasattr(data, "__len__") else 0
    except (TypeError, ValueError):
        pass
    return 0


def _in_flight(feature: str, host: str):
    # (feature, where the data really goes): the socket layer keeps it for every connection opened meanwhile
    token = _ctx.set((feature, host))
    return token


def _count_stream(resp, entry: Dict, feature: str = "", target: str = "") -> None:
    """A streamed answer (chat, model download) is counted while it is read; the finished entry replaces the first.
    When the level is closed meanwhile, the reader gets OfflineBlocked at once, not a stream that just ends."""
    if not isinstance(resp, requests.Response) or not (entry.get("id") or classify(target) != "this_pc"):
        return
    total = {"n": 0}

    def finish():
        if entry.get("id") and (entry.get("bytes_in") != total["n"] or entry.get("outcome") == "cut"):
            entry["bytes_in"] = total["n"]
            _append(entry)

    def stop_if_refused(cause=None):
        if refused(target, feature):
            entry.update(outcome="cut", error="offline mode")
            resp.close()
            raise OfflineBlocked(target, feature) from cause

    def wrap(name):
        orig = getattr(resp, name, None)
        if orig is None:
            return

        def counted(*a, **k):
            try:
                for chunk in orig(*a, **k):
                    stop_if_refused()
                    total["n"] += len(chunk)
                    yield chunk
                stop_if_refused()  # an end that came from closing is not the end of the answer
            except OfflineBlocked:
                raise
            except Exception as e:
                stop_if_refused(e)
                raise
            finally:
                finish()
        setattr(resp, name, counted)

    wrap("iter_lines")
    wrap("iter_content")


def request(method: str, url: str, *, feature: str, purpose: str = "", via: str = "", acts_for: str = "", **kw):
    """requests.<method>(url, **kw) with the recording and the offline rule. ``via`` names a destination that a local
    service contacts for us (the local Ollama pulling a model from its registry). ``acts_for`` does the same for a
    request that was checked and recorded before (check_model): it is only ended when the level is closed."""
    host, port, scheme = _host_port(url)
    shown = via or host  # where the data really goes
    if via:
        port = None
    if refused(shown, feature):
        record(feature, shown, purpose=purpose, scheme=scheme, port=port, method=method, outcome="blocked", bytes_out=0,
               error="offline mode")
        raise OfflineBlocked(shown, feature)
    target = acts_for or shown
    token = _in_flight(feature, target)
    started = record(feature, shown, purpose=purpose, scheme=scheme, port=port, method=method, bytes_out=_body_size(kw),
                     bytes_in=None, via="local Ollama" if via else "")
    try:
        fn = getattr(requests, method.lower(), None) or (lambda u, **k: requests.request(method, u, **k))
        resp = fn(url, **kw)
    except Exception as e:
        cut = refused(target, feature)
        if started.get("id"):
            started.update(outcome="cut" if cut else "error", error="offline mode" if cut else f"{type(e).__name__}: {e}"[:200])
            _append(started)
        if cut and not isinstance(e, OfflineBlocked):
            raise OfflineBlocked(target, feature) from e
        raise
    finally:
        _ctx.reset(token)
    if started.get("id"):
        started["status"] = getattr(resp, "status_code", None)
        # redirects to another host are connections of their own
        for r in getattr(resp, "history", None) or []:
            nxt = getattr(r, "headers", {}).get("Location", "") if hasattr(r, "headers") else ""
            nh = urlparse(nxt).hostname
            if nh and nh.lower() != host:
                record(feature, nh.lower(), purpose=(purpose or FEATURES.get(feature, "")) + " (redirect)",
                       scheme=urlparse(nxt).scheme, method="GET", bytes_in=None)
        if kw.get("stream"):
            _count_stream(resp, started, feature, target)
        else:
            try:
                started["bytes_in"] = int(resp.headers.get("Content-Length") or len(resp.content))
            except Exception:
                started["bytes_in"] = None
        _append(started)
    elif kw.get("stream"):
        _count_stream(resp, started, feature, target)
    return resp


def get(url, *, feature, purpose="", via="", **kw):
    return request("GET", url, feature=feature, purpose=purpose, via=via, **kw)


def post(url, *, feature, purpose="", via="", **kw):
    return request("POST", url, feature=feature, purpose=purpose, via=via, **kw)


def delete(url, *, feature, purpose="", via="", **kw):
    return request("DELETE", url, feature=feature, purpose=purpose, via=via, **kw)


@contextlib.contextmanager
def external(feature: str, host: str, *, purpose: str = "", scheme: str = "https", port: int = 443) -> Iterator[Dict]:
    """For a library that makes its own connection (web search, YouTube transcripts, model downloads): refuses while
    offline, otherwise records the connection (its size is not known) and lets the library run."""
    if refused(host, feature):
        record(feature, host, purpose=purpose, scheme=scheme, port=port, outcome="blocked", error="offline mode")
        raise OfflineBlocked(host, feature)
    entry = record(feature, host, purpose=purpose, scheme=scheme, port=port, bytes_out=None, bytes_in=None)
    token = _in_flight(feature, host)
    try:
        yield entry
    except Exception as e:
        cut = refused(host, feature)
        if entry.get("id"):
            entry.update(outcome="cut" if cut else "error", error="offline mode" if cut else f"{type(e).__name__}: {e}"[:200])
            _append(entry)
        if cut and not isinstance(e, OfflineBlocked):
            raise OfflineBlocked(host, feature) from e
        raise
    finally:
        _ctx.reset(token)


def is_cloud_model(name: str) -> bool:
    """Ollama's ":cloud" models run on Ollama's servers although the app talks to the local Ollama."""
    n = (name or "").lower()
    return bool(n) and (n.endswith(":cloud") or n.endswith("-cloud") or ":cloud" in n.split("/")[-1] or "-cloud" in n.split(":")[-1])


def check_model(name: str) -> None:
    """Called before a model is used: a cloud model is a connection to the internet and obeys the offline switch."""
    if not is_cloud_model(name):
        return
    if is_offline():
        record("ollama_cloud_model", "ollama.com", scheme="https", outcome="blocked", error="offline mode")
        raise OfflineBlocked("ollama.com", "ollama_cloud_model")
    record("ollama_cloud_model", "ollama.com", scheme="https", via="local Ollama", bytes_out=None)


# ---------------------------------------------------------------------------------------------------------------
# e-mail (IMAP) for "Letters from e-mail" (docs/mail-import.md): TLS only, recorded, refused while offline
# ---------------------------------------------------------------------------------------------------------------
IMAP_SECURITY = ("ssl", "starttls")   # IMAPS (port 993) or STARTTLS (port 143); plain IMAP is never used


class PlainTextRefused(ValueError):
    """A mail connection without TLS was asked for, or the server does not offer STARTTLS: StarkLLM never sends a mail
    password over an unencrypted connection."""


def _imap_tls_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context()          # the certificate and the host name are checked
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    return ctx


@contextlib.contextmanager
def imap(host: str, port: int, *, security: str, feature: str = "mail_import", purpose: str = "",
         timeout: float = 30.0) -> Iterator["imaplib.IMAP4"]:
    """An IMAP connection that is encrypted before anything else is said (no login without TLS), recorded in the
    network log, and refused while offline. The caller logs in and reads; this module logs out."""
    host = (host or "").strip().lower()
    if security not in IMAP_SECURITY:
        raise PlainTextRefused("Only encrypted connections (IMAPS or STARTTLS) are allowed.")
    scheme = "imaps" if security == "ssl" else "imap+starttls"
    if refused(host, feature):
        record(feature, host, purpose=purpose, scheme=scheme, port=port, outcome="blocked", error="offline mode")
        raise OfflineBlocked(host, feature)
    entry = record(feature, host, purpose=purpose, scheme=scheme, port=port, bytes_out=None, bytes_in=None)
    token = _in_flight(feature, host)
    conn = None
    try:
        ctx = _imap_tls_context()
        if security == "ssl":
            conn = imaplib.IMAP4_SSL(host, port, ssl_context=ctx, timeout=timeout)
        else:
            conn = imaplib.IMAP4(host, port, timeout=timeout)
            if "STARTTLS" not in tuple(getattr(conn, "capabilities", ()) or ()):
                raise PlainTextRefused("The mail server does not offer STARTTLS; StarkLLM does not log in without encryption.")
            conn.starttls(ssl_context=ctx)
        yield conn
    except Exception as e:
        cut = refused(host, feature)
        if entry.get("id"):
            entry.update(outcome="cut" if cut else "error", error="offline mode" if cut else f"{type(e).__name__}: {e}"[:200])
            _append(entry)
        if cut and not isinstance(e, OfflineBlocked):
            raise OfflineBlocked(host, feature) from e
        raise
    finally:
        if conn is not None:
            try:
                conn.logout()
            except Exception:
                pass
        _ctx.reset(token)


# ---------------------------------------------------------------------------------------------------------------
# second line of defence: the socket layer
# ---------------------------------------------------------------------------------------------------------------
def _guard_address(sock, address, again: bool = False) -> None:
    if sock.family not in (socket.AF_INET, socket.AF_INET6) or not isinstance(address, tuple):
        return
    host = str(address[0])
    if classify(host) == "this_pc":
        return
    name = _names.get(host, host)
    if refused(host, (_ctx.get() or ("",))[0]):
        if again:
            sock.close()
        record("unattributed", name, purpose="Blocked at the socket layer", port=address[1], outcome="blocked",
               error="offline mode")
        raise OfflineBlocked(name, "unattributed")
    if _ctx.get() is None and not again:
        record("unattributed", name, purpose=FEATURES["unattributed"], port=address[1])


# The connections that are open, so that closing the level can end them: file number -> (address, feature, host). TLS
# takes the number over from the plain socket, so the number is kept, not the object; the address is compared before
# anything is done with it, so a number that was used again for something else is left alone.
_connected: Dict[int, tuple] = {}


def _is_number(host) -> bool:
    try:
        ipaddress.ip_address(str(host).split("%")[0])
        return True
    except ValueError:
        return False


def _remember(sock, address) -> None:
    if sock.family not in (socket.AF_INET, socket.AF_INET6) or not isinstance(address, tuple):
        return
    feature, host = _ctx.get() or ("", _names.get(str(address[0]), str(address[0])))
    if classify(host) != "this_pc":
        with _lock:
            _connected[sock.fileno()] = (address, feature, host)


def _stop_refused() -> List[str]:
    """Ends the open connections the level in force refuses. A reader that waits for data gets an error at once; the
    wrappers above turn it into OfflineBlocked. Returns the features that were ended."""
    with _lock:
        hit = [(fd, *entry) for fd, entry in _connected.items() if refused(entry[2], entry[1])]
        for fd, *_ in hit:
            _connected.pop(fd, None)
    stopped = []
    for fd, address, feature, host in hit:
        try:
            s = socket.socket(fileno=fd)
        except OSError:
            continue  # closed long ago
        try:
            peer = s.getpeername()
            if peer[1] == address[1] and (peer[0] == str(address[0]) or not _is_number(address[0])):
                s.shutdown(socket.SHUT_RDWR)
                stopped.append(feature or "unattributed")
        except OSError:
            pass  # not connected any more
        finally:
            s.detach()  # it belongs to whoever opened it
    return sorted(set(stopped))


def _guarded_connect(self, address):
    _guard_address(self, address)
    try:
        result = _real_connect(self, address)
    finally:
        _remember(self, address)
    _guard_address(self, address, again=True)  # closed while it was connecting
    return result


def _guarded_connect_ex(self, address):
    try:
        _guard_address(self, address)
    except OfflineBlocked:
        return 111  # ECONNREFUSED: what connect_ex reports instead of raising
    result = _real_connect_ex(self, address)
    _remember(self, address)
    return result


# a datagram needs no connect()
def _guarded_sendto(self, data, *args):
    if args:
        _guard_address(self, args[-1])
    return _real_sendto(self, data, *args)


def _guarded_sendmsg(self, buffers, ancdata=(), flags=0, address=None):
    if address is None:
        return _real_sendmsg(self, buffers, ancdata, flags)
    _guard_address(self, address)
    return _real_sendmsg(self, buffers, ancdata, flags, address)


def _guarded_getaddrinfo(host, *args, **kwargs):
    name = host.decode() if isinstance(host, bytes) else host
    if name is not None and refused(str(name), (_ctx.get() or ("",))[0]):
        try:
            ipaddress.ip_address(str(name).strip("[]"))  # a number needs no lookup; connect() decides about it
        except ValueError:
            record("unattributed", str(name), purpose="Name lookup blocked (DNS)", outcome="blocked", error="offline mode")
            raise OfflineBlocked(str(name), "dns")
    result = _real_getaddrinfo(host, *args, **kwargs)
    if name and not is_offline():
        for info in result:
            _names.setdefault(info[4][0], str(name))
    return result


_installed = False


def install() -> None:
    """Puts the checks into socket. Safe to call more than once."""
    global _installed
    if _installed:
        return
    socket.socket.connect = _guarded_connect
    socket.socket.connect_ex = _guarded_connect_ex
    socket.socket.sendto = _guarded_sendto
    if _real_sendmsg:
        socket.socket.sendmsg = _guarded_sendmsg
    socket.getaddrinfo = _guarded_getaddrinfo
    _installed = True


def uninstall() -> None:
    global _installed
    socket.socket.connect = _real_connect
    socket.socket.connect_ex = _real_connect_ex
    socket.socket.sendto = _real_sendto
    if _real_sendmsg:
        socket.socket.sendmsg = _real_sendmsg
    socket.getaddrinfo = _real_getaddrinfo
    _installed = False
