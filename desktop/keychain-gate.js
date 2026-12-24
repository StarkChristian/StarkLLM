// One door to the key store of the computer (Electron safeStorage) for the whole desktop app.
//
// Windows (DPAPI) answers at once and never asks the user: there the door only passes the call on, as before.
// macOS keeps the key in the login Keychain ("StarkLLM Safe Storage") and may put a question on the screen before it
// hands the key out (a new signature after an update, a restored Mac). The plain calls of safeStorage wait for the
// answer and hold the whole app while they wait: called at the start, no window opens and the engine is not started.
// So on a Mac nothing here touches safeStorage until its question was asked in the background (the calls that return a
// promise) and answered with yes. Until then, and after a no, the key store counts as not available: the features that
// need it say so (note()), nothing is written without encryption, and the rest of the app works.
//
//   state()      'ready' | 'none' (no key store on this system) | 'unknown' | 'asking' | 'refused' (the last three: Mac)
//   ask()        asks once, in the background -> promise of true/false; open as long as the question is on the screen
//   settle(ms)   ask(), but waits at most ms -> the state then
//   need(ms)     for a feature that needs the key store now: waits at most ms, throws KeyStoreError (code keychain-asking or
//                keychain-refused, message in the language of the app); after a no it asks again unless { again: false }
//   available()  true when the key store can be used now; never waits
//   keyStore()   the interface of data-key.js { name, isAvailable(), wrap(Buffer), unwrap(Buffer) }
//   sealText(text) -> Buffer, openText(Buffer) -> text; they throw KeyStoreError when the key store cannot be used now
//   sealer()     { seal, unseal } of the two, or null while the key store is closed (a Mac is then asked in the background)
//   problem()    null, or { error, message } while the Keychain of a Mac is closed: what a feature answers then
//   whenReady(fn) / whenSettled(fn)   once: after the yes / after the answer of a Mac; at once on every other system
const i18n = require('./i18n');

class KeyStoreError extends Error {
  constructor(code, message) {
    super(message);
    this.code = code;
  }
}

// what a feature says while the key store of a Mac is closed, in the language of the app
const NOTES = {
  asking: (t) => t('macOS is asking whether StarkLLM may use its key in the Keychain ("StarkLLM Safe Storage"). Please answer that question and try again. Until then StarkLLM cannot open or save passwords and keys.'),
  refused: (t) => t('StarkLLM was not allowed to use its key in the macOS Keychain ("StarkLLM Safe Storage"), so it cannot open or save passwords and keys. Nothing was saved. Try again, or close StarkLLM and open it again, and choose "Allow" when macOS asks.'),
};

function createKeychainGate({ safeStorage, platform = process.platform, log = () => {}, t = i18n.t } = {}) {
  // the question in the background needs the calls that return a promise (Electron 40 and later)
  const asks = platform === 'darwin' && Boolean(safeStorage)
    && typeof safeStorage.isAsyncEncryptionAvailable === 'function' && typeof safeStorage.encryptStringAsync === 'function';
  let state = 'unknown';
  let asking = null;
  const onReady = [];
  const onSettled = [];

  const plainAvailable = () => {
    try {
      if (!safeStorage || typeof safeStorage.isEncryptionAvailable !== 'function' || !safeStorage.isEncryptionAvailable()) return false;
      // Linux without a keyring falls back to a fixed password ("basic_text"): that is not protection.
      return !(typeof safeStorage.getSelectedStorageBackend === 'function' && safeStorage.getSelectedStorageBackend() === 'basic_text');
    } catch {
      return false;
    }
  };

  const run = (list) => {
    for (const fn of list.splice(0)) {
      try { fn(); } catch (e) { log(`key store: ${e.message}`); }
    }
  };

  function ask() {
    if (!asks) return Promise.resolve(plainAvailable());
    if (!asking) {
      state = 'asking';
      asking = (async () => {
        let ok = false;
        try {
          // the first of these puts the question of macOS on the screen when there is one; the second proves the key is here
          ok = (await safeStorage.isAsyncEncryptionAvailable()) === true && Buffer.isBuffer(await safeStorage.encryptStringAsync('StarkLLM'));
        } catch (e) {
          log(`key store: the Keychain did not give the key (${e.message})`);
        }
        state = ok ? 'ready' : 'refused';
        log(`key store: ${ok ? 'the Keychain is open' : 'the Keychain is not available; passwords and keys stay closed'}`);
        if (ok) run(onReady);
        run(onSettled);
        return ok;
      })();
    }
    return asking;
  }

  const current = () => (asks ? state : (plainAvailable() ? 'ready' : 'none'));

  async function settle(ms = 0) {
    if (!asks) return current();
    const answer = ask();
    if (state === 'asking') {
      let timer = null;
      await Promise.race([answer, new Promise((resolve) => { timer = setTimeout(resolve, Math.max(0, ms)); })]);
      clearTimeout(timer);
    }
    return state;
  }

  function note() {
    const s = current();
    return NOTES[s] ? NOTES[s](t) : null;
  }

  // again: the user asks for it (a password is saved), so after a no macOS may ask once more. Reading in the
  // background passes again: false, so that one no is not followed by a question for every saved secret.
  async function need(ms = 30000, { again = true } = {}) {
    if (!asks) return current() === 'ready';
    if (state === 'refused' && again) { asking = null; state = 'unknown'; }
    const s = (await settle(ms)) === 'asking' ? 'asking' : state;
    if (s !== 'ready') throw new KeyStoreError(`keychain-${s}`, (NOTES[s] || NOTES.refused)(t));
    return true;
  }

  // a Mac: only after the yes (the plain calls below would wait for the question otherwise)
  const available = () => (asks ? state === 'ready' && plainAvailable() : plainAvailable());

  const mustBeOpen = () => {
    if (!asks || state === 'ready') return;
    if (state === 'unknown') ask().catch(() => {}); // nobody asked yet: in the background, this call does not wait
    const s = state === 'refused' ? 'refused' : 'asking';
    throw new KeyStoreError(`keychain-${s}`, NOTES[s](t));
  };

  function sealText(text) {
    mustBeOpen();
    return safeStorage.encryptString(String(text));
  }

  function openText(buf) {
    mustBeOpen();
    return safeStorage.decryptString(buf);
  }

  const sealer = () => {
    if (available()) return { seal: sealText, unseal: openText };
    ask().catch(() => {});
    return null;
  };

  function problem() {
    if (!asks || state === 'ready') return null;
    if (state === 'unknown') ask().catch(() => {});
    const s = state === 'refused' ? 'refused' : 'asking';
    return { error: `keychain-${s}`, message: NOTES[s](t) };
  }

  return {
    asks,
    sealer,
    problem,
    state: current,
    ask,
    settle,
    need,
    note,
    available,
    sealText,
    openText,
    keyStore: () => ({
      name: 'electron-safe-storage',
      isAvailable: available,
      wrap: (buf) => sealText(buf.toString('base64')),
      unwrap: (buf) => Buffer.from(openText(buf), 'base64'),
    }),
    whenReady(fn) {
      if (!asks || state === 'ready') { fn(); return; } // a system that never asks: now, as before
      onReady.push(fn);
    },
    whenSettled(fn) {
      if (!asks || state === 'ready' || state === 'refused') { fn(); return; }
      onSettled.push(fn);
    },
  };
}

let gate = null;
// the door of this run of the app (main.js gives the log once)
function shared({ log } = {}) {
  if (!gate) gate = createKeychainGate({ safeStorage: require('electron').safeStorage, log: (line) => sharedLog(line) });
  if (log) sharedLog = log;
  return gate;
}
let sharedLog = () => {};

module.exports = { createKeychainGate, shared, KeyStoreError, NOTES };
