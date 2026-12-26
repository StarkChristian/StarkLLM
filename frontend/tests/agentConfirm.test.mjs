// The confirm card (docs/design/safe-agent.md, 4): one shape for every yes, built from what the code knows
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { verbOf, fromWebTask, fromTool, redLines, needsTick, VERBS, factsText, factsHash } from '../src/utils/agentConfirm.js';

test('the verb comes from the button\'s own words, in every language of the app', () => {
  const cases = [
    ['Pay now', 'pay'], ['Jetzt zahlungspflichtig bestellen', 'pay'], ['Pagar ahora', 'pay'], ['Ödeme yap', 'pay'],
    ['支払う', 'pay'], ['\u067e\u0631\u062f\u0627\u062e\u062a', 'pay'], ['\u0627\u062f\u0641\u0639\u0020\u0627\u0644\u0622\u0646', 'pay'],
    ['Buy now', 'buy'], ['In den Warenkorb und kaufen', 'buy'], ['Commander', 'buy'], ['Acquista', 'buy'], ['Satın al', 'buy'],
    ['购买', 'buy'], ['\u062e\u0631\u06cc\u062f', 'buy'],
    ['Book a table', 'book'], ['Jetzt buchen', 'book'], ['Réserver', 'book'], ['Prenota', 'book'], ['予約する', 'book'],
    ['Delete account', 'delete'], ['Löschen', 'delete'], ['Supprimer', 'delete'], ['Sil', 'delete'], ['\u062d\u0630\u0641', 'delete'], ['删除', 'delete'],
    ['Publish', 'publish'], ['Post', 'publish'], ['Veröffentlichen', 'publish'], ['投稿する', 'publish'],
    ['Send', 'send'], ['Absenden', 'send'], ['Envoyer', 'send'], ['Invia', 'send'], ['Gönder', 'send'], ['送信', 'send'], ['\u0627\u0631\u0633\u0627\u0644', 'send'],
    ['Weiter', 'change'], ['Next', 'change'],
  ];
  for (const [label, verb] of cases) assert.equal(verbOf(label), verb, label);
  // a word that only starts like one does not count
  for (const label of ['Bookmark', 'Postleitzahl', 'Silber', 'Ordner', 'Comprobar', 'Exclusive offer']) assert.equal(verbOf(label), 'change', label);
  assert.equal(verbOf('Next', { how: 'effect' }), 'send');
  assert.equal(verbOf('Weiter', { pays: true }), 'pay');
});

test('a web task question becomes a card with the site, never the model\'s choice of words', () => {
  const ask = { qid: 'q1', kind: 'confirm', text: 'Bestellen', url: 'https://shop.example/cart', extra: { notInTask: true, modelSays: 'x'.repeat(500) } };
  const c = fromWebTask(ask);
  assert.equal(c.id, 'q1');
  assert.equal(c.cls, 'outward');
  assert.equal(c.verb, 'buy');
  assert.deepEqual(c.where, { kind: 'site', name: 'shop.example', host: 'shop.example' });
  assert.equal(c.modelSays.length, 200);
  assert.deepEqual(redLines(c), ['notInTask']);
  assert.equal(needsTick(c), true);
  // a verb the desktop app names wins; one it does not know is ignored
  assert.equal(fromWebTask({ ...ask, extra: { verb: 'delete' } }).verb, 'delete');
  assert.equal(fromWebTask({ ...ask, extra: { verb: 'launch' } }).verb, 'buy');
  // the held request of a click names its own host
  assert.equal(fromWebTask({ ...ask, extra: { how: 'effect', host: 'api.pay.example' } }).where.name, 'api.pay.example');
  // no red line: no tick
  assert.equal(needsTick(fromWebTask({ ...ask, extra: {} })), false);
  assert.equal(needsTick(fromWebTask({ ...ask, extra: { readOutside: 'mail.example' } })), true);
});

test('a web step that might pay, buy or sign in is the user\'s own step: its card does not say StarkLLM wants to pay or buy', () => {
  const at = (text, extra = {}) => fromWebTask({ qid: 'q2', kind: 'confirm', text, url: 'https://shop.example/', extra });
  for (const label of ['Payment methods', 'Pay later options', 'Order history', 'Check out our blog', 'Bestellübersicht']) {
    assert.equal(at(label, { pay: 'ask' }).ownStep, true, label);
    assert.equal(at(label).ownStep, true, `${label} (words alone)`);
  }
  assert.equal(at('Weiter', { pay: 'ask' }).ownStep, true);
  assert.equal(at('Send message').ownStep, false);
  assert.equal(at('Delete draft').ownStep, false);
  const card = readFileSync(new URL('../src/components/AgentConfirmCard.jsx', import.meta.url), 'utf8');
  assert.match(card, /if \(c\.ownStep\) return site;/);
  assert.match(card, /const site = shown\(c\.where\.name\);/);
});

test('a tool call becomes a card of its class; reading outside data alone keeps the tool card\'s own tick', () => {
  const c = fromTool({ toolName: 'ext__mail__send_message', label: 'mail / send_message', policy: { tier: 'exec', outside: true, taintedBy: 'web / fetch' } });
  assert.equal(c.cls, 'outward');
  assert.equal(c.verb, 'send');
  assert.deepEqual(redLines(c), ['readOutside']);
  assert.equal(needsTick(c), false);
  assert.equal(fromTool({ toolName: 'read_file', policy: { tier: 'read' } }).cls, 'read');
  assert.equal(fromTool({ toolName: 'x', policy: null }).cls, 'outward');   // unknown counts as outward
  assert.ok(VERBS.includes(c.verb));
});

test('both cards use the one card; there is never an "always" on it', () => {
  const read = (f) => readFileSync(new URL(`../src/components/${f}`, import.meta.url), 'utf8');
  const card = read('AgentConfirmCard.jsx');
  const web = read('WebTaskCard.jsx');
  assert.match(web, /if \(ask\.kind === 'confirm'\) return <WebTaskConfirm ask=\{ask\} onReply=\{onReply\} \/>;/);
  assert.match(read('ToolCallCard.jsx'), /confirmHeadline\(fromTool\(/);
  assert.doesNotMatch(card, /Always allow/);
  assert.match(card, /disabled=\{!ready\}/);
  assert.match(card, /I have checked what is sent and want this\./);
});

test('a card has an id, a rev and a stable hash of its facts, without protected values', async () => {
  const ask = { qid: 'q7', text: 'Send', url: 'https://x.example/f', extra: { rev: 2, sends: [{ label: 'Name', value: 'Ana' }, { label: 'PIN', value: '1234', filled: true }], modelSays: 'trust me' } };
  const c = fromWebTask(ask);
  assert.equal(c.rev, 2);
  assert.doesNotMatch(factsText(c), /1234|trust me|q7/);
  const again = fromWebTask({ ...ask, extra: { ...ask.extra, modelSays: 'other words' } });
  assert.equal(await factsHash(c), await factsHash(again));   // the model's words are no fact
  const changed = fromWebTask({ ...ask, extra: { ...ask.extra, sends: [{ label: 'Name', value: 'Bob' }] } });
  assert.notEqual(await factsHash(c), await factsHash(changed));
  assert.match(await factsHash(c), /^[0-9a-f]{64}$/);
  assert.equal(fromWebTask({ ...ask, extra: { rev: -1 } }).rev, 0);
});
