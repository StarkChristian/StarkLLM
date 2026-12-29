// Settings > Protection with the key file gone and its recovery envelope there: the page says so in the user's language
// and shows the recovery key field, instead of making a new key over the old one.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { needsRecoveryKey, showsUnlock } from '../src/utils/protectionKey.js';

const read = (f) => fs.readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');

test('the refusal of the desktop app asks for the recovery key, other errors do not', () => {
  assert.equal(needsRecoveryKey({ error: 'recovery-exists', message: 'x' }), true);
  for (const r of [{ error: 'exists' }, { error: 'no-key-store' }, { recoveryKey: 'A' }, null, undefined]) assert.equal(needsRecoveryKey(r), false);
  assert.match(fs.readFileSync(new URL('../../desktop/data-key.js', import.meta.url), 'utf8'), /'recovery-exists'/, 'the code the desktop app sends');
});

test('the recovery key field is shown while locked and after the refusal', () => {
  assert.equal(showsUnlock({ locked: true, needRecovery: false }), true);
  assert.equal(showsUnlock({ locked: false, needRecovery: true }), true);
  assert.equal(showsUnlock({ locked: false, needRecovery: false }), false);
});

test('"Turn on protection" follows it: create, refusal, message and field, recovery', () => {
  const src = read('components/ProtectionSettings.jsx');
  const begin = src.slice(src.indexOf('const begin = async'), src.indexOf('const afterKey'));
  assert.match(begin, /createKey\(\{ keepOld \}\);\s+if \(needsRecoveryKey\(r\)\) \{\s+setNeedRecovery\(true\);\s+throw new Error\(t\('The key of this computer is missing/);
  assert.match(src, /\{showsUnlock\(\{ locked, needRecovery \}\) && \(/);
  const card = src.slice(src.indexOf('{showsUnlock('), src.indexOf("t('Unlock with recovery key')"));
  assert.match(card, /value=\{recoveryInput\}/);
  const unlock = src.slice(src.indexOf('const unlock = async'), src.indexOf('const setPassphrase'));
  assert.match(unlock, /recover\(recoveryInput\)/);
  assert.match(unlock, /setNeedRecovery\(false\)/);
});

test('the sentence is there in every language', () => {
  for (const c of ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja']) {
    const d = JSON.parse(read(`i18n/${c}.json`));
    const key = Object.keys(d).find((k) => k.startsWith('The key of this computer is missing'));
    assert.ok(key && d[key] && d[key] !== key, c);
  }
});

test('a new key without the recovery key needs a second, explicit yes, and is offered only after the refusal', () => {
  const src = read('components/ProtectionSettings.jsx');
  assert.match(src, /\{needRecovery && !locked && \(\s+<button[\s\S]*?window\.confirm\(t\('Make a new key without the recovery key\?[\s\S]*?begin\(\{ keepOld: true \}\)[\s\S]*?t\('I do not have the recovery key'\)/);
  assert.match(src, /onClick=\{\(\) => begin\(\)\}/, 'the ordinary button never passes keepOld (nor the click event)');
  assert.equal((src.match(/keepOld: true/g) || []).length, 1);
});

test('the page says which data a recovery key opens', () => {
  const src = read('components/ProtectionSettings.jsx');
  assert.match(src, /r\.error === 'older-data'[\s\S]*?belongs to data that was locked before \{date\}/);
  assert.match(src, /r\.opens === 'older'[\s\S]*?opened data that was locked before \{date\}/);
});
