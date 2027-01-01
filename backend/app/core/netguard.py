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
import itertools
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
from urllib.parse import urljoin, urlparse

import requests
import urllib3.connection

logger = logging.getLogger(__name__)

DATA_DIR = "data"
LOG_FILE = "network_log.jsonl"
STATE_FILE = "privacy.json"
MAX_LOG_BYTES = 4 * 1024 * 1024  # the log is trimmed to its newest MAX_KEEP lines when it grows past this
MAX_KEEP = 5000

# Feature keys the panel shows (the UI translates them); the text is the English default of the purpose.
FEATURES: Dict[str, str] = {
    "model_download": "Download of an AI model by the local Ollama",
    "ollama_cloud_model": "A cloud model of Ollama (it runs on Ollama's servers, not on this computer)",
    "web_search": "Web search the user switched on for a question",
    "web_search_key": "Web search with the user's own key of a search service",
    "web_import": "Import of a web page the user entered",
    "youtube_import": "Import of a YouTube transcript the user entered",
    "github_import": "Import of a GitHub repository the user entered",
    "market_prices": "Live prices in the dashboard widget the user switched on",
    "cloud_llm": "Chat with the online AI provider the user configured",
    "speech_model_download": "One-time download of the speech recognition model",
    "speech_pack_download": "Download of one speech pack for dictation the user asked for (about 35 MB)",
    "ocr_language_pack": "Download of one OCR language file the user asked for in Settings",
    "reranker_model_download": "One-time download of the search reranker model the user asked for in Settings",
    "voice_download": "Download of one voice for reading aloud the user asked for",
    "mail_import": "Check of the e-mail account the user added for letters (attachments only, read-only)",
    "support_request": "Question or suggestion the user sent to StarkLLM support from the help",
    "scanner": "A scan from the scanner on the home network the user chose",
    "scanner_search": "Search for scanners on the home network after the user pressed Search",
    "unattributed": "A connection that did not go through StarkLLM's network layer",
}


class OfflineBlocked(requests.exceptions.ConnectionError):
    """Raised instead of connecting while the fully offline switch is on. It is a ConnectionError (and so an OSError)
    on purpose: every caller that already handles an unreachable server handles this too."""

    def __init__(self, host: str, feature: str = ""):
        self.host = host
        self.feature = feature
        super().__init__(f"Fully offline mode is on: the connection to {host or 'the internet'} was {self.what}.")

    what = "blocked"


class OfflineEnded(OfflineBlocked):
    """The switch closed while this transfer was running: it was ended, what came of it is not complete."""

    what = "ended"


# ---------------------------------------------------------------------------------------------------------------
# state: the offline switch
# ---------------------------------------------------------------------------------------------------------------
_lock = threading.RLock()
_state: Optional[Dict] = None


def _state_path() -> str:
    return os.path.join(DATA_DIR, STATE_FILE)


def _log_path() -> str:
    return os.path.join(DATA_DIR, LOG_FILE)


def _env_offline() -> bool:
    return os.getenv("STARKLLM_OFFLINE", "").strip().lower() in ("1", "true", "yes", "on")


def _load_state() -> Dict:
    global _state
    with _lock:
        if _state is None:
            data = {}
            try:
                with open(_state_path(), encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, dict) or not isinstance(data.get("offline"), bool):
                    raise ValueError("not the state")
            except FileNotFoundError:
                pass                             # the first start: online
            except (OSError, ValueError) as e:
                # it is there and cannot be read (cut off when the power went): the switch may have been on
                logger.warning("the offline switch could not be read (%s): fully offline until it is turned off", type(e).__name__)
                data = {"offline": True}
            offline = bool(data.get("offline"))
            set_by = data.get("set_by") if offline and isinstance(data.get("set_by"), int) else None
            # the privacy switch: "confidential" is the fully offline switch with one more step (see level())
            _state = {"offline": offline, "set_by": set_by,
                      "confidential": bool(offline and isinstance(data, dict) and data.get("confidential"))}
            if _env_offline() and not _state["offline"]:
                # the desktop app starts the engine offline when the user left the switch on: that sticks. Nobody
                # signed in did it, so set_by stays None (only the administrator or the desktop app turn it off).
                _state["offline"] = True
                _save_state()
        return _state


def _save_state() -> None:
    try:
        os.makedirs(DATA_DIR or ".", exist_ok=True)
        tmp = _state_path() + ".tmp"
        saved = {"offline": bool(_state["offline"])}
        if _state["offline"] and _state.get("set_by") is not None:
            saved["set_by"] = _state["set_by"]
        if _state["offline"] and _state.get("confidential"):
            saved["confidential"] = True
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(saved, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, _state_path())
    except OSError as e:
        logger.warning("could not save the offline switch: %s", e)
        if _state["offline"]:                    # an empty file needs no room, and means offline at the next start
            with contextlib.suppress(OSError):
                os.truncate(_state_path(), 0)


def is_offline() -> bool:
    return _load_state()["offline"]


def offline_set_by() -> Optional[int]:
    """The id of the account that turned the switch on; None when it is off, or when it came from STARKLLM_OFFLINE or
    the desktop app on this PC."""
    state = _load_state()
    return state.get("set_by") if state["offline"] else None


def set_offline(value: bool, set_by: Optional[int] = None) -> bool:
    """Turns the fully offline switch on or off and returns the new state. STARKLLM_OFFLINE=1 at start turns it on.
    set_by is the account that turns it on (None: the desktop app or the environment). Turning on a switch that is
    already on keeps who turned it on first, so a second account cannot take it over and then turn it off."""
    with _lock:
        state = _load_state()
        if value and not state["offline"]:
            state["set_by"] = set_by
        elif not value:
            state["set_by"] = None
        state["offline"] = bool(value)
        if not value:
            state["confidential"] = False   # on keeps a confidential engine confidential; off is "connected"
        _save_state()
    if value:
        transfers.end_all()
    return is_offline()


# The privacy switch of the app (top bar): the same switch with three levels, each more private than the one before.
# "offline" is the fully offline switch; "confidential" is offline, and the desktop app also runs no task in a project
# folder and writes nothing to the clipboard. For the engine both mean: nothing but this PC is reached.
LEVELS = ("connected", "offline", "confidential")


def level() -> str:
    state = _load_state()
    if not state["offline"]:
        return "connected"
    return "confidential" if state.get("confidential") else "offline"


def set_level(value: str, set_by: Optional[int] = None) -> str:
    """Sets the level and returns it. Like set_offline: the account that first left "connected" is kept (set_by), so
    another account cannot take the switch over and then loosen it."""
    if value not in LEVELS:
        raise ValueError(f"unknown privacy level: {value}")
    with _lock:
        state = _load_state()
        if value != "connected" and not state["offline"]:
            state["set_by"] = set_by
        elif value == "connected":
            state["set_by"] = None
        state["offline"] = value != "connected"
        state["confidential"] = value == "confidential"
        _save_state()
    if value != "connected":
        transfers.end_all()
    return level()


def reset_for_tests() -> None:
    global _state, _local_counts
    with _lock:
        _state, _local_counts = None, {}
        _names.clear()
        transfers.forget_for_tests()
        _models_elsewhere.clear()
        _this_pc_cache.update(ips=set(), at=0.0)
        _models.update(at=0.0, base="", hosts={})


# ---------------------------------------------------------------------------------------------------------------
# where a connection goes
# ---------------------------------------------------------------------------------------------------------------
_real_getaddrinfo = socket.getaddrinfo
_real_connect = socket.socket.connect
_real_connect_ex = socket.socket.connect_ex
_this_pc_cache: Dict = {"ips": set(), "at": 0.0}
_names: Dict[str, str] = {}  # ip -> the name it was resolved from, to say a host instead of a number in the log


def _ollama_host() -> str:
    try:
        from app.core.config import settings
        return (urlparse(settings.OLLAMA_BASE_URL).hostname or "").lower()
    except Exception:  # never fail a request because of the log
        return ""


def _this_pc_names() -> set:
    names = {"localhost", "host.docker.internal", "ip6-localhost", "127.0.0.1", "::1", "0.0.0.0", ""}
    names.add(_ollama_host())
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
    for name in ("host.docker.internal", _ollama_host()):
        if not name:
            continue
        try:
            for info in _real_getaddrinfo(name, None):
                ips.add(info[4][0])
        except OSError:
            pass
    _this_pc_cache.update(ips=ips, at=now)
    return ips


from app.core.addresses import (  # noqa: E402,F401  (re-exported: netguard.FetchLimit, netguard.within, ...)
    NOT_ON_THE_INTERNET, FetchLimit, NotOnTheInternet, Page, _host_port, _number_spelling, _through_users_proxy, is_internet_ip,
    local_multicast, within)


def classify(host: str) -> str:
    """"this_pc" (never counted as outgoing), "lan" (another device on the local network) or "internet"."""
    h = (host or "").strip("[]").lower()
    if h in _this_pc_names() or h.endswith(".localhost"):
        return "this_pc"
    try:
        ip = ipaddress.ip_address(h.split("%")[0])
    except ValueError:
        ip = _number_spelling(h)
        if ip is None:
            return "lan" if h.rstrip(".").endswith((".local", ".lan", ".internal", ".home.arpa")) else "internet"
        h = str(ip)
    if ip.is_loopback or h in _this_pc_ips():
        return "this_pc"
    if ip.is_private or ip.is_link_local or local_multicast(ip):
        return "lan"
    return "internet"


# ---------------------------------------------------------------------------------------------------------------
# the log
# ---------------------------------------------------------------------------------------------------------------
_local_counts: Dict[str, int] = {}
_ctx: contextvars.ContextVar = contextvars.ContextVar("starkllm_network_ctx", default=None)
_internet_only: contextvars.ContextVar = contextvars.ContextVar("starkllm_internet_only", default=None)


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
    if request_account.current() is not None:   # each account sees its own connections and the PC's own work
        entry["account"] = request_account.current()
    _append(entry)
    return entry


def entries(limit: int = 1000, account: Optional[int] = None) -> List[Dict]:
    """The newest entries first. A line that is written again later with the same id (a stream that finished) replaces
    the earlier one. With account: only that account's connections and those of no account (the PC's own work)."""
    with _lock:
        by_id: Dict[str, Dict] = {}
        order: List[str] = []
        for e in _read_lines(_log_path()):
            if e.get("id") not in by_id:
                order.append(e.get("id"))
            by_id[e.get("id")] = e
    rows = (by_id[i] for i in reversed(order))
    if account is not None:
        rows = (e for e in rows if e.get("account") in (None, account))
    return list(itertools.islice(rows, limit))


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
    return {"offline": is_offline(), "level": level(), "set_by": offline_set_by(), "local_requests": local_counts(),
            "log_entries": len(entries(100000))}


# ---------------------------------------------------------------------------------------------------------------
# the wrapper
# ---------------------------------------------------------------------------------------------------------------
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
    token = _ctx.set((feature, host))
    return token


def request(method: str, url: str, *, feature: str, purpose: str = "", via: str = "", **kw):
    """requests.<method>(url, **kw) with the recording and the offline rule. ``via`` names a destination that a local
    service contacts for us (the local Ollama pulling a model from its registry)."""
    host, port, scheme = _host_port(url)
    shown = via or host  # where the data really goes
    if via:
        port = None
    running = transfers.Transfer(_runs_at(feature, url, kw) or shown, feature)
    if is_offline() and classify(shown) != "this_pc":
        record(feature, shown, purpose=purpose, scheme=scheme, port=port, method=method, outcome="blocked", bytes_out=0,
               error="offline mode")
        raise OfflineBlocked(shown, feature)
    running.check()
    token = _in_flight(feature, running.host)
    started = record(feature, shown, purpose=purpose, scheme=scheme, port=port, method=method, bytes_out=_body_size(kw),
                     bytes_in=None, via="local Ollama" if via else "")
    try:
        fn = getattr(requests, method.lower(), None) or (lambda u, **k: requests.request(method, u, **k))
        resp = fn(url, **kw)
        if running.ended():
            resp.close()
            running.check()
    except Exception as e:
        if started.get("id"):
            started.update(running.outcome(e))
            _append(started)
        running.check(e)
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
            transfers.count_stream(resp, started, running)
        else:
            try:
                started["bytes_in"] = int(resp.headers.get("Content-Length") or len(resp.content))
            except Exception:
                started["bytes_in"] = None
        _append(started)
    elif kw.get("stream"):
        transfers.count_stream(resp, started, running)
    return resp


_opened = threading.local()


@contextlib.contextmanager
def connections_to(listener) -> Iterator[None]:
    """Every connection this thread opens through requests is given to listener(socket), so that whoever waits for the
    answer can end it with end_connection (services/answer_runs.py: Stop)."""
    before = getattr(_opened, "listener", None)
    _opened.listener = listener
    try:
        yield
    finally:
        _opened.listener = before


def end_connection(sock) -> None:
    """Wakes a thread that waits for data on this connection, and tells the other side that nobody reads any more."""
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except (OSError, AttributeError):
        pass


def _report_opened(cls) -> None:
    original = cls.connect
    if getattr(original, "_reports", False):
        return

    def connect(self, *a, **k):
        result = original(self, *a, **k)
        listener = getattr(_opened, "listener", None)
        if listener is not None and getattr(self, "sock", None) is not None:
            listener(self.sock)
        return result
    connect._reports = True
    cls.connect = connect


_report_opened(urllib3.connection.HTTPConnection)
_report_opened(urllib3.connection.HTTPSConnection)


def get(url, *, feature, purpose="", via="", **kw):
    return request("GET", url, feature=feature, purpose=purpose, via=via, **kw)


def post(url, *, feature, purpose="", via="", **kw):
    return request("POST", url, feature=feature, purpose=purpose, via=via, **kw)


def delete(url, *, feature, purpose="", via="", **kw):
    return request("DELETE", url, feature=feature, purpose=purpose, via=via, **kw)


FETCH_BYTES = 10 * 1024 * 1024   # one page or file of an import
FETCH_SECONDS = 60               # ... in total, however slowly the server sends it
MAX_REDIRECTS = 10


def fetch(url: str, *, feature: str, purpose: str = "", headers: Optional[Dict] = None, timeout: float = 20,
          max_bytes: Optional[int] = None, seconds: Optional[float] = None, internet_only: bool = True) -> Page:
    """A page or file the user asked to import, with limits on its size and on the whole time. Redirects are followed
    one by one, each through :func:`request` (recorded, refused while offline) and without reading their bodies.
    internet_only: every connection (first address, each redirect) must go to an internet address, else FetchLimit."""
    max_bytes, seconds = (FETCH_BYTES if max_bytes is None else max_bytes), (FETCH_SECONDS if seconds is None else seconds)
    stop = threading.Event()

    def read() -> Page:
        refused: Dict = {}   # _guard_address notes the addresses it refused here ("ips"), and the user's proxy ("allow")
        token = _internet_only.set(refused if internet_only else None)
        try:
            return hops(refused)
        except (FetchLimit, OfflineBlocked):
            raise
        except Exception as e:
            if refused.get("ips"):
                raise FetchLimit(NOT_ON_THE_INTERNET) from e
            raise
        finally:
            _internet_only.reset(token)

    def hops(refused: Dict) -> Page:
        target, sent = url, dict(headers or {})
        for _ in range(MAX_REDIRECTS):
            if internet_only and classify(urlparse(target).hostname or "") != "internet":
                raise FetchLimit(NOT_ON_THE_INTERNET)
            if internet_only and not is_offline():   # the user's own proxy may be in the home network
                _through_users_proxy(target, refused)
            resp = request("GET", target, feature=feature, purpose=purpose, headers=sent, timeout=timeout, stream=True,
                           allow_redirects=False)
            try:
                nxt = resp.headers.get("Location") if resp.status_code in (301, 302, 303, 307, 308) else None
                if nxt:
                    target = urljoin(target, nxt)
                    if urlparse(target).scheme not in ("http", "https"):
                        raise FetchLimit("The page leads to an address that is not a web page.")
                    # a page of the internet does not lead the engine to this PC or into the home network
                    if classify(urlparse(url).hostname or "") == "internet" and classify(urlparse(target).hostname or "") != "internet":
                        raise FetchLimit("The page leads to this computer or the home network.")
                    continue
                resp.raise_for_status()
                data = bytearray()
                for block in transfers.blocks(resp):
                    data += block
                    if len(data) > max_bytes:
                        raise FetchLimit(f"The page is larger than {max_bytes // (1024 * 1024)} MB.")
                    if stop.is_set():
                        raise FetchLimit("stopped")
                return Page(target, resp.status_code, bytes(data))
            finally:
                resp.close()
        raise FetchLimit("The page redirects too often.")

    try:
        return within(seconds, read)
    finally:
        stop.set()   # the reading thread ends with its next bytes


@contextlib.contextmanager
def external(feature: str, host: str, *, purpose: str = "", scheme: str = "https", port: int = 443) -> Iterator[Dict]:
    """For a library that makes its own connection (web search, YouTube transcripts, model downloads): refuses while
    offline, otherwise records the connection (its size is not known) and lets the library run. When the switch closes
    meanwhile its connections are shut, and whatever it makes of that is OfflineEnded here."""
    running = transfers.Transfer(host, feature)
    if is_offline() and classify(host) != "this_pc":
        record(feature, host, purpose=purpose, scheme=scheme, port=port, outcome="blocked", error="offline mode")
        raise OfflineBlocked(host, feature)
    entry = record(feature, host, purpose=purpose, scheme=scheme, port=port, bytes_out=None, bytes_in=None)
    token = _in_flight(feature, host)
    try:
        yield entry
        running.check()
    except Exception as e:
        if entry.get("id"):
            entry.update(running.outcome(e))
            _append(entry)
        running.check(e)
        raise
    finally:
        _ctx.reset(token)


def is_cloud_model(name: str) -> bool:
    """Ollama's ":cloud" models run on Ollama's servers although the app talks to the local Ollama."""
    n = (name or "").lower()
    return bool(n) and (n.endswith(":cloud") or n.endswith("-cloud") or ":cloud" in n.split("/")[-1] or "-cloud" in n.split(":")[-1])


class CloudModelOnPhone(OfflineBlocked):
    """A question from a paired phone never leaves the home: only models on this PC answer it."""


class ModelHostUnknown(requests.exceptions.ConnectionError):
    """It could not be found out where a model runs although it matters (fully offline, a phone): it is not used."""


# the request comes from a paired phone (main.py, phone_requests)
_phone: contextvars.ContextVar = contextvars.ContextVar("starkllm_phone_request", default=False)
_models: Dict = {"at": 0.0, "base": "", "hosts": {}}   # what Ollama says about its models, for a minute
_models_elsewhere: Dict[str, str] = {}   # model -> the computer it runs on, from its last check_model
MODELS_SECONDS = 60.0


def set_phone_request(value: bool) -> None:
    _phone.set(bool(value))


def is_phone_request() -> bool:
    return _phone.get()


def start_thread(target, *args, name: Optional[str] = None, phone: Optional[bool] = None) -> threading.Thread:
    """Work that goes on after a request, with what is known of the request (is_phone_request), or of what it works on
    (phone)."""
    ctx = contextvars.copy_context()
    if phone is not None:
        ctx.run(set_phone_request, phone)
    t = threading.Thread(target=ctx.run, args=(target, *args), daemon=True, name=name)
    t.start()
    return t


def _remote_of(entry: Dict) -> str:
    """The other computer a model runs on, "" for a model of this PC. Ollama says it in remote_host/remote_model."""
    if not isinstance(entry, dict) or not (entry.get("remote_host") or entry.get("remote_model")):
        return ""
    url = str(entry.get("remote_host") or "")
    host = (urlparse(url if "://" in url else f"//{url}").hostname or "ollama.com").lower()
    return "" if classify(host) == "this_pc" else host


def _model_key(name: str) -> str:
    n = (name or "").strip().lower()
    for prefix in ("registry.ollama.ai/", "library/"):
        n = n.removeprefix(prefix)
    return n if ":" in n.split("/")[-1] else n + ":latest"


def model_host(name: str, ask_now: bool = False) -> str:
    """The other computer a model of the local Ollama runs on ("ollama.com"), or "" when it runs on this PC. The name
    alone does not say it: a cloud model can have any name (ollama cp), so Ollama is asked. Where it matters (ask_now,
    fully offline, a phone) it is asked each time, and ModelHostUnknown is raised when it does not say."""
    if not (name or "").strip():
        return ""
    if is_cloud_model(name):
        return "ollama.com"
    from app.core.config import settings
    base, key = settings.OLLAMA_BASE_URL, _model_key(name)
    fresh = ask_now or is_offline() or is_phone_request()
    with _lock:
        known = dict(_models)
    if fresh or known["base"] != base or time.monotonic() - known["at"] > MODELS_SECONDS:
        try:
            resp = get(f"{base}/api/tags", feature="ollama", timeout=10)
            if resp.status_code != 200:
                raise ValueError(f"HTTP {resp.status_code}")
            hosts = {_model_key(m.get("name") or m.get("model") or ""): _remote_of(m)
                     for m in resp.json().get("models", []) if isinstance(m, dict)}
            known = {"at": time.monotonic(), "base": base, "hosts": hosts}
            with _lock:
                _models.update(known)
        except Exception:   # not fresh: the request itself says that Ollama does not answer
            known = {"hosts": {}}
    if key in known["hosts"]:
        return known["hosts"][key]
    if not fresh:
        return ""
    try:   # a spelling the list does not have: Ollama resolves it
        resp = post(f"{base}/api/show", feature="ollama", json={"model": name}, timeout=10)
        if resp.status_code == 404:
            return ""   # Ollama does not have it, so it does not run it either
        answer = resp.json()
        if resp.status_code != 200 or not isinstance(answer, dict):
            raise ValueError(f"HTTP {resp.status_code}")
        return _remote_of(answer)
    except Exception as e:
        raise ModelHostUnknown(f"Ollama did not say where the model '{name}' runs ({type(e).__name__}).") from e


def _runs_at(feature: str, url: str, kw: Dict) -> str:
    """The computer that answers a question to the local Ollama when that is not this PC (a cloud model, see
    check_model): the answer comes from the internet, so it ends with the switch."""
    if feature != "ollama" or urlparse(url).path not in ("/api/chat", "/api/generate", "/api/embed", "/api/embeddings"):
        return ""
    body = kw.get("json")
    return _models_elsewhere.get(_model_key(str(body.get("model") or "")), "") if isinstance(body, dict) else ""


def check_model(name: str) -> None:
    """Called before a model is used: a cloud model is a connection to the internet and obeys the offline switch."""
    host = model_host(name)
    if not host:
        _models_elsewhere.pop(_model_key(name), None)
        return
    _models_elsewhere[_model_key(name)] = host
    if is_phone_request():
        record("ollama_cloud_model", host, scheme="https", outcome="blocked", error="question from a paired phone")
        raise CloudModelOnPhone(host, "ollama_cloud_model")
    if is_offline():
        record("ollama_cloud_model", host, scheme="https", outcome="blocked", error="offline mode")
        raise OfflineBlocked(host, "ollama_cloud_model")
    record("ollama_cloud_model", host, scheme="https", via="local Ollama", bytes_out=None)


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
    running = transfers.Transfer(host, feature)
    if is_offline() and classify(host) != "this_pc":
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
        if entry.get("id"):
            entry.update(running.outcome(e))
            _append(entry)
        running.check(e)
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
def _guard_address(sock, address) -> None:
    if sock.family not in (socket.AF_INET, socket.AF_INET6) or not isinstance(address, tuple):
        return
    host = str(address[0])
    refused = _internet_only.get()   # set by fetch: only the internet, checked on the address itself (no DNS change)
    if refused is not None and host not in refused.get("allow", ()) and not is_internet_ip(host):
        refused.setdefault("ips", []).append(host)
        raise NotOnTheInternet(_names.get(host, host))
    if classify(host) == "this_pc":
        return
    name = _names.get(host, host)
    if is_offline():
        record("unattributed", name, purpose="Blocked at the socket layer", port=address[1], outcome="blocked",
               error="offline mode")
        raise OfflineBlocked(name, "unattributed")
    if _ctx.get() is None:
        record("unattributed", name, purpose=FEATURES["unattributed"], port=address[1])


def _guarded_connect(self, address):
    _guard_address(self, address)
    result = _real_connect(self, address)
    target = (_ctx.get() or ("", ""))[1]
    if transfers.remember(self, address, target) and is_offline():   # the switch closed while it was connecting
        self.close()
        raise OfflineEnded(target or str(address[0]))
    return result


def _guarded_connect_ex(self, address):
    try:
        _guard_address(self, address)
    except OfflineBlocked:
        return 111  # ECONNREFUSED: what connect_ex reports instead of raising
    result = _real_connect_ex(self, address)
    transfers.remember(self, address, (_ctx.get() or ("", ""))[1])
    return result


def _guarded_getaddrinfo(host, *args, **kwargs):
    name = host.decode() if isinstance(host, bytes) else host
    if name is not None and is_offline() and classify(str(name)) != "this_pc":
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


def _guarded_byname(real):
    def lookup(host):
        name = host.decode() if isinstance(host, bytes) else host
        if is_offline() and classify(str(name)) != "this_pc":
            _guarded_getaddrinfo(name, None)     # refused, and recorded, like every other lookup
        return real(host)
    return lookup


_real_byname = {n: getattr(socket, n) for n in ("gethostbyname", "gethostbyname_ex")}
_installed = False


def install() -> None:
    """Puts the checks into socket. Safe to call more than once."""
    global _installed
    if _installed:
        return
    socket.socket.connect = _guarded_connect
    socket.socket.connect_ex = _guarded_connect_ex
    socket.getaddrinfo = _guarded_getaddrinfo
    for n, real in _real_byname.items():
        setattr(socket, n, _guarded_byname(real))
    _installed = True


def uninstall() -> None:
    global _installed
    socket.socket.connect = _real_connect
    socket.socket.connect_ex = _real_connect_ex
    socket.getaddrinfo = _real_getaddrinfo
    for n, real in _real_byname.items():
        setattr(socket, n, real)
    _installed = False


from app.core import request_account, transfers  # noqa: E402  (last: it uses this module)
