// Starting Ollama on Windows when it does not answer (engine.js ensureOllama: the start, "Retry", the first check after
// "Install Ollama for me"). Second test PC, 20 Dec 2026 (8 GB, fresh install): right after the one-click install the Ollama
// app sometimes did not bring its server up on 11434; the page said "Ollama is not running", and only "ollama serve" typed
// by hand helped. Now the app is started first (as before); when nothing answers after its wait, the server itself is
// started once ("ollama.exe serve" next to the app), and waited for. One attempt each per start or click; nothing is
// started while an Ollama answers. No Electron here.
const fs = require('fs');
const path = require('path');

const APP_WAIT_MS = 45000;
const SERVE_WAIT_MS = 20000;

// { up: true|false, how: 'running' | 'app' | 'serve' | 'not-installed' | 'no-answer' }
async function startOllamaWin({ appFile, isUp, launch, waitFor, status = () => {}, log = () => {}, exists = fs.existsSync,
  appWaitMs = APP_WAIT_MS, serveWaitMs = SERVE_WAIT_MS } = {}) {
  if (await isUp()) return { up: true, how: 'running' };
  const serveFile = path.join(path.dirname(appFile), 'ollama.exe');
  if (!exists(appFile) && !exists(serveFile)) return { up: false, how: 'not-installed' };
  status('Starting Ollama...');
  if (exists(appFile) && launch(appFile, [])) {
    log('Ollama: the app was started');
    if (await waitFor(isUp, appWaitMs)) return { up: true, how: 'app' };
    log(`Ollama: no answer ${Math.round(appWaitMs / 1000)} s after the start of the app`);
  }
  if (await isUp()) return { up: true, how: 'app' };   // never a second server next to one that answers
  if (exists(serveFile) && launch(serveFile, ['serve'])) {
    log('Ollama: its server was started ("ollama serve")');
    if (await waitFor(isUp, serveWaitMs)) return { up: true, how: 'serve' };
  }
  log('Ollama: still no answer after the start');
  return { up: false, how: 'no-answer' };
}

module.exports = { startOllamaWin, APP_WAIT_MS, SERVE_WAIT_MS };
