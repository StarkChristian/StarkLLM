import { test } from 'node:test';
import assert from 'node:assert/strict';
import { recipeInfo, parseRecipeHeader, recipeError, shownFiles } from '../src/utils/recipes.js';

const RAW = {
  task: ' monthly report ', step: 'steps/monthly-report.md', recipe_files: ['STARK.md', 'GUIDE.md', 3],
  read: ['notes-2026-10.md', 'expenses.csv', ''], read_more: 2, not_touched: 3, documents: 6, context_tokens: 812.4,
  numbers: [{ label: 'Sum of "amount"', value: '1340.00', error: null, groups: [{ key: 'office', value: '1250.10' }, null] },
    { label: 'sum(price) from expenses.csv', value: null, error: 'column_not_found', groups: [] }, { value: '1' }],
  progress: ' - 2026-12-02: Monthly report ',
};

test('what an answer with a recipe read is cleaned the same from the header and from a saved answer', () => {
  const info = recipeInfo(RAW);
  assert.equal(info.task, 'monthly report');
  assert.deepEqual(info.recipeFiles, ['STARK.md', 'GUIDE.md']);
  assert.deepEqual(info.read, ['notes-2026-10.md', 'expenses.csv']);
  assert.equal(info.notTouched, 3);
  assert.equal(info.contextTokens, 812);
  assert.deepEqual(info.numbers, [
    { label: 'Sum of "amount"', value: '1340.00', error: null, groups: [{ key: 'office', value: '1250.10' }] },
    { label: 'sum(price) from expenses.csv', value: null, error: 'column_not_found', groups: [] },
  ]);
  assert.equal(info.progress, '- 2026-12-02: Monthly report');
  assert.deepEqual(parseRecipeHeader(encodeURIComponent(JSON.stringify(RAW))), info);
});

test('an answer without a recipe, or a broken header, shows nothing', () => {
  for (const v of [null, undefined, '', '%7B%7D', '%E0%A4%A', encodeURIComponent('[1]'), encodeURIComponent('{"read":["a"]}')]) {
    assert.equal(parseRecipeHeader(v), null);
  }
  assert.equal(recipeInfo({}), null);
  assert.equal(recipeInfo([]), null);
});

test('a long list of files is shortened and says how many more there are', () => {
  const info = recipeInfo({ ...RAW, read: Array.from({ length: 12 }, (_, i) => `f${i}.md`) });
  assert.deepEqual(shownFiles(info, 8), { files: info.read.slice(0, 8), more: 6 });
  assert.deepEqual(shownFiles(null), { files: [], more: 0 });
});

test('a refused change names its reason', () => {
  assert.deepEqual(recipeError({ detail: { code: 'too_many_lines', detail: '50', message: 'x' } }), { code: 'too_many_lines', detail: '50' });
  assert.equal(recipeError({ detail: 'Workspace not found' }), null);
  assert.equal(recipeError(null), null);
});
