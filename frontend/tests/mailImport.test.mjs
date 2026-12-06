// Settings > Letters from e-mail (docs/mail-import.md)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { parseList, accountBody, formProblem, portFor, emptyForm, formFromAccount, serverChanged } from '../src/utils/mailImport.js';

test('lists: one entry per line (or comma), no empty ones, no repeats', () => {
  assert.deepEqual(parseList(' INBOX\n\nRechnungen, INBOX ;Post '), ['INBOX', 'Rechnungen', 'Post']);
  assert.deepEqual(parseList(''), []);
});

test('the request to the engine never carries the password', () => {
  const form = { ...emptyForm(3), host: ' imap.example.org ', username: 'me@example.org', password: 'secret-pw', senders: '@amt.example' };
  const body = accountBody(form);
  assert.equal('password' in body, false);
  assert.equal(JSON.stringify(body).includes('secret-pw'), false);
  assert.deepEqual(body.folders, ['INBOX']);
  assert.equal(body.host, 'imap.example.org');
  assert.equal(body.workspace_id, 3);
  assert.equal(body.mark_read, false);   // off unless the user turns it on
  assert.equal(formFromAccount({ ...body, id: 1, password_saved: true }).password, '');
});

test('only encrypted connections can be chosen, and the form says what is missing', () => {
  const ok = { ...emptyForm(1), host: 'imap.example.org', username: 'me', password: 'x' };
  assert.equal(formProblem(ok, { needPassword: true }), null);
  assert.equal(formProblem({ ...ok, password: '' }, { needPassword: true }), 'password_needed');
  assert.equal(formProblem({ ...ok, password: '' }, { needPassword: false }), null);
  assert.equal(formProblem({ ...ok, security: 'plain' }, { needPassword: true }), 'tls_required');
  assert.equal(formProblem({ ...ok, host: 'https://imap.example.org' }, { needPassword: true }), 'bad_host');
  assert.equal(formProblem({ ...ok, port: 70000 }, { needPassword: true }), 'bad_port');
  assert.equal(formProblem({ ...ok, interval_minutes: 1 }, { needPassword: true }), 'bad_interval');
  assert.equal(portFor('starttls', 993), 143);
  assert.equal(portFor('ssl', 143), 993);
  assert.equal(portFor('ssl', 1993), 1993);   // a port the user typed stays
});

test('the page has no choice without encryption and hands the password to the desktop app only', () => {
  const src = readFileSync(new URL('../src/components/MailImportSettings.jsx', import.meta.url), 'utf8');
  const options = [...src.matchAll(/<option value="(\w+)"/g)].map((m) => m[1]);
  assert.deepEqual(options, ['ssl', 'starttls']);
  assert.match(src, /desktop\.setPassword\(body\.id, form\.password\)/);
  assert.doesNotMatch(src, /JSON\.stringify\(\{[^}]*password/);
  const settings = readFileSync(new URL('../src/components/Settings.jsx', import.meta.url), 'utf8');
  assert.match(settings, /shown === 'mail' && <MailImportSettings/);
});

test('an empty password has its own message, shown in the form; removing asks in the app, not with confirm()', () => {
  const ok = { host: 'imap.example.org', username: 'me', workspace_id: 1, security: 'ssl', port: 993, interval_minutes: 15 };
  assert.equal(formProblem({ ...ok, password: '' }, { needPassword: true }), 'password_needed');
  assert.equal(formProblem({ ...ok, password: '' }, { needPassword: false }), null);
  assert.equal(formProblem({ ...ok, host: '', password: '' }, { needPassword: true }), 'incomplete');
  const jsx = readFileSync(new URL('../src/components/MailImportSettings.jsx', import.meta.url), 'utf8');
  assert.match(jsx, /case 'password_needed'/);
  assert.match(jsx, /formError && <p[^>]*role="alert"/);
  assert.doesNotMatch(jsx, /window\.confirm/);
  assert.match(jsx, /<ConfirmDialog/);
});

test("a changed server needs the password again (a saved one is never sent to another server)", () => {
  const acc = { host: "imap.good.example", port: 993, security: "ssl", username: "a", workspace_id: 1 };
  const form = formFromAccount({ ...acc, folders: ["INBOX"], senders: [], subjects: [], interval_minutes: 15 });
  assert.equal(serverChanged(form, acc), false);
  assert.equal(serverChanged({ ...form, host: " IMAP.good.example " }, acc), false);
  for (const change of [{ host: "imap.evil.example" }, { port: "143" }, { security: "starttls" }]) assert.equal(serverChanged({ ...form, ...change }, acc), true);
  assert.equal(serverChanged(form, null), false);
  const src = readFileSync(new URL("../src/components/MailImportSettings.jsx", import.meta.url), "utf8");
  assert.match(src, /needPassword: editing === null \|\| serverChanged\(form, before\)/);
});
