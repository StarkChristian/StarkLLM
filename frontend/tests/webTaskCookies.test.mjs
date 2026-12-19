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
  'The first time a web task meets a cookie banner, StarkLLM asks you once and remembers your answer for all websites. Here you can see and change it. If a banner has no button that fits your choice, StarkLLM hands it to you.',
  'Accept', 'Only necessary', 'Not decided yet (StarkLLM asks at the next cookie banner)',
  'The website {site} shows a cookie banner. Do you accept cookies, or only the necessary ones?',
  'Your choice is remembered for all websites from now on. You can change it under Settings › Privacy and permissions.',
  'This banner has no button for only the necessary cookies. If you choose that, the banner is yours to answer in the Lucy by StarkLLM window.',
  'The cookie banner of this website has no button that fits your choice for cookies. Please answer the banner yourself in the Lucy by StarkLLM window, then press Continue.',
];
// the texts of the first version of this setting are gone
const GONE = ['Only necessary (default)', 'Ask me each time', 'Leave the banner', 'The website {site} shows a cookie banner. What should StarkLLM choose?'];

test('the texts about cookie banners are translated in all nine languages, with their placeholders', () => {
  for (const code of CODES) {
    const d = dict(code);
    for (const text of TEXTS) {
      assert.ok(d[text] && d[text] !== text, `${code}: ${text}`);
      for (const p of text.match(/\{\w+\}/g) || []) assert.ok(d[text].includes(p), `${code}: ${p} in ${text}`);
    }
    for (const text of GONE) assert.ok(!(text in d), `${code}: ${text}`);
    // the card names the place in the settings as the settings page itself does
    assert.ok(d[TEXTS[6]].includes(d['Privacy and permissions']), `${code}: the name of the settings page`);
  }
});

test('the texts are the ones the pages show', () => {
  const all = src('PrivacyPanel.jsx') + src('WebTaskCard.jsx');
  for (const text of TEXTS) assert.ok(all.includes(`t('${text}'`), text);
});

test('the settings page shows the stored choice and changes it: accept, only necessary, or not decided yet', () => {
  const panel = src('PrivacyPanel.jsx');
  const order = ["['accept', t('Accept')]", "['necessary', t('Only necessary')]", "['', t('Not decided yet (StarkLLM asks at the next cookie banner)')]"].map((v) => panel.indexOf(v));
  assert.ok(order.every((n) => n > 0) && order[0] < order[1] && order[1] < order[2]);
  // nothing is chosen for the user before the first banner
  assert.match(panel, /\[cookieChoice, setCookieChoice\] = useState\(''\)/);
  assert.match(panel, /checked=\{cookieChoice === value\}/);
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
  // two answers, accept or only necessary, and the card says that the answer is remembered
  assert.doesNotMatch(part, /ok: false/);
  assert.match(part, /Your choice is remembered for all websites from now on/);
  assert.match(part, /!x\.decline/);
});
