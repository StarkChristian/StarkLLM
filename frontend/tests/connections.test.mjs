// Settings › Connections (docs/connections.md): the helpers of the page. The rules themselves are tested in the desktop
// app (desktop/test/connections.test.js), which checks every answer again.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { initialValues, missingRequired, formatBytes, sortTools, serversOfKinds, hasConnections, groupOf, groupsPresent, worksHere, filterEntries, tileOf } from '../src/utils/connections.js';

const FIELDS = [
  { id: 'folder', kind: 'folder', required: true },
  { id: 'apiKey', kind: 'secret', required: true, default: 'never-shown' },
  { id: 'port', kind: 'number', default: 4455 },
  { id: 'allowWrite', kind: 'checkbox', default: false },
  { id: 'on', kind: 'checkbox', default: true },
];

test('a generated form starts with the defaults; a secret field always starts empty', () => {
  assert.deepEqual(initialValues(FIELDS), { folder: '', apiKey: '', port: '4455', allowWrite: false, on: true });
});

test('required fields that are empty are found; checkboxes are never missing', () => {
  assert.deepEqual(missingRequired(FIELDS, initialValues(FIELDS)), ['folder', 'apiKey']);
  assert.deepEqual(missingRequired(FIELDS, { folder: 'C:\\Docs', apiKey: '  ' }), ['apiKey']);
  assert.deepEqual(missingRequired(FIELDS, { folder: 'C:\\Docs', apiKey: 'k' }), []);
});

test('sizes, tool order and the servers of each page', () => {
  assert.equal(formatBytes(512), '512 B');
  assert.equal(formatBytes(20480), '20 KB');
  assert.equal(formatBytes(5 * 1024 * 1024), '5.0 MB');
  const tools = [{ name: 'b', tier: 'exec' }, { name: 'z', tier: 'read' }, { name: 'a', tier: 'blocked' }, { name: 'c', tier: 'write' }, { name: 'a', tier: 'read' }];
  assert.deepEqual(sortTools(tools).map((x) => `${x.tier}:${x.name}`), ['read:a', 'read:z', 'write:c', 'exec:b', 'blocked:a']);
  const servers = [{ id: '1' }, { id: '2', kind: 'catalog' }, { id: '3', kind: 'bundle' }, { id: '4', kind: 'manual' }];
  assert.deepEqual(serversOfKinds(servers, ['manual']).map((s) => s.id), ['1', '4']);
  assert.deepEqual(serversOfKinds(servers, ['catalog', 'bundle']).map((s) => s.id), ['2', '3']);
  assert.equal(hasConnections(), false); // a browser without the desktop app: no Connections page
});

test('the page and the tool card use the desktop app\'s rules, not their own', () => {
  const panel = readFileSync(new URL('../src/components/ConnectionsPanel.jsx', import.meta.url), 'utf8');
  const card = readFileSync(new URL('../src/components/ToolCallCard.jsx', import.meta.url), 'utf8');
  const settings = readFileSync(new URL('../src/components/Settings.jsx', import.meta.url), 'utf8');
  const form = readFileSync(new URL('../src/components/ConnectionsInstall.jsx', import.meta.url), 'utf8');
  assert.match(form, /bridge\.install\(entry\.id, values, \{ acknowledged: ack/);
  assert.match(panel, /mcp\.stopAll\(\)/);
  assert.match(card, /bridge\.call\(toolName, argsObj, \{ confirmed: auto !== true, checked, chatId, content, asked \}\)/);
  assert.match(card, /policy\.canAllowSession/); // only read tools get "allow for this session"
  assert.match(card, /disabled=\{Boolean\(jsonError\) \|\| blockedByCheck/);
  assert.match(settings, /s\.id === 'connections' && !hasConnections\(\)/);
});

test("removing a connection asks in the app, in the app language (2.7.0 rc2: English text with Windows buttons)", () => {
  const jsx = readFileSync(new URL("../src/components/McpServers.jsx", import.meta.url), "utf8");
  assert.doesNotMatch(jsx, /window\.confirm|\bconfirm\(/);
  assert.match(jsx, /<ConfirmDialog/);
  assert.match(jsx, /onClick=\{\(\) => setRemoving\(s\)\}/);
  const keys = [...jsx.matchAll(/\bt\(\x27([^\x27]+)\x27/g)].map((m) => m[1]);
  const asked = ["Remove the tool server “{name}”?", "Remove"].concat(keys.filter((k) => k.startsWith("StarkLLM stops it")));
  assert.equal(asked.length, 3);
  for (const code of ["de", "es", "fr", "it", "tr"]) {
    const dict = JSON.parse(readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), "utf8"));
    for (const k of asked) assert.ok(dict[k], `${code}: ${k}`);
  }
});

// ── the Connections page of the sidebar ──
const ENTRIES = [
  { id: 'files', name: 'Files (chosen folders)', publisher: 'Model Context Protocol', description: 'Reads your folders.', category: 'files', status: 'ready', here: true },
  { id: 'word', name: 'Word', publisher: 'Microsoft', description: 'Writes letters in Word.', category: 'office', status: 'ready', here: false },
  { id: 'thunderbird', name: 'Thunderbird', publisher: 'Mozilla', description: 'Écrit des courriels.', category: 'mail', status: 'ready', here: true, offHere: true },
  { id: 'blender', name: 'Blender', publisher: 'Blender', description: '3D', category: '3d', status: 'planned', here: true },
  { id: 'x', name: 'X', publisher: 'Y', description: '', category: 'unknown', status: 'ready', here: true },
];
test('the page groups the entries, in a fixed order, and only shows groups that have entries', () => {
  assert.equal(groupOf('files'), 'documents');
  assert.equal(groupOf('calendar'), 'mail');
  assert.equal(groupOf('nothing-like-this'), 'more');
  assert.deepEqual(groupsPresent(ENTRIES), ['documents', 'mail', 'office', 'creative', 'more']);
  assert.deepEqual(groupsPresent([]), []);
});
test('only what can be installed here counts as working here', () => {
  assert.deepEqual(ENTRIES.filter(worksHere).map((e) => e.id), ['files', 'x']);
});
test('the search finds names, publishers and descriptions, without accents and case; the switch hides what does not work here', () => {
  const ids = (o) => filterEntries(ENTRIES, o).map((e) => e.id);
  assert.deepEqual(ids({}), ENTRIES.map((e) => e.id));
  assert.deepEqual(ids({ query: 'MICROSOFT' }), ['word']);
  assert.deepEqual(ids({ query: 'ecrit' }), ['thunderbird']);
  assert.deepEqual(ids({ query: '  folders ' }), ['files']);
  assert.deepEqual(ids({ group: 'office' }), ['word']);
  assert.deepEqual(ids({ hereOnly: true }), ['files', 'x']);
  assert.deepEqual(ids({ query: 'word', hereOnly: true }), []);
});
test('the tags are found in the words of the page language too', () => {
  const tagged = [{ id: 'z', name: 'Zotero', publisher: 'p', description: 'library', category: 'research', status: 'ready', tags: ['pdf', 'research'] },
    { id: 'w', name: 'Word', publisher: 'p', description: 'documents', category: 'office', status: 'ready', tags: ['letters'] }];
  const german = { pdf: 'PDF', research: 'Forschung', letters: 'Briefe' };
  const ids = (query) => filterEntries(tagged, { query, tagText: (tag) => german[tag] || '' }).map((e) => e.id);
  assert.deepEqual(ids('forschung'), ['z']);
  assert.deepEqual(ids('Brief'), ['w']);
  assert.deepEqual(ids('pdf'), ['z'], 'the tag itself still counts');
  assert.deepEqual(filterEntries(tagged, { query: 'letters' }).map((e) => e.id), ['w'], 'without words of the page: the tags');
});
test('the search finds a word where a word starts; in Chinese and Japanese anywhere', () => {
  // Persian: "letter" (nama) is inside "program" (barnama) and must not find it; "letters" with ZWNJ does
  const letter = '\u0646\u0627\u0645\u0647';
  const list = [{ id: 'p', name: 'P', description: `\u0628\u0631${letter} ok`, category: 'x', status: 'ready' },
    { id: 'l', name: 'L', description: `${letter}\u200c\u0647\u0627`, category: 'x', status: 'ready' },
    { id: 'c', name: 'C', description: '\u90ae\u4ef6\u548c\u65e5\u5386', category: 'x', status: 'ready' },
    { id: 'g', name: 'G', description: 'Briefe, Outlook-Kalender', category: 'x', status: 'ready' }];
  const ids = (query) => filterEntries(list, { query }).map((e) => e.id);
  assert.deepEqual(ids(letter), ['l']);
  assert.deepEqual(ids('\u65e5\u5386'), ['c'], 'Chinese: inside the text');
  assert.deepEqual(ids('kalender'), ['g'], 'after a hyphen');
  assert.deepEqual(ids('riefe'), [], 'not inside a word');
  assert.deepEqual(ids('a.b'), [], 'a dot is a dot');
});
test('the sheet names blocked online services and uses the comma of Persian and Arabic in its lists', () => {
  const page = readFileSync(new URL('../src/components/ConnectionsDirectory.jsx', import.meta.url), 'utf8');
  assert.match(page, /e\.blockedOnline \? t\('Its tools for \{services\} cannot be turned on\.'/);
  assert.match(page, /\['fa', 'ar'\]\.includes\(language\(\)\) \? '\\u060c ' : ' · '/);
  assert.match(page, /filterEntries\(all, \{ query, group, hereOnly, tagText \}\)/);
  for (const code of ['fa', 'ar']) {
    const dict = JSON.parse(readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    assert.doesNotMatch(dict['From {publisher} · not made by StarkLLM'], /·/, code);
  }
});

test('every entry gets a tile with letters and a colour that stays the same', () => {
  const a = tileOf('files', 'Files (chosen folders)');
  assert.deepEqual(a, tileOf('files', 'Files (chosen folders)'));
  assert.ok(a.text.length >= 1 && a.text.length <= 2);
  assert.ok(a.hue >= 0 && a.hue < 360);
  assert.notEqual(tileOf('word', 'Word').hue, tileOf('excel', 'Excel').hue);
});
test('the page is in the sidebar of the desktop app only, and the Settings page leads to it', () => {
  const read = (f) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
  assert.match(read('components/Sidebar.jsx'), /NAV_ITEMS\.filter\(\(item\) => !item\.desktop \|\| hasConnections\(\)\)/);
  assert.match(read('components/Sidebar.jsx'), /id: 'connections',[^\n]*desktop: true/);
  assert.match(read('App.jsx'), /activeView === 'connections' && \(\s*<ConnectionsDirectory /);
  assert.match(read('components/Settings.jsx'), /<ConnectionsPanel onFind=\{onOpenView \? \(\) => onOpenView\('connections'\)/);
  const page = read('components/ConnectionsDirectory.jsx');
  assert.match(page, /role="dialog" aria-modal="true"/);
  assert.match(page, /ev\.key === 'Escape'/);
  assert.doesNotMatch(page, /fetch\(|https?:\/\//, 'the list comes from the desktop app, nothing is fetched');
});

test('the call log says when a call was not run, and why for an argument rule', () => {
  const panel = readFileSync(new URL('../src/components/ConnectionsPanel.jsx', import.meta.url), 'utf8');
  assert.match(panel, /startsWith\('argument rule:'\) \? t\('not run: only a file in the chosen folders'\) : t\('not run'\)/);
  assert.match(panel, /e\.outcome === 'invalid' \? notRun\(e\)/);
});

test('the install sheet names the models of a setup and the space a connection needs', () => {
  const dir = readFileSync(new URL('../src/components/ConnectionsDirectory.jsx', import.meta.url), 'utf8');
  assert.match(dir, /e\.setupSource \? \[t\('Models'\), t\('From \{host\}, only when installing\. Then it works without the internet\.', \{ host: e\.setupSource \}\)\]/);
  assert.match(dir, /e\.sizeMb \? \[t\('Space needed'\), t\('About \{disk\} on this computer, download about \{download\}'/);
});

test('a connection that may be on the internet says so: tag, sheet, form error and the list', () => {
  const read = (f) => readFileSync(new URL(`../src/components/${f}`, import.meta.url), 'utf8');
  const dir = read('ConnectionsDirectory.jsx');
  assert.match(dir, /e\.internet \? t\('Home network or internet'\)/);
  assert.match(dir, /e\.internet \? t\('Your home network, or your own server on the internet \(only with https\)\.'\)/);
  assert.match(read('ConnectionsInstall.jsx'), /'needs-https': t\('An address on the internet must start with https:\/\/\.'\)/);
  assert.match(read('ConnectionsInstall.jsx'), /entry\.internet\s+\? t\('This connection leaves this computer: it talks to a device on your home network or to your own server on the internet\./);
  assert.match(read('McpServers.jsx'), /s\.onInternet \? ` · \$\{t\('on the internet'\)\}` : s\.allowLan/);
});
