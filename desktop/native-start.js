// Starting the engine without Docker: at most two starts. The first start after an update can find the engine files
// still being copied by the update's installer (2.7.2 -> 2.8.0 test: "No module named 'sqlalchemy'", Retry worked).
// An engine that ends at once because a Python module is missing is started once more, after the package is complete
// (a safety net for files that arrived late), before the user sees an error. A file that Windows or macOS blocked is
// not started again: that would fail the same way.
//
// An engine that finds its port taken ends at once with PORT_TAKEN (backend/serve_native.py, take_port). Usually an engine
// has it that is still starting: the app crashed during its start and was opened again. That engine is waited for and
// used, like one that was running already; every few seconds a new one is tried, in case the other one ended. A program
// that accepts connections there and is not this StarkLLM's engine is told after three looks (run.foreign).
const net = require('net');

const PORT_TAKEN = 98;
const TAKEN_LOOK_MS = 5000;
const FOREIGN_AFTER = 3;
const RETRY_PAUSE_MS = 3000;
const SLOW_MS = 30000;
const STEP_LOOK_MS = 3000;
const pause = (ms) => new Promise((r) => setTimeout(r, ms));

function accepts(port) {
  return new Promise((resolve) => {
    const socket = net.connect({ host: '127.0.0.1', port });
    const done = (yes) => { socket.destroy(); resolve(yes); };
    socket.setTimeout(2000, () => done(false));
    socket.on('connect', () => done(true));
    socket.on('error', () => done(false));
  });
}

// What the engine says it is doing before it answers: a line "STARKLLM-STEP <name>" of its output
// (backend/app/db/deleted_data.py), shown on the start screen, since the one-time clean-up after an update can take
// minutes. Returns the step now shown.
function showStep(lines, status, shown) {
  const line = [].concat(lines || []).reverse().find((l) => String(l).startsWith('STARKLLM-STEP '));
  const step = line ? String(line).slice('STARKLLM-STEP '.length).trim() : null;
  if (step === shown) return shown;
  if (step === 'overwrite-deleted') {
    status('Removing traces of deleted documents and chats. This happens once after the update and can take a few minutes...');
    return step;
  }
  return shown;
}

// start(): one engine process; answers(run): true when this very engine answers (it counts run.otherKey);
// readLog(): the last lines of this run's log. Returns { exited, otherKey, timedOut } of the last start; exited is the
// exit code, or the signal's name (a string) for an engine that was killed or crashed by a signal (no exit code then).
// exited is null, too, when the engine that already had the port answers.
async function startWithRetry({ native, dir, port, start, answers, waitFor, answerMs, readLog, status, slowText, log,
  retryPauseMs = RETRY_PAUSE_MS, slowMs = SLOW_MS, takenLookMs = TAKEN_LOOK_MS, stepLookMs = STEP_LOOK_MS, listening = accepts }) {
  const run = { exited: null, otherKey: 0, timedOut: false, foreign: false };
  let current = null;
  let takenSince = 0;
  let strangers = 0;   // looks in a row at which something accepted connections and was not our engine
  for (let attempt = 1; ; attempt++) {
    Object.assign(run, { exited: null, otherKey: 0, timedOut: false });
    const child = start();
    current = child;
    child.on('exit', (code, signal) => { if (current === child) run.exited = code === null ? (signal || 'signal') : code; });
    let step = null;
    const steps = setInterval(() => { step = showStep(readLog(), status, step); }, stepLookMs);
    const slow = setTimeout(() => { if (!step) status(slowText); }, slowMs);
    if (!(await waitFor(async () => run.exited !== null || (await answers(run)) || run.otherKey > 1, answerMs))) {
      run.timedOut = run.exited === null;
      native.stopNative();
    }
    clearTimeout(slow);
    clearInterval(steps);
    if (run.exited === PORT_TAKEN) {
      if (!takenSince) {
        takenSince = Date.now();
        log('the engine ended at once: its port is in use; waiting for the engine that has it');
        status(slowText);
      }
      Object.assign(run, { exited: null, otherKey: 0 });
      if (await waitFor(async () => (await answers(run)) || run.otherKey > 1, takenLookMs)) return run;
      strangers = (await listening(port)) ? strangers + 1 : 0;
      run.foreign = strangers >= FOREIGN_AFTER;
      if (run.foreign || Date.now() - takenSince > answerMs) return Object.assign(run, { exited: PORT_TAKEN });
      attempt -= 1;   // does not count as one of the two starts
      continue;
    }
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

module.exports = { startWithRetry, accepts, showStep, RETRY_PAUSE_MS, PORT_TAKEN };
