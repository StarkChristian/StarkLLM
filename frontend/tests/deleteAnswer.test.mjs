import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const src = fs.readFileSync(new URL('../src/utils/deleteAnswer.js', import.meta.url), 'utf8')
  .replace("import { t } from '../i18n';", 'const t = (x) => x;');
const { deleteProblem, deletedLater } = await import('data:text/javascript,' + encodeURIComponent(src));

test('only a store that is in use says "in use"', () => {
  assert.match(deleteProblem(503, { code: 'index_busy', message: 'x' }), /in use right now/);
  assert.match(deleteProblem(503, { code: 'index_damaged', message: 'x' }), /may be damaged/);
  assert.match(deleteProblem(423, 'locked', 'f'), /is locked/);
  assert.equal(deleteProblem(403, 'Only the owner', 'f'), 'Only the owner');
  assert.equal(deleteProblem(500, undefined, 'f'), 'f');
});

test('what is removed later is said', () => {
  assert.match(deletedLater({ status: 'deleted', index: 'later' }), /next start/);
  for (const body of [{ status: 'deleted', index: 'deleted' }, { status: 'deleted' }, null, undefined]) assert.equal(deletedLater(body), null);
});
