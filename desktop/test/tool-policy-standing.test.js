// tool-policy.js with the user's standing levels for connections (permissions-core.js `standing`): "never" closes the
// tools of that kind, "allow" lets reading tools run without the card in every chat, but not after content of another
// source is in the chat; tools that change, run, send or delete still ask.
const test = require('node:test');
const assert = require('node:assert/strict');
const { createPolicy } = require('../tool-policy');

const levels = {};
const policy = createPolicy({ standing: (id, tier) => (levels[`${id}/${tier}`] || '') });

test('nothing set: the rules as before', () => {
  const c = policy.check({ serverId: 'files', tool: 'read_file', tier: 'read', chatId: 1 });
  assert.equal(c.ask, true);
  assert.equal(c.blocked, false);
  assert.deepEqual(policy.authorize({ serverId: 'files', tool: 'read_file', tier: 'read', chatId: 1 }), { ok: false, error: 'needs-approval' });
});

test('reading allowed by the user runs without the card, until content of another source is in the chat', () => {
  levels['files/read'] = 'allow';
  assert.equal(policy.check({ serverId: 'files', tool: 'read_file', tier: 'read', chatId: 2 }).ask, false);
  assert.deepEqual(policy.authorize({ serverId: 'files', tool: 'read_file', tier: 'read', chatId: 2 }), { ok: true, auto: true });
  policy.noteResult({ chatId: 2, untrusted: true, server: 'Mail', serverId: 'mail', tool: 'read_mail' });
  assert.equal(policy.check({ serverId: 'files', tool: 'read_file', tier: 'read', chatId: 2 }).ask, true);
  // writing still asks
  assert.equal(policy.check({ serverId: 'files', tool: 'write_file', tier: 'write', chatId: 3 }).ask, true);
  delete levels['files/read'];
});

test('closed by the user: blocked, also with the yes in the chat', () => {
  levels['files/exec'] = 'never';
  const c = policy.check({ serverId: 'files', tool: 'delete_file', tier: 'exec', chatId: 4 });
  assert.equal(c.blocked, true);
  assert.deepEqual(policy.authorize({ serverId: 'files', tool: 'delete_file', tier: 'exec', chatId: 4, approval: { confirmed: true, checked: true } }), { ok: false, error: 'tool-blocked' });
  levels['files/read'] = 'never';
  assert.deepEqual(policy.authorize({ serverId: 'files', tool: 'read_file', tier: 'read', chatId: 4, approval: { confirmed: true } }), { ok: false, error: 'tool-blocked' });
});

test('a standing function that fails changes nothing', () => {
  const p = createPolicy({ standing: () => { throw new Error('x'); } });
  assert.equal(p.check({ serverId: 's', tool: 't', tier: 'read', chatId: 1 }).blocked, false);
});
