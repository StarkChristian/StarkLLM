// The model answers one question after the other. A Talk question asked while another chat's answer is still written
// waits for it (the Mac Talk check of 30 Dec 2026: 34 and over 40 seconds). Talk says why, and offers to stop that answer.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { createAnswers } from '../src/utils/chatTurn.js';

const read = (path) => fs.readFileSync(new URL(path, import.meta.url), 'utf8');
const NOTE = 'StarkLLM is still writing an answer in another chat. Your question may have to wait until it is finished.';
const STOP = 'Stop that answer';

test('the panel shows the note and the button only while its question waits and another answer is written', () => {
  const panel = read('../src/components/TalkPanel.jsx');
  assert.match(panel, /\{otherAnswer && step === 'thinking' && \(/);
  assert.ok(panel.includes(`t('${NOTE}')`));
  assert.match(panel, /role="status"[^>]*>\{t\('StarkLLM is still writing an answer in another chat/);
  assert.match(panel, /<button type="button"[^>]*onClick=\{\(\) => onStopOtherAnswer\(\)\}>\{t\('Stop that answer'\)\}<\/button>/);
  const bar = read('../src/components/InputBar.jsx');
  assert.match(bar, /otherAnswer=\{otherAnswer && isGenerating\} onStopOtherAnswer=\{onStopOtherAnswer\}/, 'only while a question of this chat waits');
  const app = read('../src/App.jsx');
  assert.match(app, /otherAnswer=\{answers\.all\(\)\.some\(\(a\) => a !== answerHere\)\}/);
  assert.match(app, /const stopOtherAnswers = \(\) => \{ const here = answers\.here\(place\(\)\); answers\.all\(\)\.filter\(\(a\) => a !== here\)\.forEach\(\(a\) => answers\.stop\(a\)\); \};/);
});

test('"Stop that answer" stops the answers of the other chats and keeps the one of this chat', async () => {
  const stopped = [];
  const answers = createAnswers({ stop: async (a) => { stopped.push(a.chatId); return null; }, onStopped: () => {} });
  const other = answers.begin({ chatId: 1, view: 1 });
  const here = answers.begin({ chatId: 2, view: 2 });
  const place = { chatId: 2, view: 2 };
  assert.equal(answers.here(place), here);
  // what App.jsx's stopOtherAnswers does
  const mine = answers.here(place);
  await Promise.all(answers.all().filter((a) => a !== mine).map((a) => answers.stop(a)));
  assert.deepEqual(answers.all(), [here]);
  assert.ok(other.stopped);
  assert.deepEqual(stopped, [1]);
});

test('both texts are in every language', () => {
  for (const lang of ['ar', 'de', 'es', 'fa', 'fr', 'hi', 'id', 'it', 'ja', 'pt', 'ru', 'tr', 'zh']) {
    const texts = JSON.parse(read(`../src/i18n/${lang}.json`));
    for (const key of [NOTE, STOP]) assert.ok(texts[key] && texts[key] !== key, `${lang}: ${key}`);
  }
});
