// Talk mode with a keyboard and a screen reader (docs/design/live-voice.md section 10): the focus stays while the
// words are written down, a click alone works in hold mode, nothing is read aloud while the microphone is open, the
// answer is not read twice, and closing gives the focus back.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { answerReadAloud, chatAnnouncement, setAnswerReader } from '../src/utils/announce.js';

const read = (path) => fs.readFileSync(new URL(path, import.meta.url), 'utf8');
// the strip and its options (TalkOptions.jsx: the "Talk settings" popover and Settings)
const PANEL = read('../src/components/TalkPanel.jsx') + read('../src/components/TalkOptions.jsx');
const LIVE = read('../src/components/LiveTranscript.jsx');
const HOOK = read('../src/hooks/useTalkMode.js');
const BAR = read('../src/components/InputBar.jsx');
const CHAT = read('../src/components/ChatArea.jsx');
const TEXT = { writing: 'Writing…', answer: 'Answer: {answer}' };
const ANSWER = { role: 'assistant', content: 'The **deadline** is Friday.' };

test('the button keeps the focus while the words are written down, and a press then does nothing', () => {
  assert.doesNotMatch(PANEL, /disabled=\{step === 'hearing'\}/, 'a disabled button would drop the focus to the page');
  assert.match(PANEL, /aria-disabled=\{hearing \|\| undefined\}/);
  assert.match(PANEL, /if \(!hearing\) press\(\);/, 'space bar');
  assert.match(PANEL, /onPointerDown: \(e\) => \{ e\.preventDefault\(\); if \(hearing\) return;/);
  assert.match(PANEL, /onClick: \(\) => \{ if \(!hearing\) press\(\); \}/, 'tap mode');
});

test('hold mode: a click with no press before it (screen reader, Enter) starts, and the next one sends', () => {
  const hold = PANEL.slice(PANEL.indexOf('const holding'), PANEL.indexOf('const tapping'));
  assert.match(hold, /onClick: \(\) => \{\s*if \(hearing \|\| Date\.now\(\) - lastLetGo\.current < CLICK_AFTER_MS\) return;\s*if \(listening\) release\(\); else press\(\);/);
  assert.match(hold, /onPointerUp: \(\) => letGo\(\)/, 'the click right after a pointer lets go is not a second one');
  assert.match(PANEL, /const letGo = \(\) => \{ lastLetGo\.current = Date\.now\(\); release\(\); \};/);
  assert.match(PANEL, /e\.preventDefault\(\);\s*letGo\(\);/, 'space bar let go');
  assert.match(PANEL, /const CLICK_AFTER_MS = \d+;/);
});

test('nothing is read aloud while the microphone is open (it would hear the screen reader)', () => {
  assert.match(PANEL, /<p aria-live=\{micListens \? 'off' : 'polite'\} className=\{styles\.step\}/);
  assert.match(PANEL, /const micListens = listening \|\| micOn \|\| \(step === 'speaking' && interruptsNow\);/, 'also as the voice starts, before the microphone is open');
  assert.match(PANEL, /\{micOn && <span className=\{styles\.mic\}><Mic size=\{14\} aria-hidden="true" \/>\{t\('Microphone on'\)\}<\/span>\}/);
  assert.match(LIVE, /aria-live="off"/);
  assert.doesNotMatch(LIVE, /aria-live="polite"|role="status"/);
});

test('the note has one status line that is always there', () => {
  assert.match(PANEL, /<p className=\{styles\.note\} role="status">\{note\}<\/p>/);
  assert.doesNotMatch(PANEL, /\{note && <p[^>]*role="status"/);
  assert.match(read('../src/components/TalkPanel.module.css'), /\.note:empty \{ margin: 0; \}/);
});

test('the chat does not read an answer that Talk mode reads aloud', () => {
  assert.equal(chatAnnouncement(true, false, ANSWER, TEXT), 'Answer: The deadline is Friday.');
  assert.equal(chatAnnouncement(true, false, ANSWER, TEXT, true), '', 'the line is emptied: "writing" does not stay');
  assert.equal(chatAnnouncement(false, true, ANSWER, TEXT, true), 'Writing…', 'the short line still comes');
  assert.equal(chatAnnouncement(true, false, { isError: true, content: 'No connection.' }, TEXT, true), 'No connection.');
  assert.equal(answerReadAloud(), false);
  let reading = true;
  const ask = () => reading;
  const stop = setAnswerReader(ask);
  assert.equal(answerReadAloud(), true);
  reading = false;
  assert.equal(answerReadAloud(), false);
  setAnswerReader(() => { throw new Error('gone'); });
  assert.equal(answerReadAloud(), false, 'a broken question never silences the chat');
  stop();    // not the registered one any more: changes nothing
  setAnswerReader(ask)();
  assert.equal(answerReadAloud(), false);
  assert.match(HOOK, /useEffect\(\(\) => setAnswerReader\(\(\) => Boolean\(speaking\.current && !speaking\.current\.signal\.aborted && shown\.current\.settings\?\.voice\)\), \[\]\);/);
  assert.match(CHAT, /\}, answerReadAloud\(\)\);/);
});

test('closing Talk gives the focus back to the Talk button or to where the shortcut was pressed', () => {
  assert.match(BAR, /onClose=\{closeTalk\}/);
  assert.match(BAR, /talkReturn\.current = document\.activeElement;/, 'shortcut');
  assert.match(BAR, /talkReturn\.current = e\.currentTarget; setTalking\(true\);/, 'Talk button');
  assert.match(BAR, /if \(back && back\.isConnected && document\.activeElement === document\.body\) back\.focus\(\);/);
  assert.match(BAR, /if \(talking\) \{ closeTalk\(\); return; \}/);
});

test('"Send when I stop speaking" says why it is greyed out, in every language', () => {
  assert.match(PANEL, /aria-describedby=\{settings\.tap \? undefined : 'talk-ends-hint'\}/);
  assert.match(PANEL, /<span id="talk-ends-hint" className=\{styles\.optionHint\}>\{t\('Only with “Tap to start and stop”\.'\)\}<\/span>/);
  for (const code of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'pt', 'tr', 'zh']) {
    const words = JSON.parse(read(`../src/i18n/${code}.json`));
    const said = words['Only with “Tap to start and stop”.'];
    assert.ok(said && said.includes(words['Tap to start and stop']), code);
  }
});

test('"Computer voice" and "Microphone on" each have their own picture, hidden from screen readers', () => {
  assert.match(PANEL, /import \{[^}]*\bVolume2\b[^}]*\} from 'lucide-react';/);
  assert.match(PANEL, /<span className=\{styles\.badge\} role="note" aria-label=\{t\("StarkLLM's AI voice is speaking"\)\}><Volume2 size=\{14\} aria-hidden="true" \/>/);
  assert.match(PANEL, /<span className=\{styles\.mic\}><Mic size=\{14\} aria-hidden="true" \/>/);
  const css = fs.readFileSync(new URL('../src/components/TalkPanel.module.css', import.meta.url), 'utf8');
  for (const rule of ['.badge', '.mic']) {
    const body = css.slice(css.indexOf(`${rule} {`), css.indexOf('}', css.indexOf(`${rule} {`)));
    assert.match(body, /display: inline-flex;/, rule);
  }
});
