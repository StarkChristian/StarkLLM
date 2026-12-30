import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseMemoryHeader, memorySources, provenance, rejectionCode, rememberText, sortMemories, groupMemories, usage, whyHere, sourceChatId, MEMORY_MAX_CHARS } from '../src/utils/memory.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');

test('the memory chip reads the header and ignores anything broken', () => {
  const header = encodeURIComponent(JSON.stringify([{ id: 'a', text: 'I prefer trains.', pinned: true }, { id: 'b', text: '' }, null, { text: 'no id' }]));
  assert.deepEqual(parseMemoryHeader(header), [{ id: 'a', text: 'I prefer trains.', pinned: true }]);
  assert.deepEqual(parseMemoryHeader(''), []);
  assert.deepEqual(parseMemoryHeader(null), []);
  assert.deepEqual(parseMemoryHeader('%E0%A4%A'), []);
  assert.deepEqual(parseMemoryHeader(encodeURIComponent('{"id":"a"}')), []);
  assert.deepEqual(memorySources(undefined), []);
});

test('every entry gets the provenance line that says where it came from', () => {
  assert.equal(provenance({ origin: 'user' }).kind, 'typed');
  assert.deepEqual(provenance({ origin: 'user', chat_id: 3, chat_title: 'Trip', chat_exists: true, from_role: 'user' }), { kind: 'userMessage', chat: 'Trip' });
  assert.equal(provenance({ origin: 'user', chat_id: 3, chat_title: 'Trip', chat_exists: true, from_role: 'assistant' }).kind, 'answer');
  assert.equal(provenance({ origin: 'user', chat_id: 3, chat_title: 'Trip', chat_exists: true }).kind, 'chat');
  assert.equal(provenance({ origin: 'user', chat_id: 3, chat_title: null, chat_exists: false }).kind, 'deletedChat');
  assert.deepEqual(provenance({ origin: 'suggestion', status: 'active', chat_id: 3, chat_title: 'Trip', chat_exists: true }), { kind: 'acceptedFrom', chat: 'Trip' });
  assert.equal(provenance({ origin: 'suggestion', status: 'active' }).kind, 'accepted');
  assert.equal(provenance({ origin: 'suggestion', status: 'suggested', chat_id: 3, chat_title: 'Trip', chat_exists: true }).kind, 'suggestedFrom');
  assert.equal(provenance({ origin: 'suggestion', status: 'suggested' }).kind, 'suggested');
  assert.equal(provenance({ origin: 'legacy', status: 'active' }).kind, 'legacy');
  assert.equal(provenance(null).kind, 'typed');
});

test('a refused memory gives its code so the app can warn in the user\'s language', () => {
  assert.equal(rejectionCode({ detail: { code: 'addresses_ai', message: '...' } }), 'addresses_ai');
  assert.equal(rejectionCode({ detail: 'Not found' }), null);
  assert.equal(rejectionCode(null), null);
});

test('"Remember this" offers the text without tool blocks and within the limit', () => {
  assert.equal(rememberText('I live in Graz.\n```json\n{"x":1}\n```\nThanks'), 'I live in Graz.\n \nThanks');
  assert.equal(rememberText('x'.repeat(MEMORY_MAX_CHARS + 50)).length, MEMORY_MAX_CHARS);
  assert.equal(rememberText(undefined), '');
});

test('pinned memories come first, then the newest', () => {
  const order = sortMemories([
    { id: 'old', created_at: '2026-01-01' }, { id: 'pin', pinned: true, created_at: '2025-01-01' }, { id: 'new', created_at: '2026-11-01' },
  ]).map((m) => m.id);
  assert.deepEqual(order, ['pin', 'new', 'old']);
});

test('the app writes memory only from a click of the user', () => {
  // only the memory panel (typed, edited, accepted) and "Remember this" on a message call the memory routes
  const writers = [];
  const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).forEach((e) => {
    const f = path.join(d, e.name);
    if (e.isDirectory()) return walk(f);
    if (!/\.(jsx?|mjs)$/.test(e.name)) return;
    const code = fs.readFileSync(f, 'utf8');
    // the switches of a workspace (/memory/{id}/settings, memory step 2) are no memory: they only turn its use on or off
    const urls = code.match(/\/api\/v1\/chat\/memory\/[^`'"]*/g) || [];
    // the end-of-chat card route (/card/{chat}) only reads the suggestions that exist (memory step 3)
    if (urls.some((u) => !/\/settings$|\/card\//.test(u))) writers.push(path.relative(src, f).split(path.sep).join('/'));
  });
  walk(src);
  // the card (one click each: keep, replace, not this); "Remember for the next form?" after a filled form is saved
  assert.deepEqual(writers.sort(), ['components/FormRemember.jsx', 'components/MemoryCard.jsx', 'components/MemoryManager.jsx',
    'components/RememberThis.jsx']);
  const form = fs.readFileSync(path.join(src, 'components', 'FormRemember.jsx'), 'utf8');
  assert.match(form, /onClick=\{remember\}/);    // the ticked lines are saved only by the user's button
  assert.ok(!/useEffect\([^]*?fetch\(/.test(form), 'nothing is saved when the panel appears');
  const remember = fs.readFileSync(path.join(src, 'components', 'RememberThis.jsx'), 'utf8');
  assert.match(remember, /onSubmit=/);         // saved by the user's button, after the user saw (and could edit) the text
});

test('a deleted memory waits for "Undo", and closing the dialog deletes what still waits', async () => {
  const { createPendingDeletes } = await import('../src/utils/memory.js');
  const timers = new Map();
  let next = 0;
  const committed = [];
  const done = [];
  const p = createPendingDeletes({
    commit: (id) => committed.push(id),
    setTimer: (fn) => { const h = ++next; timers.set(h, fn); return h; },
    clearTimer: (h) => timers.delete(h),
  });
  p.schedule('a', (id) => done.push(id));
  p.schedule('b');
  p.schedule('c');
  assert.equal(p.undo('b'), true, 'b comes back');
  assert.equal(p.undo('b'), false, 'only once');
  [...timers.values()][0]();   // a: the wait is over
  assert.deepEqual(committed, ['a']);
  assert.deepEqual(done, ['a']);
  p.flush();                   // the dialog closes: c is deleted at once
  assert.deepEqual(committed, ['a', 'c']);
  assert.equal(p.has('c'), false);
});

test('the memory dialog: every button can be reached by keyboard and has a name; deleting all asks in the app', () => {
  const jsx = fs.readFileSync(path.join(src, 'components', 'MemoryManager.jsx'), 'utf8');
  assert.doesNotMatch(jsx, /window\.confirm/);
  assert.match(jsx, /<ConfirmDialog/);
  assert.match(jsx, /className=\{styles\.closeBtn\}[^>]*aria-label=\{t\('Close'\)\}/);
  // export and delete-all stay in the Tab order when there is nothing to export (aria-disabled, not disabled)
  assert.match(jsx, /handleExport\(\); \}\} aria-disabled=\{nothing\}/);
  assert.doesNotMatch(jsx, /clearBtn\}[^>]*\sdisabled=/);
  assert.match(jsx, /t\('Undo'\)/);
});

test('the panel groups pinned and other memories and counts the answers that used them', () => {
  const g = groupMemories([
    { id: 'old', created_at: '2026-01-01' }, { id: 'pin', pinned: true, created_at: '2025-01-01' }, { id: 'new', created_at: '2026-11-01' },
  ]);
  assert.deepEqual(g.pinned.map((m) => m.id), ['pin']);
  assert.deepEqual(g.other.map((m) => m.id), ['new', 'old']);
  assert.deepEqual(usage({ used_count: 3, last_used: '2026-12-01T10:00:00+00:00' }), { used: true, count: 3, last: '2026-12-01T10:00:00+00:00' });
  // entries of older versions have no fields: not used yet
  assert.deepEqual(usage({}), { used: false, count: 0, last: null });
  assert.equal(usage({ used_count: 0, last_used: null }).used, false);
  assert.equal(usage(null).used, false);
  assert.deepEqual(whyHere({ origin: 'user', chat_id: 3, chat_title: 'Trip', chat_exists: true, from_role: 'user' }), { kind: 'userMessage', chat: 'Trip' });
  assert.equal(sourceChatId({ chat_id: 3, chat_exists: true }), 3);
  assert.equal(sourceChatId({ chat_id: 3, chat_exists: false }), null);
  assert.equal(sourceChatId({ origin: 'user' }), null);
});

test('the panel says what memory is at the top and shows where, why and how often; every new text exists in ten languages', () => {
  const jsx = fs.readFileSync(path.join(src, 'components', 'MemoryManager.jsx'), 'utf8');
  assert.match(jsx, /styles\.description[\s\S]{0,80}Memory is a short list of facts/);
  assert.match(jsx, /usageLine\(mem\)/);
  assert.match(jsx, /whyLine\(mem\)/);
  assert.match(jsx, /groups\.pinned/);
  assert.match(jsx, /day\(u\.last/);                     // the date in the UI calendar (Solar Hijri in Persian)
  const keys = [...jsx.matchAll(/t\('((?:[^'\\]|\\.)*)'/g)].map((m) => m[1].replace(/\\'/g, "'"));
  const fresh = keys.filter((k) => /^(Memory is a short list|Not used in an answer|Used in answers|You chose|StarkLLM suggested it|An older version of StarkLLM saved|You wrote it yourself|Why is this here|Pinned memories|Other memories|Open the chat)/.test(k));
  assert.ok(fresh.length >= 14, `found ${fresh.length} new texts`);
  for (const lang of ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa']) {
    const dict = JSON.parse(fs.readFileSync(path.join(src, 'i18n', `${lang}.json`), 'utf8'));
    for (const k of fresh) {
      assert.ok(dict[k] && dict[k] !== k, `${lang}: ${k}`);
      assert.deepEqual((dict[k].match(/\{\w+\}/g) || []).sort(), (k.match(/\{\w+\}/g) || []).sort(), `${lang}: placeholders of ${k}`);
    }
  }
});

test('a date of the Persian panel is Solar Hijri', async () => {
  const { formatDay } = await import('../src/i18n/locales.js');
  assert.match(formatDay('2026-12-20', 'fa', { dateStyle: 'medium' }), /\u06f1\u06f4\u06f0\u06f5/);   // 1405
});

test('"Remember this" in a workspace with memory off says so and offers to turn it on (design 5.1)', async () => {
  const { rememberPlan } = await import('../src/utils/memory.js');
  assert.deepEqual(rememberPlan({ memory: false, recall: false }), { off: true, turnOnFirst: false }, 'off stays off unless ticked');
  assert.deepEqual(rememberPlan({ memory: false }, true), { off: true, turnOnFirst: true });
  assert.deepEqual(rememberPlan({ memory: true }, true), { off: false, turnOnFirst: false }, 'nothing to turn on');
  // a switch that could not be read is not taken for "off"
  for (const unknown of [null, undefined, {}, { memory: 'no' }, 'off']) {
    assert.deepEqual(rememberPlan(unknown, true), { off: false, turnOnFirst: false }, String(unknown));
  }
});

test('"Remember this" keeps the workspace and chat of its message when another chat is opened meanwhile', () => {
  const jsx = fs.readFileSync(path.join(src, 'components', 'RememberThis.jsx'), 'utf8').replace(/\r\n/g, '\n');
  // the props are read once, when the window opens; every later use reads the pinned values
  assert.match(jsx, /export default function RememberThis\(\{ msg, workspaceId: openIn, chatId: openChat,/);
  assert.match(jsx, /const \[\{ workspaceId, chatId \}\] = useState\(\(\) => \(\{ workspaceId: openIn, chatId: openChat \}\)\);/);
  assert.equal((jsx.match(/\bopenIn\b/g) || []).length, 2, 'openIn is read only to pin it');
  assert.equal((jsx.match(/\bopenChat\b/g) || []).length, 2, 'openChat is read only to pin it');
  // the switch is read for that workspace, and the effect names everything it uses
  assert.match(jsx, /\}, \[workspaceId, settingsUrl, token\]\);/);
});
