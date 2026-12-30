// While the desktop app starts the engine again (desktop/engine-back.js), the page stays where it is: a calm line under the
// top bar on every page, and the status dot grey, instead of failing requests and a reload once the engine is back.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const src = path.join(here, '..', 'src');
const read = (f) => fs.readFileSync(path.join(src, f), 'utf8').replace(/\r\n/g, '\n');
const TEXT = 'Restarting the engine\u2026';

test('the line sits under the top bar, above every page, and is announced calmly', () => {
  const app = read('App.jsx');
  assert.match(app, /<PrivacyBar [^\n]*\/>\n\s*<EngineRestartLine \/>/);
  const line = read('components/EngineRestartLine.jsx');
  assert.match(line, /role="status"/);                         // polite, not an alert
  assert.match(line, /t\('Restarting the engine…'\)/);
  assert.doesNotMatch(line, /role="alert"|aria-live="assertive"/);
});

test('the hook hears only the desktop app, and only two states', () => {
  const hook = read('hooks/useEngineState.js');
  assert.match(hook, /useState\('running'\)/);
  assert.match(hook, /desk\.onEngineState\(\(s\) => setState\(s === 'restarting' \? 'restarting' : 'running'\)\)/);
  assert.match(hook, /typeof desk\.onEngineState !== 'function'\) return undefined/);   // a browser without the app
});

test('the status dot is grey while restarting, asks nothing then, and asks again at once when the engine is back', () => {
  const dot = read('components/SystemStatusWidget.jsx');
  assert.match(dot, /const color = restarting \? '#768396' :/);
  assert.match(dot, /if \(restarting\) return undefined;\n\s+check\(\);/);
  assert.match(dot, /\}, \[token, restarting\]\);/);
});

test('the text is translated in every language', () => {
  for (const lang of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'pt', 'tr', 'zh']) {
    const words = JSON.parse(read(`i18n/${lang}.json`));
    assert.ok(words[TEXT] && words[TEXT] !== TEXT, lang);
  }
});
