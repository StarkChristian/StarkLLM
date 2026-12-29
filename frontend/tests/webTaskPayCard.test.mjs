// Owner's rule: paying, buying, transfers and signing in are always the user's own steps, also after a yes. When
// StarkLLM is unsure whether a click pays (desktop/webtask-userstep.js marks the question with extra.pay), the card says
// so, says that paying is always the user's own step, and says to press "Do not allow" and do such a step yourself. The buttons keep
// their names, so the guide stays right.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (rel) => readFileSync(new URL(`../src/${rel}`, import.meta.url), 'utf8');
// the web task's confirm card is drawn by AgentConfirmCard.jsx (WebTaskConfirm), called from WebTaskCard.jsx
const card = read('components/WebTaskCard.jsx') + read('components/AgentConfirmCard.jsx');
const K1 = 'StarkLLM wants to click “{label}”. This click might pay, buy or sign in.';
const K2 = 'StarkLLM wants to click a button without a name. This click might pay, buy or sign in.';
const K3 = 'StarkLLM wants to type this text into a field and press Enter. This might pay, buy or sign in.';
const NEVER = 'Paying is always your own step. If this pays, buys or signs in, press “Do not allow” and do it yourself.';

test('a card about a step that might pay says that paying is the user\'s own step and that the user presses "Do not allow"', () => {
  assert.ok(card.includes(`{x.pay && <p className={styles.warn}>{t('${NEVER}')}</p>}`), 'every such card');
  for (const k of [K1, K2, K3]) assert.ok(card.includes(`t('${k}'`), k);
  // a question StarkLLM asks only because the step might pay says so; a question about booking or sending keeps its text
  assert.match(card, /x\.pay === 'ask' && \(!x\.how \|\| x\.how === 'enter' \|\| x\.how === 'unnamed'\)/);
  // the buttons keep their names
  assert.ok(card.includes("t('Do not allow')") && card.includes("t('Allow this click')"));
});

test('the card texts are in every language, and the button named in it is the button of that language', () => {
  for (const code of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'pt', 'tr', 'zh']) {
    const d = JSON.parse(read(`i18n/${code}.json`));
    for (const k of [K1, K2, K3, NEVER]) assert.ok(d[k] && d[k] !== k, `${code}: ${k}`);
    assert.ok(d[K1].includes('{label}'), `${code}: label`);
    assert.ok(d[NEVER].includes(d['Do not allow']), `${code}: "${d['Do not allow']}" in the sentence`);
  }
});

test('the web-task line under the input says the task stops when it recognizes such a step, in every language', () => {
  const START = 'StarkLLM opens its own browser, Lucy by StarkLLM, and works on websites. It asks you before booking or sending anything. Paying, buying, money transfers and signing in are always your own steps: the task stops when it recognizes one.';
  assert.ok(read('components/InputBar.jsx').includes(`{t('${START}')}`));
  for (const code of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'pt', 'tr', 'zh']) {
    const d = JSON.parse(read(`i18n/${code}.json`));
    assert.ok(d[START] && d[START] !== START, `${code}: start line`);
  }
});
