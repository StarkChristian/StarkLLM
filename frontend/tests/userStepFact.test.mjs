// A web task that stopped at a step that is always the user's (desktop/webtask-userstep.js): paying, buying, moving
// money. The answer says it first, in the user's language (utils/webTaskText.js).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

// webTaskText.js without the i18n module (its import resolves a folder, which plain node does not)
const T = "const t = (x, v = {}) => x.replace(/[{](.+?)[}]/g, (m, k) => v[k]);";
let code = readFileSync(new URL('../src/utils/webTaskText.js', import.meta.url), 'utf8');
for (const [from, to] of [["import { t } from '../i18n';", T], ["import { list } from './locale';", "const list = (a) => a.join(', ');"]]) {
  assert.ok(code.includes(from), from);
  code = code.replace(from, to);
}
const { webTaskFactLines, webTaskFactParts } = await import('data:text/javascript;base64,' + Buffer.from(code).toString('base64'));
const tr = (key, vars = {}) => key.replace(/\{(\w+)\}/g, (_, k) => vars[k]);

test('the user step is the first line, above the answer, with the button as the page named it', () => {
  const facts = { userStep: { text: 'Buy now' }, injection: true };
  const lines = webTaskFactLines(facts, tr);
  assert.match(lines[0], /^Lucy stopped before a step you do yourself: .*Buy now.*\. Paying, buying, money transfers and signing in are always your own steps\.$/);
  const parts = webTaskFactParts(facts, tr);
  assert.match(parts.above, /Lucy stopped before a step you do yourself/);
  assert.equal(parts.above.split('\n\n').filter(Boolean).length, 2, 'the user step and the injection warning are above the answer');
});

test('no user step, or one without text: no line', () => {
  assert.deepEqual(webTaskFactLines({ userStep: { text: '' } }, tr), []);
  assert.deepEqual(webTaskFactLines({ userStep: 'Buy now' }, tr), []);
  assert.equal(webTaskFactParts({}, tr).above, '');
});

test('a step without a name of its own (Enter, a button without a name): the sentence without it, no English word', () => {
  for (const kind of ['enter', 'unnamed']) {
    const lines = webTaskFactLines({ userStep: { text: '', kind } }, tr);
    assert.deepEqual(lines, ['Lucy stopped before a step you do yourself. Paying, buying, money transfers and signing in are always your own steps.'], kind);
    assert.ok(!/Enter|without a name/.test(lines[0]), kind);
  }
});
