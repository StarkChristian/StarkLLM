// Live words in Talk mode: shown while the button is held and while that recording is written down, replaced by the
// written-down text, gone when the turn is dropped; the same microphone stream and the same setting as for dictating.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { talkShowsLive, TALK_LIVE_STEPS } from '../src/utils/liveSegments.js';
import { STEPS } from '../src/utils/voiceTurn.js';

const read = (path) => fs.readFileSync(new URL(path, import.meta.url), 'utf8');
const HOOK = read('../src/hooks/useTalkMode.js');
// the strip and its options (TalkOptions.jsx: the "Talk settings" popover and Settings)
const PANEL = read('../src/components/TalkPanel.jsx') + read('../src/components/TalkOptions.jsx');

test('the live words show while listening and writing down, never once the text is there or the answer runs', () => {
  for (const step of ['starting', 'listening', 'hearing']) assert.equal(talkShowsLive(step, ''), true, step);
  for (const step of ['idle', 'thinking', 'speaking']) assert.equal(talkShowsLive(step, ''), false, step);
  assert.equal(talkShowsLive('hearing', 'Wie spät ist es?'), false, 'the written-down text replaces them');
  for (const step of TALK_LIVE_STEPS) assert.ok(STEPS.includes(step), `${step} is a step of Talk mode`);
});

test('the live session uses the recording\'s own stream and starts only once the recorder runs', () => {
  const start = HOOK.indexOf('liveText.start(media');
  assert.ok(start > HOOK.indexOf('r.start();'), 'after the recorder has started');
  assert.ok(start < HOOK.indexOf('limit.current = setTimeout'), 'inside openMicrophone');
  assert.match(HOOK, /useLiveDictation\(\{ token, workspaceId \}\)/);
});

test('letting go ends the live session; the words stay until the written-down text or a drop clears them', () => {
  const closing = HOOK.slice(HOOK.indexOf('const closeMicrophone'), HOOK.indexOf('const silence'));
  assert.match(closing, /liveText\.stop\(\)/);
  assert.doesNotMatch(closing, /liveText\.clear\(\)/, 'the words stay while they are written down');
  const discarding = HOOK.slice(HOOK.indexOf('const discard'), HOOK.indexOf('const interrupt'));
  assert.match(discarding, /liveText\.clear\(\)/, 'Esc or a short press: nothing stays');
  const writing = HOOK.slice(HOOK.indexOf('const writeDown'), HOOK.indexOf('const openMicrophone'));
  assert.ok(writing.indexOf('liveText.clear()') < writing.indexOf('setHeard(text)'), 'cleared before the text shows');
  assert.equal((writing.match(/liveText\.clear\(\)/g) || []).length, 2, 'also when writing down failed');
  const opening = HOOK.slice(HOOK.indexOf('const openMicrophone'), HOOK.indexOf('const stopRecording'));
  assert.ok(opening.indexOf('liveText.clear()') < opening.indexOf('getUserMedia'), 'a new turn starts empty');
});

test('the panel shows the live words in its status and offers the same setting as dictation', () => {
  assert.match(PANEL, /\{talkShowsLive\(step, heard\) && <LiveTranscript live=\{live\} \/>\}/);
  assert.match(PANEL, /setLiveTextEnabled\(e\.target\.checked\)/);
  assert.match(PANEL, /t\('Show the words while I speak'\)/);
  assert.match(HOOK, /live: liveText\.live/);
});
