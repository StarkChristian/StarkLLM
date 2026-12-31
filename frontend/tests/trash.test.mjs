// The trash (utils/trash.js, components/Trash.jsx): a list or preview only says what is to go, with its name and its
// own workspace; nothing is deleted for good without a question that shows the name.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { appSource } from './appSource.mjs';

const read = (p) => fs.readFileSync(new URL(p, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const { deleteUrl, namesShown } = await import('data:text/javascript,' + encodeURIComponent(
  read('../src/utils/trash.js').replace("import { useEffect, useRef } from 'react';", 'const useEffect = () => {}, useRef = () => ({});')));
const component = (n) => read(`../src/components/${n}.jsx`);

test('an item is deleted in its own workspace, and without the trash only when asked to', () => {
  const doc = { kind: 'document', id: 7, name: 'a.pdf', workspaceId: 3 };
  assert.equal(deleteUrl(doc), '/api/v1/documents/3/documents/7');
  assert.equal(deleteUrl(doc, true), '/api/v1/documents/3/documents/7?forever=true');
  assert.equal(deleteUrl({ kind: 'chat', id: 5 }), '/api/v1/chat/session/5');
  assert.equal(deleteUrl({ kind: 'chat', id: 5 }, true), '/api/v1/chat/session/5?forever=true');
});

test('the question about the whole trash names the first items and counts the rest', () => {
  const items = Array.from({ length: 7 }, (_, i) => ({ name: `n${i}` }));
  assert.deepEqual(namesShown(items), { names: ['n0', 'n1', 'n2', 'n3', 'n4'], more: 2 });
  assert.deepEqual(namesShown(items.slice(0, 2)), { names: ['n0', 'n1'], more: 0 });
});

test('a letter can be deleted where it is seen: the inbox row and the preview, if the engine allows it', () => {
  assert.match(component('Inbox'), /doc\.can_delete && \([\s\S]{0,120}moveToTrash\(\{ kind: 'document', id: doc\.id, name: doc\.filename, workspaceId: doc\.workspace_id \}\)/);
  assert.match(component('DocumentViewerModal'), /docData\?\.can_delete && \([\s\S]{0,200}moveToTrash\(\{ kind: 'document', id: docData\.id, name: docData\.filename, workspaceId \}\)/);
});

test('every way to delete for good goes through the question with the name', () => {
  const src = component('Trash');
  assert.match(src, /message=\{t\('This is deleted from this computer: \{name\}\. It cannot be undone\.[^']*', \{ name: what \}\)\}/);
  assert.equal((src.match(/deleteNow\(/g) || []).length, 1, 'only the question starts it');
  assert.match(src, /onConfirm=\{\(\) => deleteNow\(question\)\}/);
  for (const f of ['App.jsx', 'components/DocumentManager.jsx', 'components/Sidebar.jsx', 'components/Inbox.jsx', 'components/DocumentViewerModal.jsx']) {
    assert.doesNotMatch(read(`../src/${f}`), /forever=true|\/api\/v1\/trash/, f);
  }
});

test('the texts say that the trash is still on this PC and that only the user empties it', () => {
  const src = component('Trash');
  for (const part of ['It is still on this computer.', 'is still on this computer, but StarkLLM does not use it', 'Nothing is deleted from the trash by itself; only you empty it.', 'Backups you made before may still contain it']) {
    assert.ok(src.includes(part), part);
  }
});

test('before a chat is deleted for good, the user says what happens to what Lucy learned from it', () => {
  const src = component('Trash');
  assert.match(src, /\{learned > 0 && \([\s\S]{0,900}t\('Keep them in the memory'\)[\s\S]{0,200}t\('Forget them too'\)/);
  assert.match(src, /If you keep them, Lucy can still use them in later answers; if she forgets them, they are deleted/, 'what both answers mean');
  assert.match(src, /const ask = \(next\) => \{ setForget\(false\);/, 'nothing is forgotten without a choice');
  assert.equal((src.match(/setQuestion\((?!null)/g) || []).length, 1, 'every question starts with "keep"');
  assert.match(src, /const query = learned && forget \? '\?forget_memories=true' : ''/);
  assert.match(src, /call\(`\/api\/v1\/trash\$\{query\}`/);
  assert.match(src, /`\/api\/v1\/trash\/\$\{item\.kind\}\/\$\{item\.id\}\$\{query\}`/);
  assert.match(src, /label: t\('Delete for good now'\), onClick: \(\) => askNow\(item\)/, 'also right after moving it there');
});

test('Manage Documents shows what arrived without this window (phone, watched folder, e-mail)', () => {
  const app = appSource();
  const effect = app.slice(app.indexOf('// Letters also arrive without this window'), app.indexOf('[activeWorkspace?.id, token, showDocManager]'));
  assert.match(effect, /if \(showDocManager\) fetchWorkspaceDocs\(activeWorkspace\.id\);/); // when it is opened
  assert.match(effect, /setInterval\(\(\) => fetchWorkspaceDocs\(activeWorkspace\.id\), 20000\)/); // and while it is open
  assert.match(app, /if \(docsOf\.current === workspaceId\) setWorkspaceDocs\(data\)/); // a late answer is not shown elsewhere
});
