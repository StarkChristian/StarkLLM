import test from 'node:test';
import assert from 'node:assert/strict';
import { endSession } from '../src/utils/endSession.js';

test('signing out: the desktop app first (it still needs the session), then the engine ends it', async () => {
  const calls = [];
  const call = async (url, o) => { calls.push(`${o.method} ${url} ${o.headers.Authorization}`); };
  await endSession('T', { signedOut: async (x) => { await null; calls.push(`signed out ${x}`); } }, call);
  assert.deepEqual(calls, ['signed out T', 'POST /api/v1/auth/logout Bearer T']);
});

test('also in a browser, and when the desktop app or the engine does not answer', async () => {
  const calls = [];
  await endSession('T', undefined, async () => { calls.push('engine'); });
  await endSession('T', { signedOut: async () => { throw new Error('x'); } }, async () => { calls.push('engine'); throw new TypeError('Failed to fetch'); });
  assert.deepEqual(calls, ['engine', 'engine']);
});
