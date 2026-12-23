// The list of Settings (utils/settingsPages.js): every page of 2.8.2 still opens by its old id, Esc and the back key go
// one step up, and the search knows where each setting is.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { SETTINGS_PAGES, pagesHere, placeOf, shownPanel, up, searchItems } from '../src/utils/settingsPages.js';
import { searchSettings } from '../src/utils/settingsSearch.js';
import { SETTINGS } from '../src/utils/settingsRegister.js';

const read = (f) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
const src = read('components/Settings.jsx');
const idsOf = (name) => [...src.slice(src.indexOf(`const ${name} = [`), src.indexOf('];', src.indexOf(`const ${name} = [`))).matchAll(/id: '([\w-]+)'/g)].map((m) => m[1]);
const PANELS = idsOf('SECTIONS');
// the page ids of 2.8.2
const OLD = ['account', 'instructions', 'workspace-prompt', 'model', 'chat', 'rag', 'kb', 'watch', 'connections', 'mcp', 'dev-api', 'privacy', 'phone', 'ui', 'language', 'ocr', 'letters', 'mail', 'shortcuts', 'protection', 'system', 'about'];

test('every old page id leads to its page', () => {
  const pages = pagesHere(OLD);
  const at = Object.fromEntries(OLD.map((id) => [id, placeOf(pages, id).page]));
  assert.deepEqual(at, {
    account: 'account', instructions: 'answers', 'workspace-prompt': 'answers', model: 'answers', chat: 'answers', rag: 'documents', kb: 'documents', watch: 'documents',
    connections: 'apps', mcp: 'apps', 'dev-api': 'apps', privacy: 'privacy', phone: 'phone', ui: 'look', language: 'look', ocr: 'documents', letters: 'documents', mail: 'documents',
    shortcuts: 'look', protection: 'safety', system: 'safety', about: 'about',
  });
  // and the register says the same for every single setting
  // (a panel that came later, such as My words, by its own id)
  for (const s of SETTINGS) assert.equal(at[s.old] ?? placeOf(pagesHere([...OLD, s.old]), s.old).page, s.page, s.id);
  // a page that shows its settings itself opens without a panel
  assert.deepEqual(placeOf(pages, 'model'), { page: 'answers', panel: null });
  assert.deepEqual(placeOf(pages, 'instructions'), { page: 'answers', panel: 'instructions' });
  assert.deepEqual(placeOf(pages, 'language'), { page: 'look', panel: 'language' });
});

test('Settings.jsx names the same pages and panels, and draws every panel', () => {
  assert.deepEqual(idsOf('PAGES'), SETTINGS_PAGES.map((p) => p.id));
  assert.deepEqual([...PANELS].sort(), SETTINGS_PAGES.flatMap((p) => p.panels).sort());
  for (const id of PANELS) assert.ok(src.includes(`{shown === '${id}'`), `panel ${id}`);
});

test('a page with one panel shows it; a page without panels on this machine is left out', () => {
  const pages = pagesHere(OLD.filter((id) => !['account', 'phone', 'connections', 'protection'].includes(id)));
  assert.deepEqual(pages.map((p) => p.id), ['overview', 'look', 'answers', 'documents', 'privacy', 'safety', 'apps', 'about']);
  assert.equal(shownPanel(pages, placeOf(pages, 'privacy')), 'privacy');
  assert.equal(shownPanel(pages, placeOf(pages, 'look')), '');
  assert.equal(shownPanel(pages, placeOf(pages, 'shortcuts')), 'shortcuts');
  assert.deepEqual(placeOf(pages, 'system'), { page: 'safety', panel: null });   // the only one left on its page
  for (const gone of ['account', 'phone', 'nothing', undefined]) assert.deepEqual(placeOf(pages, gone), { page: 'overview', panel: null });
});

test('up: panel, page, overview, and no further', () => {
  assert.deepEqual(up({ page: 'look', panel: 'shortcuts' }), { page: 'look', panel: null });
  assert.deepEqual(up({ page: 'look', panel: null }), { page: 'overview', panel: null });
  assert.equal(up({ page: 'overview', panel: null }), null);
});

// a link, a toast, the cloud badge, a reading hint: each id another part of the app asks for leads to a real page
test('every page that is opened from elsewhere exists', () => {
  const callers = ['App.jsx', ...readdirSync(new URL('../src/components/', import.meta.url)).filter((f) => f.endsWith('.jsx')).map((f) => `components/${f}`)].map(read).join('\n');
  const asked = [...callers.matchAll(/setSettingsSection\('([\w-]+)'\)|'starkllm_settings_section', '([\w-]+)'/g)].map((m) => m[1] || m[2]);
  assert.ok(asked.length >= 6, asked.join());
  const pages = pagesHere(PANELS);
  for (const id of asked) assert.notEqual(placeOf(pages, id).page, 'overview', `unknown settings page ${id}`);
});

const TEXTS = Object.fromEntries(SETTINGS.map((x) => [x.id, x.id === 'drive-encryption' ? ['Windows drive encryption', '', 'BitLocker'] : [`the ${x.id}`, '', '']]));
const NAMES = Object.fromEntries([...PANELS, ...SETTINGS_PAGES.map((p) => p.id)].map((id) => [id, `${id} page`]));

test('the search finds single settings, panels and pages, and knows what to open', () => {
  const items = searchItems(pagesHere(PANELS), NAMES, SETTINGS, TEXTS);
  const find = (q) => searchSettings(items, q).map((h) => [h.page, h.open, h.setting]);
  assert.deepEqual(find('bitlocker'), [['safety', 'protection', 'drive-encryption']]);
  assert.deepEqual(find('ocr page')[0], ['documents', 'ocr', undefined]);
  assert.deepEqual(items.filter((i) => i.setting).map((i) => i.setting).sort(), SETTINGS.map((x) => x.id).sort());
  for (const p of SETTINGS_PAGES) assert.ok(items.some((i) => i.page === p.id && i.open === p.id), p.id);
});

test('a setting whose panel is not there on this machine is not found', () => {
  const found = searchItems(pagesHere(['mail']), NAMES, SETTINGS, TEXTS).filter((i) => i.setting && !['look', 'answers'].includes(i.page));
  assert.deepEqual(found.map((i) => i.setting), ['letters-mail']);
});
