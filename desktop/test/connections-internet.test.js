// An address on the internet for a connection (docs/connections.md, allowInternet): only where the catalog allows it
// (Nextcloud on the user's own server), only for a program that connects there itself, and only with https.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
require('../testdata/no-electron');
const core = require('../connections-core');
const { createConfirm } = require('../native-confirm');

const catalog = core.loadCatalog();
const entry = (id) => catalog.entries.find((e) => e.id === id);
const copy = (x) => JSON.parse(JSON.stringify(x));

test('an internet address is allowed only where the catalog says so, and only with https', () => {
  const open = { allowLan: true, allowInternet: true };
  assert.equal(core.checkUrl('https://cloud.example.org', open), null);
  assert.equal(core.checkUrl('https://cloud.example.org:8443/nextcloud', open), null);
  assert.equal(core.checkUrl('https://203.0.113.7', open), null);
  assert.equal(core.checkUrl('http://cloud.example.org', open), 'needs-https');
  assert.equal(core.checkUrl('http://203.0.113.7', open), 'needs-https');
  // the home network and this PC stay as they were, also without https
  assert.equal(core.checkUrl('http://nextcloud.local', open), null);
  assert.equal(core.checkUrl('http://192.168.1.20/nextcloud', open), null);
  assert.equal(core.checkUrl('http://127.0.0.1:8080', open), null);
  // still refused
  assert.equal(core.checkUrl('https://0.0.0.0', open), 'binds-all');
  assert.equal(core.checkUrl('https://anna:pw@cloud.example.org', open), 'invalid-url');
  assert.equal(core.checkUrl('ftp://cloud.example.org', open), 'invalid-url');
  // without the permission: as before
  assert.equal(core.checkUrl('https://cloud.example.org', { allowLan: true }), 'not-local');
  assert.equal(core.checkUrl('https://cloud.example.org'), 'not-local');
});

test('Nextcloud takes a https address on the internet; the other entries do not', () => {
  const nc = entry('nextcloud');
  assert.equal(nc.allowInternet, true);
  const ok = core.applyForm(nc, { url: 'https://cloud.example.org', user: 'anna', password: 'app-pass' });
  assert.ok(ok.ok, JSON.stringify(ok.errors));
  assert.equal(ok.env.NEXTCLOUD_HOST, 'https://cloud.example.org');
  assert.equal(core.onInternet(nc, ok.values), true);
  const plainHttp = core.applyForm(nc, { url: 'http://cloud.example.org', user: 'anna', password: 'app-pass' });
  assert.deepEqual(plainHttp.errors, [{ field: 'url', error: 'needs-https' }]);
  const home = core.applyForm(nc, { url: 'http://nextcloud.local', user: 'anna', password: 'app-pass' });
  assert.ok(home.ok);
  assert.equal(core.onInternet(nc, home.values), false);
  // Paperless-ngx and Home Assistant stay on the home network
  assert.equal(core.applyForm(entry('paperless-ngx'), { url: 'https://paper.example.org', token: 't' }).errors[0].error, 'not-local');
  assert.equal(core.applyForm(entry('home-assistant'), { url: 'https://ha.example.org/api/mcp', token: 't' }).errors[0].error, 'not-local');
  assert.equal(core.onInternet(entry('paperless-ngx'), { url: 'https://paper.example.org' }), false);
  assert.deepEqual(catalog.entries.filter((e) => e.allowInternet).map((e) => e.id), ['nextcloud']);
});

test('the catalog rule: the internet only for a program of its own, with a home-network address field', () => {
  assert.deepEqual(core.validateCatalog(catalog), []);
  const bad = (change) => { const c = copy(catalog); change(c.entries.find((e) => e.id === 'nextcloud'), c); return core.validateCatalog(c); };
  assert.ok(bad((e) => { e.transport = 'http'; e.url = '{url}'; }).some((m) => /allowInternet needs/.test(m)), 'not for an HTTP connection');
  assert.ok(bad((e) => { delete e.allowLan; e.network = 'lan'; }).some((m) => /allowInternet needs/.test(m)));
  assert.ok(bad((e) => { delete e.fields[0].internet; }).some((m) => /allowInternet needs/.test(m)), 'needs a field');
  assert.ok(bad((e) => { delete e.allowInternet; }).some((m) => /field url internet needs/.test(m)));
  assert.ok(bad((e) => { delete e.fields[0].lan; }).some((m) => /field url internet needs/.test(m)));
  const ha = (c) => c.entries.find((e) => e.id === 'home-assistant');
  assert.ok(bad((e, c) => { ha(c).allowInternet = true; ha(c).fields[0].internet = true; }).some((m) => /home-assistant: allowInternet needs/.test(m)));
});

test('the page says it: the tag, the field hint and the sheet, in every language', () => {
  for (const lang of core.LANGS) {
    const view = core.catalogView(catalog, lang, 'win32');
    const nc = view.find((e) => e.id === 'nextcloud');
    assert.equal(nc.internet, true);
    assert.ok(view.filter((e) => e.id !== 'nextcloud').every((e) => e.internet === false));
    const url = nc.fields.find((f) => f.id === 'url');
    assert.ok(url.internet && url.lan);
    assert.match(url.hint, /https:\/\//, lang);
    assert.match(nc.needsApp, /https/, lang);
    assert.match(nc.description, /https/, lang);
  }
  // the privacy table names the internet host and https
  const privacy = fs.readFileSync(path.join(__dirname, '..', '..', 'docs', 'privacy-network.md'), 'utf8');
  const row = privacy.split('\n').find((l) => l.startsWith('| D16c |'));
  assert.match(row, /internet/);
  assert.match(row, /https/);
});

test('the install question says that the address is on the internet', async () => {
  const calls = [];
  const confirm = createConfirm({ dialog: { showMessageBox: async (...a) => { calls.push(a[a.length - 1]); return { response: 1, checkboxChecked: false }; } } });
  const line = 'This address is on the internet, not in your home network. The program connects to it there, only with https.';
  await confirm.installEntry({ name: 'Nextcloud', publisher: 'Chris Coutinho', pkg: 'nextcloud-mcp-server 0.282.1', source: 'pypi.org', address: 'https://cloud.example.org', internet: true });
  assert.ok(calls[0].detail.includes(`Address: https://cloud.example.org\n${line}`), calls[0].detail);
  await confirm.installEntry({ name: 'Nextcloud', publisher: 'Chris Coutinho', pkg: 'nextcloud-mcp-server 0.282.1', source: 'pypi.org', address: 'http://nextcloud.local' });
  assert.ok(!calls[1].detail.includes(line));
  await confirm.installWritable({ name: 'Nextcloud', folders: [], args: [], env: { NEXTCLOUD_HOST: 'https://cloud.example.org' }, internet: true });
  assert.ok(calls[2].detail.includes(`yourself.\n\n${line}`), calls[2].detail);
  // connections.js hands it over on both ways of asking
  const src = fs.readFileSync(path.join(__dirname, '..', 'connections.js'), 'utf8');
  assert.match(src, /installWritable\(\{[^\n]*internet: onInternet\(entry, form\)/);
  assert.match(src, /installEntry\(\{[^\n]*internet: onInternet\(entry, form\)/);
});
