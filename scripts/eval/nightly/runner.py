"""Asks the questions of one kit against the test engine (#566), the same way as MSI's ev.ps1.

Kit layout: <kits>/<kit>/<lang>/docs/*.txt|*.pdf and <lang>/questions.json. Per language one workspace with all
documents; every question with followup_of = null in a new chat, a follow-up in its parent's chat. The knowledge
base and the web search are off; stream = true. One JSON line per answer, with the fields of MSI's results.jsonl.

Guards before every question (and during an answer for the heat): the quiet hours (no run at night, 03:00-05:00 by
default), the heat (stop at --heat-stop degrees C, go on at --heat-resume or below) and mains power.
"""
import ctypes
import datetime as dt
import json
import re
import subprocess
import threading
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

# Windows thermal zone, in tenths of a kelvin; the counter has a German and an English name
_ZONE_PS = ("$n=@('\\Thermozoneninformationen(*)\\Hochpräzise Temperatur','\\Thermal Zone Information(*)\\High "
            "Precision Temperature');while($true){$v=0;foreach($c in $n){try{$s=(Get-Counter $c -EA Stop)."
            "CounterSamples|?{$_.InstanceName -match 'thrm'}|select -First 1;if($s){$v=[math]::Round($s.CookedValue/"
            "10-273.15,1);break}}catch{}};[Console]::Out.WriteLine($v);[Console]::Out.Flush();Start-Sleep 5}")


class QuietHours(Exception):
    """Raised before a question when the quiet hours are near: the run stops and is resumed later."""


def in_quiet(now, start, end, margin_min):
    """True from margin_min before start until end (local time; the window may cross midnight)."""
    def mins(t):
        return t.hour * 60 + t.minute
    s, e, n = (mins(start) - margin_min) % 1440, mins(end), mins(now)
    return s <= n < e if s <= e else (n >= s or n < e)


class Heat:
    """Highest temperature of the GPU (nvidia-smi) and the THRM zone, sampled in the background."""

    def __init__(self, log):
        self.log, self.zone, self.proc = log, 0.0, None
        try:
            self.proc = subprocess.Popen(["powershell", "-NoProfile", "-Command", _ZONE_PS], stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            threading.Thread(target=self._read, daemon=True).start()
        except OSError:
            log("no thermal zone reading (powershell missing)")

    def _read(self):
        for line in self.proc.stdout:
            try:
                self.zone = float(line.strip().replace(",", "."))
            except ValueError:
                pass

    @staticmethod
    def gpu():
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, timeout=10,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
            return max(float(x) for x in out.split()) if out.strip() else 0.0
        except (OSError, ValueError, subprocess.SubprocessError):
            return 0.0

    def now(self):
        return max(self.zone, self.gpu())

    def close(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()


def on_mains():
    """False only when Windows says the PC runs on battery."""
    try:
        class Status(ctypes.Structure):
            _fields_ = [("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("pct", ctypes.c_ubyte),
                        ("r", ctypes.c_ubyte), ("life", ctypes.c_ulong), ("full", ctypes.c_ulong)]
        st = Status()
        if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st)):
            return st.ac != 0
    except (AttributeError, OSError):
        pass
    return True


class Api:
    def __init__(self, base, token):
        self.base, self.auth = base.rstrip("/") + "/api/v1", {"Authorization": "Bearer " + token}

    def call(self, method, path, body=None, timeout=900):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={**self.auth, "Content-Type": "application/json; charset=utf-8"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
        return json.loads(raw.decode("utf-8")) if raw else None

    def upload(self, ws, path):
        boundary = uuid.uuid4().hex
        name = Path(path).name
        head = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"; '
                f"filename*=UTF-8''{urllib.parse.quote(name)}\r\nContent-Type: application/octet-stream\r\n\r\n")
        body = head.encode("utf-8") + Path(path).read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(f"{self.base}/documents/{ws}/upload", data=body, method="POST",
                                     headers={**self.auth, "Content-Type": "multipart/form-data; boundary=" + boundary})
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.loads(r.read().decode("utf-8"))


def ensure_workspace(api, name, docs_dir, log, wait_min=10):
    """The workspace with all documents of one language, indexed. Returns its id, or None when not all got indexed."""
    ws = next((w for w in api.call("GET", "/workspaces/") if w.get("name") == name), None)
    ws_id = ws["id"] if ws else api.call("POST", "/workspaces/", {"name": name})["id"]
    files = sorted(p for p in Path(docs_dir).iterdir() if p.suffix.lower() in (".txt", ".pdf"))
    have = {d["filename"] for d in api.call("GET", f"/documents/{ws_id}")}
    for f in files:
        if f.name not in have:
            api.upload(ws_id, f)
    names = {f.name for f in files}
    t0 = time.time()
    while True:
        docs = [d for d in api.call("GET", f"/documents/{ws_id}") if d["filename"] in names]
        done = [d for d in docs if d.get("status") in ("indexed", "failed")]
        if len(docs) == len(names) and len(done) == len(docs) or time.time() - t0 > wait_min * 60:
            break
        time.sleep(5)
    bad = sorted(d["filename"] for d in docs if d.get("status") != "indexed")
    if bad or len(docs) < len(names):
        log(f"workspace {name}: not indexed: {bad or 'missing uploads'}")
        return None
    return ws_id


class OllamaLog:
    """Reload, LAN-load and speed lines of Ollama's server.log written during one answer (optional)."""

    def __init__(self, path):
        self.path = Path(path) if path else None
        self.pos = 0

    def mark(self):
        self.pos = self.path.stat().st_size if self.path and self.path.is_file() else 0

    def read(self, lan_host):
        if not (self.path and self.path.is_file()):
            return 0, 0, ""
        with open(self.path, "rb") as fh:
            fh.seek(self.pos)
            text = fh.read().decode("utf-8", "replace")
        reloads = text.count("reloading model")
        ext = len(re.findall(re.escape(lan_host) + r" \| POST", text)) if lan_host else 0
        m = re.findall(r"\s+eval time =\s+([\d.]+) ms /\s+(\d+) tokens.*?([\d.]+) tokens per second", text)
        ev = f"{m[-1][1]} tok / {int(float(m[-1][0]))} ms / {m[-1][2]} tok/s" if m else ""
        return reloads, ext, ev


def ask(api, cfg, heat, body):
    """One streamed answer. Returns (text, ttft, total, headers, zone_peak, heat_abort)."""
    req = urllib.request.Request(api.base + "/chat/", data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={**api.auth, "Content-Type": "application/json; charset=utf-8"})
    t0, peak, ttft, parts, hot = time.time(), heat.now(), None, [], False
    stop = threading.Event()

    def watch():
        nonlocal peak, hot
        while not stop.wait(5):
            t = heat.now()
            peak = max(peak, t)
            if t >= cfg.heat_stop:
                hot = True
                try:
                    api.call("POST", "/chat/stop", {"request_id": body["request_id"]}, timeout=30)
                except OSError:
                    pass
                return

    threading.Thread(target=watch, daemon=True).start()
    try:
        with urllib.request.urlopen(req, timeout=cfg.answer_timeout) as r:
            headers = {k.lower(): v for k, v in r.headers.items()}  # uvicorn sends lower-case names
            while True:
                chunk = r.read1(512) if hasattr(r, "read1") else r.read(512)
                if not chunk:
                    break
                if ttft is None and chunk.strip():
                    ttft = round(time.time() - t0, 2)
                parts.append(chunk)
                if hot or time.time() - t0 > cfg.answer_timeout:
                    break
    finally:
        stop.set()
    return b"".join(parts).decode("utf-8", "replace"), ttft, round(time.time() - t0, 2), headers, peak, hot


def wait_cool(heat, cfg, log):
    if heat.now() >= cfg.heat_stop:
        log(f"heat {heat.now()} C: pause until {cfg.heat_resume} C")
        while heat.now() > cfg.heat_resume:
            time.sleep(15)
        log("cooled")


def guards(cfg, heat, log):
    if in_quiet(dt.datetime.now().time(), cfg.quiet_start, cfg.quiet_end, cfg.quiet_margin):
        raise QuietHours()
    if not on_mains():
        log("on battery: wait for mains power")
        while not on_mains():
            time.sleep(15)
        time.sleep(60)
    wait_cool(heat, cfg, log)


def done_ids(results):
    """id -> chat of the answers already in results (a resumed run skips them)."""
    done = {}
    if Path(results).is_file():
        for line in Path(results).read_text(encoding="utf-8-sig").splitlines():
            if line.strip():
                r = json.loads(line)
                if not r.get("err"):
                    done[(r["lang"], r["id"])] = r.get("chat")
    return done


def run_kit(api, cfg, kit, langs, results, tag, heat, log):
    """Asks all questions of one kit in the given languages; appends to results. Raises QuietHours to stop."""
    done = done_ids(results)
    olog = OllamaLog(cfg.ollama_log)
    for lang in langs:
        kdir = Path(cfg.kits) / kit / lang
        if not kdir.is_dir():
            log(f"{kit} {lang}: not in the kit folder, skipped")
            continue
        questions = json.loads((kdir / "questions.json").read_text(encoding="utf-8-sig"))["questions"]
        if all((lang, q["id"]) in done for q in questions):
            continue
        guards(cfg, heat, log)
        ws_id = ensure_workspace(api, f"{kit} {lang} {tag}", kdir / "docs", log)
        if ws_id is None:
            continue
        chats = {qid: c for (lg, qid), c in done.items() if lg == lang}
        for q in questions:
            if (lang, q["id"]) in done:
                continue
            guards(cfg, heat, log)
            row = ask_one(api, cfg, heat, olog, lang, ws_id, q, chats)
            if row["chat"]:
                chats[q["id"]] = row["chat"]
            with open(results, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            log(f"{kit} {lang} {q['id']} total={row['total']}s zone={row['zone_peak']} err={row['err']}")
            if row["err"] == "aborted: heat":
                wait_cool(heat, cfg, log)


def ask_one(api, cfg, heat, olog, lang, ws_id, q, chats):
    today = dt.date.today().isoformat()
    body = {"workspace_id": ws_id, "message": q["question"], "stream": True, "use_knowledge_base": False,
            "use_web_search": False, "model": cfg.model, "provider": "ollama", "language": lang, "today": today,
            "request_id": "nightly-" + uuid.uuid4().hex[:12]}
    err, parent = "", None
    if q.get("followup_of"):
        parent = chats.get(q["followup_of"])
        if parent:
            body["chat_id"] = int(parent)
        else:
            err = f"parent {q['followup_of']} chat missing"
    olog.mark()
    text, ttft, total, hdr, peak, hot = "", None, None, {}, 0.0, False
    try:
        text, ttft, total, hdr, peak, hot = ask(api, cfg, heat, body)
    except OSError as e:
        err = (err + " " + str(e)).strip()
    if hot:
        err = "aborted: heat"
    reloads, ext, ev = olog.read(cfg.lan_host)
    chat = hdr.get("x-chat-id", "")
    if chat:
        try:
            saved = [m for m in api.call("GET", f"/chat/messages/{chat}") if m.get("role") == "assistant"]
            text = saved[-1]["content"] if saved else text
        except OSError as e:
            err = (err + " messages: " + str(e)).strip()
    return {"lang": lang, "id": q["id"], "ws_id": ws_id, "chat": chat, "question": q["question"], "answer": text,
            "sources": urllib.parse.unquote(hdr.get("x-ws-sources", "")), "ttft": ttft, "total": total,
            "zone_peak": peak, "reloads": reloads, "ext_post": ext, "ollama_eval": ev, "err": err, "run_date": today}
