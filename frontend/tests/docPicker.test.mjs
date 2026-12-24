// "+" > "From my documents" (src/utils/docPicker.js, components/DocPicker.jsx): a letter already in the workspace is
// attached to the next question like an upload (2.9.0-beta.2 test: it could not be attached at all, uploading it again
// was refused as a duplicate). Backend: services/picked_documents.py.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { MAX_PICKED, fold, pickable, inboxInfo, toggle, moveIndex, pickedDocIds, sentPick } from '../src/utils/docPicker.js';
import { freshUploadIds } from '../src/utils/freshUploads.js';
import { addMenuItems } from '../src/utils/addMenu.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (f) => fs.readFileSync(path.join(src, f), 'utf8');

const DOCS = [
  { id: 1, filename: 'stromrechnung-2026.pdf', status: 'indexed', created_at: '2026-10-01T10:00:00' },
  { id: 2, filename: 'Facture-Électricité.pdf', status: 'indexed', created_at: '2026-12-01T10:00:00' },
  { id: 3, filename: 'zahnarzt.pdf', status: 'extracting', created_at: '2026-12-20T10:00:00' },
  { id: 4, filename: '\u0642\u0628\u0636-\u0628\u0631\u0642.pdf', status: 'indexed', created_at: '2026-11-01T10:00:00' },
];

test('only read documents can be picked, newest first', () => {
  assert.deepEqual(pickable(DOCS).map((d) => d.id), [2, 4, 1]);
  assert.deepEqual(pickable(undefined), []);
});

test('the search finds file names without case or accents, and by sender and date where known', () => {
  assert.deepEqual(pickable(DOCS, 'STROM').map((d) => d.id), [1]);
  assert.deepEqual(pickable(DOCS, 'electricite').map((d) => d.id), [2]);
  const info = { 1: { sender: 'Stadtwerke München', date: '2026-09-28' } };
  assert.deepEqual(pickable(DOCS, 'stadtwerke munchen', info).map((d) => d.id), [1]);
  assert.deepEqual(pickable(DOCS, '2026-09', info).map((d) => d.id), [1]);
  assert.deepEqual(pickable(DOCS, 'stadtwerke'), []);   // without the inbox, only the file name
  assert.deepEqual(pickable(DOCS, 'nothing like it'), []);
});

test('a Persian name is found when it is typed with the Arabic keyboard', () => {
  // Arabic kaf and yeh for the Persian letters
  assert.equal(fold('\u0643\u064a'), fold('\u06a9\u06cc'));
  assert.deepEqual(pickable(DOCS, '\u0642\u0628\u0636').map((d) => d.id), [4]);
});

test('sender and letter date come from the inbox, only for this workspace', () => {
  const inbox = { documents: [
    { scope: 'ws', id: 1, workspace_id: 7, facts: { sender: { value: 'Stadtwerke' }, date: { value: '2026-09-28' } } },
    { scope: 'ws', id: 5, workspace_id: 8, facts: { sender: { value: 'Other' } } },
    { scope: 'kb', id: 1, workspace_id: 7, facts: { sender: { value: 'Book' } } },
    { scope: 'ws', id: 6, workspace_id: 7, facts: {} },
  ] };
  assert.deepEqual(inboxInfo(inbox, 7), { 1: { sender: 'Stadtwerke', date: '2026-09-28' } });
  assert.deepEqual(inboxInfo(null, 7), {});
});

test('picking toggles and never goes beyond the limit', () => {
  let p = [];
  for (let i = 1; i <= MAX_PICKED + 2; i++) p = toggle(p, i);
  assert.equal(p.length, MAX_PICKED);
  assert.deepEqual(toggle(p, 1), p.slice(1));
  assert.deepEqual(toggle(undefined, 9), [9]);
});

test('arrows, Home and End move in the list, other keys are not ours', () => {
  assert.equal(moveIndex('ArrowDown', 0, 3), 1);
  assert.equal(moveIndex('ArrowDown', 2, 3), 2);
  assert.equal(moveIndex('ArrowUp', 0, 3), 0);
  assert.equal(moveIndex('Home', 2, 3), 0);
  assert.equal(moveIndex('End', 0, 3), 2);
  assert.equal(moveIndex('a', 0, 3), null);
  assert.equal(moveIndex('ArrowDown', 0, 0), null);
});

test('the letters picked since the last answer go with the next question, and are no fresh uploads', () => {
  const messages = [
    { role: 'system', pickedDocId: 9, content: 'old pick' },
    { role: 'user', content: 'q' },
    { role: 'assistant', content: 'a' },
    { role: 'system', pickedDocId: 1, content: 'stromrechnung-2026.pdf is attached to your next question.' },
    { role: 'system', docId: 7, content: 'zahnarzt.pdf is ready.' },
    { role: 'system', pickedDocId: 1, content: 'twice' },
  ];
  assert.deepEqual(pickedDocIds(messages), [1]);
  assert.deepEqual(freshUploadIds(messages), [7]);   // the server's time rule for uploads does not apply to a pick
  assert.deepEqual(pickedDocIds(messages.slice(0, 3)), []);
  assert.deepEqual(pickedDocIds([{ role: 'assistant', greeting: true }, { role: 'system', pickedDocId: 2 }]), [2]);
});

test('a sent pick keeps its line but loses Remove; other lines stay as they are', () => {
  const line = { role: 'system', pickedDocId: 1, content: 'x' };
  assert.equal(sentPick(line).pickedSent, true);
  const other = { role: 'system', docId: 2 };
  assert.equal(sentPick(other), other);
});

test('"From my documents" is in the + menu right after "Add a file", only where it is offered', () => {
  assert.deepEqual(addMenuItems({ docs: true, image: true }), ['file', 'docs', 'image', 'template']);
  assert.deepEqual(addMenuItems({ image: true }), ['file', 'image', 'template']);
  const menu = read('components/AddMenu.jsx');
  assert.match(menu, /docs: \{ icon: <FolderOpen size=\{18\} \/>, label: t\('From my documents'\), action: onAddFromDocuments/);
  assert.match(read('components/InputBar.jsx'), /onAddFromDocuments=\{onPickDocuments\}/);
});

test('the chat request sends the picked ids, and a duplicate upload offers the one that is there', () => {
  const app = read('App.jsx');
  assert.match(app, /const pickedIds = pickedDocIds\(messagesRef\.current\)/);
  assert.match(app, /attached_document_ids: pickedIds/);
  assert.match(app, /attachExisting: Number\.isInteger\(newDoc\.id\) \? \{ id: newDoc\.id, filename: newDoc\.filename \}/);
  assert.match(app, /<DocPicker documents=\{workspaceDocs\}/);
  const line = read('components/DocPicker.jsx');
  assert.match(line, /t\('Attach the existing one to this question'\)/);
  // the start page and the chat show the line with its button
  assert.match(read('components/StartPage.jsx'), /<AttachLine msg=\{m\} actions=\{attachActions\} \/>/);
  assert.match(read('components/ChatArea.jsx'), /<AttachLine msg=\{msg\} actions=\{attachActions\} \/>/);
});

test('the picker is a dialog with a multi-select listbox that the keyboard and screen readers can use', () => {
  const p = read('components/DocPicker.jsx');
  assert.match(p, /<DialogBox [^>]*labelledBy=/);
  assert.match(p, /role="listbox" aria-multiselectable="true"/);
  assert.match(p, /role="option" aria-selected=\{on\}/);
  assert.match(p, /aria-activedescendant=/);
  assert.match(p, /<bdi className=\{styles\.name\}>\{d\.filename\}<\/bdi>/);   // right to left: the name is isolated
  assert.doesNotMatch(fs.readFileSync(path.join(src, 'components', 'DocPicker.module.css'), 'utf8'), /(margin|padding)-(left|right)|text-align: (left|right)/);
});

test('every new text exists in the ten other languages', () => {
  const keys = ['From my documents', 'Attach a letter that is already in your documents to your next question', 'Attach from my documents',
    'Only for your next question. You can pick up to {count}.', 'Search by name, sender or date', 'Added {date}',
    'No document fits this search.', 'No read documents in this workspace yet.', '{count} picked', 'Attach ({count})',
    'Attach the existing one to this question', 'Do not attach {name}', '{name} is attached to your next question.'];
  for (const lang of ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa', 'pt']) {
    const texts = JSON.parse(read(`i18n/${lang}.json`));
    for (const k of keys) {
      assert.ok(texts[k] && texts[k] !== k, `${lang}: ${k}`);
      for (const ph of k.match(/\{\w+\}/g) || []) assert.ok(texts[k].includes(ph), `${lang}: ${k} keeps ${ph}`);
    }
  }
});
