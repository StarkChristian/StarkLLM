import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

// the module with a t() that shows which text was asked for (src/i18n needs the bundler)
const src = fs.readFileSync(new URL('../src/utils/pdfForm.js', import.meta.url), 'utf8')
  .replace("import { t } from '../i18n';", "const t = (x, v = {}) => '<' + x.replace(/\\{(\\w+)\\}/g, (m, k) => v[k]) + '>';");
const { aiTextNote, explainRequest, fieldLabel, formNote, formUrl, inputLimit, kindText, listedFields } =
  await import('data:text/javascript;base64,' + Buffer.from(src).toString('base64'));

test('a box whose help text and printed text do not match is marked as uncertain', () => {
  assert.equal(fieldLabel({ label: 'Rent' }), 'Rent');
  assert.equal(fieldLabel({ label: 'Rent', label_unsure: true }), 'Rent <(label uncertain)>');
  assert.equal(fieldLabel(null), '');
});

test('a box whose text speaks to an AI assistant is explained without it, and the viewer says so', () => {
  assert.match(aiTextNote({ label: 'IBAN', speaks_to_ai: true }), /^<This box has text meant for an AI assistant\./);
  assert.equal(aiTextNote({ label: 'IBAN', speaks_to_ai: false }), null);
  assert.equal(aiTextNote({ label: 'IBAN' }), null);
  assert.equal(aiTextNote(null), null);
  const panel = fs.readFileSync(new URL('../src/components/FormFields.jsx', import.meta.url), 'utf8');
  assert.match(panel, /aiTextNote\(field\) && <p className=\{styles\.note\} role="note">/);
  assert.match(panel, /f\.speaks_to_ai && <> · \{t\('Unusual text'\)\}/);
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

const more = await import('data:text/javascript;base64,' + Buffer.from(src).toString('base64'));

test('fill rows: no signature or office box, one row per radio group, personal numbers wait for a check', () => {
  const fields = [
    { id: 'a', kind: 'text', name: 'street', value: '' },
    { id: 'b', kind: 'text', name: 'iban', value: '' },
    { id: 'c', kind: 'signature', name: 'sign' },
    { id: 'd', kind: 'text', name: 'office', read_only: true },
    { id: 'e', kind: 'radio', name: 'pay', option: 'cash', value: '' },
    { id: 'f', kind: 'radio', name: 'pay', option: 'bank', value: 'bank' },
    { id: 'g', kind: 'check', name: 'agree', value: '' },
    { id: 'h', kind: 'button', name: 'print' },
  ];
  const proposals = [{ id: 'a', value: 'Lindenweg 7', check: false }, { id: 'b', value: 'DE89', check: true }];
  const rows = more.fillRows(fields, proposals);
  assert.deepEqual(rows.map((r) => r.id), ['a', 'b', 'e', 'g']);
  assert.deepEqual(rows[2].options, ['cash', 'bank']);
  assert.equal(rows[2].original, 'bank');
  assert.equal(more.startValue(rows[0]), 'Lindenweg 7');
  assert.equal(more.startValue(rows[1]), '', 'a personal number is never put in by itself');
  assert.equal(more.startValue(rows[3]), false);
});

test('fill request: only the boxes the user changed', () => {
  const rows = more.fillRows([
    { id: 'a', kind: 'text', name: 'street', value: 'Hauptstr. 1' },
    { id: 'g', kind: 'check', name: 'agree', value: '' },
    { id: 'k', kind: 'text', name: 'city', value: '' },
  ], []);
  assert.deepEqual(more.fillRequest(rows, { a: 'Hauptstr. 1', g: true, k: '' }), { values: { g: true } });
  assert.deepEqual(more.fillRequest(rows, { a: 'Lindenweg 7' }), { values: { a: 'Lindenweg 7' } });
});

test('every reason a box was not written has its own plain text', () => {
  const reasons = ['never', 'read_only', 'not_an_option', 'too_long', 'letters'];
  assert.equal(new Set(reasons.map(more.skipText)).size, reasons.length);
  assert.equal(more.skipText('unknown'), more.skipText('unreadable'));
});

test('preview: the pages with boxes, in order, and the same values as for saving', () => {
  const rows = more.fillRows([
    { id: 'a', kind: 'text', name: 'street', value: '', page: 2 },
    { id: 'b', kind: 'text', name: 'city', value: '', page: 1 },
    { id: 'c', kind: 'text', name: 'zip', value: '', page: 2 },
  ], []);
  assert.deepEqual(more.formPages(rows), [1, 2]);
  assert.deepEqual(more.formPages([]), []);
  assert.deepEqual(more.previewRequest(rows, { a: 'Lindenweg 7' }, 2), { values: { a: 'Lindenweg 7' }, page: 2 });
  assert.equal(more.previewRequest(rows, {}, undefined).page, 1);
});

test('the viewer shows the filled copy from its first page once it is opened, else the document it was opened with', () => {
  assert.deepEqual(more.viewerDocument({ openedId: 42, documentId: 7, initialPage: 3 }), { id: 42, page: 1 });
  assert.deepEqual(more.viewerDocument({ openedId: null, documentId: 7, initialPage: 3 }), { id: 7, page: 3 });
  assert.deepEqual(more.viewerDocument({ documentId: 7 }), { id: 7, page: 1 });
});

test('remember for the next form: all offered lines ticked at first, only the ticked ones are sent, one each', () => {
  const lines = [{ id: 'p1-f1', text: 'Straße: Lindenweg 7' }, { id: 'p1-f2', text: 'Geburtsdatum: 12.08.1964' }];
  assert.deepEqual(more.rememberStart(lines), { 'p1-f1': true, 'p1-f2': true });
  assert.deepEqual(more.rememberBodies(lines, { 'p1-f1': true, 'p1-f2': false }), [{ content: 'Straße: Lindenweg 7' }]);
  assert.deepEqual(more.rememberBodies(lines, {}), []);
  assert.deepEqual(more.rememberStart(undefined), {});
});

test('the model is asked about unknown boxes only with memory on; its guess never overwrites what the user typed', () => {
  const fields = [{ id: 'a', kind: 'text', label: 'Straße' }, { id: 'b', kind: 'text', label: 'Anschrift' },
    { id: 'c', kind: 'check', label: 'ledig' }];
  assert.equal(more.shouldGuess({ memory: true, proposals: [{ id: 'a', kind: 'street' }, { id: 'b', kind: null }] }, fields), true);
  assert.equal(more.shouldGuess({ memory: false, proposals: [{ id: 'b', kind: null }] }, fields), false);
  assert.equal(more.shouldGuess({ memory: true, proposals: [{ id: 'c', kind: null }] }, fields), false);
  const first = more.fillRows(fields, [{ id: 'a', kind: 'street', value: 'Lindenweg 7', check: false }, { id: 'b', kind: null }]);
  const typed = { a: 'Hauptstr. 9', b: '', c: false };
  const second = more.fillRows(fields, [{ id: 'a', kind: 'street', value: 'Lindenweg 7', check: false },
    { id: 'b', kind: 'street', value: 'Lindenweg 7', check: true, guessed: true }]);
  assert.deepEqual(more.nextValues(typed, first, second), { a: 'Hauptstr. 9', b: '', c: false });
  const untouched = { a: 'Lindenweg 7', b: '', c: false };
  assert.deepEqual(more.nextValues(untouched, first, second), { a: 'Lindenweg 7', b: '', c: false }, 'a guess waits for "Use"');
});

test('an IBAN in one box per character is one row: one "Use" fills every box, a character each', () => {
  const fields = [0, 1, 2, 3].map((n) => ({ id: `i${n}`, kind: 'text', label: `IBAN Ziffer ${n + 1}`, max_len: 1, value: '' }))
    .concat([{ id: 'c', kind: 'text', label: 'Ort', value: '' }]);
  const proposals = ['D', 'E', '0', '2'].map((value, n) => ({ id: `i${n}`, kind: 'iban', value, check: true, group: 'i0' }))
    .concat([{ id: 'c', kind: 'city', value: 'Köln', check: false }]);
  const rows = more.fillRows(fields, proposals);
  assert.deepEqual(rows.map((r) => r.id), ['i0', 'c']);
  assert.equal(rows[0].field.label, 'IBAN Ziffer');
  assert.equal(rows[0].field.max_len, null, 'a pasted IBAN with spaces fits the one box');
  assert.equal(rows[0].proposal.value, 'DE02');
  assert.equal(more.startValue(rows[0]), '', 'still waits for "Use"');
  assert.deepEqual(more.fillRequest(rows, { i0: 'DE 02', c: 'Köln' }).values, { i0: 'D', i1: 'E', i2: '0', i3: '2', c: 'Köln' });
  // more characters than boxes: nothing goes in, and the row says it is too long
  assert.ok(more.splitTooLong(rows[0], 'DE021'));
  assert.deepEqual(more.fillRequest(rows, { i0: 'DE021' }).values, {});
});

test('printing: every page up to the limit, the values on screen, a sharp picture, and nothing from the form runs', () => {
  assert.deepEqual(more.printPages(3), [1, 2, 3]);
  assert.deepEqual(more.printPages(0), []);
  assert.equal(more.printPages(500).length, more.MAX_PRINT_PAGES);
  const rows = more.fillRows([{ id: 'a', kind: 'text', label: 'Straße', page: 2 }], []);
  assert.deepEqual(more.printRequest(rows, { a: 'Lindenweg 7' }, 2), { values: { a: 'Lindenweg 7' }, page: 2, for_print: true });
  const html = more.printableForm(['blob:x/1', 'blob:x/2'], 'Antrag <script>alert(1)</script>');
  assert.equal((html.match(/<img /g) || []).length, 2);
  assert.ok(!html.includes('<script>'), 'the form title is text, never markup');
  assert.match(html, /@page\{margin:0\}/);
});

test('a box of single cells takes a date with its dots; the input never cuts the year', () => {
  // Anmeldung München, "Tag des Einzugs": 8 cells (comb, MaxLen 8), Tag | Monat | Jahr
  assert.equal(inputLimit({ max_len: 8, comb: true }), 10);
  assert.ok('01.02.2027'.length <= inputLimit({ max_len: 8, comb: true }));
  assert.equal(inputLimit({ max_len: 10 }), 10);
  assert.equal(inputLimit({ max_len: 5, comb: false }), 5);
  assert.equal(inputLimit({}), 500);
  const fill = fs.readFileSync(new URL('../src/components/FormFill.jsx', import.meta.url), 'utf8');
  assert.match(fill, /maxLength=\{inputLimit\(f\)\}/);
});
