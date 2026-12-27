// Starting the engine without Docker: at most two starts. The first start after an update can find the engine files
// still being copied by the update's installer (2.7.2 -> 2.8.0 test: "No module named 'sqlalchemy'", Retry worked).
// An engine that ends at once because a Python module is missing is started once more, after the package is complete
// (a safety net for files that arrived late), before the user sees an error. A file that Windows or macOS blocked is
// not started again: that would fail the same way.
const RETRY_PAUSE_MS = 3000;
const SLOW_MS = 30000;
const pause = (ms) => new Promise((r) => setTimeout(r, ms));

// start(): one engine process; answers(run): true when this very engine answers (it counts run.otherKey);
// readLog(): the last lines of this run's log. Returns { exited, otherKey, timedOut } of the last start; exited is the
// exit code, or the signal's name (a string) for an engine that was killed or crashed by a signal (no exit code then).
async function startWithRetry({ native, dir, start, answers, waitFor, answerMs, readLog, status, slowText, log,
  retryPauseMs = RETRY_PAUSE_MS, slowMs = SLOW_MS }) {
  const run = { exited: null, otherKey: 0, timedOut: false };
  let current = null;
  for (let attempt = 1; ; attempt++) {
    Object.assign(run, { exited: null, otherKey: 0, timedOut: false });
    const child = start();
    current = child;
    child.on('exit', (code, signal) => { if (current === child) run.exited = code === null ? (signal || 'signal') : code; });
    const slow = setTimeout(() => status(slowText), slowMs);
    if (!(await waitFor(async () => run.exited !== null || (await answers(run)) || run.otherKey > 1, answerMs))) {
      run.timedOut = run.exited === null;
      native.stopNative();
    }
    clearTimeout(slow);
    if (attempt > 1 || run.exited === null || run.otherKey > 1) return run;
    const lines = readLog();
    const lost = native.blockedFile(lines) ? null : native.missingModule(lines);
    if (!lost) return run;
    log(`the engine ended at once: Python module ${lost} not found; starting it once more when the engine files are complete`);
    status(slowText);
    await native.waitForPackage(dir, { log });
    await pause(retryPauseMs);
  }
}

module.exports = { startWithRetry, RETRY_PAUSE_MS };
