// The key store of the computer while the app starts (keychain-gate.js has the door itself). Windows answers at once.
// A Mac may put a question about its Keychain on the screen: the window is open and the engine runs by then, the start
// screen names the question, and the app opens after a short while without the saved keys. They are handed over when
// the answer comes. A Mac that keeps nothing sealed yet is not asked at the start at all.
const fs = require('fs');
const path = require('path');
const { KeyStoreError, shared } = require('./keychain-gate');

const START_MS = 8000;   // how long the start screen waits for the answer when the key of the protection is needed
const STATUS_MS = 1500;  // Settings pages that show whether the key store is there

// what only the key store opens, in the data folder of the app
const SEALED = ['protection/data-key.wrapped', 'protection/mail-secrets.json', 'protection/cloud-keys.json', 'protection/search-keys.json',
  'protection/backup-passphrase.wrapped', 'phone/phone-link.json', 'connections-secrets.json', 'browser'];

// keychain: the door. dataDir() -> the data folder. status(text): the line of the start screen. t: i18n.
// unlock() -> { ok, skipped } hands the key of the protection to the engine; deliver(): mail passwords and the keys of
// online services; reload(): the page reads its lists again (it had asked a locked engine).
function createKeychainStart({ keychain, dataDir, status = () => {}, t = (s) => s, log = () => {}, unlock, deliver, reload = () => {}, startMs = START_MS, statusMs = STATUS_MS }) {
  let late = false;     // this run opened the app before the key of the protection could be read
  let waits = false;    // after() is waiting for the key store

  const sealedThings = () => SEALED.some((name) => fs.existsSync(path.join(dataDir(), name)));

  async function after() {
    if (late) {
      late = false;
      const r = await unlock();
      if (r && r.ok && !r.skipped) reload();
    }
    await deliver();
  }

  return {
    sealedThings,
    // the key of the protection is needed now -> true when the key store is open; false: the app opens without the key
    async keyAtStart() {
      const hint = setTimeout(() => {
        if (keychain.state() === 'asking') status(t('macOS is asking for the Keychain. You can answer now or later.'));
      }, Math.min(1000, startMs / 2));
      try {
        late = (await keychain.settle(startMs)) !== 'ready';
        return !late;
      } finally {
        clearTimeout(hint);
      }
    },
    // the user unlocks in Settings: the page stays as it is
    unlockedByHand() { late = false; },
    // The app opens. What is sealed here is opened in the background, and nothing waits for the answer of a Mac.
    // start(): what reads sealed things later (backup schedule, phone link); after the answer, also after a no.
    open(start) {
      const sealed = sealedThings();
      if (sealed) keychain.ask().catch(() => {});
      if (!waits) {
        waits = true;
        keychain.whenReady(() => { waits = false; after().catch((e) => log(`key store: ${e.message}`)); });
      }
      if (sealed) keychain.whenSettled(start);
      else start();
    },
    // a status for a Settings page, with the reason when the Keychain of a Mac is closed
    async withNote(read) {
      await keychain.settle(statusMs);
      return { ...(await read()), keyStoreNote: keychain.note() };
    },
  };
}

module.exports = { createKeychainStart, SEALED, KeyStoreError, shared };
