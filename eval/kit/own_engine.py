"""An engine of the kit's own: the installed StarkLLM engine package (resources\\engine-native), started on a free port
with an empty temporary folder as its data folder and a secret of its own, the way the desktop app starts it
(desktop/native-engine.js: nativeEnv, startNative). With no accounts in it, the desktop sign-in (POST
/auth/desktop-session) gives the kit a session without a password or a token. The user's Ollama is used; the user's
own data folder (%APPDATA%\\StarkLLM) and running engine are never touched. stop() ends the process tree and removes
the temporary folder.
"""
import os
import pathlib
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request


def default_package() -> pathlib.Path:
    if sys.platform == "darwin":
        return pathlib.Path("/Applications/StarkLLM.app/Contents/Resources/engine-native")
    return pathlib.Path(os.environ.get("LOCALAPPDATA", str(pathlib.Path.home() / "AppData" / "Local"))) / "Programs" / "StarkLLM" / "resources" / "engine-native"


def python_of(package: pathlib.Path) -> pathlib.Path:
    for p in (package / "runtime" / "python.exe", package / "runtime" / "bin" / "python3"):
        if p.exists():
            return p
    raise SystemExit(f"no engine Python in {package}\\runtime: give --engine-dir (the folder resources\\engine-native of the installed StarkLLM)")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class OwnEngine:
    def __init__(self, package, ollama, model, python=None, log=print, ready_s=600):
        self.package = pathlib.Path(package)
        self.python = pathlib.Path(python) if python else python_of(self.package)
        self.script = self.package / "backend" / "serve_native.py"
        if not self.script.exists():
            raise SystemExit(f"no {self.script}: give --engine-dir")
        self.ollama, self.model, self.log, self.ready_s = ollama, model, log, ready_s
        self.proc = None
        self.home = None

    def start(self):
        # a new empty folder of our own; the engine keeps its database and index in .\data below it
        self.home = pathlib.Path(tempfile.mkdtemp(prefix="starkllm-evalkit-engine-"))
        self.key_file = self.home / "secret.key"
        secret = secrets.token_hex(32)
        self.key_file.write_text(secret, encoding="utf-8")
        self.port = free_port()
        self.base = f"http://127.0.0.1:{self.port}"
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
        env.update({
            "STARKLLM_CODE_RUNNER": "off", "KB_DATA_DIR": str(self.home / "kb"), "HOST_KB_PATH": str(self.home / "kb"),
            "OLLAMA_BASE_URL": self.ollama, "SECRET_KEY": secret, "STARKLLM_PUBLISHED_PORTS": "", "STARKLLM_OFFLINE": "",
            "STARKLLM_KB_SYNC": "", "STARKLLM_PYCACHE": str(self.home / "pycache"), "DEFAULT_TEXT_MODEL": self.model,
            "DEFAULT_EMBEDDING_MODEL": os.environ.get("DEFAULT_EMBEDDING_MODEL", "nomic-embed-text"),
            "HF_HUB_DISABLE_TELEMETRY": "1", "HF_HUB_OFFLINE": "1", "DO_NOT_TRACK": "1", "ORT_DISABLE_TELEMETRY": "1",
            "ANONYMIZED_TELEMETRY": "False", "RAGAS_DO_NOT_TRACK": "true", "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8",
        })
        if (self.package / "ui").is_dir():
            env["STARKLLM_STATIC_DIR"] = str(self.package / "ui")
        (self.home / "kb").mkdir()
        self.logfile = (self.home / "engine.log").open("w", encoding="utf-8")
        flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
        self.proc = subprocess.Popen([str(self.python), str(self.script), "--port", str(self.port)], cwd=str(self.home), env=env,
                                     stdout=self.logfile, stderr=subprocess.STDOUT, creationflags=flags, start_new_session=(os.name != "nt"))
        self.log({"step": "own-engine", "port": self.port, "folder": str(self.home), "python": str(self.python)})
        t0 = time.time()
        while time.time() - t0 < self.ready_s:
            if self.proc.poll() is not None:
                raise SystemExit(f"the engine ended at start (code {self.proc.returncode}):\n{self.tail()}")
            try:
                urllib.request.urlopen(self.base + "/api/v1/version", timeout=3)
                self.log({"step": "own-engine ready", "seconds": round(time.time() - t0)})
                return self
            except Exception:
                time.sleep(2)
        self.stop()
        raise SystemExit("the engine did not answer in time")

    def tail(self, n=30):
        try:
            return "\n".join((self.home / "engine.log").read_text(encoding="utf-8", errors="replace").splitlines()[-n:])
        except OSError:
            return ""

    def stop(self):
        if self.proc and self.proc.poll() is None:
            if os.name == "nt":
                subprocess.call(["taskkill", "/T", "/F", "/PID", str(self.proc.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                import signal
                try:
                    os.killpg(self.proc.pid, signal.SIGTERM)
                except OSError:
                    self.proc.terminate()
            try:
                self.proc.wait(30)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        try:
            self.logfile.close()
        except Exception:
            pass
        # only the folder this object made (its name is ours and it is in the temp folder)
        home = self.home
        if home and home.name.startswith("starkllm-evalkit-engine-") and home.parent == pathlib.Path(tempfile.gettempdir()):
            for _ in range(10):
                shutil.rmtree(home, ignore_errors=True)
                if not home.exists():
                    break
                time.sleep(2)
            self.log({"step": "own-engine stopped", "removed": not home.exists()})
