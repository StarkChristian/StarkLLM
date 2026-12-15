// 2.7.0 rc6 test (§54), the switches of a new chat:
// 1. a new chat kept "Terminal: invoice-project" and the compare picker "Second model…"; only Web task was reset;
// 2. with the picker open and no model chosen, compare had no way off (no ×, no "Compare models" toggle).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { NEW_CHAT_MODES, resetChatModes, createNewChat, terminalChip } from '../src/utils/webTask.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (...p) => fs.readFileSync(path.join(src, ...p), 'utf8').replace(/\r\n/g, '\n');
const app = read('App.jsx');
const bar = read('components', 'InputBar.jsx');
// since chat page F (issue #575) the modes that are on are chips inside the box, the picker of the second model too
const chips = read('components', 'ModeChips.jsx');

// the modes of a chat as the app keeps them, with every switch on (as in the test: Terminal, Web task, the picker)
function chatState() {
  const state = { useWebTask: true, useTerminal: true, compareModel: 'qwen2.5:7b', comparePicking: true };
  const modes = Object.fromEntries(Object.keys(NEW_CHAT_MODES).map((k) => [k, (v) => { state[k] = v; }]));
  return { state, modes };
}

test('1: "+" runs the handler of the app and every mode switch is off afterwards, the picker too', async () => {
  const { state, modes } = chatState();
  const calls = [];
  const created = [];
  let aborted = false;
  const chat = await createNewChat({
    workspace: { id: 7 },
    fetch: async (url, opts) => { calls.push([url, opts.method]); return { ok: true, status: 200, json: async () => ({ id: 42, title: 'New Chat' }) }; },
    headers: { Authorization: 'Bearer x' },
    abort: () => { aborted = true; },
    onUnauthorized: () => assert.fail('not unauthorized'),
    onCreated: (c) => created.push({ chat: c, modes: { ...state } }),
    modes,
  });
  assert.deepEqual(calls, [['/api/v1/chat/sessions/7', 'POST']]);
  assert.equal(aborted, true);
  assert.deepEqual(chat, { id: 42, title: 'New Chat' });
  assert.deepEqual(state, { useWebTask: false, useTerminal: false, compareModel: '', comparePicking: false });
  // the modes are off before the new chat is shown
  assert.deepEqual(created[0].modes, state);
});

test('1: a failed or refused "+" changes no switch', async () => {
  for (const status of [500, 401]) {
    const { state, modes } = chatState();
    let loggedOut = false;
    const chat = await createNewChat({
      workspace: { id: 7 }, fetch: async () => ({ ok: false, status, json: async () => ({}) }), modes,
      onUnauthorized: () => { loggedOut = true; }, onCreated: () => assert.fail('no chat'),
    });
    assert.equal(chat, null);
    assert.equal(loggedOut, status === 401);
    assert.equal(state.useTerminal, true);
  }
  assert.equal(await createNewChat({ workspace: null, fetch: () => assert.fail('no request'), modes: chatState().modes }), null);
});

test('1: every mode needs its setter (a mode added later cannot be forgotten in the app)', () => {
  assert.throws(() => resetChatModes({ useWebTask() {}, useTerminal() {}, compareModel() {} }), /comparePicking/);
});

test('1: App.jsx uses that handler with a setter for every mode; the picker state lives in the app', () => {
  const start = app.indexOf('const handleNewChat = async');
  const body = app.slice(start, app.indexOf('const handleDeleteChat', start));
  assert.ok(body.includes('await createNewChat({'), 'handleNewChat runs createNewChat');
  for (const mode of Object.keys(NEW_CHAT_MODES)) {
    assert.match(body, new RegExp(`\\b${mode}: set[A-Z]\\w+`), mode);
  }
  assert.match(app, /const \[comparePicking, setComparePicking\] = useState\(false\)/);
  assert.match(app, /comparePicking=\{comparePicking\}/);
  assert.match(app, /onSetComparePicking=\{setComparePicking\}/);
  // going to another chat closes the picker too
  assert.match(app, /useEffect\(\(\) => \{ setComparePicking\(false\); \}, \[activeChatId\]\)/);
  // the message box has no picker state of its own any more (it outlived the chat)
  assert.doesNotMatch(bar, /useState\(false\);\s*\n\s*const \[installedModels/);
  assert.doesNotMatch(bar, /\[comparePicking, setComparePicking\] = useState/);
});

test('1: an off terminal is the plain "Terminal" item of the + menu; its folder shows only while it is on', () => {
  const folder = { folder: 'C:\\work\\invoice-project', name: 'invoice-project' };
  assert.equal(terminalChip({ terminalFolder: null, useTerminal: false }), 'choose');
  assert.equal(terminalChip({ terminalFolder: folder, useTerminal: false }), 'off');
  assert.equal(terminalChip({ terminalFolder: folder, useTerminal: true }), 'on');
  // the menu item is "Terminal" in every state, checked only while on; without a folder it asks for one first
  assert.match(bar, /modes\.terminal = \{ icon: <TerminalSquare size=\{18\} \/>, label: t\('Terminal'\), checked: terminalState === 'on'/);
  assert.match(bar, /if \(terminalState !== 'choose'\) \{ onToggleTerminal\(\); return; \}\s*const r = await onChooseTerminalFolder\(\);/);
  assert.ok(!bar.includes("t('Terminal: {folder}'") && !chips.includes("t('Terminal: {folder}'"));
  // the folder is in the chip only while the terminal is on
  assert.match(chips, /<span className=\{styles\.chipText\}>\{t\('Terminal'\)\} · <bdi>\{chip\.folder\}<\/bdi><\/span>/);
});

test('2: the open picker always has a way off: an entry in the list, the × and Esc', () => {
  const picker = chips.slice(chips.indexOf("if (chip.id === 'compare' && chip.picking) {"), chips.indexOf("if (chip.id === 'compare') {"));
  assert.ok(picker.length > 200, 'the picker is in the compare chip');
  assert.ok(picker.includes("<option value={COMPARE_OFF}>{t('Turn comparing off')}</option>"));
  assert.match(picker, /if \(v && v !== COMPARE_OFF\) onSetCompareModel\(v\);\s*\n\s*setComparePicking\(false\);/);
  assert.match(picker, /e\.key === 'Escape'[^}]*setComparePicking\(false\)/);
  assert.match(picker, /\{off\(t\('Turn comparing off'\), \(\) => setComparePicking\(false\)\)\}/);
  assert.match(chips, /const off = \(label, action\) => \(\s*<button type="button" className=\{styles\.chipX\} onClick=\{action\} title=\{label\} aria-label=\{label\}>/);
});

test('2: "Turn comparing off" is translated in every UI language', () => {
  for (const code of ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja']) {
    const dict = JSON.parse(read('i18n', `${code}.json`));
    assert.ok(dict['Turn comparing off'] && dict['Turn comparing off'] !== 'Turn comparing off', code);
    assert.equal(dict['Terminal: {folder}'], undefined, code);
  }
  const fa = JSON.parse(read('i18n', 'fa.json'))['Turn comparing off'];
  assert.doesNotMatch(fa, /[\u064A\u0643]/, 'Persian yeh and keheh, not the Arabic letters');
});
