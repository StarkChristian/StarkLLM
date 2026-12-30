"""Which web pages may use the engine from a browser (CORS) and ask it to change something (local_only, main.py).

A page counts by its whole origin, scheme, host and port, never by its host name alone. Always allowed:
- the engine's own page: the Origin is the address the request came to (the desktop app without Docker serves page and
  API from one port; the web UI in Docker forwards the browser's Host header, frontend/nginx.conf);
- the ports docker-compose.yml publishes for this PC (STARKLLM_PUBLISHED_PORTS, "8000,5173": API, web UI), on a local
  host name.
Development servers on other ports (Vite on 5173 or 5174, 3000, 8080, port 80) only when STARKLLM_DEV=1."""
import os
import re
from typing import Optional
from urllib.parse import urlsplit

LOCAL_NAMES = ("localhost", "127.0.0.1", "[::1]")
DEV_PORTS = (5173, 5174, 3000, 8080, 80)


def dev_mode() -> bool:
    return os.getenv("STARKLLM_DEV", "").strip() == "1"


def _published_ports() -> list:
    return [int(p) for p in re.findall(r"\d{1,5}", os.getenv("STARKLLM_PUBLISHED_PORTS", "")) if 0 < int(p) < 65536]


def _local(port: int) -> set:
    return {f"http://{name}" if port == 80 else f"http://{name}:{port}" for name in LOCAL_NAMES}


def allowed_origins() -> set:
    """The origins of other ports that may use the engine (besides its own page)."""
    found = set()
    for port in _published_ports() + (list(DEV_PORTS) if dev_mode() else []):
        found |= _local(port)
    return found


def _parts(origin: str) -> Optional[tuple]:
    try:
        u = urlsplit((origin or "").strip().lower())
        if u.scheme not in ("http", "https") or not u.hostname or u.path not in ("", "/") or u.query or u.username:
            return None
        return u.scheme, u.hostname, u.port or (443 if u.scheme == "https" else 80)
    except ValueError:
        return None


def same_origin(origin: str, host_header: str, scheme: str = "http") -> bool:
    """The page is the engine's own: its origin is the address (Host header) this request came to."""
    page, here = _parts(origin), _parts(f"{scheme}://{(host_header or '').strip()}")
    return page is not None and page == here


def allowed_cors(origin: str) -> bool:
    return origin in allowed_origins()


def may_use(origin: str, host_header: str, local_hosts: set, scheme: str = "http") -> bool:
    """A page with this Origin may ask the engine to change something."""
    page = _parts(origin)
    if page is None:
        return False
    host = page[1].strip("[]")
    if host not in local_hosts:
        return False
    return same_origin(origin, host_header, scheme) or allowed_cors(origin)
