// A microphone that gives no sound must still end with a message in the Talk panel (the Mac Talk check of 30 Dec 2026,
// screen locked: after letting go the panel went back to "Hold the button" without a word). Three ways: the button is
// let go before the microphone opened, the microphone never opens, the recording ends by itself.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { MIC_SLOW_MS, MIC_START_MS, SHORTEST_MS, earlyRelease, nextTurn } from '../src/utils/voiceTurn.js';

const HOOK = fs.readFileSync(new URL('../src/hooks/useTalkMode.js', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const body = (name) => {
  const start = HOOK.indexOf(`const ${name} = `);
  assert.ok(start >= 0, name);
  const end = HOOK.indexOf('\n  };\n', start);
  return HOOK.slice(start, end);
};

test('let go before the microphone opened: a short press is told to hold, a long one that the microphone did not start', () => {
  assert.equal(earlyRelease(0), 'hold');
  assert.equal(earlyRelease(MIC_SLOW_MS - 1), 'hold');
  assert.equal(earlyRelease(MIC_SLOW_MS), 'microphone');
  assert.equal(earlyRelease(4000), 'microphone', 'the Mac check held about four seconds');
  assert.ok(MIC_SLOW_MS > SHORTEST_MS);
  // the turn itself still goes back to the start and drops the recording
  assert.deepEqual(nextTurn('starting', 'release', false), ['idle', 'discard']);
});

test('the panel says why when the button is let go before the microphone opened', () => {
  const release = body('release');
  const early = release.slice(release.indexOf("stepRef.current === 'starting'"));
  assert.match(early, /earlyRelease\(Date\.now\(\) - pressedAt\.current\)/);
  assert.match(early, /act\(go\('release'\)\);\s*setNote\(why === 'microphone' \? microphoneText\('busy'\) : t\('Hold the button while you speak\.'\)\)/);
  assert.match(release, /!shown\.current\.settings\.tap && stepRef\.current === 'starting'/, 'tap mode keeps waiting for the second tap');
});

test('a microphone that never opens ends the wait with a message, and is stopped if it opens later', () => {
  assert.ok(MIC_START_MS >= 5000 && MIC_START_MS <= 20000);
  const open = body('openMicrophone');
  assert.match(open, /setTimeout\(\(\) => \{\s*if \(opening\.current !== mine \|\| stepRef\.current !== 'starting'\) return;\s*setNote\(microphoneText\('busy'\)\);\s*go\('failed'\);\s*\}, MIC_START_MS\)/);
  assert.match(open, /clearTimeout\(late\);\s*if \(!given && \(stepRef\.current !== 'starting' \|\| opening\.current !== mine\)\) \{ media\.getTracks\(\)\.forEach\(\(track\) => track\.stop\(\)\); return; \}/);
  assert.match(open, /catch \(error\) \{\s*clearTimeout\(late\);\s*if \(!given && opening\.current !== mine\) return;/);
  assert.deepEqual(nextTurn('starting', 'failed'), ['idle', null]);
});

test('a recording that ended by itself is still written down; with nothing to write down the panel says "Nothing was heard"', () => {
  const stop = body('stopRecording');
  assert.match(stop, /else if \(!request\.current\) \{ closeMicrophone\(\); setNote\(problemText\('no_speech'\)\); go\('empty'\); \}/);
  assert.doesNotMatch(stop, /else \{ closeMicrophone\(\); go\('empty'\); \}/, 'the old way ended without a word');
});
