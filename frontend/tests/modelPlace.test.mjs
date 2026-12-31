// The mark "Cloud" next to a model that runs on Ollama's servers (utils/modelPlace.js, components/CloudMark.jsx): shown
// wherever models are listed or picked; a model whose place the engine did not say gets no mark and is not called local.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
import { cloudName, placeOf, placesOf, withPlace } from '../src/utils/modelPlace.js';
import { macWords } from '../src/i18n/thisComputer.js';
import { appSource } from './appSource.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const src = path.join(here, '..', 'src');
const read = (f) => fs.readFileSync(path.join(src, f), 'utf8').replace(/\r\n/g, '\n');
const HINT = "Runs on Ollama's servers, not on this computer";
const TEXTS = [HINT, "It answers in the chat and runs on Ollama's servers, not on this computer.", 'It answers in the chat.'];

test('the place of a model is what the engine said, and unknown when it said nothing', () => {
  const places = { 'qwen3:4b': 'local', 'copy:latest': 'cloud', 'big:latest': 'unknown', 'odd:latest': 'somewhere' };
  assert.equal(placeOf('qwen3:4b', places), 'local');
  assert.equal(placeOf('copy:latest', places), 'cloud');       // a cloud model under another name (ollama cp)
  assert.equal(placeOf('copy', places), 'cloud');              // no tag means :latest
  assert.equal(placeOf('COPY:latest', places), 'cloud');
  assert.equal(placeOf('big:latest', places), 'unknown');
  assert.equal(placeOf('odd:latest', places), 'unknown');      // a word this page does not know is not "local"
  // nothing said: an older engine, a list that did not load, a model that is not installed
  for (const none of [undefined, null, {}, [], 'local']) {
    assert.equal(placeOf('qwen3:4b', none), 'unknown');
    assert.equal(placeOf('glm-5:cloud', none), 'cloud');       // the name says it
  }
  assert.equal(placeOf('', places), 'unknown');
  assert.equal(placeOf(undefined, places), 'unknown');
  // a cloud name stays "cloud" whatever a list says
  assert.equal(placeOf('glm-5:cloud', { 'glm-5:cloud': 'local' }), 'cloud');
});

test('the name check is the one of the desktop app and of the engine', () => {
  const desktop = createRequire(import.meta.url)('../../desktop/model-host.js');
  const names = ['glm-5:cloud', 'gpt-oss:120b-cloud', 'user/glm-5:cloud', 'qwen3:4b', 'cloudy:7b', 'my-cloud-notes:latest',
    'hf.co/user/model:Q4', 'copy:latest', '', 'CLOUD', 'x:Cloud'];
  for (const n of names) assert.equal(cloudName(n), desktop.cloudName(n), n);
  assert.equal(cloudName('glm-5:cloud'), true);
  assert.equal(cloudName('qwen3:4b'), false);
  assert.equal(cloudName('cloudy:7b'), false);
  const engine = fs.readFileSync(path.join(here, '..', '..', 'backend', 'app', 'core', 'netguard.py'), 'utf8');
  assert.match(engine, /n\.endswith\(":cloud"\) or n\.endswith\("-cloud"\) or ":cloud" in n\.split\("\/"\)\[-1\] or "-cloud" in n\.split\(":"\)\[-1\]/);
});

test('the places of the detailed list; a line of a list names the cloud', () => {
  assert.deepEqual(placesOf([{ name: 'a:1', place: 'local' }, { name: 'b:1', place: 'cloud' }, { name: 'c:1' }, { name: 'd:1', place: 'x' }, null, 'e']),
    { 'a:1': 'local', 'b:1': 'cloud' });
  assert.deepEqual(placesOf(undefined), {});
  assert.equal(withPlace('glm-5:cloud', 'cloud', 'Cloud'), 'glm-5:cloud \u00b7 Cloud');
  assert.equal(withPlace('qwen3:4b', 'local', 'Cloud'), 'qwen3:4b');
  assert.equal(withPlace('qwen3:4b', 'unknown', 'Cloud'), 'qwen3:4b');
});

test('the mark shows only for a cloud model, with its explanation for mouse, keyboard and screen reader', () => {
  const mark = read('components/CloudMark.jsx');
  assert.match(mark, /if \(place !== 'cloud'\) return null;/);
  assert.ok(mark.includes(`t("${HINT}")`));
  assert.match(mark, /t\('Cloud'\)/);
  assert.match(mark, /tabIndex=\{0\} title=\{hint\} aria-describedby=\{id\}/);
});

test('every place that lists or picks models shows the mark', () => {
  const settings = read('components/SettingsAnswers.jsx');
  assert.match(settings, /withPlace\(.*placeOf\(m, gen\.places\), t\('Cloud'\)\)/);
  assert.match(settings, /<option key=\{m\} value=\{m\}>\{line\(m\)\}<\/option>/);
  assert.match(settings, /<option value=\{gen\.model\}>\{line\(gen\.model\)\}<\/option>/);
  const chips = read('components/ModeChips.jsx');
  assert.match(chips, /withPlace\(m, placeOf\(m, modelPlaces\), t\('Cloud'\)\)/);
  assert.match(chips, /<CloudMark place=\{placeOf\(chip\.model, modelPlaces\)\} \/>/);
  assert.match(read('components/InputBar.jsx'), /setModelPlaces\(j\.places \|\| \{\}\)/);
  assert.match(read('components/InputBar.jsx'), /modelPlaces=\{modelPlaces\}/);
  assert.match(read('components/ModelHubModal.jsx'), /<CloudMark place=\{placeOf\(m\.name, \{ \[m\.name\]: m\.place \}\)\} \/>/);
  assert.match(read('components/SystemStatusWidget.jsx'), /\{m\}<CloudMark place=\{placeOf\(m, data\.model_places\)\} \/>/);
  assert.match(read('components/Sidebar.jsx'), /modelPlace === 'cloud' && .*<CloudMark place="cloud" \/>/);
  const app = read('App.jsx');
  assert.match(app, /onPlace: setModelPlace/);
  assert.match(app, /modelPlace=\{modelPlace\}/);
  assert.match(app, /cloudModel=\{modelPlace === 'cloud'\}/);
  assert.match(read('hooks/useGeneration.js'), /if \(d\?\.places\) setPlaces\(d\.places\)/);
});

test('Settings says "runs on this computer" only for a model the engine called local', () => {
  const settings = read('components/SettingsAnswers.jsx');
  const where = settings.slice(settings.indexOf('const where ='), settings.indexOf('const line ='));
  assert.match(where, /gen\.place === 'cloud' \? <>\{t\("It answers in the chat and runs on Ollama's servers, not on this computer\."\)\}<CloudMark place="cloud" \/><\/>/);
  assert.match(where, /gen\.place === 'local' \? t\('It answers in the chat and runs on this computer\.'\) : t\('It answers in the chat\.'\)/);
  assert.equal(settings.split("t('It answers in the chat and runs on this computer.')").length, 2, 'said in one place only');
  assert.match(settings, /hint=\{where\}/);
  // with an online AI provider the place of an Ollama model is not claimed at all
  assert.match(read('hooks/useGeneration.js'), /place: online\.provider === 'ollama' \? placeOf\(shown\.model, places\) : 'unknown'/);
});

test('the chat box says it while the chat uses a cloud model of Ollama', () => {
  const bar = read('components/InputBar.jsx');
  const at = bar.indexOf('{!cloudHost && cloudModel && (');
  assert.ok(at > 0);
  const badge = bar.slice(at, bar.indexOf('{pendingImage && ('));
  assert.ok(badge.includes(`title={t("${HINT}")}`));
  assert.match(badge, /t\('Cloud: \{host\} receives your question and document passages', \{ host: 'ollama\.com' \}\)/);
  const hook = read('hooks/useInstalledModel.js');
  assert.match(hook, /onPlace\?\.\(ollama \? placeOf\(model, \{\}\) : 'unknown'\)/);
  assert.match(hook, /onPlace\?\.\(placeOf\(model, placesOf\(data\.models\)\)\)/);
});

test('the texts exist in every language, name Ollama, and say computer also on a Mac', () => {
  const dir = path.join(src, 'i18n');
  const codes = fs.readdirSync(dir).filter((f) => /^[a-z]{2}\.json$/.test(f)).map((f) => f.replace('.json', ''));
  assert.deepEqual(codes.sort(), ['ar', 'de', 'es', 'fa', 'fr', 'hi', 'id', 'it', 'ja', 'pt', 'ru', 'tr', 'zh']);
  for (const code of codes) {
    const texts = JSON.parse(fs.readFileSync(path.join(dir, `${code}.json`), 'utf8'));
    for (const key of TEXTS) assert.ok(texts[key] && texts[key].trim(), `${code}: ${key}`);
    assert.ok(texts[TEXTS[0]].includes('Ollama') && texts[TEXTS[1]].includes('Ollama'), code);
    assert.ok(texts.Cloud && texts.Cloud.trim(), `${code}: Cloud`);
    // the long sentence starts like the short one it replaces, so the row reads the same in each state
    assert.ok(texts[TEXTS[1]].startsWith(texts[TEXTS[2]].replace(/[.\u3002\u0964]$/, '').replace(/\u307e\u3059$/, '')), code);
  }
  assert.equal(macWords(HINT), "Runs on Ollama's servers, not on this computer");
});

test('the line under an answer comes from the engine, in the chat, for a picture, and when a chat is opened again', () => {
  const app = appSource();
  assert.match(app, /const cloudHostHeader = response\.headers\.get\('X-Cloud-Provider'\) \|\| null;/);
  assert.match(app, /const imageCloudHost = res\.headers\.get\('X-Cloud-Provider'\) \|\| null;/);
  assert.match(app, /\.\.\.\(full && imageCloudHost \? \{ cloudHost: imageCloudHost \} : \{\}\)/);
  assert.match(app, /cloudHost: m\.sources\.cloud \|\| null,/);
  const chat = read('components/ChatArea.jsx');
  assert.match(chat, /\{msg\.cloudHost && \(/);
  assert.match(chat, /t\('Answered by \{host\} \(cloud\)', \{ host: isolate\(msg\.cloudHost\) \}\)/);
  // the engine names the computer for a cloud model of Ollama too (llm_service.answer_host)
  const engine = fs.readFileSync(path.join(here, '..', '..', 'backend', 'app', 'api', 'chat.py'), 'utf8');
  assert.match(engine, /ct\.cloud = await asyncio\.to_thread\(answer_host, req\.provider or "ollama", req\.base_url, ct\.model_name\) or ""/);
  assert.doesNotMatch(engine, /\bcloud_host\(/);
});
