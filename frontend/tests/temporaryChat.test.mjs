// A temporary chat (utils/temporaryChat.js, hooks/useTemporaryChat.js): the switch of the start page makes or switches
// the chat, leaving it removes it in the engine, and while it is open the chat says so and offers no "Remember this".
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { closeTemporary, switchTemporary, temporaryAvailable, toClose } from '../src/utils/temporaryChat.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (...p) => fs.readFileSync(path.join(src, ...p), 'utf8').replace(/\r\n/g, '\n');

function fakeFetch(answers) {
  const calls = [];
  const f = async (url, opts = {}) => {
    calls.push({ url, method: opts.method || 'GET', body: opts.body, keepalive: opts.keepalive });
    const a = answers[`${opts.method || 'GET'} ${url}`] || { status: 200, body: {} };
    return { ok: a.status < 300, status: a.status, json: async () => a.body };
  };
  f.calls = calls;
  return f;
}

test('leaving the temporary chat closes it; staying in it does not', () => {
  assert.equal(toClose(null, 5), null);
  assert.equal(toClose(5, 5), null);
  assert.equal(toClose(5, '5'), null);
  assert.equal(toClose(5, 6), 5);
  assert.equal(toClose(5, null), 5);
});

test('closing asks the engine to remove it, also while the window closes', async () => {
  const f = fakeFetch({});
  assert.equal(await closeTemporary({ fetch: f, headers: {}, chatId: 9, keepalive: true }), true);
  assert.deepEqual(f.calls, [{ url: '/api/v1/chat/temporary/9', method: 'DELETE', body: undefined, keepalive: true }]);
  assert.equal(await closeTemporary({ fetch: f, headers: {}, chatId: null }), false);
  assert.equal(await closeTemporary({ fetch: async () => { throw new Error('engine away'); }, headers: {}, chatId: 9 }), false);
});

test('the switch turns an empty chat into a temporary one, or makes a new one when there is no chat', async () => {
  const f = fakeFetch({ 'POST /api/v1/chat/temporary/3': { status: 200, body: { id: 77, title: 'New Chat', temporary: true } } });
  const made = await switchTemporary({ fetch: f, headers: {}, workspaceId: 3, chatId: null, on: true });
  assert.deepEqual([made.ok, made.chatId, made.temporary], [true, 77, true]);
  const switched = await switchTemporary({ fetch: f, headers: {}, workspaceId: 3, chatId: 12, on: true });
  assert.deepEqual([switched.ok, switched.chatId, switched.temporary], [true, 12, true]);
  assert.equal(f.calls[1].url, '/api/v1/chat/session/12/temporary');
  assert.equal(f.calls[1].method, 'PUT');
  assert.deepEqual(JSON.parse(f.calls[1].body), { temporary: true });
  // a chat with messages stays what it was
  const refused = await switchTemporary({ fetch: fakeFetch({ 'PUT /api/v1/chat/session/12/temporary': { status: 409, body: {} } }),
    headers: {}, workspaceId: 3, chatId: 12, on: true });
  assert.deepEqual([refused.ok, refused.temporary], [false, false]);
});

test('the switch is only offered when the engine has temporary chats', async () => {
  assert.equal(await temporaryAvailable({ fetch: fakeFetch({ 'GET /api/v1/chat/temporary': { status: 200, body: { enabled: true } } }), headers: {} }), true);
  assert.equal(await temporaryAvailable({ fetch: fakeFetch({ 'GET /api/v1/chat/temporary': { status: 200, body: { enabled: false } } }), headers: {} }), false);
  assert.equal(await temporaryAvailable({ fetch: fakeFetch({ 'GET /api/v1/chat/temporary': { status: 404, body: {} } }), headers: {} }), false);
});

test('the app shows the switch on the start page, the note in the chat, and no "Remember this" there', () => {
  const app = read('App.jsx');
  assert.match(app, /useTemporaryChat\(\{[^]*activeChatId/);
  assert.match(app, /temporary=\{temporary\}/);
  const start = read('components', 'StartPage.jsx');
  assert.match(start, /<TemporarySwitch on=\{temporary\.isTemporary\}/);
  const area = read('components', 'ChatArea.jsx');
  assert.match(area, /temporary\.isTemporary && <TemporaryBanner \/>/);
  assert.match(area, /onRemember=\{[^}]*!\(temporary && temporary\.isTemporary\)/);
  const hook = read('hooks', 'useTemporaryChat.js');
  assert.match(hook, /addEventListener\('pagehide'/);
  assert.match(hook, /drafts\.forget/);
});

test('a temporary chat offers no "Rewind to here" or "New chat from here": nothing of it is kept', () => {
  const area = read('components', 'ChatArea.jsx');
  assert.match(area, /onRewind=\{onRewind && !\(temporary && temporary\.isTemporary\) && canBranchAt\(/);
  assert.match(area, /\{onRewind && <BranchMenu /, 'without onRewind no branch menu, so no fork either');
});

test('the switch keeps the focus while busy, says when it failed, keeps its hint and has edges in high contrast', () => {
  const jsx = fs.readFileSync(new URL('../src/components/TemporaryChat.jsx', import.meta.url), 'utf8');
  assert.ok(!/\sdisabled=\{/.test(jsx), 'not switched off while busy, so the focus stays on it');
  assert.match(jsx, /aria-disabled=\{busy \? 'true' : undefined\}/);
  assert.match(jsx, /onClick=\{\(\) => \{ if \(!busy\) onToggle\(!on\); \}\}/);
  assert.match(jsx, /aria-describedby=\{hintId\}/);
  assert.match(jsx, /className=\{styles\.hint\} id=\{hintId\}/);
  // the alert line is always there, empty until a switch fails, so that its words are heard
  assert.match(jsx, /role="alert">\{failed \? t\('The temporary chat could not be turned on or off\. Please try again\.'\) : ''\}/);
  const css = fs.readFileSync(new URL('../src/components/TemporaryChat.module.css', import.meta.url), 'utf8');
  assert.match(css, /@media \(forced-colors: active\) \{[^}]*\.switch \{ border-color: ButtonText;/);
  const hook = fs.readFileSync(new URL('../src/hooks/useTemporaryChat.js', import.meta.url), 'utf8');
  assert.match(hook, /setFailed\(r\.status !== 401\)/);
  assert.match(hook, /catch \{\s*setFailed\(true\);/);
});
