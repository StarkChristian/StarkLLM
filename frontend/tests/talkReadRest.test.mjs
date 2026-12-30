// Talk mode reads the whole answer, never a shortened one: a long answer stops after its first part, the voice asks
// "Shall I read the rest?" and "Read the rest" goes on where it stopped (utils/readRest.js, hooks/useTalkMode.js).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { FIRST_WORDS, LEAST_REST, firstPart, wordsOf } from '../src/utils/readRest.js';
import { nextTurn } from '../src/utils/voiceTurn.js';

const HOOK = fs.readFileSync(new URL('../src/hooks/useTalkMode.js', import.meta.url), 'utf8');
const PANEL = fs.readFileSync(new URL('../src/components/TalkPanel.jsx', import.meta.url), 'utf8');

const part = (n) => Array.from({ length: n }, (_, i) => `w${i}`).join(' ');
/** An answer of parts with these word counts; writing: more is still coming after the last one. */
function answer(counts, writing = false) {
  const parts = counts.map(part);
  const all = async (n) => parts[n];
  const left = (n) => ({ words: counts.slice(n).reduce((a, b) => a + b, 0), writing });
  return { parts, all, left };
}
async function readAll(at) {
  const out = [];
  for (let n = 0; ; n += 1) {
    const p = await at(n);
    if (p === undefined) return out;
    out.push(p);
  }
}

test('words are counted; in Chinese and Japanese two signs make one word', () => {
  assert.equal(wordsOf('Die Steuer: 412,00 EUR bis 15.12.2026.'), 6, 'an amount or a date is one word');
  assert.equal(wordsOf('税金は四百十二ユーロです'), 6);
  assert.equal(wordsOf(''), 0);
});

test('a short answer is read to its end', async () => {
  const a = answer([40, 50, 20]);
  const { at, stop } = firstPart(a.all, 0, a.left);
  assert.deepEqual(await readAll(at), a.parts);
  assert.equal(stop.at, null);
});

test('a long answer stops after about the first words and says where the rest begins', async () => {
  const a = answer([60, 70, 80, 90]);
  const { at, stop } = firstPart(a.all, 0, a.left);
  assert.deepEqual(await readAll(at), a.parts.slice(0, 2), `${FIRST_WORDS} words, then the question`);
  assert.equal(stop.at, 2);
  const more = firstPart(a.all, stop.at, a.left);
  assert.deepEqual(await readAll(more.at), a.parts.slice(2), '"Read the rest" goes on where it stopped');
  assert.equal(more.stop.at, null);
});

test('a short rest is read at once; an answer still being written always stops at the limit', async () => {
  const short = answer([70, 60, LEAST_REST]);
  assert.deepEqual(await readAll(firstPart(short.all, 0, short.left).at), short.parts, 'no question for a few words');
  const growing = answer([70, 60, 10], true);
  const g = firstPart(growing.all, 0, growing.left);
  assert.deepEqual(await readAll(g.at), growing.parts.slice(0, 2));
  assert.equal(g.stop.at, 2, 'more is coming: it is offered');
});

test('the same part asked twice is counted once (the first look and playParts both ask for part 0)', async () => {
  const a = answer([100, 30, 60]);
  const { at, stop } = firstPart(a.all, 0, a.left);
  assert.equal(await at(0), a.parts[0]);
  assert.equal(await at(0), a.parts[0]);
  assert.equal(await at(1), a.parts[1]);
  assert.equal(await at(2), undefined);
  assert.equal(stop.at, 2);
});

test('"Read the rest" starts from the idle step and speaks without listening first', () => {
  assert.deepEqual(nextTurn('idle', 'rest'), ['thinking', null]);
  assert.deepEqual(nextTurn('thinking', 'speaks'), ['speaking', null]);
});

test('the hook asks after the first part, and a new question or another chat drops the offer', () => {
  assert.match(HOOK, /await playParts\(partAt, make, play, stopped\.signal\);\s*if \(stop\.at != null && !stopped\.signal\.aborted\) await offerRest\(\{ base, question, before: earlier \|\| before, from: stop\.at \}, stopped\.signal\);/);
  assert.match(HOOK, /const ask = t\('Shall I read the rest\?'\);/);
  // the rest is found in the chat by the same question and the chat as it was before it was sent
  assert.match(HOOK, /const speakAnswer = async \(base, question, from = 0, earlier = null\) =>/);
  assert.match(HOOK, /questionAt\(shown\.current\.messages, base, question, earlier \|\| before\)/);
  assert.match(HOOK, /go\('rest'\);\s*speakAnswer\(base, question, from, before\);/);
  const press = HOOK.slice(HOOK.indexOf('const press'), HOOK.indexOf('const release'));
  assert.match(press, /setRest\(null\);[^\n]*\n\s*act\(go\('press'\)\);/);
  assert.match(HOOK, /stepRef\.current = 'idle'; setStep\('idle'\);\s*setRest\(null\);\s*\}, \[chatId\]\)/);
  assert.match(HOOK, /setRest\(null\);\s*act\(go\('cancel'\)\);/);
  assert.match(PANEL, /\{rest && step === 'idle' && \(/);
  assert.match(PANEL, /onClick=\{\(\) => readRest\(\)\}>\{t\('Read the rest'\)\}/);
});
