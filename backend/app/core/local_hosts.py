"""The host names the engine answers to: it listens on 127.0.0.1 and serves this PC only. Used by the request filter in
main.py and by the live voice route (WebSocket requests do not pass the "http" middlewares)."""
import os

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
DOCKER_HOSTS = {"backend"}  # the web UI's proxy inside Docker; the engine the desktop app starts has none


def host_name(value: str) -> str:
    """"http://127.0.0.1:18000/x" or "127.0.0.1:18000" -> "127.0.0.1"; "[::1]:8000" -> "::1"."""
    value = (value or "").strip().lower()
    if "://" in value:
        value = value.split("://", 1)[1]
    value = value.split("/", 1)[0]
    if value.startswith("["):
        return value[1:value.find("]")] if "]" in value else value
    return value.rsplit(":", 1)[0] if value.count(":") == 1 else value


def allowed_hosts() -> set:
    extra = {h.strip().lower() for h in os.getenv("STARKLLM_ALLOWED_HOSTS", "").split(",") if h.strip()}
    if os.getenv("PYTEST_CURRENT_TEST"):
        extra.add("testserver")  # FastAPI's test client
    native = os.getenv("STARKLLM_NATIVE_ENGINE", "").strip() == "1"
    return LOCAL_HOSTS | (set() if native else DOCKER_HOSTS) | extra


def local_request(host: str, origin: str = "") -> bool:
    """A request that names a local host and, when it comes from a page, from one of this PC's pages."""
    allowed = allowed_hosts()
    return host_name(host) in allowed and (not origin or host_name(origin) in allowed)
