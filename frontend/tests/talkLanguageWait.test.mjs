// Talk mode picks the voice from the language of the answer. While the answer is still written, its first lines can be
// a list of labels and numbers with hardly a common word (the Mac Talk check of 30 Dec 2026: an English invoice was not
// read, "There is no voice on this computer for the language of this text."): then Talk waits for more of the answer.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { textLanguage, UNKNOWN } from '../src/utils/speech.js';
import { textForLanguage } from '../src/utils/voiceTurn.js';

const INVOICE = 'Invoice Example\nInvoice Number: INV-20261230-001\nDate: 30 December 2026\nDue Date: 13 January 2027\n'
  + 'Recipient: Herr Müller, Hauptstraße 5, 52062 Aachen\nAmount: 120,00 EUR\nPlease pay the amount by the due date, and tell me if you want a reminder.';
const english = (said) => textLanguage(said, 'en');

test('the first lines of the invoice show no language yet, the whole answer is English', () => {
  assert.equal(english(INVOICE.slice(0, 90)), UNKNOWN, 'the case seen on the Mac');
  assert.equal(english(INVOICE), 'en');
});

test('while the answer is written, Talk waits for more of it until its language is clear', async () => {
  let shown = 90;
  let slept = 0;
  const text = await textForLanguage({
    read: () => INVOICE.slice(0, shown), language: english, writing: () => shown < INVOICE.length, unknown: UNKNOWN,
    sleep: async () => { slept += 1; shown = Math.min(INVOICE.length, shown + 40); },
  });
  assert.equal(english(text), 'en');
  assert.ok(slept > 0 && slept < 10);
});

test('a clear language is taken at once; a finished answer or a stop ends the wait', async () => {
  let slept = 0;
  const sleep = async () => { slept += 1; };
  assert.equal(await textForLanguage({ read: () => 'Your deadline is on Monday.', language: english, writing: () => true, unknown: UNKNOWN, sleep }), 'Your deadline is on Monday.');
  assert.equal(slept, 0);
  const part = INVOICE.slice(0, 90);
  assert.equal(await textForLanguage({ read: () => part, language: english, writing: () => false, unknown: UNKNOWN, sleep }), part, 'finished: no voice is said then');
  const stop = new AbortController();
  stop.abort();
  assert.equal(await textForLanguage({ read: () => part, language: english, writing: () => true, unknown: UNKNOWN, signal: stop.signal, sleep }), part);
  assert.equal(slept, 0);
});

test('Talk mode uses it before choosing the voice', () => {
  const hook = fs.readFileSync(new URL('../src/hooks/useTalkMode.js', import.meta.url), 'utf8');
  assert.match(hook, /const text = await textForLanguage\(\{ read: \(\) => spokenText\(latest\(\)\.content\), language: \(said\) => textLanguage\(said, language\(\)\),\s*writing: \(\) => Boolean\(shown\.current\.isGenerating\), unknown: UNKNOWN, signal: stopped\.signal \}\);\s*const \{ voice, own, code \} = await voiceFor\(text\);/);
});
