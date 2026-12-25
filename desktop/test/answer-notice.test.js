// 2.8.3: "Your answer is ready" (answer-notice.js)
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const i18n = require('../i18n');
const { APP_ID, createAnswerNotice, register } = require('../answer-notice');

function parts({ focused = false, supported = true } = {}) {
  const shown = []; const sent = []; let opened = 0;
  class Notification {
    constructor(opts) { this.opts = opts; this.on = (name, f) => { this[name] = f; }; }
    show() { shown.push(this); }
    close() { this.closed = true; }
    static isSupported() { return supported; }
  }
  const win = { isDestroyed: () => false, isFocused: () => focused, webContents: { send: (...a) => sent.push(a) } };
  return { shown, sent, opened: () => opened, Notification, getWindow: () => win, openWindow: () => { opened += 1; } };
}

test('a notice only while the window is not in front; a click brings it back and opens that chat', () => {
  assert.equal(createAnswerNotice(parts({ focused: true })).ready({ workspaceId: 1, chatId: 2 }), false);
  assert.equal(createAnswerNotice(parts({ supported: false })).ready({ workspaceId: 1, chatId: 2 }), false);
  const p = parts();
  assert.equal(createAnswerNotice(p).ready({ workspaceId: 1, chatId: 2 }), true);
  p.shown[0].click();
  assert.equal(p.opened(), 1);
  assert.deepEqual(p.sent, [['answer:open', { workspaceId: 1, chatId: 2 }]]);
});

test('the notice never carries a text of the page', () => {
  const p = parts();
  createAnswerNotice(p).ready({ workspaceId: 1, chatId: 2, title: 'Mahnung', body: 'IBAN', text: 'secret' });
  assert.deepEqual(p.shown[0].opts, { title: 'Your answer is ready', body: 'Click here to open the chat.' });
  for (const bad of [null, {}, { workspaceId: 1 }, { workspaceId: 1, chatId: 'x' }, { workspaceId: 1, chatId: 0 }]) assert.equal(createAnswerNotice(p).ready(bad), false);
});

test('a second answer of the same chat takes the place of the first notice', () => {
  const p = parts();
  const notice = createAnswerNotice(p);
  notice.ready({ workspaceId: 1, chatId: 2 });
  notice.ready({ workspaceId: 1, chatId: 3 });
  notice.ready({ workspaceId: 1, chatId: 2 });
  assert.deepEqual(p.shown.map((n) => Boolean(n.closed)), [true, false, false]);
});

test('only the own page may ask for it; Windows knows the app by the name of its Start menu entry', () => {
  const p = parts(); let heard; const ids = [];
  let allow; let brief; const ipcMain = { on: (name, f) => { if (name === 'answer:allow') allow = f; else if (name === 'brief:ready') brief = f; else { assert.equal(name, 'answer:ready'); heard = f; } } };
  register(ipcMain, { ...p, app: { setAppUserModelId: (id) => ids.push(id) }, platform: 'win32', fromApp: (e) => e.own });
  heard({ own: false }, { workspaceId: 1, chatId: 2 });
  assert.equal(p.shown.length, 0);
  heard({ own: true }, { workspaceId: 1, chatId: 2 });
  assert.equal(p.shown.length, 1);
  allow({ own: false });
  assert.equal(p.shown.length, 1);
  allow({ own: true });
  assert.equal(p.shown.length, 2);
  assert.equal(p.shown[1].opts.title, 'StarkLLM tells you here');
  brief({ own: false });
  assert.equal(p.shown.length, 2);
  brief({ own: true });
  assert.equal(p.shown.length, 3);
  register(ipcMain, { ...p, app: { setAppUserModelId: (id) => ids.push(id) }, platform: 'darwin', fromApp: () => true });
  assert.deepEqual(ids, [APP_ID]);
  assert.equal(APP_ID, require('../package.json').build.appId);
});

test('the notice is in the language of the interface, and the preload hands over two numbers only', () => {
  i18n.setLanguage('de');
  try {
    const p = parts();
    createAnswerNotice(p).ready({ workspaceId: 1, chatId: 2 });
    assert.equal(p.shown[0].opts.title, 'Ihre Antwort ist fertig');
  } finally {
    i18n.setLanguage('en');
  }
  const preload = fs.readFileSync(path.join(__dirname, '..', 'preload.js'), 'utf8');
  assert.match(preload, /send\('answer:ready', \{ workspaceId: Number\([^}]*\) \|\| 0, chatId: Number\([^}]*\) \|\| 0 \}\)/);
});

test('the morning brief notice: one fixed text, no content, only while the window is not in front', () => {
  assert.equal(createAnswerNotice(parts({ focused: true })).brief(), false);
  assert.equal(createAnswerNotice(parts({ supported: false })).brief(), false);
  const p = parts();
  const n = createAnswerNotice(p);
  assert.equal(n.brief('Rundfunkbeitrag, 3 overdue'), true);           // whatever is passed, the text is fixed
  assert.deepEqual(p.shown[0].opts, { title: i18n.t('Your morning brief is ready.') });
  n.brief();
  assert.equal(p.shown[0].closed, true);                                // one notice at a time
  p.shown[1].click();
  assert.equal(p.opened(), 1);
  assert.deepEqual(p.sent, []);
  const handlers = {};
  register({ on: (name, f) => { handlers[name] = f; } }, { app: { setAppUserModelId() {} }, fromApp: () => true, platform: 'linux', ...parts() });
  assert.equal(typeof handlers['brief:ready'], 'function');
  const preload = fs.readFileSync(path.join(__dirname, '..', 'preload.js'), 'utf8');
  assert.match(preload, /briefReady: \(\) => ipcRenderer\.send\('brief:ready'\)/);
});
