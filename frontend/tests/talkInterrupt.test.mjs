// Interrupting the answer by speaking (docs/design/live-voice.md, section 3.2): the loudness of the room with the voice
// playing is learnt first; speech over it for 300 ms interrupts, a cough does not, a quiet frame inside a word is
// forgiven; after an interruption by speaking the turn ends after a pause; no recorder runs while listening for it (only
// its last seconds stay in memory, tests/talkPreRoll.test.mjs).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { rmsOf, createDetector, createSilence, speakingInterrupts, echoCancels, QUIET_MS } from '../src/utils/voiceLevel.js';
import { nextTurn, talkSettings, saveTalkSettings } from '../src/utils/voiceTurn.js';

const HOOK = fs.readFileSync(new URL('../src/hooks/useTalkMode.js', import.meta.url), 'utf8');
// the strip and its options (TalkOptions.jsx: the "Talk settings" popover and Settings)
const PANEL = ['TalkPanel.jsx', 'TalkOptions.jsx'].map((f) => fs.readFileSync(new URL(`../src/components/${f}`, import.meta.url), 'utf8')).join('');

// levels every 20 ms: [level, how many frames]
const feed = (detector, runs) => {
  let at = 0;
  for (const [level, frames] of runs) {
    for (let i = 0; i < frames; i += 1) {
      if (detector.feed(level, at)) return at;
      at += 20;
    }
  }
  return null;
};

test('the loudness of a block of samples', () => {
  assert.equal(rmsOf([]), 0);
  assert.equal(rmsOf(new Float32Array([0.5, -0.5, 0.5, -0.5])), 0.5);
});

test('speech over the voice for 300 ms interrupts; the room with the voice playing does not', () => {
  const at = feed(createDetector(), [[0.03, 25], [0.03, 50], [0.2, 30]]);
  assert.equal(at, 500 + 1000 + 300);
});

test('a cough (100 ms) does not interrupt', () => {
  assert.equal(feed(createDetector(), [[0.03, 25], [0.3, 5], [0.03, 100]]), null);
});

test('one quiet frame inside a word is forgiven, a real pause is not', () => {
  assert.notEqual(feed(createDetector(), [[0.01, 25], [0.2, 8], [0.01, 1], [0.2, 10]]), null);
  assert.equal(feed(createDetector(), [[0.01, 25], [0.2, 8], [0.01, 3], [0.2, 8], [0.01, 50]]), null);
});

test('the threshold follows the room, and never falls below a floor', () => {
  const loud = createDetector();
  feed(loud, [[0.1, 26]]);
  assert.ok(Math.abs(loud.threshold - 0.3) < 1e-9);
  const quiet = createDetector();
  feed(quiet, [[0, 26]]);
  assert.equal(quiet.threshold, 0.02);
});

test('after speaking over the voice, the turn ends after a pause', () => {
  const silence = createSilence(0.1, QUIET_MS, 1000);
  assert.equal(silence.feed(0.3, 1500), false);
  assert.equal(silence.feed(0.01, 2000), false);
  assert.equal(silence.feed(0.01, 1500 + QUIET_MS), true);
});

test('the steps: speaking over the voice listens at once; a pause ends the turn', () => {
  assert.deepEqual(nextTurn('speaking', 'voice'), ['listening', 'interrupt-voice']);
  assert.deepEqual(nextTurn('listening', 'silence'), ['hearing', 'stop']);
  assert.deepEqual(nextTurn('thinking', 'voice'), ['thinking', null]);      // nothing is spoken yet
  assert.deepEqual(nextTurn('hearing', 'silence'), ['hearing', null]);
});

test('on by default only where the echo is cancelled; the user\'s choice is kept', () => {
  const nav = (echo) => ({ mediaDevices: { getSupportedConstraints: () => ({ echoCancellation: echo }) } });
  assert.equal(echoCancels(nav(true)), true);
  assert.equal(echoCancels({}), false);
  assert.equal(speakingInterrupts({}, nav(true)), true);
  assert.equal(speakingInterrupts({}, nav(false)), false);
  assert.equal(speakingInterrupts({ speak: false }, nav(true)), false);
  const store = new Map();
  const box = { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, v) };
  saveTalkSettings({ tap: false, voice: true, speak: false }, box);
  assert.deepEqual(talkSettings(box), { tap: false, voice: true, speak: false });
});

test('while listening for an interruption no recorder runs, and the same microphone then records', () => {
  const monitor = HOOK.slice(HOOK.indexOf('const startMonitor'), HOOK.indexOf('const closeMicrophone'));
  assert.doesNotMatch(monitor, /MediaRecorder/);
  assert.match(monitor, /echoCancellation: true/);
  assert.match(HOOK, /openMicrophone\(m\.stream\)/);
  assert.match(PANEL, /Interrupt by speaking/);
  assert.match(PANEL, /Use headphones/);
});

test('the microphone is never left on when listening over the voice cannot start', async () => {
  const { nextTurn } = await import('../src/utils/voiceTurn.js');
  assert.deepEqual(nextTurn('listening', 'failed', false), ['idle', null], 'a recorder that fails on the open microphone ends the turn');
  assert.deepEqual(nextTurn('listening', 'failed', true), ['idle', null]);
  const hook = fs.readFileSync(new URL('../src/hooks/useTalkMode.js', import.meta.url), 'utf8');
  const monitor = hook.slice(hook.indexOf('const startMonitor'), hook.indexOf('const m = { stream: media'));
  assert.match(monitor, /try \{\s*context = new AudioContext\(\);[\s\S]*?\} catch \{[^\n]*\n\s*media\.getTracks\(\)\.forEach\(\(track\) => track\.stop\(\)\);/);
});

test('"Microphone on" is shown exactly while the microphone listens over the voice', () => {
  const stop = HOOK.slice(HOOK.indexOf('const stopMonitor'), HOOK.indexOf('const startMonitor'));
  // gone the moment it closes: set before anything else, also when there was nothing to close
  assert.match(stop, /monitor\.current = null;\s*setMicOn\(false\);\s*if \(!m\) return;/);
  const start = HOOK.slice(HOOK.indexOf('const startMonitor'), HOOK.indexOf('const closeMicrophone'));
  // shown only once the microphone is really open and listening; never on a path that gives it up
  assert.match(start, /monitor\.current = m;\s*setMicOn\(true\);\s*\};$/m);
  assert.equal((start.match(/setMicOn\(true\)/g) || []).length, 1);
  // every way the listening ends goes through stopMonitor: the end of the voice, closing, Esc, another chat
  assert.match(HOOK, /const closeMicrophone = \(\) => \{\s*stopMonitor\(\);/);
  assert.match(HOOK, /if \(monitor\.current && !monitor\.current\.handedOver\) stopMonitor\(\);/);
  assert.match(PANEL, /\{micOn && <span className=\{styles\.mic\}><Mic size=\{14\} aria-hidden="true" \/>\{t\('Microphone on'\)\}<\/span>\}/);
  for (const code of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'pt', 'tr', 'zh']) {
    const words = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    assert.ok(words['Microphone on'] && words['Microphone on'] !== 'Microphone on', code);
  }
});
