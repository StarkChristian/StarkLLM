// "Check before sending" (docs/design/live-voice.md section 3.1): the written-down text is shown a moment with
// "Cancel" before it is sent; "Always confirm before sending" waits for "Send". Esc cancels; the text is said once.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { CHECK_MS, STEPS, checkText, nextTurn, saveTalkSettings, talkSettings } from '../src/utils/voiceTurn.js';
import { isolate } from '../src/utils/bidi.js';

const read = (path) => fs.readFileSync(new URL(path, import.meta.url), 'utf8');
const HOOK = read('../src/hooks/useTalkMode.js');
// the strip and its options (TalkOptions.jsx: the "Talk settings" popover and Settings)
const PANEL = read('../src/components/TalkPanel.jsx') + read('../src/components/TalkOptions.jsx');
const run = (events, tap = false) => {
  let step = 'idle';
  const actions = [];
  for (const event of events) {
    const [next, action] = nextTurn(step, event, tap);
    step = next;
    if (action) actions.push(action);
  }
  return { step, actions };
};

test('the written-down text waits in its own step; sent, cancelled, or replaced by speaking again', () => {
  assert.ok(STEPS.includes('checking'));
  assert.deepEqual(run(['press', 'ready', 'release', 'heard']), { step: 'checking', actions: ['open', 'stop', 'check'] });
  assert.deepEqual(run(['press', 'ready', 'release', 'heard', 'send']), { step: 'thinking', actions: ['open', 'stop', 'check', 'send'] });
  assert.deepEqual(run(['press', 'ready', 'release', 'heard', 'cancel']), { step: 'idle', actions: ['open', 'stop', 'check', 'discard'] }, 'Esc or Cancel');
  assert.deepEqual(run(['press', 'ready', 'release', 'heard', 'press']), { step: 'starting', actions: ['open', 'stop', 'check', 'open'] }, 'speaking again instead');
  assert.deepEqual(run(['press', 'ready', 'release', 'heard', 'empty']), { step: 'idle', actions: ['open', 'stop', 'check'] }, 'an answer is written meanwhile');
  assert.deepEqual(run(['press', 'ready', 'release', 'heard', 'left']), { step: 'checking', actions: ['open', 'stop', 'check'] }, 'leaving the window changes nothing');
  assert.deepEqual(run(['press', 'ready', 'release', 'heard'], true), { step: 'listening', actions: ['open'] }, 'tap mode: letting go is not the end');
});

test('a short moment by default, nothing more for everyone; the setting waits for "Send"', () => {
  assert.ok(CHECK_MS >= 1000 && CHECK_MS <= 2000, 'long enough to press Esc, short enough not to slow every turn');
  assert.match(HOOK, /if \(go\('heard'\) !== 'check'\) return;\s*checked\.current = \{ text, timer: shown\.current\.settings\.confirm \? null : setTimeout\(sendChecked, CHECK_MS\) \};/);
  const send = HOOK.slice(HOOK.indexOf('const sendChecked'), HOOK.indexOf('const stopMonitor'));
  assert.match(send, /if \(!pending \|\| stepRef\.current !== 'checking'\) return;/, 'sent once, and only from the check');
  assert.match(send, /if \(shown\.current\.isGenerating\) \{[^}]*go\('empty'\);/, 'not while an answer is written');
  assert.match(send, /if \(go\('send'\) !== 'send'\) return;[\s\S]*onSendMessage\(pending\.text\);\s*speakAnswer\(base, pending\.text\);/);
  const store = new Map();
  const fake = { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, v) };
  assert.equal(talkSettings(fake).confirm, undefined, 'off unless chosen');
  saveTalkSettings({ tap: false, voice: true, confirm: true }, fake);
  assert.equal(talkSettings(fake).confirm, true);
  saveTalkSettings({ tap: false, voice: true, confirm: false }, fake);
  assert.equal(talkSettings(fake).confirm, undefined);
});

test('any way out but sending drops the text: Esc, Cancel, closing, another chat, speaking again', () => {
  assert.match(HOOK, /if \(was === 'checking' && next !== 'checking' && action !== 'send'\) dropChecked\(event === 'cancel'\);/);
  const drop = HOOK.slice(HOOK.indexOf('const dropChecked'), HOOK.indexOf('const sendChecked'));
  assert.match(drop, /clearTimeout\(checked\.current\.timer\);\s*checked\.current = null;/);
  assert.match(drop, /if \(cancelled\) \{ setHeard\(''\); setNote\(t\('Not sent\.'\)\); \}/);
  assert.match(HOOK, /dropChecked\(false\);[^\n]*\n\s*discard\(\); silence\(\); stepRef\.current = 'idle'; setStep\('idle'\);/, 'another chat: never sent there');
  assert.match(HOOK, /sendNow: sendChecked/);
});

test('keyboard and screen reader: the text is said once in the live line, Esc cancels, the focus is on "Send"', () => {
  const t = (key, values = {}) => key.replace(/\{(\w+)\}/g, (_, k) => values[k]);
  assert.equal(checkText('What is due?', false, t), `Sending in a moment: ${isolate('What is due?')}`);
  assert.equal(checkText('What is due?', true, t), `Is this right? ${isolate('What is due?')}`);
  assert.match(PANEL, /<p aria-live=\{micListens \? 'off' : 'polite'\} className=\{styles\.step\} dir="auto">\{checking \? checkText\(heard, settings\.confirm, t\)/);
  assert.match(PANEL, /\{heard && !checking && <p className=\{styles\.heard\}/, 'not a second time below');
  assert.match(PANEL, /if \(step === 'idle'\) onClose\(\); else cancel\(\);/, 'Esc cancels the check (not idle)');
  assert.match(PANEL, /\{settings\.confirm && <button ref=\{sendButton\} type="button" className=\{styles\.checkSend\} onClick=\{\(\) => sendNow\(\)\}>\{t\('Send'\)\}<\/button>\}/);
  assert.match(PANEL, /<button type="button" className=\{styles\.checkCancel\} onClick=\{\(\) => cancel\(\)\}>\{t\('Cancel'\)\}<\/button>/);
  assert.match(PANEL, /if \(checking && settings\.confirm\) sendButton\.current\?\.focus\(\);\s*else if \(!checking && document\.activeElement === document\.body\) button\.current\?\.focus\(\);/);
  assert.match(PANEL, /checked=\{Boolean\(settings\.confirm\)\} onChange=\{\(e\) => change\(\{ confirm: e\.target\.checked \}\)\} \/> \{t\('Always confirm before sending'\)\}/);
});

test('the new texts are in every language', () => {
  for (const code of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'pt', 'tr', 'zh']) {
    const words = JSON.parse(read(`../src/i18n/${code}.json`));
    for (const k of ['Sending in a moment: {text}', 'Is this right? {text}', 'Always confirm before sending', 'Not sent.']) {
      assert.ok(words[k] && words[k] !== k, `${code}: ${k}`);
      if (k.includes('{text}')) assert.ok(words[k].includes('{text}'), `${code}: ${k} keeps {text}`);
    }
  }
});

test('nothing is sent after the page part that holds Talk is gone', () => {
  assert.match(HOOK, /useEffect\(\(\) => \(\) => \{ dropChecked\(false\); discard\(\); silence\(\); \}, \[\]\);/);
});
