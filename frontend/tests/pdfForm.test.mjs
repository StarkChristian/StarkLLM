import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

// the module with a t() that shows which text was asked for (src/i18n needs the bundler)
const src = fs.readFileSync(new URL('../src/utils/pdfForm.js', import.meta.url), 'utf8')
  .replace("import { t } from '../i18n';", "const t = (x, v = {}) => '<' + x.replace(/\\{(\\w+)\\}/g, (m, k) => v[k]) + '>';");
const { explainRequest, fieldLabel, formNote, formUrl, kindText, listedFields } =
  await import('data:text/javascript;base64,' + Buffer.from(src).toString('base64'));

test('a box whose help text and printed text do not match is marked as uncertain', () => {
  assert.equal(fieldLabel({ label: 'Rent' }), 'Rent');
  assert.equal(fieldLabel({ label: 'Rent', label_unsure: true }), 'Rent <(label uncertain)>');
  assert.equal(fieldLabel(null), '');
});

test('every kind of box has a plain name; an unknown kind is a box to write in', () => {
  for (const kind of ['text', 'check', 'radio', 'choice', 'signature']) assert.ok(kindText(kind));
  assert.equal(kindText('something new'), kindText('text'));
  assert.notEqual(kindText('check'), kindText('text'));
});

test('push buttons of a form are not listed: they ask nothing of the user', () => {
  const form = { fields: [{ id: 'a', kind: 'text' }, { id: 'b', kind: 'button' }, null, { id: 'c', kind: 'signature' }] };
  assert.deepEqual(listedFields(form).map((f) => f.id), ['a', 'c']);
  assert.deepEqual(listedFields(null), []);
});

test('a form that cannot be read, and one read in part, are said; a normal form says nothing', () => {
  assert.match(formNote({ unsupported: 'xfa' }, 0), /PDF/);
  assert.ok(formNote({ unsupported: 'password' }, 0));
  assert.equal(formNote({ left_out: true }, 500), '<Only the first 500 boxes are shown.>');
  assert.equal(formNote({ fields: [] }, 3), null);
});

test('the explanation is always asked of the model of this PC', () => {
  assert.deepEqual(explainRequest({ fieldId: 'p1-f2', question: '  ', model: '', language: 'de' }),
    { field_id: 'p1-f2', provider: 'ollama', language: 'de' });
  const body = explainRequest({ fieldId: 'p1-f2', question: 'x'.repeat(1500), model: 'qwen3:8b' });
  assert.equal(body.question.length, 1000);
  assert.equal(body.model, 'qwen3:8b');
  assert.equal(body.provider, 'ollama');
  assert.equal(formUrl(3, 41), '/api/v1/documents/3/documents/41/form');
});
