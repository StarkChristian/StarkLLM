import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseMemoryHeader, memorySources, splitMemorySources, memorySwitches } from '../src/utils/memory.js';

// Memory step 2: the switches of a workspace, the chips of earlier chats an answer quoted, the one-time offer.
const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (...p) => fs.readFileSync(path.join(src, ...p), 'utf8');

test('an answer\'s sources split into memories, quoted earlier chats and the offer; the offer only in a live answer', () => {
  const list = [
    { id: 'm1', text: 'I prefer trains.', pinned: false },
    { kind: 'chat', id: 'chat-7', chat_id: 7, title: 'Landlord letter', date: '2026-11-03', text: 'Mr Keller ...' },
    { kind: 'chat', id: 'chat-x', chat_id: 'x', title: 'broken' },
    { kind: 'recall_offer', id: 'recall-offer', text: '' },
    { kind: 'other', id: 'o', text: 'unknown kinds are left out' },
  ];
  const live = parseMemoryHeader(encodeURIComponent(JSON.stringify(list)));
  assert.deepEqual(splitMemorySources(live), {
    memories: [{ id: 'm1', text: 'I prefer trains.', pinned: false }],
    chats: [{ kind: 'chat', id: 'chat-7', chatId: 7, title: 'Landlord letter', date: '2026-11-03', text: 'Mr Keller ...' }],
    offer: true,
  });
  // a saved answer that is opened again does not offer it again
  assert.equal(splitMemorySources(memorySources(list)).offer, false);
  assert.equal(splitMemorySources(memorySources(list)).chats.length, 1);
  assert.deepEqual(splitMemorySources(undefined), { memories: [], chats: [], offer: false });
});

test('the switches default to memory on and the look into earlier chats off', () => {
  assert.deepEqual(memorySwitches(null), { memory: false, recall: false, indexed: 0 }, 'memory is off unless turned on');
  assert.deepEqual(memorySwitches({ memory: false, recall: true, indexed: 12 }), { memory: false, recall: true, indexed: 12 });
  assert.deepEqual(memorySwitches({ memory: 'no', indexed: -1 }), { memory: false, recall: false, indexed: 0 });
});

test('the switches are in the memory panel and on the workspace settings page; off asks whether to delete the index', () => {
  const sw = read('components', 'MemorySwitches.jsx');
  assert.match(sw, /role="switch"/);
  assert.match(sw, /row\('memory', t\('Use memory'\)/);
  assert.match(sw, /row\('recall', t\('Look into earlier chats'\)/);
  assert.match(sw, /key === 'recall' && !value && next\.indexed > 0\) setAskDelete\(true\)/);
  assert.match(sw, /recall-index`, \{ method: 'DELETE'/);
  const panel = read('components', 'MemoryManager.jsx');
  assert.match(panel, /with the switch below\.'\)\}\s*<\/div>\s*<MemorySwitches workspaceId=\{workspace\.id\}/);
  assert.doesNotMatch(panel, /To switch memory off, delete the entries/);
  assert.match(read('components', 'SettingsInstructions.jsx'), /<MemorySwitches workspaceId=\{activeWorkspace\.id\}/);
});

test('a quoted earlier chat is a chip with its title and date that opens the chat; the offer card turns it on', () => {
  const chips = read('components', 'RecallChips.jsx');
  assert.match(chips, /onOpenChat\(c\.chatId\)/);
  assert.match(chips, /day\(c\.date, \{ dateStyle: 'medium' \}\)/);          // the UI calendar: Solar Hijri in Persian
  assert.match(chips, /JSON\.stringify\(\{ recall: true \}\)/);
  const area = read('components', 'ChatArea.jsx');
  assert.match(area, /<RecallChips chats=\{mem\.chats\} onOpenChat=\{onOpenChat\} \/>/);
  assert.match(area, /mem\.offer && <RecallOffer workspaceId=\{workspaceId\} token=\{token\} \/>/);
  assert.match(area, /onOpenChat=\{onOpenChat \? steady\.onOpenChat : null\}/);
});

test('every new text exists in ten languages with the same placeholders', () => {
  const files = ['MemorySwitches.jsx', 'RecallChips.jsx', 'SettingsInstructions.jsx', 'MemoryManager.jsx'].map((f) => read('components', f)).join('\n');
  const keys = [...files.matchAll(/t\('((?:[^'\\]|\\.)*)'/g)].map((m) => m[1].replace(/\\'/g, "'"));
  const fresh = keys.filter((k) => /earlier chat|switch below|Use memory|saved facts of this workspace|Delete the index|^Keep it$|setting could not be saved|Memory in this workspace/.test(k));
  assert.ok(fresh.length >= 13, `found ${fresh.length} new texts`);
  for (const lang of ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa']) {
    const dict = JSON.parse(fs.readFileSync(path.join(src, 'i18n', `${lang}.json`), 'utf8'));
    for (const k of [...fresh, 'Turn on', 'No, thanks']) {
      assert.ok(dict[k] && dict[k] !== k, `${lang}: ${k}`);
      assert.deepEqual((dict[k].match(/\{\w+\}/g) || []).sort(), (k.match(/\{\w+\}/g) || []).sort(), `${lang}: placeholders of ${k}`);
    }
  }
});
