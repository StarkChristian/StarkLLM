// Settings > Phone keeps a status that carries the phone link's own problem (it shows it), and drops only answers of
// a failed call. Before, any status with `error` was dropped: the page then said "Off" with a greyed-out switch.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { isPhoneStatus } from '../src/utils/phoneStatus.js';

const page = fs.readFileSync(new URL('../src/components/PhoneSettings.jsx', import.meta.url), 'utf8');

test('a status with the phone link\'s own problem is still a status', () => {
  for (const error of ['certificate', 'port-busy', 'failed', 'offline', 'public-network']) {
    assert.equal(isPhoneStatus({ enabled: true, listening: false, error, devices: [] }), true, error);
  }
  assert.equal(isPhoneStatus({ enabled: false, error: null, devices: [] }), true);
});

test('an answer of a failed call is not a status', () => {
  assert.equal(isPhoneStatus({ error: 'not-allowed' }), false);
  assert.equal(isPhoneStatus({ error: 'failed', message: 'boom' }), false);
  assert.equal(isPhoneStatus(null), false);
  assert.equal(isPhoneStatus(undefined), false);
  assert.equal(isPhoneStatus('x'), false);
});

test('the page keeps such a status and shows its problem; turning on or off does not fail on it', () => {
  assert.match(page, /if \(!isPhoneStatus\(s\)\) return;/);
  assert.doesNotMatch(page, /if \(!s \|\| s\.error\) return;/);
  assert.match(page, /const s = await api\.setEnabled\(!\(status && status\.enabled\)\);\s+if \(!isPhoneStatus\(s\)\) check\(s\);/);
  assert.match(page, /status && on && !status\.offline && status\.error && <div/);   // where the problem is shown
});
