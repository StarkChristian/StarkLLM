import test from 'node:test';
import assert from 'node:assert/strict';
import { isolate, FSI, PDI } from '../src/utils/bidi.js';

const ALI = '\u0639\u0644\u06cc\u200c\u0631\u0636\u0627';

test('a name with a half-space stays itself on the way to the engine and back', () => {
  const form = new URLSearchParams();
  form.append('username', ALI);
  assert.equal(form.toString(), `username=${encodeURIComponent(ALI)}`);
  assert.ok(form.toString().includes('%E2%80%8C'));
  assert.equal(new URLSearchParams(form.toString()).get('username'), ALI);
  assert.equal(JSON.parse(JSON.stringify({ username: ALI })).username, ALI);
  assert.equal(new TextDecoder().decode(new TextEncoder().encode(ALI)), ALI);
  assert.equal(` ${ALI} `.trim(), ALI);
  assert.equal(`${ALI}\u200c`.trim(), `${ALI}\u200c`, 'trim does not hide one at the end: the engine refuses it');
  assert.equal(ALI[0].toUpperCase(), '\u0639');
});

test('a name is shown as one piece in text of the other direction', () => {
  assert.equal(isolate(ALI), FSI + ALI + PDI);
});
