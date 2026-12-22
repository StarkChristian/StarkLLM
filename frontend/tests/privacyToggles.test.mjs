// The web search and web task toggles are off in Offline and Confidential, with the reason; on in Connected.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { webToggle } from '../src/utils/privacyToggles.js';

const t = (s) => s;

test('connected: both toggles are usable and have no reason', () => {
  for (const kind of ['search', 'task']) assert.deepEqual(webToggle('connected', kind, t), { disabled: false, reason: '' });
});

test('offline and confidential: both toggles are disabled, each with its own reason', () => {
  const seen = new Set();
  for (const level of ['offline', 'confidential']) for (const kind of ['search', 'task']) {
    const r = webToggle(level, kind, t);
    assert.equal(r.disabled, true);
    assert.ok(r.reason.length > 10);
    seen.add(r.reason);
  }
  assert.equal(seen.size, 4);
  assert.match(webToggle('confidential', 'search', t).reason, /Confidential/);
});

test('the web switch and the web task of the + menu use the helper (disabled, title, aria-description)', () => {
  const src = fs.readFileSync(new URL('../src/components/InputBar.jsx', import.meta.url), 'utf8');
  // web search: a switch in the box, disabled with the reason in its tooltip and aria-description
  assert.ok(src.includes("const webOff = webToggle(privacyLevel, 'search', t);"));
  assert.match(src, /disabled=\{offline\}\s*aria-description=\{webOff\.reason \|\| undefined\}\s*title=\{offline \? webOff\.reason :/);
  // web task: a mode of the + menu that says why it is off instead of what it does (AddMenu.jsx)
  assert.ok(src.includes("disabled: offline ? webToggle(privacyLevel, 'task', t).reason : ''"));
});

test('the four reasons are translated in all nine languages', () => {
  const keys = [];
  for (const level of ['offline', 'confidential']) for (const kind of ['search', 'task']) keys.push(webToggle(level, kind, (s) => s).reason);
  for (const lang of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'tr', 'zh']) {
    const cat = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${lang}.json`, import.meta.url), 'utf8'));
    for (const k of keys) assert.ok(cat[k] && cat[k] !== k, `${lang}: ${k}`);
  }
});
