// "This letter" typed right after an upload means that letter: the chat request names the uploads of this chat since
// its last answer (src/utils/freshUploads.js, backend services/this_document.py).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { freshUploadIds } from '../src/utils/freshUploads.js';
import { appSource } from './appSource.mjs';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');

test('the uploads after the last answer are fresh, the ones before it are not', () => {
  const messages = [
    { role: 'system', docId: 3, content: 'old.pdf is ready.' },
    { role: 'user', content: 'Was steht in der Stromrechnung?' },
    { role: 'assistant', content: 'Die Stromrechnung ...' },
    { role: 'system', docId: 7, content: 'zahnarzt.pdf is ready. Ask me about it.' },
    { role: 'system', uploadId: 8, content: 'Reading kfz.pdf…' },
    { role: 'system', content: 'x.pdf is already in your documents' },
  ];
  assert.deepEqual(freshUploadIds(messages), [7, 8]);
  assert.deepEqual(freshUploadIds(messages.slice(0, 3)), []);
  assert.deepEqual(freshUploadIds([]), []);
  assert.deepEqual(freshUploadIds(undefined), []);
});

test('the greeting is no answer', () => {
  assert.deepEqual(freshUploadIds([{ role: 'assistant', greeting: true, content: 'Hi' }, { role: 'system', docId: 4 }]), [4]);
});

test('the ready line keeps the document id and the chat request sends the fresh ids', () => {
  const app = appSource();
  assert.match(app, /docId: m\.uploadId/);
  assert.match(app, /freshUploadIds\(messagesRef\.current\)/);
  assert.match(app, /fresh_document_ids: freshIds/);
});
