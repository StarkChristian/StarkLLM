// A step in the chat could not reach n8n (owner's demo, 17 Dec 2026: n8n down, then its MCP access off; the card said
// only a red error): the card opens the page the user needs and says in one sentence what to do there.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { reachCode, reachText, guessPage } from '../src/utils/n8nReach.js';

const LANGS = ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'fa', 'ar'];

test('the codes of an unreachable n8n, and only those, open a page', () => {
  assert.equal(reachCode({ error: 'not-running' }), 'not-running');
  for (const code of ['unreachable', 'no-mcp', 'signin-needed', 'unauthorized', 'token-cleared']) assert.equal(reachCode({ error: 'failed', code }), code);
  for (const r of [null, { error: 'needs-approval' }, { error: 'tool-off' }, { error: 'offline' }, { error: 'failed', code: 'n8n-error' }, { error: 'failed', message: 'x' }]) assert.equal(reachCode(r), '', JSON.stringify(r));
  assert.deepEqual(guessPage('no-mcp'), { page: 'mcp', why: 'no-mcp' });
  assert.deepEqual(guessPage('signin-needed'), { page: 'signin' });
  assert.deepEqual(guessPage('unreachable'), { page: 'n8n' });
  // an error that is no missing answer opens no page and does not say that n8n is off
  assert.equal(reachCode({ error: 'failed', code: 'unexpected' }), 'unexpected');
  assert.deepEqual(guessPage('unexpected'), { page: '', why: 'unexpected' });
  assert.match(reachText((k) => k, guessPage('unexpected')), /could not finish/);
  assert.match(reachText((k) => k, { page: 'mcp', why: 'bad-token' }), /cannot be an access token/);
});

test('one sentence per page, in all ten languages; never asks for a password in StarkLLM', () => {
  const t = (k) => k;
  const texts = [{ page: 'signin' }, { page: 'mcp', why: 'no-mcp' }, { page: 'mcp', why: 'unauthorized' }, { page: 'n8n' }].map((o) => reachText(t, o));
  assert.ok(texts.every(Boolean));
  assert.match(texts[1], /switch the MCP access on/);
  assert.match(texts[3], /start n8n first/);
  assert.equal(reachText(t, { error: 'not-set' }), '');
  const src = readFileSync(new URL('../src/components/ToolCallCard.jsx', import.meta.url), 'utf8');
  for (const key of [...texts, 'n8n answers again. Run this step again.']) {
    assert.ok(!/password/i.test(key));
    for (const lang of LANGS) {
      const dict = JSON.parse(readFileSync(new URL(`../src/i18n/${lang}.json`, import.meta.url), 'utf8'));
      assert.ok(typeof dict[key] === 'string' && dict[key].includes('n8n'), `${lang}: ${key}`);
    }
  }
  assert.match(src, /t\('n8n answers again\. Run this step again\.'\)/);
});
