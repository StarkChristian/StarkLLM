import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { listed, photoCheckRows, readFromPicture, unsureIn, unsureParts } from '../src/utils/photoCheck.js';
import { appSource } from './appSource.mjs';

const read = (file) => readFileSync(new URL(`../src/${file}`, import.meta.url), 'utf8');
const answer = (photoCheck) => ({ role: 'assistant', content: '84 EUR', photoCheck });
const question = { role: 'user', content: '?' };

test('the line stands once for each picture of a chat', () => {
  const chat = [question, answer(['ws:1']), question, answer(['ws:1']), question, answer([]), question, answer(['ws:1', 'ws:2']), question, answer(undefined)];
  assert.deepEqual([...photoCheckRows(chat)], [1, 7]);
  assert.deepEqual([...photoCheckRows([question, answer(['image:a']), question, answer(['image:b'])])], [1, 3]);
  assert.deepEqual([...photoCheckRows([])], []);
  // the first answer was deleted: the next one says it
  assert.deepEqual([...photoCheckRows(chat.slice(2))], [1, 5]);
});

test('the sources window knows a photo or scan by its label', () => {
  for (const l of ['bill.jpg (Image (OCR))', 'a.pdf (Page 2 (Vision))', 'fax.tif (Page 1 (OCR))']) assert.ok(readFromPicture(['b.pdf (Page 1)', l]), l);
  assert.equal(readFromPicture(['b.pdf (Page 1)', 'OCR.txt (Chunk 2)', 'x (summary of the whole document)']), false);
  assert.equal(readFromPicture(undefined), false);
});

test('a number that was hard to read is named under every answer that gives it', () => {
  const unsure = { ...answer(['ws:1']), photoUnsure: ['2,850,000'] };
  assert.deepEqual([...photoCheckRows([question, answer(['ws:1']), question, unsure, question, answer(['ws:1'])])], [1, 3]);
  assert.equal(listed(['IR05 0170', '12']), '\u2068IR05 0170\u2069 · \u206812\u2069');
  assert.deepEqual(unsureIn([{ unsure: ['12.50'] }, {}, { unsure: ['12.50', '7'] }]), ['12.50', '7']);
  assert.deepEqual(unsureIn(undefined), []);
  assert.deepEqual(unsureParts(['12.50']), { named: ['12.50'], many: false });
  assert.deepEqual(unsureParts(['12.50', '*']), { named: ['12.50'], many: true });
  assert.deepEqual(unsureParts(Array.from({ length: 31 }, (_, i) => `${1000 + i}`)), { named: [], many: true });
  assert.deepEqual(unsureParts(undefined), { named: [], many: false });
  const app = read('App.jsx');
  assert.match(app, /photoUnsure: m\.sources\.photo_unsure \|\| \[\]/);
  assert.match(app, /photoUnsure: saved\.sources\.photo_unsure \|\| \[\]/);
  assert.match(read('components/SourcesModal.jsx'), /numbers=\{unsureIn\(shown\)\}/);
});

test('answer, image question, reopened chat and sources window use it', () => {
  assert.match(read('components/ChatArea.jsx'), /\{photoCheck && <PhotoCheckNote lang=\{lang\} numbers=\{msg\.photoUnsure\} \/>\}/);
  assert.match(read('components/ChatArea.jsx'), /photoCheck=\{photoRows\.has\(i\)\}/);
  assert.match(read('components/SourcesModal.jsx'), /readFromPicture\(shown\.map/);
  const app = appSource();
  assert.match(app, /photoCheck: m\.sources\.photo_check \|\| \[\]/);
  assert.match(app, /refreshAnswerSources\(imageChatId, full, turnId\)/);
});
