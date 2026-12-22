// The language the user chose wins over the language of Windows, also when the page's own storage lost it: the
// desktop app keeps the choice in userData/language.json (only a choice, never a language found from Windows), and the
// preload puts it back into the page's storage before the page starts.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const vm = require('vm');
const i18n = require('../i18n');

const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-lang-'));

test('savedChoice: the saved language, else null', () => {
  const dir = tmp();
  assert.equal(i18n.savedChoice(dir), null);
  i18n.save(dir, 'en');
  assert.equal(i18n.savedChoice(dir), 'en');
  fs.writeFileSync(path.join(dir, 'language.json'), JSON.stringify({ language: 'xx' }));
  assert.equal(i18n.savedChoice(dir), null);
  fs.writeFileSync(path.join(dir, 'language.json'), 'not json');
  assert.equal(i18n.savedChoice(dir), null);
});

test('init: a saved English beats a German Windows', () => {
  const dir = tmp();
  i18n.save(dir, 'en');
  assert.equal(i18n.init(dir, 'de-DE'), 'en');
  assert.equal(i18n.init(tmp(), 'de-DE'), 'de');
  i18n.setLanguage('en');
});

// preload.js run with a stand-in for Electron and a page storage
function runPreload({ desktopSaved, pageSaved }) {
  const store = new Map(pageSaved ? [['starkllm_language', pageSaved]] : []);
  const sent = [];
  const ipcRenderer = {
    sendSync: (channel) => (channel === 'desktop:saved-language' ? desktopSaved : null),
    send: (...args) => sent.push(args),
    invoke: async () => null,
    on: () => {},
    removeListener: () => {},
  };
  let bridge = null;
  const electron = { ipcRenderer, contextBridge: { exposeInMainWorld: (_name, api) => { bridge = api; } }, webUtils: {} };
  const window = { location: { protocol: 'http:', pathname: '/' }, addEventListener: () => {}, localStorage: { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v)), removeItem: (k) => store.delete(k) } };
  const code = fs.readFileSync(path.join(__dirname, '..', 'preload.js'), 'utf8');
  vm.runInNewContext(code, { require: (m) => (m === 'electron' ? electron : require(m)), window, process: { platform: 'win32' }, console, setTimeout, clearTimeout }, { filename: 'preload.js' });
  return { store, sent, bridge };
}

test('preload: an empty page storage gets the kept choice back', () => {
  const { store } = runPreload({ desktopSaved: 'en', pageSaved: null });
  assert.equal(store.get('starkllm_language'), 'en');
});

test('preload: the page\'s own choice stays', () => {
  const { store } = runPreload({ desktopSaved: 'en', pageSaved: 'pt' });
  assert.equal(store.get('starkllm_language'), 'pt');
});

test('preload: nothing kept, nothing written (the page finds the language of Windows)', () => {
  const { store } = runPreload({ desktopSaved: null, pageSaved: null });
  assert.equal(store.has('starkllm_language'), false);
});

test('preload: setLanguage tells whether it is a choice', () => {
  const { sent, bridge } = runPreload({ desktopSaved: null, pageSaved: null });
  bridge.setLanguage('de');
  bridge.setLanguage('en', true);
  assert.deepEqual(sent.filter((a) => a[0] === 'desktop:set-language'), [['desktop:set-language', 'de', false], ['desktop:set-language', 'en', true]]);
});

test('language-ipc.js: only a choice is saved to language.json, and only the app page may tell', () => {
  const dir = tmp();
  const on = {};
  const seen = [];
  let own = true;
  i18n.setLanguage('en');
  require('../language-ipc').register({ ipcMain: { on: (name, fn) => { on[name] = fn; } }, i18n, userData: () => dir,
    fromAppPage: () => own, ownPage: () => own, changed: (what) => seen.push(what) });
  on['desktop:set-language']({}, 'pt', false);          // found from Windows: the dialogs change, nothing is kept
  assert.equal(i18n.language(), 'pt');
  assert.equal(i18n.savedChoice(dir), null);
  on['desktop:set-language']({}, 'pt', true);           // chosen: kept, and no second change of the dialogs
  assert.equal(i18n.savedChoice(dir), 'pt');
  assert.deepEqual(seen, ['language']);
  const asked = {};
  on['desktop:saved-language'](asked);
  assert.equal(asked.returnValue, 'pt');
  own = false;                                           // another page: nothing changes, nothing is told
  on['desktop:set-language']({}, 'de', true);
  on['desktop:saved-language'](asked);
  assert.equal(i18n.language(), 'pt');
  assert.equal(i18n.savedChoice(dir), 'pt');
  assert.equal(asked.returnValue, null);
  i18n.setLanguage('en');
  assert.match(fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8'), /require\('\.\/language-ipc'\)\.register\(/);
});
