"""The engine for the nightly eval (#566): the backend of main from source, run with the installed app's runtime.

The source comes as a zip of the repository (git archive or GitHub's codeload; the commit is in the zip comment) or from
a git checkout. Only backend/ is unpacked. The engine is started with the installed app's signed Python (read-only):
Smart App Control on the test PC blocks unsigned pip wheels, so a virtual environment does not start. The app's own
backend is taken off sys.path and the source backend goes first. The engine has its own data folder, port and test
SECRET_KEY, and never touches the installed app or its data.
"""
import hashlib
import hmac
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

# Environment of the test engine; the same as MSI's from-source route (start-src.ps1)
ENGINE_ENV = {
    "OLLAMA_BASE_URL": "http://127.0.0.1:11434",
    "STARKLLM_PUBLISHED_PORTS": "",
    "STARKLLM_OFFLINE": "",
    "STARKLLM_CODE_RUNNER": "off",
    "STARKLLM_RAG_PIECES": "1",
    "HF_HUB_DISABLE_TELEMETRY": "1",
    "DO_NOT_TRACK": "1",
    "ORT_DISABLE_TELEMETRY": "1",
    "ANONYMIZED_TELEMETRY": "False",
    "RAGAS_DO_NOT_TRACK": "true",
    "PYTHONUNBUFFERED": "1",
    "PYTHONIOENCODING": "utf-8",
}

RUN_SRC = """import sys, runpy
sys.path[:] = [p for p in sys.path if not p.replace('\\\\', '/').rstrip('/').lower().endswith('engine-native/backend')]
sys.path.insert(0, {backend!r})
sys.argv = [{serve!r}, '--port', '{port}']
runpy.run_path(sys.argv[0], run_name='__main__')
"""


def default_runtime():
    """The installed app's Python on Windows (None elsewhere)."""
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        return None
    return Path(base) / "Programs" / "StarkLLM" / "resources" / "engine-native" / "runtime" / "python.exe"


def unpack_backend(zip_path, dest):
    """Unpacks only backend/ of a repository zip into dest/backend. Returns the commit id from the zip comment, or ''.

    Archives from git archive and GitHub put all files under one top folder (StarkLLM-main/backend/...) or none.
    Members that would land outside dest are refused."""
    dest = Path(dest)
    target = (dest / "backend").resolve()
    with zipfile.ZipFile(zip_path) as z:
        sha = z.comment.decode("ascii", "replace").strip()
        names = [n.replace("\\", "/") for n in z.namelist()]
        prefix = ""
        if not any(n.startswith("backend/") for n in names):
            tops = {n.split("/", 1)[0] for n in names if "/" in n}
            prefix = next((t + "/" for t in sorted(tops) if any(n.startswith(t + "/backend/") for n in names)), None)
            if prefix is None:
                raise ValueError("no backend/ folder in " + str(zip_path))
        if target.exists():
            shutil.rmtree(target)
        count = 0
        for info, name in zip(z.infolist(), names):
            if not name.startswith(prefix + "backend/") or name.endswith("/"):
                continue
            out = (dest / name[len(prefix):]).resolve()
            if target not in out.parents:
                raise ValueError("unsafe path in zip: " + name)
            out.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(out, "wb") as fh:
                shutil.copyfileobj(src, fh)
            count += 1
    if not (target / "serve_native.py").is_file():
        raise ValueError("backend/serve_native.py missing in " + str(zip_path))
    return sha if len(sha) == 40 and all(c in "0123456789abcdef" for c in sha) else ""


def fetch_source(cfg, run_dir, log):
    """Gets main's backend into run_dir/src. Returns (backend_dir, commit)."""
    src = Path(run_dir) / "src"
    src.mkdir(parents=True, exist_ok=True)
    if cfg.git_dir:
        git = ["git", "-C", str(cfg.git_dir)]
        subprocess.run(git + ["fetch", "-q", "origin"], check=True)
        sha = subprocess.run(git + ["rev-parse", "origin/" + cfg.branch], check=True, capture_output=True,
                             text=True).stdout.strip()
        zip_path = src / "source.zip"
        subprocess.run(git + ["archive", "--format=zip", "-o", str(zip_path), sha, "backend"], check=True)
    else:
        zip_path = src / "source.zip"
        log("download " + cfg.source_zip)
        with urllib.request.urlopen(cfg.source_zip, timeout=300) as r, open(zip_path, "wb") as fh:
            shutil.copyfileobj(r, fh)
        sha = ""
    found = unpack_backend(zip_path, src)
    sha = sha or found or "unknown"
    log(f"source {sha[:12]} unpacked to {src / 'backend'}")
    return src / "backend", sha


def test_key(path):
    """The test engine's own SECRET_KEY: read from path, or made (random) and written there on the first run."""
    path = Path(path)
    if path.is_file():
        key = path.read_text(encoding="ascii").strip()
        if len(key) >= 32:
            return key
    path.parent.mkdir(parents=True, exist_ok=True)
    key = secrets.token_hex(32)
    path.write_text(key, encoding="ascii")
    return key


def engine_env(cfg, data_dir, sha, key, base=None):
    env = dict(os.environ if base is None else base)
    env.update(ENGINE_ENV)
    env.update({
        "SECRET_KEY": key,
        "DEFAULT_TEXT_MODEL": cfg.model,
        "DEFAULT_VISION_MODEL": cfg.model,
        "DEFAULT_EMBEDDING_MODEL": cfg.embed_model,
        "KB_DATA_DIR": str(Path(data_dir) / "kb"),
        "HOST_KB_PATH": str(Path(data_dir) / "kb"),
        "STARKLLM_TZ": cfg.tz,
        "STARKLLM_ENGINE_BUILD": f"src-{cfg.branch}-{sha[:8]}",
        "STARKLLM_PYCACHE": str(Path(data_dir) / "pycache"),
    })
    return env


class Engine:
    """One engine process from source. start() waits for /health; stop() ends only this process."""

    def __init__(self, cfg, backend_dir, data_dir, sha, log):
        self.cfg, self.backend, self.data, self.sha, self.log = cfg, Path(backend_dir), Path(data_dir), sha, log
        self.base = f"http://127.0.0.1:{cfg.port}"
        self.proc = None

    def start(self):
        (self.data / "kb").mkdir(parents=True, exist_ok=True)
        runner = self.data / "run_src.py"
        runner.write_text(RUN_SRC.format(backend=str(self.backend), serve=str(self.backend / "serve_native.py"),
                                         port=self.cfg.port), encoding="ascii")
        key = test_key(self.cfg.key_file)
        python = str(self.cfg.runtime or sys.executable)
        out = open(self.data / "engine-src.out", "ab")
        err = open(self.data / "engine-src.err", "ab")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
        self.proc = subprocess.Popen([python, str(runner)], cwd=self.data, stdout=out, stderr=err,
                                     env=engine_env(self.cfg, self.data, self.sha, key), creationflags=flags)
        self.log(f"engine pid {self.proc.pid} port {self.cfg.port} ({python})")
        t0 = time.time()
        while time.time() - t0 < self.cfg.start_timeout:
            if self.proc.poll() is not None:
                raise RuntimeError("engine ended at start, see " + str(self.data / "engine-src.err"))
            try:
                with urllib.request.urlopen(self.base + "/health", timeout=3) as r:
                    health = json.loads(r.read() or b"{}")
                self.log("engine up: " + json.dumps(health)[:200])
                return desktop_session(self.base, key)
            except OSError:
                time.sleep(3)
        self.stop()
        raise RuntimeError("engine did not answer /health in time")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(30)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.log("engine stopped")
        self.proc = None


def _mac(key, ctx, *parts):
    return hmac.new(key.encode(), "\n".join((ctx, *parts)).encode(), hashlib.sha256).hexdigest()


def desktop_session(base, key):
    """A session the way the desktop app gets one: the engine proves it holds the key, then a signed
    POST /auth/desktop-session. Returns the bearer token (never printed or written to the log)."""
    def post(path, body, headers=None):
        req = urllib.request.Request(base + path, data=body, method="POST",
                                     headers={"Content-Type": "application/json", **(headers or {})})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())

    ch = secrets.token_hex(32)
    pr = post("/api/v1/engine/proof", json.dumps({"challenge": ch}).encode())
    nonce, port = pr["nonce"], pr["port"]
    if not hmac.compare_digest(pr["proof"], _mac(key, "starkllm-engine-proof-v1", ch, nonce, str(port))):
        raise RuntimeError("engine proof wrong: another engine is on this port")
    path, body = "/api/v1/auth/desktop-session", b""
    sig = _mac(key, "starkllm-app-request-v1", "POST", path, ch, nonce, hashlib.sha256(body).hexdigest())
    return post(path, body, {"X-StarkLLM-App": f"{ch}.{nonce}.{sig}"})["access_token"]
