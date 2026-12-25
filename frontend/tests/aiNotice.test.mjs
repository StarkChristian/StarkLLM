// "You are talking to an AI" in Talk mode (EU AI Act Art. 50(1), docs/design/live-voice.md section 10.1): the session
// starts with the sentence, it comes again after ten minutes without talking or after a time in the background, it
// stays written in the panel, and "AI voice" is shown whenever StarkLLM's voice speaks, in every language.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { NOTICE_PAUSE_MS, freshNotice, noticeDue, noticeSaid, talked, wentAway } from '../src/utils/aiNotice.js';

const HOOK = fs.readFileSync(new URL('../src/hooks/useTalkMode.js', import.meta.url), 'utf8');
const PANEL = fs.readFileSync(new URL('../src/components/TalkPanel.jsx', import.meta.url), 'utf8');
const SENTENCE = 'This is StarkLLM, an AI program on your computer.';
const LANGUAGES = ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'pt', 'tr', 'zh'];

test('a new session says the sentence first', () => {
  assert.equal(noticeDue(freshNotice(1000), 1000), true);
});

test('said once, it is not repeated while the user keeps talking', () => {
  let state = noticeSaid(freshNotice(0), 0);
  for (let minute = 1; minute <= 30; minute += 1) {
    const now = minute * 60 * 1000;
    assert.equal(noticeDue(state, now), false, `minute ${minute}`);
    state = talked(state, now);
  }
});

test('after about ten minutes without talking it is said again', () => {
  const state = talked(noticeSaid(freshNotice(0), 0), 60 * 1000);
  assert.equal(noticeDue(state, 60 * 1000 + NOTICE_PAUSE_MS - 1), false);
  assert.equal(noticeDue(state, 60 * 1000 + NOTICE_PAUSE_MS), true);
  assert.equal(NOTICE_PAUSE_MS, 10 * 60 * 1000);
});

test('back from the background it is said again, and only once', () => {
  const away = wentAway(noticeSaid(freshNotice(0), 0));
  assert.equal(noticeDue(away, 5000), true);
  assert.equal(noticeDue(noticeSaid(away, 5000), 6000), false);
});

test('the panel opens with the sentence; a press after a pause says it before listening', () => {
  assert.match(HOOK, /if \(noticeDue\(notice\.current, Date\.now\(\)\)\) sayNotice\(\);/);
  const press = HOOK.slice(HOOK.indexOf('const press = async'), HOOK.indexOf('const release = '));
  assert.ok(press.indexOf('await sayNotice()') < press.indexOf("act(go('press'))"));
  assert.match(HOOK, /visibilitychange/);
});

test('the sentence is always written; it is spoken only when answers are read aloud', () => {
  const say = HOOK.slice(HOOK.indexOf('const sayNotice = async'), HOOK.indexOf('const speakAnswer = async'));
  assert.ok(say.indexOf('setNoticeShown(true)') < say.indexOf('if (!shown.current.settings.voice) return;'));
  assert.match(say, /There is no voice on this PC for the language of this text\./);
  assert.match(PANEL, /noticeShown && <p className=\{styles\.notice\}/);
});

test('"AI voice" is shown while the sentence or an answer is spoken', () => {
  assert.match(PANEL, /\(announcing \|\| step === 'speaking'\) && <span className=\{styles\.badge\}>\{t\('AI voice'\)\}<\/span>/);
});

test('both texts are in every language, and Persian writes "computer" in the plain form', () => {
  for (const code of LANGUAGES) {
    const words = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    assert.ok(words[SENTENCE] && words[SENTENCE] !== SENTENCE, code);
    assert.ok(words['AI voice'], code);
  }
  const fa = JSON.parse(fs.readFileSync(new URL('../src/i18n/fa.json', import.meta.url), 'utf8'))[SENTENCE];
  const computer = '\u0631\u0627\u06cc\u0627\u0646\u0647';
  const at = fa.indexOf(computer);
  assert.ok(at >= 0);
  assert.ok(!['\u0654', '\u200c'].includes(fa[at + computer.length]));
});
