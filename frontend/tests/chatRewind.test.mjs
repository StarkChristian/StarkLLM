// "Rewind to here" and "New chat from here" (utils/chatRewind.js, hooks/useChatRewind.js, components/MessageBranch.jsx):
// what leaves the chat, what goes back into the message box, what a new chat copies, and when "Undo" is offered.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { canBranchAt, forkBody, hadImage, questionText, rewindCut, rewindOffered, rewindStart, undoableRewind, undoProblem } from '../src/utils/chatRewind.js';
import { cutFrom, storedCount } from '../src/utils/chatTurn.js';

const read = (f) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');

const chat = [
  { role: 'system', greeting: true, content: 'Hello' },
  { id: 11, role: 'user', content: 'What does the landlord want?' },
  { id: 12, role: 'assistant', content: 'He wants the rent by Friday.' },
  { role: 'system', content: 'rent.pdf is ready' },
  { id: 13, role: 'user', content: 'Write a reply.\n\n\u{1F5BC} letter.png' },
  { role: 'assistant', content: 'Dear Mr. Rossi, ...' },          // just written: no id on the page yet
];

test('a question goes with everything after it; after an answer only what follows goes', () => {
  assert.equal(rewindStart(chat, 1), 1);
  assert.deepEqual(rewindCut(chat, 1), { from_message_id: 11, keep_count: 0 });
  assert.equal(rewindStart(chat, 2), 3);
  assert.deepEqual(rewindCut(chat, 2), { from_message_id: 13, keep_count: 2 });   // the upload line is no message
  assert.equal(rewindCut(chat, 5), null);                                         // nothing stored after the last answer
});

test('the question comes back into the message box without the note of its image', () => {
  assert.equal(questionText(chat[1]), 'What does the landlord want?');
  assert.equal(questionText(chat[4]), 'Write a reply.');
  assert.equal(questionText(chat[2]), '');
  assert.equal(hadImage(chat[4]), true);
  assert.equal(hadImage(chat[1]), false);
});

test('a new chat copies up to a message by its id, or by the count when the page has no id yet', () => {
  assert.deepEqual(forkBody(chat, 2), { message_id: 12 });
  assert.deepEqual(forkBody(chat, 5), { keep_count: 4 });
  assert.equal(forkBody(chat, 0), null);
  assert.equal(storedCount(chat, 3), 2);
  assert.deepEqual(cutFrom(chat, 4), { from_message_id: 13, keep_count: 2 });   // unchanged by the refactoring
});

test('the menu is offered for questions and whole answers, never while an answer is written', () => {
  assert.equal(canBranchAt(chat, 1, false), true);
  assert.equal(canBranchAt(chat, 2, false), true);
  assert.equal(canBranchAt(chat, 2, true), false);
  assert.equal(canBranchAt(chat, 0, false), false);
  assert.equal(canBranchAt(chat, 3, false), false);
  assert.equal(canBranchAt([{ role: 'assistant', content: 'x', isError: true }], 0, false), false);
});

test('"Undo" is offered in its chat until something new is asked there', () => {
  const last = { chatId: 7, partId: 99, length: 3 };
  const kept = chat.slice(0, 3);
  assert.equal(undoableRewind(last, 7, kept), last);
  assert.equal(undoableRewind(last, 7, [...kept, { role: 'system', content: 'note' }]), last);
  assert.equal(undoableRewind(last, 7, [...kept, { role: 'user', content: 'new' }]), null);
  assert.equal(undoableRewind(last, 8, kept), null);
  assert.equal(undoableRewind(null, 7, kept), null);
});

test('why "Undo" did not work is told in plain words', () => {
  assert.equal(undoProblem(409, { detail: { code: 'chat_changed' } }), 'changed');
  assert.equal(undoProblem(404, null), 'gone');
  assert.equal(undoProblem(500, null), 'failed');
});

test('the menu is only shown when the engine says the switch is on', () => {
  assert.equal(rewindOffered({ version: '2.9.0', chat_rewind: true }), true);
  assert.equal(rewindOffered({ version: '2.9.0', chat_rewind: false }), false);
  assert.equal(rewindOffered({ version: '2.8.5' }), false);      // an engine that does not know the menu
  assert.equal(rewindOffered(null), false);                      // no answer yet
  const hook = read('hooks/useChatRewind.js');
  assert.match(hook, /fetch\('\/api\/v1\/version'\)[\s\S]*setOffered\(rewindOffered\(j\)\)/);
  assert.match(hook, /return \{ offered, rewind, fork/);
});

test('the chat offers the menu, the undo note, and the app wires them to the engine', () => {
  const area = read('components/ChatArea.jsx');
  assert.match(area, /onRewind && <BranchMenu index=\{i\}/);
  assert.match(area, /rewound && !isGenerating && <RewindNote/);
  const app = read('App.jsx');
  assert.match(app, /onRewind=\{activeChatId && branch\.offered \? branch\.rewind : null\} onFork=\{branch\.fork\} onUndoRewind=\{branch\.undo\}/);
  const hook = read('hooks/useChatRewind.js');
  assert.match(hook, /call\('rewind', \{ chat_id: chatId, \.\.\.cut, part_title:/);
  assert.match(hook, /call\(`rewind\/\$\{which\.partId\}\/undo`\)/);
  assert.match(hook, /call\('fork', \{ chat_id: chatId, \.\.\.body, title:/);
  const menu = read('components/MessageBranch.jsx');
  assert.match(menu, /aria-haspopup="menu"/);
  assert.match(menu, /role="menu"[\s\S]*onKeyDown=\{\(e\) => menuKeys\(/);
  assert.equal((menu.match(/<button role="menuitem"/g) || []).length, 2);
});
