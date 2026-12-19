// The Mac's own part of an in-app update (updates.js does the rest, docs/mac-update-design.md). electron-updater loads the
// zip and checks its checksum; macOS's part is Squirrel.Mac, reached through Electron's autoUpdater: it unpacks the zip,
// accepts only an app that fits the signature of the running one, and replaces the app once StarkLLM has ended.
// From the moment Squirrel has accepted a version, it is installed at the next quit and cannot be taken back. So the
// database is copied before stage().
const fs = require('fs');
const path = require('path');
const { featureOn } = require('./platform-features');

const STAGE_TIMEOUT_MS = 10 * 60 * 1000; // unpacking and checking about 600 MB

// ".../StarkLLM.app/Contents/MacOS/StarkLLM" -> ".../StarkLLM.app"; '' when this is no app
function appBundle(execPath) {
  const dir = path.posix.resolve(execPath, '..', '..', '..');
  return dir.endsWith('.app') ? dir : '';
}

// Can the app be replaced where it is? A downloaded app that was not moved runs from a read-only copy
// (AppTranslocation), an app opened in the dmg from a read-only disk, and a user without admin rights may not change
// /Applications.
function canReplace(execPath, access = fs.accessSync) {
  const app = appBundle(execPath);
  if (!app || app.includes('/AppTranslocation/')) return false;
  try {
    access(app, fs.constants.W_OK);
    access(path.posix.dirname(app), fs.constants.W_OK);
    return true;
  } catch {
    return false;
  }
}

// Hands the downloaded zip to Squirrel.Mac: resolves when it has accepted the new version, rejects when it has not.
function stage(native, timeoutMs = STAGE_TIMEOUT_MS) {
  return new Promise((resolve, reject) => {
    let timer = null;
    const end = (how, value) => {
      clearTimeout(timer);
      native.removeListener('update-downloaded', ready);
      native.removeListener('update-not-available', none);
      native.removeListener('error', failed);
      how(value);
    };
    const ready = () => end(resolve);
    const none = () => end(reject, new Error('macOS was given no new version'));
    const failed = (e) => end(reject, e instanceof Error ? e : new Error(String(e)));
    native.on('update-downloaded', ready);
    native.on('update-not-available', none);
    native.on('error', failed);
    timer = setTimeout(() => end(reject, new Error(`macOS did not finish checking the new version within ${Math.round(timeoutMs / 1000)} seconds`)), timeoutMs);
    try { native.checkForUpdates(); } catch (e) { failed(e); }
  });
}

// Electron's autoUpdater on a Mac where updates are on, else null. beforeRestart: "Restart now" closes the windows before
// 'before-quit' comes; main.js then must not hide them to the menu bar, or the restart never happens.
// The 'error' listener stays for good: Squirrel can report one after stage() has ended, and an 'error' nobody listens to
// would end the app.
function macNativeUpdater(beforeRestart, { log = () => {}, platform = process.platform, on = featureOn('appUpdates', platform),
  load = () => require('electron').autoUpdater } = {}) {
  if (platform !== 'darwin' || !on) return null;
  const native = load();
  native.on('error', (e) => log(`macOS updater: ${e instanceof Error ? e.message : e}`));
  native.on('before-quit-for-update', beforeRestart);
  return native;
}

module.exports = { macNativeUpdater, appBundle, canReplace, stage, STAGE_TIMEOUT_MS };
