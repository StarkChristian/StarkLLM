// What the window does while the engine watch starts the engine again (engine-watch-core.js). The app page stays where
// it is: it hears 'restarting' (a calm line and a grey dot instead of failing requests) and 'running' once the engine
// answers again, without a reload. The new engine process starts locked when protection at rest is on, so it gets the
// data key again first; a key with a passphrase needs the passphrase page, the one case that leaves the page.
// No Electron here: desktop/test/engine-back.test.js tests it.

// window(): the main window or null. isApp(url): the window shows the app. keys(): the data key manager (status()).
// unlock(): hands the key to the engine. relock(): the next start hands it over again. obtain(): the app page's session.
// askPassphrase(): opens the passphrase page, which shows the app again.
function createEngineBack({ window, isApp, keys, unlock, relock, obtain, askPassphrase, log = () => {} }) {
  const shown = () => { const w = window(); return w && !w.isDestroyed() && isApp(w.webContents.getURL()) ? w : null; };
  const send = (state) => { const w = shown(); if (w) w.webContents.send('engine:state', state); };

  async function back() {
    const key = keys().status();
    if (key.hasKey && key.passphrase) {
      if (shown()) await askPassphrase();
      return;
    }
    if (key.hasKey) {
      const r = await unlock();
      if (r && r.error) log(`protection: the restarted engine did not take the key (${r.error})`);
    }
    try { await obtain(); } catch (e) { log(`local session after a restart: ${e.message}`); }
    send('running');
  }

  // the engine is gone, and its key with it: also a start by hand (Retry after three tries) hands the key over again
  function down() {
    relock();
    send('restarting');
  }

  return { down, back };
}

module.exports = { createEngineBack };
