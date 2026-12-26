// 2.7.2: what the desktop app found when it compared the answer of a web task with the page stands under the answer; the
// step line and the end message of a press that did not arrive, and the note of a cut PDF file, are in every language.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { reduceWebTask, initialWebTask } from '../src/utils/webTask.js';

// the modules with a t() that gives the English text back (as the app does in English), without the app's dictionaries
const T = "const t = (x, v = {}) => x.replace(/[{](.+?)[}]/g, (m, k) => v[k]);";
const load = (name, swaps) => {
  let src = readFileSync(new URL(`../src/utils/${name}`, import.meta.url), 'utf8');
  for (const [from, to] of swaps) { assert.ok(src.includes(from), from); src = src.replace(from, to); }
  return import('data:text/javascript;base64,' + Buffer.from(src).toString('base64'));
};
const { webTaskErrorText, webTaskFactLines } = await load('webTaskText.js', [["import { t } from '../i18n';", T], ["import { list } from './locale';", "const list = (a) => a.join(', ');"]]);
const { engineText } = await load('engineTexts.js', [["import { t } from '../i18n';", T]]);

const dict = (code) => JSON.parse(readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
const CODES = ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja'];
const LOST = 'the click did not reach the page and nothing was pressed; the browser window may be covered or minimised';
const ENDED = 'A click did not reach the page twice, so nothing was pressed and the task was ended. The StarkLLM browser window may be covered or minimised: show it and start the task again.';
const ENDED_SHOWN = 'A click did not reach the page twice, so nothing was pressed and the task was ended. The Lucy by StarkLLM window may be covered or minimised: show it and start the task again.';
const CUT = 'This PDF file is incomplete or damaged: its end is missing. Please get the file again.';
const NEW = [LOST, ENDED_SHOWN, CUT,
  'Check this: the page shows {shown} as the billing period, and the answer names another one.',
  'Ticked by the page itself and still ticked: {items}.',
  'Sent in this task with your yes: {items}.',
  'Not in the basket, because it is not ticked on the page: {items}.',
  'You worked in the browser window yourself during this task: StarkLLM does not know whether something was sent there.',
  'The fields of the page hold:',
  '(filled in by you, not shown here)'];

test('the answer of a task keeps what the app found, and the lines name it', () => {
  const facts = { period: ['Pay monthly'], extras: ['Premium support 4,99 €'], sent: ['Send'] };
  const state = reduceWebTask(initialWebTask('x'), { type: 'answer', text: 'Yearly.', facts });
  assert.deepEqual(state.facts, facts);
  assert.equal(reduceWebTask(initialWebTask('x'), { type: 'answer', text: 'ok' }).facts, null);
  const lines = webTaskFactLines(facts);
  assert.equal(lines.length, 3);
  assert.match(lines[0], /“Pay monthly”/);
  assert.match(lines[1], /“Premium support 4,99 €”/);
  assert.match(lines[2], /“Send”/);
  assert.equal(webTaskFactLines({ sent: 'unknown' }).length, 1);
  // 2.7.2 (W2): an extra the answer lists although it is not ticked
  const absent = webTaskFactLines({ notIn: ['PrintPlus 4,90 €'], sent: ['Send'] });
  assert.equal(absent.length, 2);
  assert.match(absent[0], /^Not in the basket, because it is not ticked on the page: “PrintPlus 4,90 €”\.$/);
  assert.deepEqual(webTaskFactLines({ notIn: 'x' }), []);
  assert.deepEqual(webTaskFactLines(null), []);
  assert.deepEqual(webTaskFactLines({}), []);
  assert.deepEqual(webTaskFactLines({ period: 'x', extras: [3, ''], sent: [] }), []);
});

test('a text of the page in such a line cannot become a link or formatting', () => {
  const [line] = webTaskFactLines({ extras: ['[Free gift](https://evil.example) **now** `x` <b>'] });
  assert.ok(!/[\[\]()<>*`]/.test(line.replace(/[“”]/g, '')), line);
  assert.match(line, /Free gifthttps:\/\/evil\.example now x b/);
});

test('the step line and the end message of a press that did not arrive are known texts', () => {
  const source = readFileSync(new URL('../src/utils/webTaskText.js', import.meta.url), 'utf8');
  assert.ok(source.includes(`tr('${LOST}')`) && source.includes(`tr('${ENDED_SHOWN}')`)); // tr: the task's language (F10)
  assert.equal(webTaskErrorText(LOST), LOST);       // English stays English
  assert.equal(webTaskErrorText(ENDED), ENDED_SHOWN);
  assert.equal(engineText(CUT), CUT);
  assert.ok(readFileSync(new URL('../src/utils/engineTexts.js', import.meta.url), 'utf8').includes(`t('${CUT}')`));
});

for (const code of CODES) {
  test(`${code}: the new texts are translated, with their places`, () => {
    const d = dict(code);
    for (const key of NEW) {
      assert.ok(typeof d[key] === 'string' && d[key] && d[key] !== key, `${code}: ${key}`);
      assert.deepEqual((d[key].match(/\{\w+\}/g) || []).sort(), (key.match(/\{\w+\}/g) || []).sort(), `${code}: ${key}`);
    }
    // the sentences that were shown in English on the MSI (fa, ar, tr, ja, zh)
    assert.ok(!/did not|covered|minimi[sz]ed/i.test(d[LOST] + d[ENDED_SHOWN]), code);
  });
}

test('the question before sending shows the fields of the page', () => {
  const card = readFileSync(new URL('../src/components/AgentConfirmCard.jsx', import.meta.url), 'utf8');
  assert.match(card, /x\.sends\.map\(\(f\) => `\$\{shown\(f\.label\)\}: \$\{f\.filled \? t\('\(filled in by you, not shown here\)'\) : shown\(f\.value\)\}`\)/);
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /state\.answer \+ found \+ pageLink/);
});
