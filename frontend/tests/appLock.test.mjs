// Settings > Protection: the app lock with Windows Hello (desktop/hello-lock.js). The page names every answer of the
// desktop app in plain words, uses only the calls the desktop app offers, and on a Mac says Touch ID instead.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const root = new URL('../..', import.meta.url);
const read = (p) => fs.readFileSync(new URL(p, root), 'utf8');

test('every refusal of the desktop app has its own words on the page', () => {
  const words = read('frontend/src/utils/appLock.js');
  for (const code of ['not-set-up', 'canceled', 'busy', 'too-many', 'blocked', 'locked']) assert.match(words, new RegExp(`case '${code}':`), code);
  const core = read('desktop/hello-lock-core.js');
  const told = new Set([...core.slice(core.indexOf('const WINDOWS_WORDS'), core.indexOf('};', core.indexOf('const WINDOWS_WORDS'))).matchAll(/'([a-z-]+)'/g)].map((m) => m[1]));
  for (const code of told) if (!['ok', 'available', 'failed'].includes(code)) assert.match(words, new RegExp(`case '${code}':`), code);
});

test('the page uses the three calls of the desktop app, and the desktop app answers them only for the app page', () => {
  const preload = read('desktop/preload.js');
  const glue = read('desktop/hello-lock.js');
  for (const ch of ['app-lock:status', 'app-lock:set-enabled', 'app-lock:set-minutes']) {
    assert.ok(preload.includes(`ipcRenderer.invoke('${ch}'`), ch);
    assert.match(glue, new RegExp(`ipcMain\\.handle\\('${ch}', async \\(event[^)]*\\) => \\{?\\s*(?:if \\(!fromApp\\(event\\)\\)|\\(fromApp\\(event\\))`), ch);
  }
  const page = read('frontend/src/components/AppLockSettings.jsx');
  assert.match(page, /window\.starkllmDesktop\.appLock/);
  assert.match(read('frontend/src/components/Settings.jsx'), /shown === 'protection' && <><AppLockSettings \/>/);
});

test('on a Mac every Windows Hello text of the page is a Touch ID text, in every language', () => {
  const mac = JSON.parse(read('frontend/src/i18n/mac/texts.json'));
  const page = read('frontend/src/components/AppLockSettings.jsx') + read('frontend/src/utils/appLock.js') + read('frontend/src/utils/settingsTexts.js');
  const hello = [...page.matchAll(/t\('([^']*Windows Hello[^']*)'\)/g)].map((m) => m[1]);
  assert.ok(hello.length >= 4, hello.join('|'));
  for (const text of hello) {
    assert.ok(mac[text], `no Mac text for "${text}"`);
    assert.match(mac[text].en, /Touch ID/, text);
    for (const lang of ['de', 'fr', 'es', 'it', 'pt', 'tr', 'zh', 'ja', 'ar', 'fa']) assert.ok(mac[text][lang], `${lang}: ${text}`);
  }
});
