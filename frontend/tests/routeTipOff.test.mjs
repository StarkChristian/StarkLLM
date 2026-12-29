// "Don't show again" under the tip about a better model for the language of the message (components/RouteTipOff.jsx;
// engine: backend/app/services/model_route.py, api/chat_context.py).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (f) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');

test('the choice is offered under the newest answer when the engine says it holds the tip that comes back', () => {
  assert.match(read('components/AnswerOffers.jsx'), /<RouteTipOff token=\{token\} answer=\{answer\} \/>/);
  const card = read('components/RouteTipOff.jsx');
  assert.match(card, /fetch\('\/api\/v1\/chat\/route-tip', \{ method: 'POST'/);
  assert.match(card, /if \(live && d\.offer\) setState\('offer'\)/);
  assert.match(card, /if \(!state\) return null;/);
});

test('the setting is written only by the button, and nothing is downloaded from here', () => {
  const card = read('components/RouteTipOff.jsx');
  const put = card.indexOf("'/api/v1/chat/route-tips'");
  assert.ok(put > card.indexOf('const off = async'), 'written only in "Don\'t show again"');
  assert.equal(card.split('/api/v1/chat/route-tips\'').length, 2);
  assert.match(card, /JSON\.stringify\(\{ show: false \}\)/);
  assert.doesNotMatch(card, /\/models\/pull|\/api\/pull|download\(/i);
});

test('its texts are in every language of the app', () => {
  const card = read('components/RouteTipOff.jsx');
  const keys = [...card.matchAll(/\bt\('([^']+)'\)|\bt\("([^"]+)"\)/g)].map((m) => m[1] || m[2]);
  assert.deepEqual(keys.sort(), ["Don't show again", 'Saved', 'This could not be saved. Please try again.']);
  for (const code of ['ar', 'de', 'es', 'fa', 'fr', 'hi', 'id', 'it', 'ja', 'pt', 'ru', 'tr', 'zh']) {
    const texts = JSON.parse(read(`i18n/${code}.json`));
    for (const key of keys) assert.ok(texts[key], `${code}: ${key}`);
  }
});

test('Settings > Answers turns the tip back on, next to the switch for the model by language', () => {
  const page = read('components/SettingsAnswers.jsx');
  const routing = page.indexOf('id="model-by-language"');
  const tip = page.indexOf('id="model-tip"');
  assert.ok(routing > 0 && tip > routing && tip - routing < 600, 'right after the routing switch');
  assert.match(page, /<Switch checked=\{prefs\.route_tips !== false\} onChange=\{\(on\) => chatValue\('model-tip', \{ route_tips: on \}, true\)\}/);
  assert.match(read('utils/settingsRegister.js'), /\{ id: 'model-tip', page: 'answers', old: 'model' \}/);
});
