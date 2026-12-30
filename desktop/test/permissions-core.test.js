// The one decision about what Lucy may do on a site, in a local tool or with a connection (permissions-core.js,
// docs/design/safe-agent.md section 5): fixed cells, defaults, the user's levels, loosening only after a yes, the older
// site rules taken over, one encrypted file per account. No Electron.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { createPermissions, decideIn, keyOf } = require('../permissions-core');

// a stand-in for the computer's key store: reversible, but not plain text
const seal = (s) => Buffer.from(Buffer.from(s, 'utf8').toString('base64').split('').reverse().join(''), 'utf8');
const unseal = (b) => Buffer.from(b.toString('utf8').split('').reverse().join(''), 'base64').toString('utf8');
const tmpDir = () => fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-perm-'));
const site = (host) => ({ kind: 'site', host });
const conn = (id) => ({ kind: 'connection', id });
const N8N = { kind: 'local', origin: 'http://127.0.0.1:5678' };

test('the places: only clean hosts, exact local addresses and plain connection ids', () => {
  assert.equal(keyOf(site('WWW.Example.ORG.')), 'site:example.org');
  assert.equal(keyOf(N8N), 'local:http://127.0.0.1:5678');
  assert.equal(keyOf(conn('files')), 'connection:files');
  for (const bad of [site(''), site('exa mple.org'), site('a..b'), site('.x.org'), { kind: 'local', origin: 'http://192.168.1.1:80' },
    { kind: 'local', origin: 'https://example.com:443' }, conn(''), conn('a b'), { kind: 'desktop', id: 'windows' }, null, 'site:x.org']) {
    assert.equal(keyOf(bad), '', JSON.stringify(bad));
  }
});

test('fixed cells hold whatever is stored', () => {
  const rows = { 'site:shop.example': { read: 'allow', prepare: 'allow', outward: 'allow' } };
  // the user's own steps
  assert.deepEqual(decideIn(rows, { subject: site('shop.example'), cls: 'user' }), { level: 'user', fixed: true, why: 'user-only' });
  // outward is never 'allow', even when a file says so
  assert.equal(decideIn(rows, { subject: site('shop.example'), cls: 'outward' }).level, 'ask');
  // an unknown class counts as outward
  assert.equal(decideIn(rows, { subject: site('shop.example'), cls: 'delete-everything' }).level, 'ask');
  assert.equal(decideIn(rows, { subject: site('shop.example'), cls: undefined }).level, 'ask');
  // nobody there: ask becomes never, and outward is always never
  assert.equal(decideIn(rows, { subject: site('shop.example'), cls: 'outward', unattended: true }).level, 'never');
  assert.equal(decideIn({}, { subject: conn('files'), cls: 'read', unattended: true }).level, 'never');
  assert.equal(decideIn(rows, { subject: site('shop.example'), cls: 'read', unattended: true }).level, 'allow');
  // a place that is not a known kind (the desktop, another program) is never
  assert.equal(decideIn({}, { subject: { kind: 'desktop', id: 'windows' }, cls: 'read' }).level, 'never');
});

test('defaults: ordinary sites read and fill, sensitive kinds ask first, outward asks, connections ask', () => {
  assert.equal(decideIn({}, { subject: site('wikipedia.org'), cls: 'read' }).level, 'allow');
  assert.equal(decideIn({}, { subject: site('wikipedia.org'), cls: 'prepare' }).level, 'allow');
  assert.equal(decideIn({}, { subject: site('wikipedia.org'), cls: 'outward' }).level, 'ask');
  for (const cls of ['read', 'prepare', 'outward']) assert.equal(decideIn({}, { subject: conn('files'), cls }).level, 'ask', cls);
  const why = decideIn({}, { subject: site('wikipedia.org'), cls: 'read' }).why;
  assert.equal(why, 'default');
  for (const h of ['sparkasse.de', 'paypal.com', 'elster.de', 'doctolib.de']) assert.equal(decideIn({}, { subject: site(h), cls: 'read' }).level, 'ask', h);
  // the user allowed a bank: it is read without the question, sending still asks
  const rows = { 'site:sparkasse.de': { read: 'allow' } };
  assert.equal(decideIn(rows, { subject: site('sparkasse.de'), cls: 'read' }).level, 'allow');
  assert.equal(decideIn(rows, { subject: site('sparkasse.de'), cls: 'outward' }).level, 'ask');
  // adult sites are never opened, also when a file says allow
  assert.deepEqual(decideIn({ 'site:pornhub.com': { read: 'allow' } }, { subject: site('pornhub.com'), cls: 'read' }), { level: 'never', fixed: true, why: 'adult' });
});

test('a local tool only when the task names it, and never unattended', () => {
  assert.equal(decideIn({}, { subject: N8N, cls: 'read' }).level, 'never');
  assert.equal(decideIn({}, { subject: N8N, cls: 'read', named: true }).level, 'allow');
  assert.equal(decideIn({}, { subject: N8N, cls: 'outward', named: true }).level, 'ask');
  assert.equal(decideIn({}, { subject: N8N, cls: 'read', named: true, unattended: true }).level, 'never');
});

test('a site the user closed is closed for every class, also its subdomains; the most exact rule counts', () => {
  const rows = { 'site:example.org': { read: 'never' }, 'site:shop.example.org': { read: 'allow' } };
  for (const cls of ['read', 'prepare', 'outward']) assert.equal(decideIn(rows, { subject: site('www.example.org'), cls }).level, 'never', cls);
  assert.equal(decideIn(rows, { subject: site('a.b.example.org'), cls: 'prepare' }).level, 'never');
  assert.equal(decideIn(rows, { subject: site('shop.example.org'), cls: 'read' }).level, 'allow');
  assert.equal(decideIn(rows, { subject: site('pay.shop.example.org'), cls: 'outward' }).level, 'ask');
  assert.equal(decideIn(rows, { subject: site('notexample.org'), cls: 'read' }).level, 'allow');
});

test('loosening needs the yes, tightening works at once', () => {
  const p = createPermissions({});
  assert.deepEqual(p.set(site('shop.example'), 'prepare', 'never'), { ok: true, before: 'allow', after: 'never', loosens: false });
  assert.equal(p.decide({ subject: site('shop.example'), cls: 'prepare' }).level, 'never');
  const asked = p.set(site('shop.example'), 'prepare', 'allow');
  assert.equal(asked.needsConfirm, true);
  assert.equal(p.decide({ subject: site('shop.example'), cls: 'prepare' }).level, 'never', 'nothing changed without the yes');
  // going back to the default is loosening here too
  assert.equal(p.set(site('shop.example'), 'prepare', '').needsConfirm, true);
  assert.equal(p.set(site('shop.example'), 'prepare', 'allow', { confirmed: true }).ok, true);
  assert.equal(p.decide({ subject: site('shop.example'), cls: 'prepare' }).level, 'allow');
  // a connection's reads: from ask to allow needs the yes
  assert.equal(p.set(conn('files'), 'read', 'allow').needsConfirm, true);
  assert.equal(p.set(conn('files'), 'read', 'allow', { confirmed: 'yes' }).needsConfirm, true, 'only true counts');
  // outward can never be allow
  assert.deepEqual(p.set(site('shop.example'), 'outward', 'allow', { confirmed: true }), { error: 'fixed' });
  assert.equal(p.set(site('shop.example'), 'outward', 'never').ok, true);
  assert.equal(p.set(site('shop.example'), 'outward', 'ask').needsConfirm, true);
  for (const bad of [[site('shop.example'), 'user', 'allow'], [site('shop.example'), 'read', 'maybe'], [site('bad host'), 'read', 'never']]) {
    assert.deepEqual(p.set(...bad), { error: 'invalid' }, JSON.stringify(bad));
  }
});

test('one encrypted file per account; another account does not see it', () => {
  const dir = tmpDir();
  const a = createPermissions({ dir, account: 'anna', seal, unseal });
  assert.equal(a.persistent, true);
  a.set(site('shop.example'), 'read', 'never');
  const files = fs.readdirSync(dir).filter((f) => f.endsWith('.bin'));
  assert.equal(files.length, 1);
  const raw = fs.readFileSync(path.join(dir, files[0]), 'utf8');
  assert.ok(!raw.includes('shop.example'), 'no host in plain text');
  assert.ok(!files[0].includes('anna'), 'the file name does not say who it belongs to');
  assert.equal(createPermissions({ dir, account: 'anna', seal, unseal }).decide({ subject: site('shop.example'), cls: 'read' }).level, 'never');
  assert.equal(createPermissions({ dir, account: 'ben', seal, unseal }).decide({ subject: site('shop.example'), cls: 'read' }).level, 'allow');
});

test('without encryption nothing is written; a damaged file gives the defaults, never allow', () => {
  const dir = tmpDir();
  const p = createPermissions({ dir, account: 'anna' });
  assert.equal(p.persistent, false);
  p.set(site('shop.example'), 'read', 'never');
  assert.deepEqual(fs.readdirSync(dir), []);
  const q = createPermissions({ dir, account: 'anna', seal, unseal });
  q.set(conn('files'), 'read', 'never');
  fs.writeFileSync(q.save() && fs.readdirSync(dir).map((f) => path.join(dir, f)).find((f) => f.endsWith('.bin')), 'garbage');
  const r = createPermissions({ dir, account: 'anna', seal, unseal });
  assert.equal(r.unreadable, true);
  assert.equal(r.decide({ subject: conn('files'), cls: 'read' }).level, 'ask');
  // a file that says outward: allow is read as ask
  const dir2 = tmpDir();
  const file = require('../permissions-core').fileOf(dir2, 'anna');
  fs.writeFileSync(file, seal(JSON.stringify({ v: 1, adopted: true, rows: { 'site:shop.example': { outward: 'allow' }, 'nonsense': { read: 'allow' }, 'site:x y': { read: 'allow' } } })));
  const s = createPermissions({ dir: dir2, account: 'anna', seal, unseal });
  assert.equal(s.decide({ subject: site('shop.example'), cls: 'outward' }).level, 'ask');
  assert.deepEqual(s.list().map((e) => e.key), ['site:shop.example']);
});

test('the older site rules are taken over once and kept up to date for an older version', () => {
  const dir = tmpDir();
  const mirrored = [];
  const legacy = () => ({ 'bank.example': 'allow', 'bad.example': 'block', 'odd.example': 'maybe', 'bad host': 'allow' });
  const p = createPermissions({ dir, account: 'anna', seal, unseal, legacy, mirror: (h, r) => mirrored.push([h, r]) });
  assert.equal(p.siteRule('bank.example'), 'allow');
  assert.equal(p.siteRule('www.bad.example'), 'block');
  assert.equal(p.siteRule('odd.example'), '');
  assert.deepEqual(p.siteRules(), { 'bank.example': 'allow', 'bad.example': 'block' });
  // removed by the user: not taken over again at the next start
  p.set(site('bad.example'), 'read', '', { confirmed: true });
  assert.deepEqual(mirrored, [['bad.example', null]]);
  const again = createPermissions({ dir, account: 'anna', seal, unseal, legacy });
  assert.equal(again.siteRule('bad.example'), '');
  // a rule set now is mirrored in the older shape
  again.set(site('news.example'), 'read', 'never');
  assert.deepEqual(again.siteRules(), { 'bank.example': 'allow', 'news.example': 'block' });
});

test('the list for the settings page shows the level in force and what the user set', () => {
  const p = createPermissions({});
  p.set(site('mybank.de'), 'read', 'never');
  p.set(conn('files'), 'outward', 'never');
  const rows = Object.fromEntries(p.list().map((r) => [r.key, r]));
  assert.deepEqual(rows['site:mybank.de'].levels, { read: 'never', prepare: 'allow', outward: 'ask' });
  assert.deepEqual(rows['site:mybank.de'].set, { read: 'never', prepare: '', outward: '' });
  assert.deepEqual(rows['connection:files'].levels, { read: 'ask', prepare: 'ask', outward: 'never' });
  assert.equal(p.decide({ subject: site('mybank.de'), cls: 'outward' }).level, 'never', 'closed site: outward never too');
});

test('connections: reading may be allowed, changing asks at least in this version, closed means closed', () => {
  const p = createPermissions({});
  assert.equal(p.standing('files', 'read'), '', 'nothing set: the rules of tool-policy.js');
  assert.deepEqual(p.set(conn('files'), 'prepare', 'allow', { confirmed: true }), { error: 'fixed' });
  assert.equal(decideIn({ 'connection:files': { prepare: 'allow' } }, { subject: conn('files'), cls: 'prepare' }).level, 'ask');
  p.set(conn('files'), 'read', 'allow', { confirmed: true });
  assert.equal(p.standing('files', 'read'), 'allow');
  assert.equal(p.standing('files', 'write'), '');
  assert.equal(p.standing('files', 'exec'), '');
  p.set(conn('files'), 'outward', 'never');
  assert.equal(p.standing('files', 'exec'), 'never');
  assert.equal(p.standing('files', 'blocked'), 'never');
  p.set(conn('mail'), 'read', 'never');
  for (const tier of ['read', 'write', 'exec']) assert.equal(p.standing('mail', tier), 'never', tier);
});

test('a web task\'s question before sending on a site closed for sending is answered no', () => {
  const p = createPermissions({});
  assert.equal(p.outwardClosed('https://shop.example/cart'), false);
  p.set(site('shop.example'), 'outward', 'never');
  assert.equal(p.outwardClosed('https://www.shop.example/cart'), true);
  assert.equal(p.outwardClosed('https://other.example/'), false);
  p.set(site('closed.example'), 'read', 'never');
  assert.equal(p.outwardClosed('https://closed.example/x'), true);
  assert.equal(p.outwardClosed('not a url'), false);
  assert.equal(p.outwardClosed(''), false);
});

test('back to the defaults: one question when that widens anything; the levels of places not set', () => {
  const mirrored = [];
  const p = createPermissions({ mirror: (h, r) => mirrored.push([h, r]) });
  p.set(site('shop.example'), 'outward', 'never');
  assert.equal(p.reset(site('shop.example')).needsConfirm, true);
  assert.equal(p.decide({ subject: site('shop.example'), cls: 'outward' }).level, 'never');
  assert.deepEqual(p.reset(site('shop.example'), { confirmed: true }), { ok: true, loosens: true });
  assert.equal(p.decide({ subject: site('shop.example'), cls: 'outward' }).level, 'ask');
  p.set(site('bank.example'), 'read', 'allow', { confirmed: true });
  assert.deepEqual(p.reset(site('bank.example')), { ok: true, loosens: false }, 'narrowing back needs no question');
  assert.deepEqual(mirrored, [['bank.example', 'allow'], ['bank.example', null]]);
  assert.deepEqual(p.reset(site('never-set.example')), { ok: true, loosens: false });
  assert.deepEqual(p.reset({ kind: 'desktop' }), { error: 'invalid' });
  const [a, b, c] = p.levelsOf([conn('files'), site('paypal.com'), { kind: 'x' }]);
  assert.deepEqual(a, { key: 'connection:files', levels: { read: 'ask', prepare: 'ask', outward: 'ask' } });
  assert.deepEqual(b.levels, { read: 'ask', prepare: 'allow', outward: 'ask' });
  assert.deepEqual(c, { key: '', levels: null });
  assert.equal(p.levelsOf('nope').length, 0);
});

test('the two rows of the web: reading only, ask by default, loosening needs the dialog', () => {
  const { createPermissions: make, decideIn: decide, keyOf: key } = require('../permissions-core');
  assert.equal(key({ kind: 'web', what: 'search' }), 'web:search');
  assert.equal(key({ kind: 'web', what: 'read' }), 'web:read');
  assert.equal(key({ kind: 'web', what: 'post' }), '');
  const search = { kind: 'web', what: 'search' };
  assert.equal(decide({}, { subject: search, cls: 'read' }).level, 'ask');
  assert.equal(decide({}, { subject: search, cls: 'read', unattended: true }).level, 'never');
  assert.deepEqual(decide({}, { subject: search, cls: 'outward' }), { level: 'never', fixed: true, why: 'read-only' });
  assert.deepEqual(decide({}, { subject: search, cls: 'prepare' }), { level: 'never', fixed: true, why: 'read-only' });
  const p = make({});
  assert.deepEqual(p.web(), { search: 'ask', read: 'ask' });
  assert.deepEqual(p.set(search, 'read', 'allow'), { needsConfirm: true, before: 'ask', after: 'allow' });
  assert.equal(p.set(search, 'read', 'allow', { confirmed: true }).ok, true);
  assert.equal(p.set({ kind: 'web', what: 'read' }, 'read', 'never').ok, true);   // tightening: no question
  assert.deepEqual(p.web(), { search: 'allow', read: 'never' });
  assert.deepEqual(p.set(search, 'prepare', 'never'), { error: 'fixed' });
  assert.equal(p.decide({ subject: search, cls: 'read', unattended: true }).level, 'allow');
});
