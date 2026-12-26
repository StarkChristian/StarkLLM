// "You are talking to an AI" in Talk mode (EU AI Act Art. 50(1), docs/design/live-voice.md section 10.1): the session
// starts with the sentence, it comes again after ten minutes without talking or after a time in the background, it
// stays written in the panel, and "Computer voice" is shown whenever StarkLLM's voice speaks, in every language.
// Wording: Line R's AI Act notes (spoken start line, screen line, reminder, badge).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { isolate } from '../src/utils/bidi.js';
import { NOTICE_PAUSE_MS, NOTICE_REPEAT_MS, NOTICE_WORDING, answerMadeOnline, answeredOnline, destinationList, onlineDestinations, freshNotice, noticeDue, noticeKind, noticeSaid, talked, wentAway } from '../src/utils/aiNotice.js';

const HOOK = fs.readFileSync(new URL('../src/hooks/useTalkMode.js', import.meta.url), 'utf8');
const PANEL = fs.readFileSync(new URL('../src/components/TalkPanel.jsx', import.meta.url), 'utf8');
const START = 'Hello, this is StarkLLM. I am a computer voice, not a person. I run on your computer.';
const SCREEN = 'You are talking to a computer program (AI). Your voice stays on this computer.';
const REMINDER = 'This is still StarkLLM, a computer program.';
const START_ONLINE = 'Hello, this is StarkLLM. I am a computer voice, not a person. My answers come from an online AI service.';
const SCREEN_ONLINE = 'Your words go to {list} and the answers come from there.';
const TEXTS = [START, SCREEN, REMINDER, 'Computer voice', START_ONLINE, SCREEN_ONLINE];
const LANGUAGES = ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'pt', 'tr', 'zh'];

test('a new session says the sentence first', () => {
  assert.equal(noticeDue(freshNotice(1000), 1000), true);
});

test('said once, it is not repeated while the user keeps talking, for half an hour', () => {
  let state = noticeSaid(freshNotice(0), 0);
  for (let minute = 1; minute < 30; minute += 1) {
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

test('in a long session without a pause it is said again every half hour', () => {
  let state = noticeSaid(freshNotice(0), 0);
  for (let minute = 1; minute < 30; minute += 1) state = talked(state, minute * 60 * 1000);
  assert.equal(noticeDue(state, NOTICE_REPEAT_MS - 1), false);
  assert.equal(noticeDue(state, NOTICE_REPEAT_MS), true);
  assert.equal(NOTICE_REPEAT_MS, 30 * 60 * 1000);
  state = noticeSaid(state, NOTICE_REPEAT_MS);
  assert.equal(noticeDue(talked(state, NOTICE_REPEAT_MS + 60 * 1000), NOTICE_REPEAT_MS + 60 * 1000), false);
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
  assert.match(PANEL, /\{noticeShown && <p className=\{styles\.notice\} role="note" dir="auto">\{t\('You are talking to a computer program \(AI\)\. Your voice stays/);
  assert.match(PANEL, /\{noticeShown === 'reminder' && <p className=\{styles\.notice\} role="note" dir="auto">\{t\('This is still StarkLLM, a computer program\.'\)\}/);
  assert.doesNotMatch(HOOK + PANEL, /settings\.(notice|announce)/, 'no setting for it');
});

test('"Computer voice" is shown while the sentence or an answer is spoken', () => {
  assert.match(PANEL, /\(announcing \|\| step === 'speaking'\) && <span className=\{styles\.badge\} role="note" aria-label=\{t\("StarkLLM's AI voice is speaking"\)\}><Volume2 size=\{14\} aria-hidden="true" \/>\{t\('Computer voice'\)\}<\/span>/);
  assert.doesNotMatch(PANEL, /t\('AI voice'\)/);
});

test('the texts are in every language, and Persian writes "computer" in the plain form', () => {
  for (const code of LANGUAGES) {
    const words = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    for (const text of [...TEXTS, "StarkLLM's AI voice is speaking"]) assert.ok(words[text] && words[text] !== text, `${code}: ${text}`);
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
  assert.match(PANEL, /const online = onlineDestinations\(\{ cloudHost: currentCloudHost\(\), cloudModel: talk\.cloudModel, \.\.\.talk\.reach \}\)/);
  assert.match(fs.readFileSync(new URL('../src/components/InputBar.jsx', import.meta.url), 'utf8'), /useTalkMode\(\{[^}]*toast, cloudModel, reach \}\)/);
  assert.match(PANEL, /dir="auto">\{t\('You are talking to a computer program \(AI\)\. Your voice stays on this computer\.'\)\}\s*\{online\.length > 0 && <> \{t\('Your words go to \{list\} and the answers come from there\.', \{ list: destinationList\(online, t, language\(\)\) \}\)\}<\/>\}<\/p>/,
    'the first part always, the second whenever the words can reach a place on the internet');
  assert.match(HOOK, /const online = answerMadeOnline\(\{ cloudHost: currentCloudHost\(\), cloudModel: shown\.current\.cloudModel, \.\.\.shown\.current\.reach \}\)/);
  assert.match(HOOK, /const start = online\s*\? t\('Hello, this is StarkLLM\. I am a computer voice, not a person\. My answers come from an online AI service\.'\)\s*: t\('Hello, this is StarkLLM\. I am a computer voice, not a person\. I run on your computer\.'\)/);
  assert.doesNotMatch(START_ONLINE + SCREEN_ONLINE, /stays on this computer|run on your computer/);
  assert.doesNotMatch(SCREEN, /what you say|words/i, 'the part always shown claims only what is always true: the voice');
  assert.doesNotMatch(REMINDER, /stays|run on/, 'the reminder makes no claim about where the answer is made');
  for (const code of LANGUAGES) {
    const words = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    assert.ok(words[SCREEN_ONLINE].includes('{list}'), `${code}: the places are named`);
    assert.equal(words['Your words go to {provider} and the answer comes from there, like a typed message.'], undefined, `${code}: old text gone`);
    assert.equal(words['You are talking to a computer program (AI). What you say stays on this computer.'], undefined, `${code}: old text gone`);
  }
});

test('every name is set apart from the sentence around it, so right-to-left text keeps its order', () => {
  assert.equal(isolate('api.openai.com'), '\u2068api.openai.com\u2069');
  const places = onlineDestinations({ cloudHost: 'api.openai.com', imageCloudHost: 'ollama.com', webSearch: true });
  for (const code of LANGUAGES) {
    const words = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    const tr = (key) => words[key] || key;
    for (const key of [SCREEN_ONLINE, 'a web search service', 'the websites of the web task']) {
      assert.doesNotMatch(words[key], /[\u2066-\u2069]/, `${code}: the marks come from isolate(), not the text`);
    }
    const shown = words[SCREEN_ONLINE].replace('{list}', destinationList(places, tr, code));
    assert.equal(shown.match(/\u2068/g).length, 2, `${code}: one pair per host name`);
    assert.equal(shown.match(/\u2069/g).length, 2, code);
    assert.ok(shown.includes(isolate('api.openai.com')) && shown.includes(isolate('ollama.com')), code);
    assert.ok(shown.includes(words['a web search service']), `${code}: web search named`);
  }
});

test('the notice names every place on the internet the words can reach, each source on its own and each once', () => {
  const t = (key) => key;
  const names = (where) => onlineDestinations(where).map((p) => p.host || p.kind);
  assert.deepEqual(names({}), [], 'nothing leaves: no second part');
  assert.deepEqual(names({ cloudHost: null, cloudModel: false, compareCloud: false, imageCloudHost: null, webSearch: false, webTask: false }), []);
  assert.deepEqual(names({ cloudHost: 'api.openai.com' }), ['api.openai.com'], 'the online provider of the chat');
  assert.deepEqual(names({ cloudModel: true }), ['ollama.com'], "one of Ollama's cloud models for the chat");
  assert.deepEqual(names({ compareCloud: true }), ['ollama.com'], 'the cloud model of a comparison');
  assert.deepEqual(names({ imageCloudHost: 'ollama.com' }), ['ollama.com'], 'the cloud model that read the image');
  assert.deepEqual(names({ webSearch: true }), ['search'], 'web search');
  assert.deepEqual(names({ webTask: true }), ['task'], 'web tasks');
  assert.deepEqual(names({ cloudHost: 'api.openai.com', cloudModel: true, compareCloud: true, imageCloudHost: 'ollama.com', webSearch: true, webTask: true }),
    ['api.openai.com', 'ollama.com', 'search', 'task'], 'all of them, each place once');
  assert.equal(destinationList(onlineDestinations({ cloudHost: 'api.openai.com', webSearch: true, webTask: true }), t, 'en'),
    `${isolate('api.openai.com')}, a web search service, and the websites of the web task`);
  assert.equal(destinationList(onlineDestinations({ cloudModel: true }), t, 'de'), isolate('ollama.com'));
  // the spoken start says "online AI" only when an AI model on the internet makes the answer
  assert.equal(answerMadeOnline({ webSearch: true, webTask: true }), false);
  for (const where of [{ cloudHost: 'api.openai.com' }, { cloudModel: true }, { compareCloud: true }, { imageCloudHost: 'ollama.com' }]) {
    assert.equal(answerMadeOnline(where), true, JSON.stringify(where));
  }
});

test('the page hands every source to Talk: settings, comparison, image, web search, web tasks', () => {
  const inputBar = fs.readFileSync(new URL('../src/components/InputBar.jsx', import.meta.url), 'utf8');
  assert.match(inputBar, /compareCloud: Boolean\(compareModel\) && Boolean\(compareCloud\) && currentProvider\(\) === 'ollama'/);
  // the place the engine said, not the name: a cloud model copied under another name (ollama cp) counts
  const appSource = fs.readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.match(appSource, /compareCloud=\{Boolean\(compareModel\) && placeOf\(compareModel, modelPlaces\) === 'cloud'\}/);
  assert.match(appSource, /onPlaces: \(places\) => \{ setModelPlaces\(places\); setPlacesKnown\(true\); \},/);
  const hook = fs.readFileSync(new URL('../src/hooks/useInstalledModel.js', import.meta.url), 'utf8');
  assert.match(hook, /onPlaces\?\.\(placesOf\(data\.models\)\);/);
  assert.match(inputBar, /imageCloudHost: imageFollowUp \? imageFollowUpCloud \|\| null : null/);
  assert.match(inputBar, /webSearch: Boolean\(useWebSearch\) && !offline/);
  assert.match(inputBar, /webTask: Boolean\(useWebTask\) && Boolean\(webTaskAvailable\) && !offline/);
  const app = fs.readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /setImageFollowUp\(\{[^}]*answer: full, cloudHost: imageCloudHost \}\)/, 'the image follow-up remembers who read the image');
  assert.match(app, /imageFollowUpCloud=\{\(imageFollowUp && String\(imageFollowUp\.chatId\) === String\(activeChatId\) && imageFollowUp\.cloudHost\) \|\| ''\}/);
  assert.match(app, /compareModel && savedProvider === 'ollama'/, 'App compares only with Ollama, as the notice assumes');
});

test('no Talk text claims that everything stays on this computer: with an online AI the words leave it', () => {
  const inputBar = fs.readFileSync(new URL('../src/components/InputBar.jsx', import.meta.url), 'utf8');
  assert.ok(inputBar.includes("t('Talk with StarkLLM: hold a button and speak, and hear the answer. Your voice stays on this computer.')"));
  for (const source of [HOOK, PANEL, inputBar]) {
    assert.doesNotMatch(source, /Everything stays on this computer|What you say stays on this computer/);
  }
});

test('the tools of other apps the user connected are named when any is on', async () => {
  const { toolsOn } = await import('../src/utils/aiNotice.js');
  const t = (key) => key;
  const names = (where) => onlineDestinations(where).map((p) => p.host || p.kind);
  assert.deepEqual(names({ tools: true }), ['tools'], 'a local model with an MCP server or n8n turned on');
  assert.deepEqual(names({ tools: false }), []);
  assert.equal(destinationList(onlineDestinations({ tools: true }), t, 'en'), 'the tools you connected');
  assert.equal(answerMadeOnline({ tools: true }), false, 'a tool does not make the answer');
  assert.equal(toolsOn({ tools: [{ name: 'ext__notes__add' }] }), true);
  for (const none of [{ tools: [] }, {}, null, { tools: 'x' }]) assert.equal(toolsOn(none), false, JSON.stringify(none));
  const hook = fs.readFileSync(new URL('../src/hooks/useTalkMode.js', import.meta.url), 'utf8');
  // the same source and the same rule as App.jsx, which sends the tools with every question only with Ollama
  assert.match(hook, /if \(!bridge \|\| currentProvider\(\) !== 'ollama'\) \{ setTools\(false\); return; \}/);
  assert.match(hook, /bridge\.enabledTools\(\{ model: '' \}\)\)\.then\(\(answer\) => setTools\(toolsOn\(answer\)\)\)/);
  assert.match(hook, /const opened = \(\) => \{\s*lookTools\(\);/, 'looked up when the panel opens');
  assert.match(hook, /held\.current = true;\s*lookTools\(\);/, 'and again on every press');
  assert.match(hook, /const reachAll = \{ \.\.\.reach, tools \};/);
  const app = fs.readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /const r = await b\.enabledTools\(\{ model: effectiveModel \|\| '' \}\); extraTools = \(r && r\.tools\) \|\| \[\];/);
});

test('a chat model whose place the engine cannot tell is named as maybe online, on the safe side', () => {
  const t = (key) => key;
  const names = (where) => onlineDestinations(where).map((p) => p.host || p.kind);
  assert.deepEqual(names({ modelUnsure: true }), ['unsure']);
  assert.deepEqual(names({ modelUnsure: true, webSearch: true }), ['unsure', 'search'], 'the chat model first');
  assert.deepEqual(names({ modelUnsure: true, cloudHost: 'api.openai.com' }), ['api.openai.com'], 'a known place wins');
  assert.deepEqual(names({ modelUnsure: true, cloudModel: true }), ['ollama.com']);
  assert.equal(destinationList(onlineDestinations({ modelUnsure: true }), t, 'en'), 'an AI service that may be online');
  assert.equal(answerMadeOnline({ modelUnsure: true }), true, 'the spoken start does not say "on your computer" then');
  const inputBar = fs.readFileSync(new URL('../src/components/InputBar.jsx', import.meta.url), 'utf8');
  assert.match(inputBar, /modelUnsure: Boolean\(modelUnsure\) && currentProvider\(\) === 'ollama',/);
  const app = fs.readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /modelUnsure=\{placesKnown && modelPlace === 'unknown'\}/);
});

test('the new list texts are in every language', () => {
  for (const code of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'pt', 'tr', 'zh']) {
    const words = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    for (const key of ['the tools you connected', 'an AI service that may be online', 'Microphone on']) {
      assert.ok(words[key] && words[key] !== key, `${code}: ${key}`);
    }
  }
});

test('"Microphone on" stands right beside "Computer voice"', () => {
  const panel = fs.readFileSync(new URL('../src/components/TalkPanel.jsx', import.meta.url), 'utf8');
  assert.match(panel, /\{t\('Computer voice'\)\}<\/span>\}\s*\{micOn && <span className=\{styles\.mic\}><Mic size=\{14\} aria-hidden="true" \/>\{t\('Microphone on'\)\}<\/span>\}/);
});

test('a comparison model whose place the engine cannot tell is named as maybe online too', () => {
  const t = (key) => key;
  const names = (where) => onlineDestinations(where).map((p) => p.host || p.kind);
  assert.deepEqual(names({ compareUnsure: true }), ['unsure']);
  assert.deepEqual(names({ compareUnsure: true, modelUnsure: true }), ['unsure'], 'named once');
  assert.deepEqual(names({ compareUnsure: true, cloudHost: 'api.openai.com' }), ['unsure', 'api.openai.com']);
  assert.equal(destinationList(onlineDestinations({ compareUnsure: true }), t, 'en'), 'an AI service that may be online');
  assert.equal(answerMadeOnline({ compareUnsure: true }), true);
  const inputBar = fs.readFileSync(new URL('../src/components/InputBar.jsx', import.meta.url), 'utf8');
  assert.match(inputBar, /compareUnsure: Boolean\(compareModel\) && Boolean\(compareUnsure\) && currentProvider\(\) === 'ollama',/);
  const app = fs.readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /compareUnsure=\{Boolean\(compareModel\) && placesKnown && placeOf\(compareModel, modelPlaces\) === 'unknown'\}/);
});

test('"not asked yet" is not the engine\'s "unknown": a local model is not named online once the engine has said it', async () => {
  const { PLACE_WAIT_MS } = await import('../src/utils/aiNotice.js');
  const names = (where) => onlineDestinations(where).map((p) => p.host || p.kind);
  // before the engine answers: careful (maybe online); after it: only what it said
  assert.deepEqual(names({ placePending: true }), ['unsure']);
  assert.deepEqual(names({ placePending: false, modelUnsure: false }), [], 'a local model');
  assert.equal(answerMadeOnline({ placePending: true }), true);
  assert.deepEqual(names({ placePending: true, cloudModel: true }), ['ollama.com'], 'a cloud name is known at once');
  const app = fs.readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /onPlaces: \(places\) => \{ setModelPlaces\(places\); setPlacesKnown\(true\); \}/);
  assert.match(app, /modelUnsure=\{placesKnown && modelPlace === 'unknown'\}/);
  assert.match(app, /placePending=\{!placesKnown && modelPlace !== 'cloud'\}/);
  // the opening sentence waits for the engine's answer (at most PLACE_WAIT_MS), then says it once, rightly
  assert.equal(PLACE_WAIT_MS, 3000);
  const hook = fs.readFileSync(new URL('../src/hooks/useTalkMode.js', import.meta.url), 'utf8');
  const say = hook.slice(hook.indexOf('const sayNotice'), hook.indexOf('const speakAnswer'));
  assert.match(say, /for \(let waited = 0; shown\.current\.reach\.placePending && waited < PLACE_WAIT_MS; waited \+= 100\)/);
  assert.match(say, /if \(closings\.current !== mine\) return;/, 'no sentence after the panel was closed meanwhile');
  assert.ok(say.indexOf('PLACE_WAIT_MS') < say.indexOf('const online = answerMadeOnline'), 'decided after the wait');
});

test('Line D review: Japanese and Chinese wording of the notice sentence', () => {
  const ja = JSON.parse(fs.readFileSync(new URL('../src/i18n/ja.json', import.meta.url), 'utf8'));
  const zh = JSON.parse(fs.readFileSync(new URL('../src/i18n/zh.json', import.meta.url), 'utf8'));
  const key = 'Your words go to {list} and the answers come from there.';
  assert.ok(!ja[key].includes('あなた'), 'no "you" pronoun in Japanese app texts');
  assert.ok(ja[key].includes('{list}') && zh[key].includes('{list}'));
  assert.ok(!zh[key].includes('话语'));
});
