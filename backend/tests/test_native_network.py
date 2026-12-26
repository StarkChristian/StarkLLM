"""Native libraries of the engine open no connection and ask for no name while they work: search reranker, read-aloud,
voice activity detection of Whisper, ChromaDB. The network layer (netguard) sees Python's connections only; this test
looks one level below, at the C library: a small preloaded library writes down every getaddrinfo, connect and sendto to
anything but this PC, in the process and its children. Linux with a C compiler (the engine image has one)."""
import os
import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
CC = shutil.which("gcc") or shutil.which("cc")

SHIM = r"""
#define _GNU_SOURCE
#include <dlfcn.h>
#include <netdb.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>
static void note(const char *what, const char *name) {
  const char *f = getenv("NET_NOTES");
  if (!f) return;
  int fd = open(f, O_WRONLY | O_CREAT | O_APPEND, 0600);
  if (fd < 0) return;
  char b[400];
  int n = snprintf(b, sizeof b, "%s %s\n", what, name ? name : "?");
  if (write(fd, b, n) < 0) {}
  close(fd);
}
static int local(const struct sockaddr *a, char *out) {
  if (!a) return 1;
  if (a->sa_family == AF_INET) {
    inet_ntop(AF_INET, &((struct sockaddr_in *)a)->sin_addr, out, 64);
    return !strncmp(out, "127.", 4);
  }
  if (a->sa_family == AF_INET6) {
    inet_ntop(AF_INET6, &((struct sockaddr_in6 *)a)->sin6_addr, out, 64);
    return !strcmp(out, "::1");
  }
  return 1;
}
int getaddrinfo(const char *node, const char *service, const struct addrinfo *hints, struct addrinfo **res) {
  static int (*real)(const char *, const char *, const struct addrinfo *, struct addrinfo **);
  if (!real) real = dlsym(RTLD_NEXT, "getaddrinfo");
  if (node && strcmp(node, "localhost") && strncmp(node, "127.", 4) && strcmp(node, "::1")) note("name", node);
  return real(node, service, hints, res);
}
struct hostent *gethostbyname(const char *node) {
  static struct hostent *(*real)(const char *);
  if (!real) real = dlsym(RTLD_NEXT, "gethostbyname");
  if (node && strcmp(node, "localhost")) note("name", node);
  return real(node);
}
int connect(int fd, const struct sockaddr *a, socklen_t l) {
  static int (*real)(int, const struct sockaddr *, socklen_t);
  if (!real) real = dlsym(RTLD_NEXT, "connect");
  char s[64] = "";
  if (!local(a, s)) note("connect", s);
  return real(fd, a, l);
}
ssize_t sendto(int fd, const void *b, size_t n, int f, const struct sockaddr *a, socklen_t l) {
  static ssize_t (*real)(int, const void *, size_t, int, const struct sockaddr *, socklen_t);
  if (!real) real = dlsym(RTLD_NEXT, "sendto");
  char s[64] = "";
  if (!local(a, s)) note("sendto", s);
  return real(fd, b, n, f, a, l);
}
"""

WORK = """
import os, sys, time, tempfile
sys.path.insert(0, {backend!r})
os.chdir(tempfile.mkdtemp())
os.makedirs("data", exist_ok=True)
from app.core import config                      # the first module every entry loads
shipped = os.environ.get("STARKLLM_RERANKER_DIR") or ""
assert os.path.isdir(os.path.join(shipped, "ms-marco-TinyBERT-L-2-v2")), "the search reranker's model is not in this engine"
from app.core.chroma_store import open_chroma
c = open_chroma("data/chroma").get_or_create_collection("check")
c.add(ids=["1", "2"], documents=["Rechnung", "invoice"], embeddings=[[0.1, 0.2], [0.2, 0.1]])
assert c.query(query_embeddings=[[0.1, 0.2]], n_results=1)["ids"][0] == ["1"]
from app.services import rag_service as R
from flashrank import Ranker, RerankRequest
from app.services import small_reranker
folder = small_reranker.model_folder()
assert os.path.isdir(os.path.join(folder, "ms-marco-TinyBERT-L-2-v2")), folder
Ranker(model_name="ms-marco-TinyBERT-L-2-v2", cache_dir=folder).rerank(RerankRequest(query="Rechnung", passages=[{{"text": "Rechnung 4711"}}, {{"text": "Wetter"}}]))
from app.services.voice_service import VoiceService
VoiceService().synthesize("Guten Tag", os.path.abspath("data/a.wav"), voice="de_DE-thorsten-medium")
assert os.path.getsize("data/a.wav") > 10000
from faster_whisper.audio import decode_audio
from faster_whisper.vad import get_speech_timestamps
assert get_speech_timestamps(decode_audio("data/a.wav"))
import onnxruntime
assert os.environ["ORT_DISABLE_TELEMETRY"] == "1"
print("worked with onnxruntime", onnxruntime.__version__)
time.sleep({wait})                                # an uploader works some seconds after the start, and at the end
"""


def _notes(tmp_path, code, env=None):
    shim = tmp_path / "shim.so"
    if not shim.exists():
        (tmp_path / "shim.c").write_text(SHIM)
        subprocess.run([CC, "-shared", "-fPIC", "-o", str(shim), str(tmp_path / "shim.c"), "-ldl"], check=True)
    notes = tmp_path / "notes.txt"
    notes.unlink(missing_ok=True)
    full = {**os.environ, "LD_PRELOAD": str(shim), "NET_NOTES": str(notes), **(env or {})}
    r = subprocess.run([sys.executable, "-c", code], env=full, capture_output=True, text=True, timeout=240)
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-3000:]
    return sorted(set(notes.read_text().split("\n")) - {""}) if notes.exists() else []


needs_shim = pytest.mark.skipif(sys.platform != "linux" or not CC, reason="Linux with a C compiler")


@needs_shim
def test_the_check_sees_names_and_connections_also_of_a_child(tmp_path):
    child = "import socket; s = socket.socket(); s.settimeout(1)\ntry: s.connect((\'192.0.2.1\', 9))\nexcept OSError: pass"
    code = textwrap.dedent(f"""
        import socket, subprocess, sys
        try: socket.getaddrinfo("name.invalid", 443)
        except OSError: pass
        socket.getaddrinfo("localhost", 80)
        subprocess.run([sys.executable, "-c", {child!r}])
    """)
    assert _notes(tmp_path, code) == ["connect 192.0.2.1", "name name.invalid"]


@needs_shim
def test_the_native_libraries_ask_for_no_name_and_open_no_connection(tmp_path):
    # an outer environment that tries to turn it on changes nothing
    code = WORK.format(backend=str(BACKEND_DIR), wait=20)
    assert _notes(tmp_path, code, {"ORT_DISABLE_TELEMETRY": "0", "STARKLLM_OFFLINE": ""}) == []


def test_every_entry_switches_it_off_before_the_library_can_start():
    first = (BACKEND_DIR / "serve_native.py").read_text(encoding="utf-8")
    code = first.split('"""', 2)[2]
    assert re.match(r'\s*import os\s+os\.environ\["ORT_DISABLE_TELEMETRY"\] = "1"', code)
    assert (BACKEND_DIR / "app" / "main.py").read_text(encoding="utf-8").startswith("from app.core import onnx_quiet")
    assert (BACKEND_DIR / "app" / "core" / "config.py").read_text(encoding="utf-8").index("onnx_quiet") < 60
    docker = (BACKEND_DIR / "Dockerfile").read_text(encoding="utf-8")
    assert docker.index("ENV ORT_DISABLE_TELEMETRY=1") < docker.index("RUN pip install")
    compose = BACKEND_DIR.parent / "docker-compose.yml"
    if compose.exists():
        assert "- ORT_DISABLE_TELEMETRY=1" in compose.read_text(encoding="utf-8")
    from app.services import voice_service
    command = voice_service.piper_command()
    assert "ORT_DISABLE_TELEMETRY" in command[2] and "disable_telemetry_events" in command[2]


def test_an_outer_setting_cannot_turn_it_on():
    env = {**os.environ, "ORT_DISABLE_TELEMETRY": "0", "PYTHONPATH": str(BACKEND_DIR)}
    out = subprocess.run([sys.executable, "-c", "from app.core import config; import os; print(os.environ['ORT_DISABLE_TELEMETRY'])"],
                         env=env, capture_output=True, text=True, timeout=60)
    assert out.stdout.strip() == "1", out.stderr


def test_onnxruntime_is_pinned_and_every_import_in_the_engine_is_quiet():
    requirements = (BACKEND_DIR / "requirements.txt").read_text(encoding="utf-8")
    assert re.search(r"^onnxruntime==\d+\.\d+\.\d+$", requirements, re.M)
    loose = []
    for path in (BACKEND_DIR / "app").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for m in re.finditer(r"^\s*(?:import onnxruntime|from (?:onnxruntime|flashrank|faster_whisper|piper(?:_tts)?) ?\S* import|import (?:piper|flashrank|faster_whisper))", text, re.M):
            # speak_chinese.py, speak_persian.py and speak_worker.py only ever run inside RUN_QUIET (asserted below)
            if path.name not in ("onnx_quiet.py", "speak_chinese.py", "speak_persian.py", "speak_worker.py") and "quiet()" not in text[max(0, m.start() - 260):m.start()]:
                loose.append(f"{path.name}: {m.group(0).strip()}")
    assert not loose, loose
    from app.core import onnx_quiet
    from app.services import voice_service
    for voice, program in (("zh_CN-chaowen-medium", "speak_chinese.py"), ("fa_IR-mana-tinyava", "speak_persian.py")):
        command = voice_service.speak_command(voice + ".onnx")
        assert command[2] == onnx_quiet.RUN_QUIET and command[3].endswith(program)
    command = voice_service.worker_command("de_DE-thorsten-medium.onnx", "de_DE-thorsten-medium")
    assert command[2] == onnx_quiet.RUN_QUIET and command[3].endswith("speak_worker.py")
