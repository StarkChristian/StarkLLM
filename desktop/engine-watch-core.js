// The engine watch: an engine without Docker that ends by itself (a crash, or ended from outside) is started again by
// the app. Before, it stayed gone: the window showed only a red dot, a question said "try again" and trying again could
// not help, and a paired phone kept showing "Connected" (Android and Mac test, 26 Dec 2026, A7).
//
// At most three starts, after a pause each (2 s, 10 s, 30 s). An engine that then ran for ten minutes counts as healthy
// again, so a crash once a day is always started again, but an engine that ends right after each start is not started
// forever: after the third try the window says so, with the Retry button (diagnostics.js), and nothing is started by
// itself any more until Retry. An engine that the app ends itself (quit, update) is no loss (native-engine.js).
// While the engine is not running, the phone link answers that it is not ready (phonelink.js, hello).
// No Electron here: desktop/test/engine-watch.test.js tests it.

const PAUSES_MS = [2000, 10000, 30000];
const STEADY_MS = 10 * 60 * 1000;

// restart(): starts the engine again, gives { ok }. down(): it is gone and is being started again. back(): it runs again.
// gaveUp(): three starts did not help.
// native: native-engine.js; its whenLost hook calls lost().
function createEngineWatch({ restart, down = () => {}, back = () => {}, gaveUp = () => {}, log = () => {}, native = null,
  pausesMs = PAUSES_MS, steadyMs = STEADY_MS, now = () => Date.now(), pause = (ms) => new Promise((r) => setTimeout(r, ms)) }) {
  let state = 'idle';   // idle: no engine started by the app; running; restarting; stopped: gave up until Retry
  let tries = 0;
  let upSince = 0;
  let run = 0;          // counts starts by hand, so a restart that one of them overtook stops

  // the app started the engine (fresh: by its own start or Retry, the tries start anew)
  function started({ fresh = false } = {}) {
    if (fresh) tries = 0;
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
    if (now() - upSince >= steadyMs) tries = 0;
    const mine = run;
    state = 'restarting';
    try { down(); } catch { /* only what the window shows */ }
    log(`the engine ended by itself (exit code ${code}); starting it again`);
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
  return { started, stop, lost, state: () => state, busy: () => state === 'restarting', up: () => state === 'running' || state === 'idle' };
}

module.exports = { createEngineWatch, PAUSES_MS, STEADY_MS };
