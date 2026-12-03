// Cookie banners in web tasks: the setting with its three choices, the card "Ask me each time" and the hand-over of a
// banner without a button for "only necessary" are in every language.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { reduceWebTask, initialWebTask } from '../src/utils/webTask.js';

const dict = (code) => JSON.parse(readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
const src = (name) => readFileSync(new URL(`../src/components/${name}`, import.meta.url), 'utf8');
const CODES = ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja'];
const TEXTS = [
  'Cookie banners in web tasks',
  'What StarkLLM chooses when a website shows a cookie banner during a web task. If a banner has no button for only the necessary cookies, StarkLLM hands it to you and never accepts it for you.',
  'Only necessary (default)', 'Ask me each time', 'Accept all', 'Only necessary', 'Leave the banner',
  'The website {site} shows a cookie banner. What should StarkLLM choose?',
  'This banner has no button for only the necessary cookies. If you choose that, the banner is yours to answer in the StarkLLM browser window.',
  'The cookie banner of this website has no button for only the necessary cookies. StarkLLM does not accept cookies for you. Please answer the banner yourself in the StarkLLM browser window, then press Continue.',
];

test('the texts about cookie banners are translated in all nine languages, with their placeholders', () => {
  for (const code of CODES) {
    const d = dict(code);
    for (const text of TEXTS) {
      assert.ok(d[text] && d[text] !== text, `${code}: ${text}`);
      for (const p of text.match(/\{\w+\}/g) || []) assert.ok(d[text].includes(p), `${code}: ${p} in ${text}`);
    }
  }
});

test('the texts are the ones the pages show', () => {
  const all = src('PrivacyPanel.jsx') + src('WebTaskCard.jsx');
  for (const text of TEXTS) assert.ok(all.includes(`t('${text}'`), text);
});

test('the settings page offers the three choices, "only necessary" first, and stores the choice in the desktop app', () => {
  const panel = src('PrivacyPanel.jsx');
  const order = ['necessary', 'ask', 'accept'].map((v) => panel.indexOf(`['${v}', t(`));
  assert.ok(order.every((n) => n > 0) && order[0] < order[1] && order[1] < order[2]);
  assert.match(panel, /useState\('necessary'\)/);
  assert.match(panel, /setCookies\(value\)/);
});

test('the question about a banner reaches the card with what it needs, and each button answers it', () => {
  const s = reduceWebTask({ ...initialWebTask('t'), status: 'running' }, { type: 'ask', qid: 'q1', ask: 'cookies', text: 'news.example', url: 'https://news.example/', extra: { decline: false } });
  assert.equal(s.ask.kind, 'cookies');
  assert.equal(s.ask.text, 'news.example');
  assert.deepEqual(s.ask.extra, { decline: false });
  const card = src('WebTaskCard.jsx');
  const part = card.slice(card.indexOf("ask.kind === 'cookies'"), card.indexOf("ask.kind === 'handoff'"));
  assert.match(part, /ok: true, choice: 'necessary'/);
  assert.match(part, /ok: true, choice: 'accept'/);
  assert.match(part, /ok: false/);
  assert.match(part, /!x\.decline/);
});
