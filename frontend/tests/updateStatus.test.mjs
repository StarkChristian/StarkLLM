// Settings > About, the update line (2.8.1). 8 Dec 2026, a 2.8.0-rc4 test build: the self-update failed, and the page
// stayed on "Checking..." and then on "Downloading update: 0 %" for good. Every failure must end in an error with its
// step, and nothing may wait for good.
import test from 'node:test';
import assert from 'node:assert/strict';
import { IDLE, CHECK_LIMIT_MS, DOWNLOAD_LIMIT_MS, startCheck, withStatus, withResult, withTime, isWorking } from '../src/utils/updateStatus.js';

test('the failure seen on 8 Dec: the download error replaces "0 %" at once, and the check result keeps it', () => {
  let s = startCheck(0);
  s = withStatus(s, { phase: 'available', version: '2.8.0' }, 1);
  assert.equal(s.phase, 'available');
  assert.ok(isWorking(s));
  s = withStatus(s, { phase: 'downloading', percent: 0 }, 2);
  assert.deepEqual(s, { phase: 'downloading', percent: 0, since: 2 });
  s = withStatus(s, { phase: 'error', stage: 'download', error: 'No published versions on GitHub' }, 3);
  assert.deepEqual(s, { phase: 'error', stage: 'download', error: 'No published versions on GitHub' });
  assert.ok(!isWorking(s), 'the button works again ("Try again")');
  // the answer of the check arrives when the user closed the message box
  s = withResult(s, { latest: '2.8.0', error: 'No published versions on GitHub', stage: 'download' });
  assert.equal(s.phase, 'error');
  assert.equal(s.stage, 'download');
});

test('every step has its own error; a check that failed without a stage is a check error', () => {
  assert.equal(withResult(IDLE, { error: 'GitHub answered 503' }).stage, 'check');
  assert.equal(withResult(IDLE, { error: 'spawn UNKNOWN', stage: 'install' }).stage, 'install');
  assert.equal(withResult(IDLE, new Error('ipc gone')).stage, 'check');
  assert.equal(withStatus(IDLE, { phase: 'error', stage: 'install', error: 'disk full' }).stage, 'install');
  assert.equal(withStatus(IDLE, { phase: 'error', stage: 'something else' }).stage, 'download');
});

test('"Checking..." without an answer and a download that does not move end as errors; a moving download never does', () => {
  const checking = startCheck(0);
  assert.equal(withTime(checking, CHECK_LIMIT_MS - 1), checking);
  assert.deepEqual(withTime(checking, CHECK_LIMIT_MS + 1), { phase: 'error', stage: 'check', error: '', timedOut: true });
  let d = withStatus(IDLE, { phase: 'downloading', percent: 5 }, 0);
  d = withStatus(d, { phase: 'downloading', percent: 5 }, DOWNLOAD_LIMIT_MS - 10); // the same percent: no progress
  assert.equal(withTime(d, DOWNLOAD_LIMIT_MS + 1).timedOut, true);
  let moving = withStatus(IDLE, { phase: 'downloading', percent: 5 }, 0);
  moving = withStatus(moving, { phase: 'downloading', percent: 6 }, DOWNLOAD_LIMIT_MS - 10);
  assert.equal(withTime(moving, DOWNLOAD_LIMIT_MS + 1).phase, 'downloading');
  // waiting for the user's answer in the update window is not a hang
  const available = withStatus(IDLE, { phase: 'available', version: '2.8.1' }, 0);
  assert.equal(withTime(available, 10 * DOWNLOAD_LIMIT_MS).phase, 'available');
});

test('the other answers: up to date, a note, an open update window, and the end of a good download', () => {
  assert.equal(withResult(startCheck(0), { upToDate: true }).phase, 'current');
  assert.deepEqual(withResult(startCheck(0), { note: 'There are no StarkLLM updates for Mac yet.' }), { phase: 'note', text: 'There are no StarkLLM updates for Mac yet.' });
  assert.equal(withResult(startCheck(0), { busy: true, latest: '2.8.1' }).phase, 'busy');
  assert.equal(withResult(startCheck(0), { latest: '2.8.1' }), IDLE, '"Later": nothing to show');
  assert.equal(withResult(startCheck(0), null), IDLE);
  assert.equal(withStatus({ phase: 'downloading', percent: 100, since: 0 }, { phase: 'done' }), IDLE);
  const err = { phase: 'error', stage: 'download', error: 'x' };
  assert.equal(withStatus(err, { phase: 'done' }), err, '"done" never hides an error');
  assert.equal(withStatus(err, null), err);
  assert.equal(withStatus(IDLE, { phase: 'downloading', percent: 250 }, 0).percent, 100);
});
