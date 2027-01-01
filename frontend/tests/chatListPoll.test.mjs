// A chat started on the phone shows up in the open window without a reload (utils/chatListPoll.js; Android and Mac test,
// 26 Dec 2026, A2): the chat list is read again like the documents, and an unchanged list is not drawn again.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { CHAT_LIST_MS, keepIfSame } from '../src/utils/chatListPoll.js';

const here = path.dirname(fileURLToPath(import.meta.url));
const app = fs.readFileSync(path.join(here, '..', 'src', 'App.jsx'), 'utf8').replace(/\r\n/g, '\n');

test('an unchanged list stays the same list; a new or changed chat gives the new one', () => {
  const shown = [{ id: 2, title: 'Rent', is_pinned: false }, { id: 1, title: 'Hello', is_pinned: false }];
  assert.equal(keepIfSame(shown, [{ is_pinned: false, title: 'Rent', id: 2 }, { id: 1, title: 'Hello', is_pinned: false }]), shown);
  const phone = [{ id: 3, title: 'From the phone', is_pinned: false }, ...shown];
  assert.equal(keepIfSame(shown, phone), phone);
  const renamed = [{ id: 2, title: 'Rent 2027', is_pinned: false }, shown[1]];
  assert.equal(keepIfSame(shown, renamed), renamed);
  assert.equal(keepIfSame(shown, null), shown);          // a failed read keeps what is shown
  assert.deepEqual(keepIfSame(null, []), []);
});

test('the window reads the chat list again like the documents, while it is visible', () => {
  assert.equal(CHAT_LIST_MS, 20000);
  assert.match(app, /setInterval\(\(\) => \{ if \(!document\.hidden\) \{ refreshChatList\(activeWorkspace\.id\); refreshReports\(\); \} \}, CHAT_LIST_MS\)/);
  assert.match(app, /setChats\(\(shown\) => keepIfSame\(shown, data\)\)/);
  assert.match(app, /setInterval\(\(\) => fetchWorkspaceDocs\(activeWorkspace\.id\), 20000\)/);   // the documents' cadence
});
