// Quitting never waits long. Some steps before the end wait for an answer (the engine forgets the keys, the port on the
// home router is removed, ...), and on a Mac a call to the Keychain may wait for a question that nobody answers. After
// LIMIT_MS the app ends anyway. Secrets are written whole by code that runs to its end (a temporary file, then a
// rename), and only after the Keychain said yes, so ending here leaves no half-written or half-encrypted file.
const LIMIT_MS = 2000;

// main.js, before the other 'before-quit' handlers. beforeExit: what must happen even then (the engine child ends).
function guardQuit(app, { limitMs = LIMIT_MS, beforeExit = () => {}, log = () => {}, proc = process, timer = setTimeout } = {}) {
  let armed = null;
  const arm = () => {
    if (armed) return;
    armed = timer(() => {
      log(`quit: still busy after ${limitMs} ms, the app ends now`);
      try {
        beforeExit();
      } catch (e) {
        log(`quit: ${e.message}`);
      }
      app.exit(0);
    }, limitMs);
  };
  app.on('before-quit', arm);
  // the end asked by the system or a script (kill, logout): the same way as Quit in the menu, with the same limit
  for (const signal of ['SIGTERM', 'SIGINT']) {
    proc.on(signal, () => {
      arm();
      app.quit();
    });
  }
  return { arm, armed: () => Boolean(armed) };
}

module.exports = { guardQuit, LIMIT_MS };
