// Lucy suggests a new chat with a summary when a chat gets long (utils/longChatHint.js, components/LongChatHint.jsx;
// engine: services/long_chat.py): when the offer shows, that it shows once per chat, and the way back from the new chat.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { SEEN_KEY, MAX_SEEN, seenChats, markSeen, offerNewChat, continuedFrom } from '../src/utils/longChatHint.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (...p) => fs.readFileSync(path.join(src, ...p), 'utf8').replace(/\r\n/g, '\n');

function memoryStorage() {
  const data = {};
  return { getItem: (k) => (k in data ? data[k] : null), setItem: (k, v) => { data[k] = String(v); }, data };
}

const LONG = { long: true, summary: 'GOALS:\n- a letter to the landlord', running: false };

test('the offer comes for a long chat with a summary, not while an answer is written or a summary is made', () => {
  assert.equal(offerNewChat(LONG, { chatId: 7, generating: false, seen: [] }), true);
  assert.equal(offerNewChat(LONG, { chatId: 7, generating: true, seen: [] }), false);
  assert.equal(offerNewChat({ ...LONG, running: true }, { chatId: 7, generating: false, seen: [] }), false);
  assert.equal(offerNewChat({ ...LONG, long: false }, { chatId: 7, generating: false, seen: [] }), false);
  assert.equal(offerNewChat({ ...LONG, summary: ' ' }, { chatId: 7, generating: false, seen: [] }), false);
  assert.equal(offerNewChat(null, { chatId: 7, generating: false, seen: [] }), false);
  assert.equal(offerNewChat(LONG, { chatId: NaN, generating: false, seen: [] }), false);   // a chat not saved yet
});

test('the offer comes at most once per chat, and the list on this PC stays small', () => {
  const storage = memoryStorage();
  assert.deepEqual(seenChats(storage), []);
  markSeen(7, storage);
  assert.equal(offerNewChat(LONG, { chatId: 7, generating: false, seen: seenChats(storage) }), false);
  assert.equal(offerNewChat(LONG, { chatId: 8, generating: false, seen: seenChats(storage) }), true);
  for (let id = 100; id < 100 + MAX_SEEN + 20; id += 1) markSeen(id, storage);
  const seen = seenChats(storage);
  assert.equal(seen.length, MAX_SEEN);
  assert.equal(seen[seen.length - 1], 100 + MAX_SEEN + 19);
  storage.setItem(SEEN_KEY, '{broken');
  assert.deepEqual(seenChats(storage), []);
});

test('a chat started from a summary shows where it came from, also when the old chat is gone', () => {
  assert.deepEqual(continuedFrom({ summary: 'GOALS:\n- x', upto_message_id: 0, continued_from: { id: 3, title: 'Rent' } }),
    { from: { id: 3, title: 'Rent' } });
  assert.deepEqual(continuedFrom({ summary: 'GOALS:\n- x', upto_message_id: 0, continued_from: null }), { from: null });
  assert.equal(continuedFrom({ summary: 'GOALS:\n- x', upto_message_id: 12, continued_from: null }), null);
  assert.equal(continuedFrom({ summary: '', upto_message_id: null }), null);
  assert.equal(continuedFrom(null), null);
});

test('the chat window shows the offer at the end of the chat and the note at its start', () => {
  const area = read('components', 'ChatArea.jsx');
  assert.match(area, /<LongChatOffer memory=\{memory\} chatId=\{chatId\} isGenerating=\{isGenerating\} \/>/);
  assert.match(area, /<ContinuedNote memory=\{memory\} onOpenChat=\{onOpenChat\} \/>/);
  const hint = read('components', 'LongChatHint.jsx');
  assert.match(hint, /memory\.newChat\(\)/);
  assert.match(hint, /onOpenChat\(start\.from\.id\)/);
});

test('every text of the offer is in all languages', () => {
  const keys = ['This chat is getting long. A new chat that starts with a summary of it often answers better.',
    'Start a new chat with a summary', 'Not now', 'This chat continues “{title}”. The AI starts with its summary.',
    'This chat starts with the summary of an earlier chat.', 'Open the earlier chat', 'Show summary'];
  for (const lang of ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa', 'pt']) {
    const dict = JSON.parse(read('i18n', `${lang}.json`));
    for (const k of keys) {
      assert.ok(dict[k], `${lang}: ${k}`);
      if (k.includes('{title}')) assert.ok(dict[k].includes('{title}'), `${lang}: ${k}`);
    }
  }
});
