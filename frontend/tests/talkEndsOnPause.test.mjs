// "Send when I stop speaking" (docs/design/live-voice.md, J10): with "Tap to start and stop" the turn ends when the
// engine hears that the speaker is done (a "speech" event with state "end" from the live session asked with
// turns: true), as a second tap would end it. Holding the button always ends with letting go.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { endsOnPause, nextTurn, talkSettings, saveTalkSettings, turnsOffered } from '../src/utils/voiceTurn.js';

const read = (path) => fs.readFileSync(new URL(path, import.meta.url), 'utf8');
const HOOK = read('../src/hooks/useTalkMode.js');
const LIVE = read('../src/hooks/useLiveDictation.js');
const PANEL = read('../src/components/TalkPanel.jsx');
const LANGUAGES = ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'pt', 'tr', 'zh'];
const box = () => { const m = new Map(); return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, v) }; };

test('only with tap to start and stop, and only when asked for', () => {
  assert.equal(endsOnPause({ tap: true, ends: true }, true), true);
  assert.equal(endsOnPause({ tap: false, ends: true }, true), false, 'holding ends with letting go');
  assert.equal(endsOnPause({ tap: true }, true), false, 'off unless the user turns it on');
  assert.equal(endsOnPause(null, true), false);
});

test('never on an engine that does not send where a turn ends: the option is not even offered', () => {
  assert.equal(endsOnPause({ tap: true, ends: true }, false), false, 'turned on earlier, but this engine cannot');
  assert.equal(endsOnPause({ tap: true, ends: true }), false);
  assert.equal(turnsOffered({ turns: true }), true);
  for (const answer of [null, undefined, {}, { turns: false }, { turns: 'yes' }, { detail: 'Not Found' }]) {
    assert.equal(turnsOffered(answer), false, JSON.stringify(answer));
  }
  assert.match(HOOK, /const \[turns, setTurns\] = useState\(false\);/, 'unknown until the engine answers');
  assert.match(HOOK, /fetch\('\/api\/v1\/voice\/live', \{ headers: auth \}\)\s*\.then\(\(r\) => \(r\.ok \? r\.json\(\) : null\)\)\.then\(\(answer\) => setTurns\(turnsOffered\(answer\)\)\)\.catch\(\(\) => setTurns\(false\)\);/);
  assert.match(PANEL, /\{turns && <label><input type="checkbox" checked=\{endsOnPause\(settings, turns\)\}/);
});

test('the setting is kept, and off by default', () => {
  const store = box();
  assert.equal(talkSettings(store).ends, undefined);
  saveTalkSettings({ tap: true, voice: true, ends: true }, store);
  assert.equal(talkSettings(store).ends, true);
  saveTalkSettings({ tap: true, voice: true, ends: false }, store);
  assert.equal(talkSettings(store).ends, undefined);
});

test('the end of speech ends a listening turn like a pause does, and nothing else', () => {
  assert.deepEqual(nextTurn('listening', 'silence', true), ['hearing', 'stop']);
  for (const step of ['idle', 'starting', 'hearing', 'thinking', 'speaking']) {
    assert.deepEqual(nextTurn(step, 'silence', true), [step, null], step);
  }
});

test('the hook asks the live session for turns and stops the recording on "end"', () => {
  assert.match(HOOK, /liveText\.start\(media, \{\s*turns: endsOnPause\(shown\.current\.settings, shown\.current\.turns\)/);
  assert.match(HOOK, /event\.state === 'end' && endsOnPause\(shown\.current\.settings, shown\.current\.turns\) && go\('silence'\) === 'stop'\) stopRecording\(\)/);
  assert.match(LIVE, /workspace_id: workspaceId \?\? null, turns \}/);
  assert.match(LIVE, /if \(event\.type === 'speech'\) \{ onSpeech\?\.\(event\); return; \}/);
  assert.match(LIVE, /if \(!\(words \|\| turns\)/, 'the session runs for turns even with live words off');
});

test('the panel offers it only with tap, says so while listening, in every language', () => {
  assert.match(PANEL, /disabled=\{!settings\.tap\}[^\n]*change\(\{ ends: e\.target\.checked \}\)/);
  assert.match(PANEL, /listening && endsOnPause\(settings, turns\) \? t\('Listening… It is sent when you stop speaking\.'\)/);
  for (const code of LANGUAGES) {
    const words = JSON.parse(read(`../src/i18n/${code}.json`));
    for (const key of ['Send when I stop speaking', 'Listening… It is sent when you stop speaking.']) {
      assert.ok(words[key] && words[key] !== key, `${code}: ${key}`);
    }
  }
});
