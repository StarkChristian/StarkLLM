// 2.8.3: "Your answer is ready" (utils/answerReady.js; the notice itself: desktop/answer-notice.js)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { LONG_MS, noticeFor, noticeOn, setNoticeOn, tellReady } from '../src/utils/answerReady.js';
import { createAnswers } from '../src/utils/chatTurn.js';

const done = (extra = {}) => ({ workspaceId: 2, chatId: 7, text: 'Die Frist ist am 3. Mai.', startedAt: 1000, stopped: false, ...extra });
const LATER = 1000 + LONG_MS;

test('only an answer that took long and ended well is told', () => {
  assert.deepEqual(noticeFor(done(), LATER), { workspaceId: 2, chatId: 7 });
  assert.equal(noticeFor(done(), LATER - 1), null);
  for (const bad of [{ stopped: true }, { failed: true }, { text: ' ' }, { chatId: null }, { workspaceId: undefined }]) assert.equal(noticeFor(done(bad), LATER), null, JSON.stringify(bad));
});

test('the desktop app gets two numbers and no word of the chat; nothing when it is switched off or there is no desktop app', () => {
  const told = [];
  const bridge = { ready: (p) => told.push(p) };
  assert.equal(tellReady(done(), { bridge, on: true, now: LATER }), true);
  assert.deepEqual(told, [{ workspaceId: 2, chatId: 7 }]);
  assert.equal(tellReady(done(), { bridge, on: false, now: LATER }), false);
  assert.equal(tellReady(done(), { bridge: null, on: true, now: LATER }), false);
  assert.equal(told.length, 1);
});

test('the switch is on until it is turned off, and works without storage', () => {
  const kept = {};
  const storage = { getItem: (k) => kept[k] ?? null, setItem: (k, v) => { kept[k] = v; }, removeItem: (k) => { delete kept[k]; } };
  assert.equal(noticeOn(storage), true);
  setNoticeOn(false, storage);
  assert.equal(noticeOn(storage), false);
  setNoticeOn(true, storage);
  assert.equal(noticeOn(storage), true);
  const broken = { getItem() { throw new Error('x'); }, setItem() { throw new Error('x'); } };
  setNoticeOn(false, broken);
  assert.equal(noticeOn(broken), true);
});

test('an answer says once that it ended by itself; a stopped one never does', async () => {
  const ended = [];
  const answers = createAnswers({ stop: async () => null, onStopped: () => {}, onEnd: (a) => ended.push(a.turnId) });
  const a = answers.begin({ turnId: 'a' });
  const b = answers.begin({ turnId: 'b' });
  assert.ok(Math.abs(Date.now() - a.startedAt) < 1000);
  answers.end(a);
  answers.end(a);
  await answers.stop(b);
  answers.end(b);
  assert.deepEqual(ended, ['a']);
});

test('the app tells it, marks failed answers, and a click opens the chat also in another workspace', () => {
  const read = (p) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
  const app = read('App.jsx');
  assert.match(app, /onEnd: \(answer\) => tellReady\(answer\)/);
  assert.equal(app.match(/answer\.failed = true;/g).length, 3);   // a question, one about an image, one the engine refused (401)
  assert.match(app, /useAnswerNotice\(\{ workspaces, activeChatId, show: setActiveView, go: handleNavigateFromSearch \}\);/);
  // the workspace opens the chat that was asked for, not its newest one
  assert.match(app, /placeRef\.current = \{ workspaceId: ws\.id, chatId: item\.id \};\n\s*handleSelectWorkspace\(ws\);/);
  assert.match(read('components/SettingsAnswers.jsx'), /\{noticeBridge\(\) && \(\s*<Card>\s*<SettingRow id="answer-notice"/);
});
