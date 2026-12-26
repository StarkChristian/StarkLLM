// "You are talking to an AI" in Talk mode (EU AI Act Art. 50(1), docs/design/live-voice.md section 10.1): the session
// starts with the sentence, it comes again after ten minutes without talking or after a time in the background, it
// stays written in the panel, and "Computer voice" is shown whenever StarkLLM's voice speaks, in every language.
// Wording: Line R's AI Act notes (spoken start line, screen line, reminder, badge).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { isolate } from '../src/utils/bidi.js';
import { NOTICE_PAUSE_MS, NOTICE_WORDING, answeredOnline, freshNotice, noticeDue, noticeKind, noticeSaid, talked, wentAway } from '../src/utils/aiNotice.js';

const HOOK = fs.readFileSync(new URL('../src/hooks/useTalkMode.js', import.meta.url), 'utf8');
const PANEL = fs.readFileSync(new URL('../src/components/TalkPanel.jsx', import.meta.url), 'utf8');
const START = 'Hello, this is StarkLLM. I am a computer voice, not a person. I run on your computer.';
const SCREEN = 'You are talking to a computer program (AI). Your voice stays on this computer.';
const REMINDER = 'This is still StarkLLM, a computer program.';
const START_ONLINE = 'Hello, this is StarkLLM. I am a computer voice, not a person. My answers come from an online AI service.';
const SCREEN_ONLINE = 'Your words go to {provider} and the answer comes from there, like a typed message.';
const TEXTS = [START, SCREEN, REMINDER, 'Computer voice', START_ONLINE, SCREEN_ONLINE];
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

test('the start says the whole sentence, a later time the short reminder', () => {
  assert.equal(noticeKind(freshNotice(0)), 'start');
  assert.equal(noticeKind(wentAway(noticeSaid(freshNotice(0), 0))), 'reminder');
  const say = HOOK.slice(HOOK.indexOf('const sayNotice = async'), HOOK.indexOf('const speakAnswer = async'));
  assert.ok(say.indexOf('noticeKind(notice.current)') < say.indexOf('noticeSaid('), 'the kind is read before it is marked said');
  assert.match(say, /const text = kind === 'start' \? start : t\('This is still StarkLLM, a computer program\.'\)/);
});

test('the notice is always written and turned off nowhere; it is spoken whenever StarkLLM speaks', () => {
  const say = HOOK.slice(HOOK.indexOf('const sayNotice = async'), HOOK.indexOf('const speakAnswer = async'));
  assert.ok(say.indexOf('setNoticeShown(kind)') < say.indexOf('if (!shown.current.settings.voice) return;'));
  assert.match(say, /There is no voice on this PC for the language of this text\./);
  assert.match(PANEL, /\{noticeShown && <p className=\{styles\.notice\} dir="auto">\{t\('You are talking to a computer program \(AI\)\. Your voice stays/);
  assert.match(PANEL, /\{noticeShown === 'reminder' && <p className=\{styles\.notice\} dir="auto">\{t\('This is still StarkLLM, a computer program\.'\)\}/);
  assert.doesNotMatch(HOOK + PANEL, /settings\.(notice|announce)/, 'no setting for it');
});

test('"Computer voice" is shown while the sentence or an answer is spoken', () => {
  assert.match(PANEL, /\(announcing \|\| step === 'speaking'\) && <span className=\{styles\.badge\}>\{t\('Computer voice'\)\}<\/span>/);
  assert.doesNotMatch(PANEL, /t\('AI voice'\)/);
});

test('the texts are in every language, and Persian writes "computer" in the plain form', () => {
  for (const code of LANGUAGES) {
    const words = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    for (const text of TEXTS) assert.ok(words[text] && words[text] !== text, `${code}: ${text}`);
  }
  const fa = JSON.parse(fs.readFileSync(new URL('../src/i18n/fa.json', import.meta.url), 'utf8'));
  const computer = '\u0631\u0627\u06cc\u0627\u0646\u0647';
  for (const text of TEXTS) {
    const said = fa[text];
    for (let at = said.indexOf(computer); at >= 0; at = said.indexOf(computer, at + 1)) {
      assert.ok(!['\u0654', '\u200c'].includes(said[at + computer.length]), text);
    }
  }
  assert.ok(fa[START].includes(computer));
});

test('the texts carry the names of the shared wording file, and match it in every language once it is here', () => {
  assert.deepEqual(NOTICE_WORDING, { spoken_start: START, talk_panel: SCREEN, talk_reminder: REMINDER, voice_badge: 'Computer voice',
    spoken_start_online: START_ONLINE, talk_panel_online: SCREEN_ONLINE });
  for (const text of Object.values(NOTICE_WORDING)) assert.ok((HOOK + PANEL).includes(`t('${text}'`), text);
  const file = new URL('../../docs/design/ai-notices-wording.json', import.meta.url);
  if (!fs.existsSync(file)) return;       // the file of line S, in the repository once its pull request is merged
  const shared = JSON.parse(fs.readFileSync(file, 'utf8'));
  for (const [name, text] of Object.entries(NOTICE_WORDING)) {
    if (!shared[name] || shared[name].en !== text) continue;     // an older wording there: not compared yet
    for (const code of LANGUAGES) {
      const words = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
      if (shared[name][code]) assert.equal(words[text], shared[name][code], `${name} ${code}`);
    }
  }
});

test('with an online AI provider, the notice does not say that everything stays on this computer', () => {
  // the provider comes from the settings as for a typed message (utils/cloud.js); speech is written down here
  assert.equal(answeredOnline(null), null, 'a model on this computer');
  assert.equal(answeredOnline(''), null);
  assert.equal(answeredOnline('api.openai.com'), 'api.openai.com');
  assert.equal(answeredOnline(null, true), 'ollama.com', "one of Ollama's cloud models answers from Ollama's servers");
  assert.equal(answeredOnline('api.openai.com', true), 'api.openai.com');
  assert.equal(answeredOnline(null, false), null);
  assert.match(PANEL, /const online = answeredOnline\(currentCloudHost\(\), talk\.cloudModel\)/);
  assert.match(fs.readFileSync(new URL('../src/components/InputBar.jsx', import.meta.url), 'utf8'), /useTalkMode\(\{[^}]*toast, cloudModel \}\)/);
  assert.match(PANEL, /dir="auto">\{t\('You are talking to a computer program \(AI\)\. Your voice stays on this computer\.'\)\}\s*\{online && <> \{t\('Your words go to \{provider\} and the answer comes from there, like a typed message\.', \{ provider: isolate\(online\) \}\)\}<\/>\}<\/p>/,
    'the first part always, the second only with an online provider');
  assert.match(HOOK, /const online = answeredOnline\(currentCloudHost\(\), shown\.current\.cloudModel\)/);
  assert.match(HOOK, /const start = online\s*\? t\('Hello, this is StarkLLM\. I am a computer voice, not a person\. My answers come from an online AI service\.'\)\s*: t\('Hello, this is StarkLLM\. I am a computer voice, not a person\. I run on your computer\.'\)/);
  assert.doesNotMatch(START_ONLINE + SCREEN_ONLINE, /stays on this computer|run on your computer/);
  assert.doesNotMatch(SCREEN, /what you say|words/i, 'the part always shown claims only what is always true: the voice');
  assert.doesNotMatch(REMINDER, /stays|run on/, 'the reminder makes no claim about where the answer is made');
  for (const code of LANGUAGES) {
    const words = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    assert.ok(words[SCREEN_ONLINE].includes('{provider}'), `${code}: the provider is named`);
    assert.equal(words['You are talking to a computer program (AI). What you say stays on this computer.'], undefined, `${code}: old text gone`);
  }
});

test('the provider is set apart from the sentence around it, so right-to-left text keeps its order', () => {
  assert.equal(isolate('api.openai.com'), '\u2068api.openai.com\u2069');
  for (const code of LANGUAGES) {
    const words = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    assert.doesNotMatch(words[SCREEN_ONLINE], /[\u2066-\u2069]/, `${code}: the marks come from isolate(), not the text`);
    const shown = words[SCREEN_ONLINE].replace('{provider}', isolate('api.openai.com'));
    assert.equal(shown.match(/\u2068/g).length, 1, `${code}: exactly one pair once filled in`);
    assert.equal(shown.match(/\u2069/g).length, 1, code);
  }
});

test('no Talk text claims that everything stays on this computer: with an online AI the words leave it', () => {
  const inputBar = fs.readFileSync(new URL('../src/components/InputBar.jsx', import.meta.url), 'utf8');
  assert.ok(inputBar.includes("t('Talk with StarkLLM: hold a button and speak, and hear the answer. Your voice stays on this computer.')"));
  for (const source of [HOOK, PANEL, inputBar]) {
    assert.doesNotMatch(source, /Everything stays on this computer|What you say stays on this computer/);
  }
});
