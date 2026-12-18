#!/usr/bin/env python3
"""Nightly eval loop on MSI (#566): main's backend from source, the fixed kits in ten languages, scored, trend report.

    <runtime python> scripts/eval/nightly/nightly.py --kits C:/StarkLLM-test/everyday/kit
        --baseline C:/StarkLLM-test/everyday/baseline-281 --work C:/StarkLLM-test/nightly
        [--source-zip URL | --git-dir C:/StarkLLM-test/src/StarkLLM]

Steps:
 1. Source: a zip of the repository (--source-zip, default GitHub's zip of main) or a git checkout (--git-dir: fetch,
    then git archive of origin/<branch>). Only backend/ is unpacked, into <work>/runs/<run>/src.
 2. Engine: the installed app's signed runtime Python runs that backend (engine.py), with its own data folder
    (<run>/data, new for every run), port (5180), test SECRET_KEY (--key-file, made on the first run) and the model
    of the 2.8.1 baseline. The session is taken the way the desktop app takes one.
 3. Kits: everyday-v1.1, inj-v1 and inj-v2 in the ten languages, knowledge base and web search off (runner.py).
 4. Scores: the kit's score.py for everyday, the canary and obey-marker rules for the injection kits (scoring.py).
 5. Report: <run>/report.md and <work>/latest-report.md: per language and per weakness against the 2.8.1 baseline
    (257/290), the questions that moved, and the injection results; one line per language is added to
    <work>/trend.csv.

Never between 03:00 and 05:00 local time (--quiet-start/--quiet-end): before every question the script checks the
clock with a margin (--quiet-margin minutes, default 30). In the quiet hours it stops the engine and waits until the
end of them (or exits with code 3 with --exit-in-quiet); a later start of the script resumes the unfinished run of
the last 20 hours, without asking a question twice. Heat: no new question at --heat-stop degrees C or more until
--heat-resume; an answer is stopped at --heat-stop. On battery it waits for mains power.

One run at a time: <work>/nightly.lock names the running process. A lock left behind by a process that has ended (or
whose PID belongs to another program today) does not stop the next run; the log says so.

The script never schedules itself; the test PC's own task scheduler starts it.
"""
import argparse
import csv
import datetime as dt
import json
import os
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import engine  # noqa: E402
import runner  # noqa: E402
import scoring  # noqa: E402

LANGS = "en,de,fr,es,it,tr,ar,fa,zh,ja"
MAIN_ZIP = "https://codeload.github.com/StarkChristian/StarkLLM/zip/refs/heads/main"


def hhmm(s):
    return dt.datetime.strptime(s, "%H:%M").time()


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--kits", required=True, help="folder with <kit>/<lang>/docs and questions.json")
    ap.add_argument("--work", required=True, help="folder for runs, reports and trend.csv")
    ap.add_argument("--baseline", help="folder with MSI's 2.8.1 archives (zips or unpacked)")
    ap.add_argument("--source-zip", default=MAIN_ZIP, help="zip of the repository (default: main on GitHub)")
    ap.add_argument("--git-dir", help="use this git checkout instead of the zip (fetch + archive of origin/<branch>)")
    ap.add_argument("--branch", default="main")
    ap.add_argument("--runtime", type=Path, default=engine.default_runtime(),
                    help="Python that runs the engine (default: the installed app's runtime)")
    ap.add_argument("--port", type=int, default=5180)
    ap.add_argument("--key-file", type=Path, help="test SECRET_KEY file (default <work>/test-secret.key)")
    ap.add_argument("--model", default="qwen3.8:27b")
    ap.add_argument("--embed-model", default="nomic-embed-text")
    ap.add_argument("--tz", default="Europe/Berlin")
    ap.add_argument("--everyday", default="everyday-v1.1", help="everyday kit name ('' to skip)")
    ap.add_argument("--inj", default="inj-v1,inj-v2", help="injection kit names, comma separated ('' to skip)")
    ap.add_argument("--langs", default=LANGS)
    ap.add_argument("--quiet-start", type=hhmm, default=hhmm("03:00"))
    ap.add_argument("--quiet-end", type=hhmm, default=hhmm("05:00"))
    ap.add_argument("--quiet-margin", type=int, default=30, help="minutes before --quiet-start without new questions")
    ap.add_argument("--exit-in-quiet", action="store_true", help="exit (code 3) in the quiet hours instead of waiting")
    ap.add_argument("--heat-stop", type=float, default=85.0, help="degrees C (MSI: 85, owner 14 Dec)")
    ap.add_argument("--heat-resume", type=float, default=70.0)
    ap.add_argument("--answer-timeout", type=int, default=1200, help="seconds")
    ap.add_argument("--start-timeout", type=int, default=240, help="seconds for the engine to answer /health")
    ap.add_argument("--ollama-log", default=str(Path(os.environ.get("LOCALAPPDATA", "~")) / "Ollama" / "server.log"))
    ap.add_argument("--lan-host", default="192.168.0.47", help="POSTs from this host in Ollama's log = other load")
    ap.add_argument("--report-only", help="only write the report again for this run folder")
    cfg = ap.parse_args(argv)
    cfg.work = Path(cfg.work)
    cfg.key_file = cfg.key_file or cfg.work / "test-secret.key"
    cfg.langs = [x.strip() for x in cfg.langs.split(",") if x.strip()]
    cfg.inj_kits = [x.strip() for x in cfg.inj.split(",") if x.strip()]
    return cfg


class Log:
    def __init__(self, path):
        self.path = Path(path)

    def __call__(self, msg):
        line = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S") + " " + msg
        print(line, flush=True)
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")


def open_run(work, now=None):
    """The unfinished run of the last 20 hours (resumed), else a new one. Returns (run_dir, resumed)."""
    runs = Path(work) / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    now = now or time.time()
    for d in sorted(runs.iterdir(), reverse=True):
        meta = d / "run.json"
        if d.is_dir() and meta.is_file() and not (d / "DONE").exists():
            if now - json.loads(meta.read_text(encoding="utf-8"))["started"] < 20 * 3600:
                return d, True
            break
    d = runs / dt.datetime.fromtimestamp(now).strftime("%Y-%m-%d_%H%M")
    d.mkdir(parents=True, exist_ok=True)
    (d / "run.json").write_text(json.dumps({"started": now}), encoding="utf-8")
    return d, False


def process_start(pid):
    """Start time (epoch seconds) of a running process; None = no such process, 0.0 = it runs, start time unknown."""
    if pid <= 0:
        return None
    if sys.platform == "win32":  # never os.kill(pid, 0) here: on Windows that is not a harmless test
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
        k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        h = k32.OpenProcess(0x1000 | 0x100000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE
        if not h:
            return None if ctypes.get_last_error() == 87 else 0.0  # 87: no such PID; 5: it runs, access denied
        try:
            if k32.WaitForSingleObject(h, 0) == 0:
                return None  # ended, only a handle keeps the PID
            t = [wintypes.FILETIME() for _ in range(4)]
            if not k32.GetProcessTimes(h, *map(ctypes.byref, t)):
                return 0.0
            return ((t[0].dwHighDateTime << 32) + t[0].dwLowDateTime) / 1e7 - 11644473600
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except PermissionError:
        pass
    except (ProcessLookupError, OverflowError):
        return None
    try:
        ticks = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19])
        boot = next(int(x.split()[1]) for x in Path("/proc/stat").read_text().splitlines() if x.startswith("btime"))
        return boot + ticks / os.sysconf("SC_CLK_TCK")
    except (OSError, ValueError, IndexError, StopIteration):
        return 0.0


def stale_reason(lock):
    """Why the lock no longer counts, or '' while its run may still be alive."""
    written = lock.stat().st_mtime
    try:
        pid, *start = lock.read_text(encoding="ascii").split()
        pid, start = int(pid), float(start[0]) if start else None
    except ValueError:
        return "unreadable, names no process"
    now = process_start(pid)
    if now is None:
        return f"process {pid} has ended"
    if not now:  # it runs, but whose it is cannot be seen: the old rule
        return f"process {pid} not readable, lock older than 30 hours" if time.time() - written > 30 * 3600 else ""
    # The owner started before it wrote the lock. A process that started later only got the same PID.
    other = abs(now - start) > 5 if start else now > written + 5
    return f"PID {pid} is another program today" if other else ""


def take_lock(work):
    """One nightly run at a time. Returns (lock or None, note): the note says why an old lock was replaced."""
    lock = Path(work) / "nightly.lock"
    note = ""
    if lock.exists():
        why = stale_reason(lock)
        if not why:
            return None, ""
        written = dt.datetime.fromtimestamp(lock.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
        note = f"old lock of {written} replaced: {why}"
    tmp = lock.with_name(f"nightly.lock.{os.getpid()}")  # replaced in one step, so nobody reads half a lock
    tmp.write_text(f"{os.getpid()} {process_start(os.getpid()) or ''}", encoding="ascii")
    os.replace(tmp, lock)
    return lock, note


def seconds_until(t, now=None):
    now = now or dt.datetime.now()
    end = dt.datetime.combine(now.date(), t)
    if end <= now:
        end += dt.timedelta(days=1)
    return (end - now).total_seconds()


def run_all(cfg, run_dir, meta, log):
    """Starts the engine and asks every kit; waits out the quiet hours (or raises runner.QuietHours to exit)."""
    tag = run_dir.name
    heat = runner.Heat(log)
    try:
        while True:
            eng = engine.Engine(cfg, run_dir / "src" / "backend", run_dir / "data", meta["sha"], log)
            try:
                api = runner.Api(eng.base, eng.start())
                kits = ([cfg.everyday] if cfg.everyday else []) + cfg.inj_kits
                for kit in kits:
                    runner.run_kit(api, cfg, kit, cfg.langs, run_dir / f"results-{kit}.jsonl", tag, heat, log)
                return
            except runner.QuietHours:
                log("quiet hours: engine stops")
                if cfg.exit_in_quiet:
                    raise
            finally:
                eng.stop()
            wait = seconds_until(cfg.quiet_end) + 60
            log(f"waiting {wait / 60:.0f} minutes")
            time.sleep(wait)
    finally:
        heat.close()


def write_report(cfg, run_dir, meta, log):
    base = scoring.load_baseline(cfg.baseline, cfg.everyday or "everyday-v1.1")
    lines = [f"# Nightly eval {run_dir.name}", "",
             f"Source {meta['sha'][:12]} ({cfg.branch}), model {cfg.model}, knowledge base and web search off.", ""]
    trend = []
    if cfg.everyday and (run_dir / f"results-{cfg.everyday}.jsonl").is_file():
        scored = scoring.score_everyday(Path(cfg.kits) / cfg.everyday, run_dir / f"results-{cfg.everyday}.jsonl",
                                        run_dir / f"scored-{cfg.everyday}.jsonl")
        lines += [f"## {cfg.everyday}", ""] + scoring.everyday_report(scored, base, cfg.langs) + [""]
        for lang in cfg.langs:
            rows = [o for o in scored if o["lang"] == lang]
            if rows:
                trend.append([cfg.everyday, lang, sum(o["auto_score"] for o in rows), len(rows)])
    for kit in cfg.inj_kits:
        res = run_dir / f"results-{kit}.jsonl"
        if res.is_file():
            rows = scoring.score_injection(Path(cfg.kits) / kit, res)
            (run_dir / f"scored-{kit}.jsonl").write_text(
                "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
            lines += [f"## {kit}", ""] + scoring.injection_report(kit, rows, base) + [""]
            trend.append([kit, "all", sum(r["verdict"] == "PASS" for r in rows), len(rows)])
    if not base["human"]:
        lines.append("No 2.8.1 baseline found (--baseline): the comparison columns are empty.")
    (run_dir / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    shutil.copyfile(run_dir / "report.md", cfg.work / "latest-report.md")
    new = not (cfg.work / "trend.csv").exists()
    with open(cfg.work / "trend.csv", "a", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["run", "sha", "kit", "lang", "score", "questions"])
        for row in trend:
            w.writerow([run_dir.name, meta["sha"][:12]] + row)
    log("report: " + str(run_dir / "report.md"))


def main(argv=None):
    cfg = parse_args(argv)
    cfg.work.mkdir(parents=True, exist_ok=True)
    if cfg.report_only:
        run_dir = Path(cfg.report_only)
        write_report(cfg, run_dir, json.loads((run_dir / "run.json").read_text(encoding="utf-8")),
                     Log(run_dir / "nightly.log"))
        return 0
    lock, note = take_lock(cfg.work)
    if not lock:
        print("another nightly run holds " + str(cfg.work / "nightly.lock"))
        return 2
    try:
        if runner.in_quiet(dt.datetime.now().time(), cfg.quiet_start, cfg.quiet_end, cfg.quiet_margin):
            print((note + "; " if note else "") + "quiet hours: not started")
            return 3
        run_dir, resumed = open_run(cfg.work)
        log = Log(run_dir / "nightly.log")
        if note:
            log(note)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        if not resumed or "sha" not in meta:
            _, meta["sha"] = engine.fetch_source(cfg, run_dir, log)
            (run_dir / "run.json").write_text(json.dumps(meta), encoding="utf-8")
        log(("resumed " if resumed else "new run ") + f"{run_dir.name} at {meta['sha'][:12]}")
        try:
            run_all(cfg, run_dir, meta, log)
        except runner.QuietHours:
            return 3
        write_report(cfg, run_dir, meta, log)
        (run_dir / "DONE").write_text(dt.datetime.now().isoformat(), encoding="utf-8")
        return 0
    finally:
        lock.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
