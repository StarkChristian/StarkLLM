// The first start on a Mac (.github/scripts/mac-first-start.mjs) checks the catalog of the Connections page. Since
// 2.10 the page gets every entry, also the Windows-only ones marked as not here; the check must accept that and still
// catch a Windows-only connection that could be installed on a Mac.
const test = require('node:test');
const assert = require('node:assert');
const path = require('path');
const { pathToFileURL } = require('url');
const core = require('../connections-core');

const SCRIPTS = path.join(__dirname, '..', '..', '.github', 'scripts');
const check = () => import(pathToFileURL(path.join(SCRIPTS, 'mac-first-start-core.mjs')).href);
const macView = () => core.catalogView(core.loadCatalog(), 'en', 'darwin', { all: true }).map((e) => ({ ...e, runtimeReady: e.here && e.status === 'ready' }));

test('the Mac catalog of the Connections page, with the entries of other systems, passes', async () => {
  const { catalogProblems, WINDOWS_ONLY } = await check();
  const entries = macView();
  for (const id of WINDOWS_ONLY) assert.ok(entries.some((e) => e.id === id), `${id} is listed, marked as not here`);
  assert.deepEqual(catalogProblems(entries), []);
});

test('a Windows-only connection that could be installed on a Mac is caught', async () => {
  const { catalogProblems } = await check();
  const entries = macView().map((e) => (e.id === 'excel' ? { ...e, here: true } : e));
  assert.deepEqual(catalogProblems(entries), ['the Windows-only connection excel is offered on the Mac']);
  const marked = macView().map((e) => (e.id === 'word' ? { ...e, marks: { ...e.marks, mac: 'yes' } } : e));
  assert.deepEqual(catalogProblems(marked), ['the Windows-only connection word is offered on the Mac']);
});

test('missing runtimes are still caught, counting only what works on the Mac', async () => {
  const { catalogProblems } = await check();
  const entries = macView().map((e) => ({ ...e, runtimeReady: e.here === false }));
  assert.deepEqual(catalogProblems(entries), ['the runtimes for connections are missing']);
  assert.deepEqual(catalogProblems([]), ['no connection can be installed on the Mac', 'the runtimes for connections are missing']);
});
