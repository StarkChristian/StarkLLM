import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createCardTrigger, cardSummary, itemKind, splitByScope, canMoveToGlobal, stillTrueList, MAX_GLOBAL, QUIET_MS } from '../src/utils/memoryCard.js';

// Memory steps 3 and 4: the end-of-chat card (when it is asked for, what it offers) and the memory panel's global facts,
// "Earlier" list and "Still true?".
const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (...p) => fs.readFileSync(path.join(src, ...p), 'utf8');
const LANGS = ['de', 'es', 'fr', 'it', 'tr', 'ja', 'zh', 'ar', 'fa'];

function fakeTimers() {
  let now = 0;
  const timers = new Map();
  let next = 1;
  return {
    setTimer: (fn, ms) => { timers.set(next, { fn, at: now + ms }); return next++; },
    clearTimer: (id) => timers.delete(id),
    advance(ms) {
      now += ms;
      for (const [id, t] of [...timers]) if (t.at <= now) { timers.delete(id); t.fn(); }
    },
    pending: () => timers.size,
  };
}

test('the card is asked for when the user leaves a chat, with the workspace it belongs to', () => {
  const calls = []; const ft = fakeTimers();
  const trigger = createCardTrigger({ due: (chat, ws) => calls.push([chat, ws]), ...ft });
  trigger.visit(1, 10, 4);
  trigger.visit(1, 11, 2);              // switched to another chat: the first one is over
  assert.deepEqual(calls, [[10, 1]]);
  trigger.visit(1, null, 0);            // a new chat (none open yet): the second one is over
  assert.deepEqual(calls, [[10, 1], [11, 1]]);
  trigger.visit(2, 12, 3);
  trigger.visit(3, 13, 3);              // another workspace
  assert.deepEqual(calls.at(-1), [12, 2]);
});

test('the card is asked for after a quiet pause, once, and a new message starts the pause again', () => {
  const calls = []; const ft = fakeTimers();
  const trigger = createCardTrigger({ due: (chat) => calls.push(chat), ...ft });
  trigger.visit(1, 10, 2);
  ft.advance(QUIET_MS - 1000);
  trigger.visit(1, 10, 3);              // a new message
  ft.advance(QUIET_MS - 1000);
  assert.deepEqual(calls, []);
  ft.advance(1500);
  assert.deepEqual(calls, [10]);
  trigger.visit(1, 10, 3);              // same state again: nothing new
  ft.advance(QUIET_MS * 3);
  trigger.visit(1, 11, 2);              // leaving a chat that was already asked for: not again
  assert.deepEqual(calls, [10]);
});

test('a chat without messages, or without an id, is never asked for; stop cancels the pause', () => {
  const calls = []; const ft = fakeTimers();
  const trigger = createCardTrigger({ due: (chat) => calls.push(chat), ...ft });
  trigger.visit(1, 10, 0);
  trigger.visit(1, null, 5);
  ft.advance(QUIET_MS * 2);
  trigger.visit(1, 11, 3);
  trigger.stop();
  ft.advance(QUIET_MS * 2);
  assert.deepEqual(calls, []);
  assert.equal(ft.pending(), 0);
});

test('the card summary keeps valid items, counts what waits in the panel and tolerates rubbish', () => {
  const items = [{ id: 'a', content: 'x', similar: null }, { id: 5 }, null, { id: 'b', content: 'y', similar: { id: 'm', content: 'old' } }];
  assert.deepEqual(cardSummary({ items, total: 7 }), { items: [items[0], items[3]], count: 2, more: 5 });
  assert.deepEqual(cardSummary(null), { items: [], count: 0, more: 0 });
  assert.equal(cardSummary({ items: [items[0]], total: 0 }).more, 0);
});

test('an item with a close memory asks "Replace?", any other is a plain "Keep?"', () => {
  assert.equal(itemKind({ id: 'a', content: 'x', similar: null }), 'keep');
  assert.equal(itemKind({ id: 'a', content: 'x' }), 'keep');
  assert.equal(itemKind({ id: 'a', content: 'x', similar: { id: 'm', content: 'old' } }), 'replace');
  assert.equal(itemKind({ id: 'a', content: 'x', similar: { id: 'm' } }), 'keep');
});

test('global facts: split by scope, at most eight, and the move offered only while there is room', () => {
  assert.equal(MAX_GLOBAL, 8);
  const list = (n) => Array.from({ length: n }, (_, i) => ({ id: `g${i}`, scope: 'global' })).concat([{ id: 'w', scope: 'workspace' }, { id: 'old' }]);
  const split = splitByScope(list(3));
  assert.equal(split.global.length, 3);
  assert.deepEqual(split.workspace.map((m) => m.id), ['w', 'old']);       // entries without a scope belong to the workspace
  assert.equal(canMoveToGlobal(list(7)), true);
  assert.equal(canMoveToGlobal(list(8)), false);
});

test('"still true?" lists only memories the engine marks, never an earlier one', () => {
  const list = [{ id: 'a', still_true: true }, { id: 'b', still_true: false }, { id: 'c' }, { id: 'd', still_true: true, status: 'earlier' }];
  assert.deepEqual(stillTrueList(list).map((m) => m.id), ['a']);
});

test('the card is a small card in the corner, not a modal, with one click for each choice', () => {
  const card = read('components', 'MemoryCard.jsx');
  assert.ok(!/DialogBox|ConfirmDialog|role="dialog"/.test(card));
  for (const label of ["t('Keep')", "t('Not this')", "t('Never suggest this kind')", "t('Replace')", "t('Keep both')", "t('No')"]) assert.ok(card.includes(label), label);
  assert.match(card, /StarkLLM noticed one thing you could keep/);
  assert.match(card, /\/never`|'never'/);
  const css = read('components', 'MemoryCard.module.css');
  assert.match(css, /position: fixed/);
});

test('the card is mounted in the chat area and the hook only asks the engine', () => {
  const area = read('components', 'ChatArea.jsx');
  assert.match(area, /useMemoryCard\(\{ token, workspaceId, chatId, messageCount: messages\.length \}\)/);
  assert.match(area, /memoryCard\.card && <MemoryCard/);
  const hook = read('hooks', 'useMemoryCard.js');
  assert.match(hook, /\/card\/\$\{cid\}/);
  assert.ok(!/accept|replace/.test(hook), 'the hook never saves anything');
});

test('the engine refusal for a ninth global fact has a text', () => {
  assert.match(read('utils', 'memoryTexts.js'), /global_full/);
});

test('every new text exists in all ten languages, with the same placeholders', () => {
  const keys = [];
  for (const f of ['components/MemoryCard.jsx', 'components/MemoryEarlier.jsx', 'components/MemoryManager.jsx', 'utils/memoryTexts.js']) {
    for (const m of read(...f.split('/')).matchAll(/\bt\('((?:[^'\\]|\\.)*)'/g)) keys.push(m[1].replace(/\\'/g, "'"));
  }
  const fresh = ['StarkLLM noticed one thing you could keep', 'Never suggest this kind', 'Earlier ({count})', 'Valid from {from} to {to}', 'Yes, still true',
    'All my workspaces', 'Use in all my workspaces', 'Allow them again', 'Replace “{old}” with “{new}”?'];
  for (const k of fresh) assert.ok(keys.includes(k), k);
  for (const l of LANGS) {
    const dict = JSON.parse(read('i18n', `${l}.json`));
    for (const k of fresh.concat(['StarkLLM noticed {count} things you could keep', 'Nothing is saved unless you click.', 'Keep both'])) {
      assert.ok(dict[k] && dict[k] !== k, `${l}: ${k}`);
      assert.deepEqual((dict[k].match(/\{\w+\}/g) || []).sort(), (k.match(/\{\w+\}/g) || []).sort(), `${l}: ${k}`);
    }
  }
});
