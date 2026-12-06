// Settings > Backup after a protected restore whose answer was lost: the real component in a small page of its own
// (react-dom/server for the states, the order of calls here; in a real window: desktop/tools/restored-key-try.js)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { takeRestoredKey } from '../src/utils/restoredKey.js';

function stubs({ storeFails = false, confirmFails = false } = {}) {
  const calls = [];
  return {
    calls,
    request: async (path) => {
      calls.push(path);
      if (path === '/key-stored' && confirmFails) throw new Error('busy');
      return path === '/restored-key' ? { data_key: 'KEY' } : { ok: true };
    },
    protection: {
      storeKey: async (k) => { calls.push(`store ${k}`); return storeFails ? { error: 'no-key-store', message: 'no place' } : { recoveryKey: 'R-1' }; },
      unlock: async () => { calls.push('unlock'); return { ok: true }; },
    },
  };
}

test('the key is stored on this PC before the engine forgets it, and the recovery key is shown', async () => {
  const s = stubs();
  assert.deepEqual(await takeRestoredKey({ ...s, pending: false }), { restored: true, recovery: 'R-1' });
  assert.deepEqual(s.calls, ['/restored-key', 'store KEY', '/key-stored', 'unlock']);
});

test('a restore that waits for the next start: nothing is unlocked with the new key now', async () => {
  const s = stubs();
  assert.deepEqual(await takeRestoredKey({ ...s, pending: true }), { restored: false, recovery: 'R-1' });
  assert.deepEqual(s.calls, ['/restored-key', 'store KEY', '/key-stored']);
});

test('a key that could not be stored stays with the engine', async () => {
  const s = stubs({ storeFails: true });
  assert.deepEqual(await takeRestoredKey({ ...s, pending: false }), { error: 'no place' });
  assert.deepEqual(s.calls, ['/restored-key', 'store KEY']);
});

test('the recovery key is shown also when the engine did not hear that it was stored', async () => {
  assert.equal((await takeRestoredKey({ ...stubs({ confirmFails: true }), pending: false })).recovery, 'R-1');
});

test('the settings page shows a restore without a report (the report was in the lost answer)', () => {
  const page = readFileSync(new URL('../src/components/EncryptedBackupSettings.jsx', import.meta.url), 'utf8');
  assert.match(page, /\{restoreInfo\.report && <Report report=\{restoreInfo\.report\} \/>\}/);
});
