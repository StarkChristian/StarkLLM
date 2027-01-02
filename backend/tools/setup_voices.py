"""The German and the English voice of the setup, fetched at build time (2.11): they are no longer kept in git.

The Docker image (backend/Dockerfile) and the engine packages for Windows and macOS (packaging/bundled_voices.py) run
this on the folder of the engine they build. It fetches what is missing from one place only, Hugging Face
(rhasspy/piper-voices at a pinned revision), and checks every file, also one that is already there, against its size
and SHA-256: the package gets the same files as before, or the build stops. Standard library only (the Docker step runs
before the engine's packages are needed); services/voice_packages.py has the same catalog, and a test keeps both equal.

    python tools/setup_voices.py <folder of the engine>/app
"""
import hashlib
import os
import sys
import urllib.request

REPO = "rhasspy/piper-voices"
REVISION = "4564f994a916fb1ff316c1024ecabd80283247ab"
PLACE = "https://huggingface.co/{repo}/resolve/{revision}/{path}"
VOICES = {   # file -> (path in the repository, size, SHA-256)
    "en_US-mike-medium.onnx": ("en/en_US/mike/medium/en_US-mike-medium.onnx", 63221984,
                               "6876866e3dfadc7f044bc5e4fbac16c47b5a1e79eaec04e3bb0c2c6e9da8a857"),
    "de_DE-thorsten-medium.onnx": ("de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx", 63221984,
                                   "fd270eb3d1ebf91d763f8a0f949b1b1bebdfefaea18c3aaf8577dd34536e064f"),
}


def _digest(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _download(url: str, dest: str) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "StarkLLM-build"})
    with urllib.request.urlopen(request, timeout=300) as r, open(dest, "wb") as f:
        for block in iter(lambda: r.read(1 << 20), b""):
            f.write(block)


def fill(app: str, fetch=_download) -> list:
    """Every voice file in `app`, checked; missing ones fetched first. Raises SystemExit when one does not match."""
    done = []
    for name, (path, size, sha256) in VOICES.items():
        dest = os.path.join(app, name)
        if not os.path.isfile(dest):
            part = dest + ".part"
            url = PLACE.format(repo=REPO, revision=REVISION, path=path)
            print("fetching", url, flush=True)
            try:
                fetch(url, part)
                if os.path.getsize(part) != size or _digest(part) != sha256:
                    raise SystemExit(f"{name}: the fetched file is not the pinned one (size or SHA-256)")
                os.replace(part, dest)
            finally:
                if os.path.exists(part):
                    os.remove(part)
        if os.path.getsize(dest) != size or _digest(dest) != sha256:
            raise SystemExit(f"{name}: not the pinned file (size or SHA-256); remove it and build again")
        done.append(dest)
    return done


if __name__ == "__main__":
    print("voices checked:", ", ".join(os.path.basename(p) for p in fill(sys.argv[1])))
