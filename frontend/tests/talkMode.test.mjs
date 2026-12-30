// Talk mode (docs/design/live-voice.md): hold to speak, the answer is read aloud, pressing again interrupts it; the
// steps cannot open a second microphone, Esc stops everything, a short press sends nothing; the panel says every step
// in words and keeps nothing of the voice.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { nextTurn, stepText, answerAfter, talkSettings, saveTalkSettings, engineNote, STEPS } from '../src/utils/voiceTurn.js';

const read = (path) => fs.readFileSync(new URL(path, import.meta.url), 'utf8');
// the strip and its options (TalkOptions.jsx: the "Talk settings" popover and Settings)
const PANEL = read('../src/components/TalkPanel.jsx') + read('../src/components/TalkOptions.jsx');
const HOOK = read('../src/hooks/useTalkMode.js');
const INPUT = read('../src/components/InputBar.jsx');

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

test('hold to speak: one turn from pressing to the end of the answer', () => {
  const turn = run(['press', 'ready', 'release', 'heard', 'send', 'speaks', 'finished']);
  assert.deepEqual(turn, { step: 'idle', actions: ['open', 'stop', 'check', 'send'] });
});

test('tap mode: a first tap starts, a second one stops; letting go does nothing', () => {
  assert.deepEqual(run(['press', 'ready', 'release', 'press'], true), { step: 'hearing', actions: ['open', 'stop'] });
  assert.deepEqual(run(['press', 'release', 'ready'], true), { step: 'listening', actions: ['open'] });
});

test('pressing while the answer is written or spoken interrupts it and listens', () => {
  assert.deepEqual(run(['press', 'ready', 'release', 'heard', 'send', 'speaks', 'press']), { step: 'starting', actions: ['open', 'stop', 'check', 'send', 'interrupt'] });
  assert.deepEqual(run(['press', 'ready', 'release', 'heard', 'send', 'press']), { step: 'starting', actions: ['open', 'stop', 'check', 'send', 'interrupt'] });
});

test('no second microphone: pressing while it opens or while the words are written does nothing', () => {
  assert.deepEqual(nextTurn('starting', 'press'), ['starting', null]);
  assert.deepEqual(nextTurn('hearing', 'press'), ['hearing', null]);
  assert.deepEqual(nextTurn('hearing', 'release'), ['hearing', null]);
});

test('letting go before the microphone is open sends nothing', () => {
  assert.deepEqual(run(['press', 'release']), { step: 'idle', actions: ['open', 'discard'] });
});

test('Esc stops everything: the recording is dropped, the voice and the answer stop', () => {
  assert.deepEqual(nextTurn('listening', 'cancel'), ['idle', 'discard']);
  assert.deepEqual(nextTurn('hearing', 'cancel'), ['idle', 'discard']);
  assert.deepEqual(nextTurn('speaking', 'cancel'), ['idle', 'interrupt']);
  assert.deepEqual(nextTurn('thinking', 'cancel'), ['idle', 'interrupt']);
  assert.deepEqual(nextTurn('idle', 'cancel'), ['idle', null]);
});

test('nothing heard, or a failure: back to the start, no message', () => {
  assert.deepEqual(run(['press', 'ready', 'release', 'empty']), { step: 'idle', actions: ['open', 'stop'] });
  assert.deepEqual(run(['press', 'failed']), { step: 'idle', actions: ['open'] });
  assert.deepEqual(nextTurn('listening', 'limit'), ['hearing', 'stop']);
});

test('every step has words of its own', () => {
  const t = (s) => s;
  // 'checking' says the written-down text itself (checkText, tests/talkConfirm.test.mjs)
  const texts = STEPS.filter((s) => s !== 'checking').map((s) => stepText(s, t));
  assert.equal(new Set(texts.slice(2)).size, 4);
  assert.match(stepText('listening', t, true), /Tap again/);
  assert.match(stepText('idle', t), /space bar/);
});

test('the answer is the first one after the message that was sent', () => {
  const messages = [{ role: 'assistant', content: 'Hello' }, { role: 'user', content: 'Hi' }];
  assert.equal(answerAfter(messages, 1), null);
  messages.push({ role: 'assistant', content: 'Good day.' });
  assert.deepEqual(answerAfter(messages, 1), { index: 2, content: 'Good day.' });
  assert.equal(answerAfter(undefined, 0), null);
});

test('the settings are remembered and a broken entry gives the defaults', () => {
  const store = new Map();
  const box = { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, v) };
  assert.deepEqual(talkSettings(box), { tap: false, voice: true });
  saveTalkSettings({ tap: true, voice: false }, box);
  assert.deepEqual(talkSettings(box), { tap: true, voice: false });
  store.set('starkllm-talk', '{broken');
  assert.deepEqual(talkSettings(box), { tap: false, voice: true });
});

test('what the engine says about a language becomes a note', () => {
  const t = (s, v) => (v ? s.replace('{language}', v.language) : s);
  const engines = { languages: [
    { language: 'fr', stt: { poor: null }, tts: { engine: 'system', offer: { language: 'fr', size: 1 } } },
    { language: 'fa', stt: { poor: 'fa' }, tts: { engine: 'piper' } },
    { language: 'de', stt: { poor: null }, tts: { engine: 'piper' } },
  ] };
  assert.match(engineNote(engines, 'fr', t, () => 'French'), /no voice for French/);
  assert.match(engineNote(engines, 'fa', t), /many mistakes/);
  assert.equal(engineNote(engines, 'de', t), '');
  assert.equal(engineNote(null, 'de', t), '');
});

test('the panel says every step in words, has Esc and a tap mode, and states what happens to the voice', () => {
  assert.match(PANEL, /aria-live=\{micListens \? 'off' : 'polite'\}/);
  assert.doesNotMatch(PANEL, /aria-pressed/, 'the changing label says the state');
  assert.match(PANEL, /'Escape'/);
  assert.match(PANEL, /Tap to start and stop/);
  assert.match(PANEL, /dir="auto"/);
  assert.match(PANEL, /is not kept/);
  assert.match(INPUT, /<TalkPanel talk=\{talk\}/);
});

test('the recording goes only to this PC, is released after use, and the microphone asks for echo cancellation', () => {
  assert.match(HOOK, /\/api\/v1\/voice\/transcribe/);
  assert.match(HOOK, /\/api\/v1\/voice\/done/);
  assert.match(HOOK, /echoCancellation: true/);
  assert.doesNotMatch(HOOK, /https?:\/\//);
  assert.doesNotMatch(HOOK, /localStorage\.setItem\([^)]*audio/i);
});

test('opening the panel with answers read aloud loads the voice in advance, and only then', () => {
  const opening = HOOK.slice(HOOK.indexOf('const opened'), HOOK.indexOf('const voiceFor'));
  assert.match(opening, /if \(shown\.current\.settings\.voice\) \{\s*fetch\('\/api\/v1\/voice\/speak\/prepare'/);
  assert.match(opening, /language: language\(\)/);
  assert.match(opening, /\.catch\(\(\) => \{\}\)/, 'an engine without it changes nothing');
});

test('the Talk button promises only what is always true: the voice stays on this computer', () => {
  const inputBar = fs.readFileSync(new URL('../src/components/InputBar.jsx', import.meta.url), 'utf8');
  assert.ok(inputBar.includes("t('Talk with StarkLLM: hold a button and speak, and hear the answer. Your voice stays on this computer.')"));
  assert.doesNotMatch(inputBar, /Everything stays on this computer/, 'with an online AI the words leave it');
});

test('Talk stops waiting when no answer comes, and does not send while an answer is being written', async () => {
  const { quietSince, noAnswerYet, NO_ANSWER_MS } = await import('../src/utils/voiceTurn.js');
  assert.equal(quietSince(null, true, 1000), null, 'an answer there or being written: not quiet');
  assert.equal(quietSince(null, false, 1000), 1000);
  assert.equal(quietSince(1000, false, 5000), 1000, 'the quiet keeps its start');
  assert.equal(quietSince(1000, true, 5000), null, 'writing again ends the quiet');
  assert.equal(noAnswerYet(1000, 1000 + NO_ANSWER_MS - 1), false);
  assert.equal(noAnswerYet(1000, 1000 + NO_ANSWER_MS), true);
  assert.equal(noAnswerYet(null, 1e12), false);
  const speak = HOOK.slice(HOOK.indexOf('const speakAnswer'), HOOK.indexOf('const writeDown'));
  assert.match(speak, /if \(!noAnswerYet\(quiet, now\)\) return;\s*clearInterval\(watch\);\s*stopped\.abort\(\);\s*setNote\(t\('No answer came\. Please try again\.'\)\);\s*done\(\);/);
  assert.match(speak, /if \(speaking\.current !== stopped\) \{ clearInterval\(watch\); return; \}/, 'the check ends with its turn');
  assert.match(HOOK, /if \(shown\.current\.isGenerating\) \{[^}]*An answer is still being written[^}]*go\('empty'\);\s*return;\s*\}\s*\/\/[^\n]*\n\s*if \(go\('heard'\) !== 'check'\) return;/);
});

test('one microphone at a time: Talk and dictating into the message box do not record together', () => {
  const inputBar = fs.readFileSync(new URL('../src/components/InputBar.jsx', import.meta.url), 'utf8');
  assert.match(inputBar, /onClick=\{\(e\) => \{ if \(talking\) \{ closeTalk\(\); return; \} if \(isRecording \|\| isTranscribing\) cancelRecording\(\);/);
  assert.match(inputBar, /onClick=\{toggleRecording\}\s*disabled=\{isTranscribing \|\| talking\}/);
});

test('closing the panel while the opening sentence plays never opens the microphone afterwards', () => {
  const press = HOOK.slice(HOOK.indexOf('const press = async'), HOOK.indexOf('const release ='));
  assert.match(press, /const mine = closings\.current;\s*saying\.current = true;\s*silence\(\);\s*await sayNotice\(\);\s*saying\.current = false;\s*if \(closings\.current !== mine\) return;/);
  const cancel = HOOK.slice(HOOK.indexOf('const cancel = () =>'), HOOK.indexOf('act(go(\'cancel\'))', HOOK.indexOf('const cancel = () =>')));
  assert.match(cancel, /closings\.current \+= 1;\s*held\.current = false;\s*if \(stepRef\.current === 'idle'\) silence\(\);/);
  const panel = fs.readFileSync(new URL('../src/components/TalkPanel.jsx', import.meta.url), 'utf8');
  assert.match(panel, /return \(\) => cancel\(\);/, 'the panel cancels when it closes');
});

test('a voice that cannot play shows a plain sentence, not the browser\'s technical message', () => {
  assert.ok(HOOK.includes("toast?.error(t('The answer could not be read aloud.'));"));
  assert.doesNotMatch(HOOK, /error\.message/, 'no raw error text is shown in Talk');
});

test('leaving the window while the opening sentence plays counts as letting go: no microphone afterwards', () => {
  assert.match(HOOK, /function leave\(\) \{\s*if \(!shown\.current\.settings\.tap\) held\.current = false;/);
});

test('leaving the window while the button is held drops the recording instead of sending it', () => {
  assert.deepEqual(run(['press', 'ready', 'left']), { step: 'idle', actions: ['open', 'discard'] });
  assert.deepEqual(run(['press', 'left']), { step: 'idle', actions: ['open', 'discard'] }, 'also while the microphone opens');
  assert.deepEqual(run(['press', 'ready', 'left'], true), { step: 'listening', actions: ['open'] }, 'tap mode: the second tap ends it');
  assert.deepEqual(run(['press', 'ready', 'release', 'left']), { step: 'hearing', actions: ['open', 'stop'] }, 'once let go, leaving changes nothing');
  assert.match(HOOK, /window\.addEventListener\('blur', away\);\s*document\.addEventListener\('visibilitychange', away\);/);
  assert.match(HOOK, /if \(go\('left'\) !== 'discard'\) return;\s*discard\(\);/);
  assert.match(PANEL, /onBlur: \(\) => leave\(\),/, 'Tab to another control while held');
});

test('a new chat keeps reading its first answer when the chat gets its id; another chat stops it', async () => {
  const { sameConversation } = await import('../src/utils/voiceTurn.js');
  assert.equal(sameConversation(null, 12, {}), true, 'the new chat got its id while the answer is awaited');
  assert.equal(sameConversation(undefined, 12, {}), true);
  assert.equal(sameConversation(null, 12, null), false, 'nothing awaited: a plain reset');
  assert.equal(sameConversation(7, 12, {}), false, 'another chat');
  assert.equal(sameConversation(12, null, {}), false, 'a new chat opened');
  assert.match(HOOK, /if \(sameConversation\(before, chatId, speaking\.current\)\) return;\s*dropChecked\(false\);[^\n]*\n\s*discard\(\); silence\(\);/);
});

test('turning reading aloud off while the answer is spoken stops the voice at once', () => {
  assert.match(HOOK, /if \(next\.voice === false && stepRef\.current === 'speaking'\) \{ silence\(\); go\('finished'\); \}/);
  assert.deepEqual(nextTurn('speaking', 'finished'), ['idle', null]);
});

test('another chat opened before the first answer came: its old answers are not read aloud', async () => {
  const { askedHere } = await import('../src/utils/voiceTurn.js');
  const sent = [{ role: 'user', content: 'What is due?' }, { role: 'assistant', content: '84 EUR.' }];
  assert.equal(askedHere(sent, 0, 'What is due?'), true);
  assert.equal(askedHere([{ role: 'assistant', greeting: true }, ...sent].filter((m) => !m.greeting), 1, 'What is due?'), true, 'a greeting was dropped');
  const other = [{ role: 'user', content: 'Old question' }, { role: 'assistant', content: 'Old answer.' }];
  assert.equal(askedHere(other, 0, 'What is due?'), false, 'another chat: not this question');
  assert.equal(askedHere(undefined, 0, 'x'), false);
  const speak = HOOK.slice(HOOK.indexOf('const speakAnswer'), HOOK.indexOf('const writeDown'));
  assert.match(speak, /const latest = \(\) => \{\s*if \(!here\(\)\) return \{ content: '', writing: true \};/, 'nothing is read from a chat without the question');
  assert.match(speak, /if \(left\(\)\) \{ clearInterval\(watch\); stopped\.abort\(\); done\(\); return; \}/, 'the turn ends once the question is gone');
  assert.match(speak, /const left = \(\) => !here\(\) && seen;/, 'not before the question was shown once (it shows a moment after sending)');
  assert.match(HOOK, /speakAnswer\(base, pending\.text\);/);
});

test('tap mode: leaving the window keeps the recording and its sign, under the same length cap', async () => {
  const { LONGEST_SECONDS } = await import('../src/utils/voiceTurn.js');
  const t = (key) => key;
  // leaving changes nothing in tap mode: the step stays 'listening', so the panel still says "Listening…" on return
  assert.deepEqual(run(['press', 'ready', 'left', 'left'], true), { step: 'listening', actions: ['open'] });
  assert.equal(stepText('listening', t, true), 'Listening… Tap again when you are done.');
  // the cap ends it as in hold mode: the recording stops and is sent
  assert.deepEqual(nextTurn('listening', 'limit', true), ['hearing', 'stop']);
  assert.equal(LONGEST_SECONDS, 120, 'the time the engine keeps a recording');
  // the timer is set for every recording, whatever the mode, and leaving does not clear it
  assert.match(HOOK, /limit\.current = setTimeout\(\(\) => \{ if \(go\('limit'\) === 'stop'\) stopRecording\(\); \}, LONGEST_SECONDS \* 1000\);/);
  const leave = HOOK.slice(HOOK.indexOf('function leave()'), HOOK.indexOf('const change ='));
  assert.doesNotMatch(leave, /clearTimeout|limit\.current/);
});

test('the same question asked again after it could not be sent: its answer is found and read', async () => {
  const { questionAt, answerAfter: after } = await import('../src/utils/voiceTurn.js');
  const { withoutUnsent } = await import('../src/utils/sendProblem.js');
  const old = { role: 'user', content: 'What is due?' };
  const chat = [{ role: 'user', content: 'Hi' }, { role: 'assistant', content: 'Hello.' },
    old, { role: 'assistant', content: 'It could not be sent.', unsent: true, failedText: 'What is due?' }];
  const base = chat.length;                         // taken when the question is sent again
  const before = new Set(chat);
  const asked = { role: 'user', content: 'What is due?' };
  const now = [...withoutUnsent(chat, 'What is due?'), asked, { role: 'assistant', content: '84 EUR.' }];
  assert.equal(questionAt(now, base, 'What is due?', before), base - 2, 'two places earlier: the unsent pair gave way');
  assert.deepEqual(after(now, questionAt(now, base, 'What is due?', before) + 1), { index: base - 1, content: '84 EUR.' });
  // an earlier question with the same words that was answered is never taken for the new one
  const answered = [old, { role: 'assistant', content: 'Old answer.' }];
  assert.equal(questionAt(answered, 2, 'What is due?', new Set(answered)), -1, 'not shown yet: nothing is read');
  assert.equal(questionAt([...answered, asked], 2, 'What is due?', new Set(answered)), 2);
  const speak = HOOK.slice(HOOK.indexOf('const speakAnswer'), HOOK.indexOf('const writeDown'));
  assert.match(speak, /const before = new Set\(shown\.current\.messages \|\| \[\]\);/);
  assert.match(speak, /const reply = \(\) => answerAfter\(shown\.current\.messages, at\(\) \+ 1\);/);
  assert.doesNotMatch(speak, /answerAfter\(shown\.current\.messages, base\)/);
});
