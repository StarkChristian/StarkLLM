import { test } from 'node:test';
import assert from 'node:assert/strict';
import { columnName, citedTable } from '../src/utils/docTables.js';

test('column names are the spreadsheet ones the export and the answers use', () => {
  assert.deepEqual([0, 1, 25, 26, 27, 701, 702].map(columnName), ['A', 'B', 'Z', 'AA', 'AB', 'ZZ', 'AAA']);
});

test('a cited table passage names its table', () => {
  assert.equal(citedTable('Table 2 on page 5 (4 rows, 3 columns). Cells ...'), 2);
  assert.equal(citedTable('The rent is 400 EUR.'), null);
  assert.equal(citedTable(undefined), null);
});
