import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { shownSection } from '../src/utils/settingsNav.js';

const IDS = ['account', 'instructions', 'model', 'privacy', 'ui', 'about'];

test('the page asked for is shown, so its tab is the one marked', () => {
  for (const id of IDS) assert.equal(shownSection(IDS, id), id);
});

test('a page that is not in the list shows the first page, and that tab is marked', () => {
  assert.equal(shownSection(IDS.filter((id) => id !== 'account'), 'account'), 'instructions');
  assert.equal(shownSection(IDS, undefined), 'account');
  assert.equal(shownSection(IDS, 'phone'), 'account');
});

// Settings.jsx renders the tab list and the panels from the same value: no panel or tab reads the raw state
test('the tab list and every panel of Settings.jsx follow the shown page', () => {
  const src = readFileSync(new URL('../src/components/Settings.jsx', import.meta.url), 'utf8');
  assert.equal(/activeSection\s*===/.test(src), false, 'a panel or tab still compares the raw state');
  // the short list of the group (SettingsNav.jsx) gets the shown page from Settings.jsx and marks it
  assert.match(src, /<GroupNav group=\{shownGroup\} shown=\{shown\}/);
  const nav = readFileSync(new URL('../src/components/SettingsNav.jsx', import.meta.url), 'utf8');
  assert.match(nav, /shown === id \? styles\.rowActive/);
  assert.match(nav, /aria-current=\{shown === id \? 'page' : undefined\}/);
  const panels = [...src.matchAll(/\{shown === '([\w-]+)'/g)].map((m) => m[1]);
  for (const id of ['account', 'privacy', 'ui', 'about', 'phone']) assert.ok(panels.includes(id), `panel ${id}`);
});

// every page another part of the app opens directly (a link, a toast, the privacy chip, the cloud badge, a reading hint)
// is a page of the list, and such a page opens inside its group, not on the overview
test('pages opened from elsewhere exist and skip the overview', () => {
  const src = readFileSync(new URL('../src/components/Settings.jsx', import.meta.url), 'utf8');
  const ids = [...src.slice(src.indexOf('const SECTIONS'), src.indexOf('];', src.indexOf('const SECTIONS'))).matchAll(/id: '([\w-]+)'/g)].map((m) => m[1]);
  const callers = ['App.jsx', 'components/Inbox.jsx', 'components/PictureNote.jsx']
    .map((f) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8')).join(String.fromCharCode(10));
  const asked = [...callers.matchAll(/setSettingsSection\('([\w-]+)'\)|'starkllm_settings_section', '([\w-]+)'/g)].map((m) => m[1] || m[2]);
  assert.ok(asked.length >= 6, asked.join());
  for (const id of asked) assert.ok(ids.includes(id), `unknown settings page ${id}`);
  assert.match(src, /useState\(\(\) => !openedFromElsewhere\.current\)/);
  assert.match(src, /if \(section\) setOverview\(false\)/);
});
