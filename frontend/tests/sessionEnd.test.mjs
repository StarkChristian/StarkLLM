// The session of the page ended while a question or a file was on its way: nothing disappears without a word.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { accountOf, createSessionEnd } from '../src/utils/sessionEnd.js';
import { createDrafts, draftKey } from '../src/utils/drafts.js';
import { questionTurn, withoutTurn } from '../src/utils/chatTurn.js';

const session = (sub, n = 1) => `x.${Buffer.from(JSON.stringify({ sub, n })).toString('base64url')}.x`;
const OLD = session('local', 1), NEW = session('local', 2), OTHER = session('second');

function page({ renewed = null, waiting = [], typed = null } = {}) {
  const p = { token: OLD, told: [], signedOut: 0, drafts: createDrafts({ release() {} }) };
  p.end = createSessionEnd({
    stored: () => p.token,
    renew: async () => renewed,
    signIn: (s) => { p.token = s; },
    signOut: () => { p.signedOut += 1; p.token = null; p.drafts.clear(); p.end.forget(); },   // App.jsx: handleLogout
    waiting: () => waiting, typed: () => typed,
    tell: (what) => p.told.push(what),
    drafts: p.drafts, boxOf: draftKey, preview: (file) => `url:${file.name}`,
  });
  p.open = (over = {}) => p.end.opened({ session: p.token, workspaceId: 1, chatId: 5, chatIds: [5, 6], ...over });
  p.box = (key) => p.drafts.get(key).text;
  p.open();
  return p;
}
const ask = (text, more = {}) => ({ text, workspaceId: 1, chatId: 5, ...more });

test('a new session: the question is in its message box again and the page says so once', async () => {
  const p = page({ renewed: NEW });
  await p.end.ended(OLD, { question: ask('When is it due?') });
  assert.deepEqual(p.told, [{ question: true }]);
  assert.equal(p.signedOut, 0);
  assert.equal(p.box('chat-5'), '');          // the chat is read again first
  p.open();
  assert.equal(p.box('chat-5'), 'When is it due?');
  p.drafts.setText('chat-5', '');
  p.open();
  assert.equal(p.box('chat-5'), '');          // once
});

test('the chat was read again before the question came back; what is typed meanwhile stays', async () => {
  const p = page({ renewed: NEW });
  await p.end.ended(OLD);                     // a request of the page was refused first
  p.open();
  p.drafts.setText('chat-5', 'typed');
  await p.end.ended(OLD, { question: ask('asked') });
  assert.equal(p.box('chat-5'), 'asked\ntyped');
});

test('no new session: the question waits for the sign-in of the same account, with its image', async () => {
  const p = page();
  await p.end.ended(OLD, { question: ask('What is this?', { file: { name: 'a.png' }, chatId: 6 }) });
  assert.equal(p.signedOut, 1);
  assert.deepEqual(p.told, [{ question: true }]);
  p.token = NEW;
  p.open();
  assert.equal(p.box('chat-6'), 'What is this?');
  assert.equal(p.drafts.get('chat-6').image.url, 'url:a.png');
});

test('a restored backup without this chat: the open one gets the question', async () => {
  const p = page({ renewed: NEW });
  await p.end.ended(OLD, { question: ask('where', { chatId: 99 }) });
  p.open();
  assert.equal(p.box('chat-5'), 'where');
  const q = page({ renewed: NEW });
  await q.end.ended(OLD, { question: ask('first') });
  q.open({ chatId: null, chatIds: [] });
  assert.equal(q.box('new-1'), 'first');
});

test('another request was refused first: the question that still waits and the typed text are kept', async () => {
  const waits = ask('waits');
  const p = page({ waiting: [waits], typed: ask('only typed') });
  await p.end.ended(OLD);
  assert.deepEqual(p.told, [{ question: true }]);
  await p.end.ended(OLD, { question: waits });   // and now its own refusal
  assert.deepEqual(p.told, [{ question: true }]);
  p.token = NEW;
  p.open();
  assert.equal(p.box('chat-5'), 'waits\nonly typed');
});

test('another account and signing out by hand get nothing of it', async () => {
  const p = page();
  await p.end.ended(OLD, { question: ask('private') });
  p.token = OTHER;
  p.open();
  assert.equal(p.box('chat-5'), '');
  p.token = NEW;
  p.open();
  assert.equal(p.box('chat-5'), '');

  const q = page();
  q.token = null; q.end.forget();                // by hand, while the question was on its way
  await q.end.ended(OLD, { question: ask('private'), upload: 'private.pdf' });
  q.token = OTHER; q.open();
  await q.end.ended(OLD, { question: ask('private'), upload: 'private.pdf' });
  assert.deepEqual([q.told, q.box('chat-5'), q.token], [[], '', OTHER]);
});

test('a file that was not uploaded is named, with a new session and without one', async () => {
  for (const renewed of [NEW, null]) {
    const p = page({ renewed });
    await p.end.ended(OLD, { upload: 'a.pdf' });
    await p.end.ended(OLD, { upload: 'b.pdf' });
    assert.deepEqual(p.told, [{ upload: 'a.pdf' }, { upload: 'b.pdf' }]);
  }
});

test('the account in a session; a text that is no session has none', () => {
  assert.equal(accountOf(session('J\u00fcrgen')), 'J\u00fcrgen');
  for (const x of ['', null, 'a.b.c']) assert.equal(accountOf(x), '');
});

test('the question leaves the chat, the rest stays', () => {
  const list = [{ role: 'user', content: 'before' }, { role: 'user', turnId: questionTurn('t') }, { role: 'assistant', turnId: 't' }];
  assert.deepEqual(withoutTurn(list, 't'), list.slice(0, 1));
});

test('the page hands over every question and upload that is refused', () => {
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
  const body = (name, to = '\n  };') => { const at = app.indexOf(name); assert.ok(at > 0, name); return app.slice(at, app.indexOf(to, at)); };
  for (const name of ['const handleImageQuestion =', 'const handleSendMessage =']) {
    assert.match(body(name), /answer\.asked = \{ text/, name);
    assert.match(body(name), /status === 401\) \{ await refusedQuestion\(answer\); return; \}\n\s+answer\.received = true;/, name);
  }
  assert.match(body('const refusedQuestion ='), /sessionEnded\(\{ question:/);
  assert.match(body('const handleFileUpload ='), /status === 401\) \{[^}]*\}\);\n\s+await sessionEnded\(\{ upload: file\.name \}\)/);
  assert.match(body('const handleTruncateChat ='), /sessionEnded\(\{ question: newText/);
  assert.match(body('const handleEditMessage ='), /handleTruncateChat\(edited, newText\)/);
  assert.match(body('const fetchAndLoadInitialChat ='), /await loadChat\(chatId\);[\s\S]*sessionEndRef\.current\.opened\(\{ session: token/);
  assert.match(body('const handleLogout ='), /sessionEndRef\.current\.forget\(\)/);
});
