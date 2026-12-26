// The engine watch: an engine without Docker that ends by itself (a crash, or ended from outside) is started again by
// the app. Before, it stayed gone: the window showed only a red dot, a question said "try again" and trying again could
// not help, and a paired phone kept showing "Connected" (Android and Mac test, 26 Dec 2026, A7).
//
// At most three starts, after a pause each (2 s, 10 s, 30 s). An engine that then ran for ten minutes counts as healthy
// again, so a crash once a day is always started again, but an engine that ends right after each start is not started
// forever: after the third try the window says so, with the Retry button (diagnostics.js), and nothing is started by
// itself any more until Retry. An engine that the app ends itself (quit, update) is no loss (native-engine.js).
// While the engine is not running, the phone link answers that it is not ready (phonelink.js, hello).
//
// An engine that hangs without ending (its process runs, but it answers nothing) is noticed by a ping: every 30 s the app
// asks the engine's /alive (answered by its event loop itself, not by the threads that read documents; backend main.py),
// with 10 s to answer. Any answer counts, also a 404 of an older engine without /alive. After two misses in a row the
// phone link already says "not ready"; after four (about two minutes) the engine is stopped and started again, with the
// same three tries as an engine that ended. No pings while the computer sleeps; after it wakes up the count starts anew
// and the first ping waits one round. Only for the app's own engine (without Docker).
// No Electron here: desktop/test/engine-watch.test.js tests it.

const PAUSES_MS = [2000, 10000, 30000];
const STEADY_MS = 10 * 60 * 1000;
const PING_MS = 30000;
const PING_TIMEOUT_MS = 10000;
const HUNG_AFTER = 4;         // misses in a row
const NOT_READY_AFTER = 2;

// restart(): starts the engine again, gives { ok }. down(): it is gone and is being started again. back(): it runs again.
// gaveUp(): three starts did not help.
// native: native-engine.js; its whenLost hook calls lost(). askAlive(timeoutMs): asks the engine's /alive, resolves on any
// answer, rejects when none comes. power(): Electron's powerMonitor (suspend, resume), asked at the first start (it
// exists only once the app is ready). every(fn, ms): the ping's timer.
function createEngineWatch({ restart, down = () => {}, back = () => {}, gaveUp = () => {}, log = () => {}, native = null,
  pausesMs = PAUSES_MS, steadyMs = STEADY_MS, now = () => Date.now(), pause = (ms) => new Promise((r) => setTimeout(r, ms)),
  askAlive = null, power = null, pingMs = PING_MS, pingTimeoutMs = PING_TIMEOUT_MS,
  every = (fn, ms) => { const h = setInterval(fn, ms); if (h.unref) h.unref(); return h; } }) {
  let state = 'idle';   // idle: no engine started by the app; running; restarting; stopped: gave up until Retry
  let tries = 0;
  let upSince = 0;
  let run = 0;          // counts starts by hand, so a restart that one of them overtook stops
  let misses = 0;       // pings in a row without an answer
  let asleep = false;
  let skip = false;     // the first round after waking up
  let pinging = false;
  let listening = false;

  function listenToPower() {
    const monitor = !listening && typeof power === 'function' ? power() : null;
    if (!monitor || typeof monitor.on !== 'function') return;
    listening = true;
    monitor.on('suspend', () => { asleep = true; });
    monitor.on('resume', () => { asleep = false; misses = 0; skip = true; });
  }

  // the app started the engine (fresh: by its own start or Retry, the tries start anew)
  function started({ fresh = false } = {}) {
    if (fresh) tries = 0;
    misses = 0;
    listenToPower();
    state = 'running';
    upSince = now();
  }

  // the app starts the engine itself now (its start, Retry): a restart under way stops
  function stop() {
    state = 'idle';
    run += 1;
  }

  async function lost(code) {
    if (state !== 'running') return;   // ended on purpose, or during a start (that start says what went wrong)
    log(`the engine ended by itself (exit code ${code}); starting it again`);
    return recover();
  }

  // one round of the ping: an answer resets the count, four misses stop the engine and start it again
  async function ping() {
    if (!askAlive || state !== 'running' || asleep || pinging) return;
    if (native && typeof native.runningEngine === 'function' && !native.runningEngine()) return;   // not the app's own engine
    if (skip) { skip = false; return; }
    pinging = true;
    const mine = run;
    let answered = true;
    try {
      await askAlive(pingTimeoutMs);
    } catch {
      answered = false;
    }
    pinging = false;
    if (mine !== run || state !== 'running' || asleep) return;
    if (answered) { misses = 0; return; }
    misses += 1;
    log(`the engine did not answer the ping (${misses} in a row)`);
    if (misses < HUNG_AFTER) return;
    log(`the engine did not answer for ${Math.round((misses * pingMs) / 1000)} s; stopping it and starting it again`);
    if (native && typeof native.stopNative === 'function') native.stopNative();   // no loss reported: it is ours to start
    await recover();
  }

  async function recover() {
    if (now() - upSince >= steadyMs) tries = 0;
    const mine = run;
    state = 'restarting';
    misses = 0;
    try { down(); } catch { /* only what the window shows */ }
    while (tries < pausesMs.length) {
      await pause(pausesMs[tries]);
      tries += 1;
      if (mine !== run) return;
      let r;
      try {
        r = await restart();
      } catch (e) {
        r = { ok: false, detail: e.message };
      }
      if (mine !== run) return;
      if (r && r.ok) {
        log(`the engine runs again (try ${tries})`);
        started();
        back(r);
        return;
      }
      log(`the engine did not start again (try ${tries}): ${(r && r.detail) || 'no answer'}`);
    }
    state = 'stopped';
    log(`the engine did not start again after ${tries} tries; waiting for Retry`);
    gaveUp(tries);
  }

  if (native && typeof native.whenLost === 'function') native.whenLost((code) => { lost(code); });
  if (askAlive) every(() => { ping(); }, pingMs);
  return { started, stop, lost, ping, state: () => state, busy: () => state === 'restarting',
    up: () => (state === 'running' && misses < NOT_READY_AFTER) || state === 'idle' };
}

module.exports = { createEngineWatch, PAUSES_MS, STEADY_MS, PING_MS, PING_TIMEOUT_MS, HUNG_AFTER, NOT_READY_AFTER };
