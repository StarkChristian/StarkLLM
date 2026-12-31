// 2.8.3: "Your answer is ready" (utils/answerReady.js; the notice itself: desktop/answer-notice.js)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { ASK_MS, LONG_MS, allowNotices, answerNotice, noticeAsked, noticeFor, noticeOn, noticeQuestion, setNoticeOn, tellReady } from '../src/utils/answerReady.js';
import { createAnswers } from '../src/utils/chatTurn.js';
import { appSource } from './appSource.mjs';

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
  const read = (p) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
  const app = appSource();
  assert.match(app, /onEnd: \(answer\) => tellReady\(answer\)/);
  assert.equal(app.match(/answer\.failed = true;/g).length, 3);   // a question, one about an image, one the engine refused (401)
  assert.match(app, /useAnswerNotice\(\{ workspaces, activeChatId, show: setActiveView, go: handleNavigateFromSearch \}\);/);
  // the workspace opens the chat that was asked for, not its newest one
  assert.match(app, /placeRef\.current = \{ workspaceId: ws\.id, chatId: item\.id \};\n\s*handleSelectWorkspace\(ws\);/);
  assert.match(read('components/SettingsAnswers.jsx'), /\{noticeBridge\(\) && \(\s*<Card>\s*<SettingRow id="answer-notice"/);
});

test('on a Mac the user is asked in the app first, once, after an answer that took long; only "Yes" lets macOS ask', () => {
  const store = () => { const kept = {}; return { getItem: (k) => kept[k] ?? null, setItem: (k, v) => { kept[k] = v; }, removeItem: (k) => { delete kept[k]; } }; };
  const calls = [];
  const bridge = { ready: () => calls.push('ready'), allow: () => calls.push('allow') };
  const end = (ms, storage) => tellReady(done(), { bridge, on: noticeOn(storage), now: 1000 + ms, mac: true, asked: noticeAsked(storage) });
  const yes = store();
  assert.equal(end(ASK_MS - 1, yes), false);
  assert.equal(noticeQuestion.get(), null);
  assert.equal(end(ASK_MS, yes), false);
  assert.deepEqual(noticeQuestion.get(), { workspaceId: 2, chatId: 7 });
  assert.deepEqual(calls, []);                       // nothing was sent: macOS has not asked
  answerNotice(true, { bridge, storage: yes, mac: true });
  assert.deepEqual(calls, ['allow']);
  assert.equal(noticeQuestion.get(), null);
  assert.equal(end(LONG_MS, yes), true);
  answerNotice(true, { bridge, storage: yes, mac: true }); // the switch in Settings later: macOS is not asked again
  assert.deepEqual(calls, ['allow', 'ready']);

  const no = store();
  end(ASK_MS, no);
  answerNotice(false, { bridge, storage: no, mac: true });
  assert.equal(end(ASK_MS * 2, no), false);
  assert.equal(noticeQuestion.get(), null);
  assert.deepEqual(calls, ['allow', 'ready']);
  answerNotice(true, { bridge, storage: no, mac: true });  // changed their mind in Settings: macOS asks now
  assert.equal(noticeOn(no), true);
  assert.deepEqual(calls, ['allow', 'ready', 'allow']);
  // Windows: as before, without a question
  const win = store();
  assert.equal(tellReady(done(), { bridge, on: true, now: LATER, mac: false, asked: noticeAsked(win) }), true);
  answerNotice(true, { bridge, storage: win, mac: false });
  assert.equal(calls.filter((c) => c === 'allow').length, 2);
});

test('the weekly backup, switched on, lets a Mac ask at once and only once; a "No" to answers stays a no', () => {
  const store = () => { const kept = {}; return { getItem: (k) => kept[k] ?? null, setItem: (k, v) => { kept[k] = v; }, removeItem: (k) => { delete kept[k]; } }; };
  let asked = 0;
  const bridge = { ready: () => {}, allow: () => { asked += 1; } };
  const storage = store();
  allowNotices({ bridge, storage, mac: false });
  assert.equal(asked, 0);
  answerNotice(false, { bridge, storage, mac: true });
  allowNotices({ bridge, storage, mac: true });
  allowNotices({ bridge, storage, mac: true });
  assert.equal(asked, 1);
  assert.equal(noticeOn(storage), false);
  // macOS has asked: an answer is told without the question of the app
  const fresh = store();
  allowNotices({ bridge, storage: fresh, mac: true });
  assert.equal(tellReady(done(), { bridge, on: noticeOn(fresh), now: 1000 + ASK_MS, mac: true, asked: noticeAsked(fresh) }), true);
  const page = readFileSync(new URL('../src/components/AutomaticBackupSettings.jsx', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
  assert.match(page, /fail\(await api\.configure\([^;]*;\n\s*allowNotices\(\);/);   // only after it was saved
});
