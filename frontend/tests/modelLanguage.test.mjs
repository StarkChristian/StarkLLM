// Models and the user's language: what the Model Hub offers, and the hint above the chat that is shown once.
import test from 'node:test';
import assert from 'node:assert/strict';
import { chatLanguage, firstHint, splitByLanguage } from '../src/utils/modelLanguage.js';
import { largerFittingCurrent } from '../src/utils/modelFit.js';

const store = () => {
  const data = {};
  return { getItem: (k) => data[k] ?? null, setItem: (k, v) => { data[k] = v; } };
};

test('models that are poor in the language stand apart; nothing installed, recommended or unmeasured does', () => {
  const { offered, poor } = splitByLanguage([
    { name: 'good', language_grade: 'good' },
    { name: 'usable', language_grade: 'usable' },
    { name: 'never measured', language_grade: 'unknown' },
    { name: 'an older engine', },
    { name: 'poor', language_grade: 'poor' },
    { name: 'poor but here', language_grade: 'poor', is_installed: true },
    { name: 'poor but the best there is', language_grade: 'poor', recommended: 'text' },
  ]);
  assert.deepEqual(poor.map((m) => m.name), ['poor']);
  assert.equal(offered.length, 6);
});

test('the language of the chat is that of its newest answer, before the first one that of the app', () => {
  assert.equal(chatLanguage([], 'de'), 'de');
  assert.equal(chatLanguage([{ role: 'user' }, { answerLanguage: 'fa' }, { role: 'user' }], 'de'), 'fa');
  assert.equal(chatLanguage([{ answerLanguage: 'fa' }, { answerLanguage: 'en' }], 'de'), 'en');
});

test('the hint comes once for a model and a language, also after a restart', () => {
  const s = store();
  assert.equal(firstHint(s, 'm:8b', 'fa'), true);
  assert.equal(firstHint(s, 'm:8b', 'fa'), false);
  assert.equal(firstHint(s, 'm:8b', 'ar'), true);
  assert.equal(firstHint(s, 'n:4b', 'fa'), true);
  s.setItem('starkllm_language_hints', 'broken');
  assert.equal(firstHint(s, 'm:8b', 'fa'), true);
});

test('a larger model that is poor in the language is not praised as the one to keep', () => {
  const rec = { text: { name: 'small:4b', need_bytes: 4e9 } };
  const mine = { name: 'large:14b', fit: { fit: 'good', need_bytes: 11e9 } };
  assert.equal(largerFittingCurrent(rec, mine), 'large:14b');
  assert.equal(largerFittingCurrent(rec, { ...mine, grade: 'poor' }), null);
});
