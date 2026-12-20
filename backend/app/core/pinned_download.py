"""One file of known size and SHA-256 from a fixed address, for the parts the user fetches on a click (the search
reranker, the voices). Nothing but the checked file is ever put in place."""
import hashlib
import os
from typing import Callable, Dict

from app.core import netguard


def sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def is_here(path: str, expected: Dict) -> bool:
    return os.path.isfile(path) and os.path.getsize(path) == expected["size"] and sha256(path) == expected["sha256"]


def fetch(url: str, dest: str, expected: Dict, progress: Callable[[int], None], feature: str, agent: str) -> None:
    """Streamed into dest.part, checked against its size and SHA-256, then moved into place."""
    resp = netguard.request("GET", url, feature=feature, stream=True, timeout=60, headers={"User-Agent": agent})
    part = dest + ".part"
    try:
        resp.raise_for_status()
        digest, n = hashlib.sha256(), 0
        with open(part, "wb") as f:
            for chunk in resp.iter_content(1024 * 1024):
                if not chunk:
                    continue
                n += len(chunk)
                if n > expected["size"]:
                    raise RuntimeError("the download is larger than the expected file")
                digest.update(chunk)
                f.write(chunk)
                progress(len(chunk))
        if n != expected["size"] or digest.hexdigest() != expected["sha256"]:
            raise RuntimeError("the downloaded file is not the expected one (size or checksum)")
        os.replace(part, dest)
    finally:
        resp.close()
        if os.path.exists(part):
            os.remove(part)
