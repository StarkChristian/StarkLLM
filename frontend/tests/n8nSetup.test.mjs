// The checklist of the first steps with n8n (utils/n8nSetup.js, components/N8nSetupSteps.jsx; owner, 19 Dec 2026)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { otherAddress, setupSteps, setupReady, firstMode, askForLocalTool, takeLocalToolFill } from '../src/utils/n8nSetup.js';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
const states = (s) => setupSteps(s).map((x) => `${x.id}:${x.state}`).join(' ');
const ON = { origin: 'http://127.0.0.1:5678', running: true, account: true, mcp: true, connected: true, local: 'yes' };

test('one step after the other: only the first missing one is open', () => {
  assert.equal(states({ ...ON, running: false, account: null, mcp: null, connected: false, local: 'no' }), 'running:now account:later mcp:later signin:later local:later');
  assert.equal(states({ ...ON, account: false, mcp: false, connected: false, local: 'no' }), 'running:done account:now mcp:later signin:later local:later');
  assert.equal(states({ ...ON, mcp: false, connected: false, local: 'no' }), 'running:done account:done mcp:now signin:later local:later');
  assert.equal(states({ ...ON, connected: false, local: 'no' }), 'running:done account:done mcp:done signin:now local:later');
  assert.equal(states({ ...ON, local: 'no' }), 'running:done account:done mcp:done signin:done local:now');
  assert.ok(setupReady(setupSteps(ON)));
});

test('what n8n does not say is never shown as done, and does not block the next step', () => {
  assert.equal(states({ ...ON, account: null, mcp: null, connected: false, local: 'no' }), 'running:done account:ask mcp:ask signin:now local:later');
  assert.ok(!setupReady(setupSteps({ ...ON, mcp: null })));
  // an n8n of the home network: no step for the local address
  assert.equal(states({ ...ON, local: '' }), 'running:done account:done mcp:done signin:done');
});

test('a beginner sees the sign-in, not the token field, while n8n is off or its MCP access is off', () => {
  assert.equal(firstMode({ configured: false, oauth: false, mcp: null }), 'oauth');
  assert.equal(firstMode({ configured: false, oauth: false, mcp: false }), 'oauth');
  assert.equal(firstMode({ configured: false, oauth: true, mcp: true }), 'oauth');
  assert.equal(firstMode({ configured: false, oauth: false, mcp: true }), 'token');
  assert.equal(firstMode({ configured: true, auth: 'token', oauth: true, mcp: true }), 'token');
});

test('the address is only filled in, once, and only one of this PC; the user adds it', () => {
  const kept = {};
  const store = { setItem: (k, v) => { kept[k] = v; }, getItem: (k) => kept[k] ?? null, removeItem: (k) => { delete kept[k]; } };
  askForLocalTool('http://127.0.0.1:5678', store);
  assert.equal(kept.starkllm_privacy_focus, 'local-tools');
  assert.equal(takeLocalToolFill(store), 'http://127.0.0.1:5678');
  assert.equal(takeLocalToolFill(store), '');
  for (const v of ['http://192.168.0.5:5678', 'https://n8n.example', 'http://127.0.0.1:5678/x', 'http://127.0.0.1.example']) { askForLocalTool(v, store); assert.equal(takeLocalToolFill(store), '', v); }
  // neither the checklist nor the n8n panel can add an address
  for (const f of ['../src/components/N8nSetupSteps.jsx', '../src/components/N8nPanel.jsx', '../src/utils/n8nSetup.js']) assert.doesNotMatch(read(f), /addLocalTool/, f);
  const panel = read('../src/components/PrivacyPanel.jsx');
  assert.match(panel, /takeLocalToolFill\(\); if \(v\) setLocalText\(v\);/);
  assert.equal([...panel.matchAll(/addLocalTool\(localText/g)].length, 1);
  assert.match(panel, /onSubmit=\{addLocalTool\}/);
});

test('n8n names another address for itself: both are shown, only for that error', () => {
  const r = { oauth: false, reason: 'oauth-other-origin', named: 'http://localhost:5678', address: 'http://localhost:5679' };
  assert.deepEqual(otherAddress(r), { named: 'http://localhost:5678', address: 'http://localhost:5679' });
  assert.deepEqual(otherAddress({ error: 'oauth-other-origin', named: 'http://a', address: 'http://b' }), { named: 'http://a', address: 'http://b' });
  for (const x of [null, { oauth: true }, { ...r, reason: 'unreachable' }, { ...r, named: '' }]) assert.equal(otherAddress(x), null);
});

test('the setting to copy for n8n has the plain address, without invisible direction marks', () => {
  const src = read('../src/components/N8nSetupSteps.jsx');
  assert.match(src, /N8N_EDITOR_BASE_URL=\{plain\}/);
  assert.match(src, /WEBHOOK_URL=\{plain\}/);
  assert.match(src, /plain: o\.address \}/);
});

test('every text of the checklist is in all ten languages and keeps the words of n8n', () => {
  const src = read('../src/components/N8nSetupSteps.jsx');
  const keys = [...src.matchAll(/\bt\('((?:[^'\\]|\\.)*)'/g)].map((m) => m[1]);
  assert.ok(keys.length >= 20);
  // most of these texts begin with "n8n": a direction guessed from the first letter puts Persian and Arabic left to right
  assert.doesNotMatch(src, /dir="auto"/);
  for (const lang of ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa']) {
    const d = JSON.parse(read(`../src/i18n/${lang}.json`));
    for (const k of keys) {
      assert.ok(typeof d[k] === 'string' && d[k].trim(), `${lang}: ${k}`);
      for (const word of ['{address}', '{allowed}', '{named}', 'N8N_EDITOR_BASE_URL={plain}', 'WEBHOOK_URL={plain}', 'Enable', 'Instance level MCP']) if (k.includes(word)) assert.ok(d[k].includes(word), `${lang}: ${word}`);
    }
    // the help names the page and the button as the interface does
    for (const k of ['unexpected', 'bad-token']) {
      const text = read('../src/components/N8nPanel.jsx').match(new RegExp(`'?${k}'?: t\\('([^']*)'`))[1];
      assert.ok(d[text], `${lang}: ${k}`);
    }
    const help = d[keys.find((k) => k.startsWith('Only needed if'))];
    assert.ok(help.includes(d.Add) && help.includes(d['Privacy & network']), lang);
  }
});
