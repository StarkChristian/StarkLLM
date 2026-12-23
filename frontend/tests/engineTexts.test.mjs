import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = fileURLToPath(new URL('../..', import.meta.url));
const read = (p) => fs.readFileSync(path.join(root, p), 'utf8');

// the module with a t() that shows which text was asked for
async function load() {
  const src = read('frontend/src/utils/engineTexts.js').replace("import { t } from '../i18n';", "const t = (x, v = {}) => '<' + x.replace(/\\{(\\w+)\\}/g, (m, k) => v[k]) + '>';");
  return import('data:text/javascript;base64,' + Buffer.from(src).toString('base64'));
}

test('a text of the engine is shown in the user\'s language, alone and behind another sentence', async () => {
  const { engineText } = await load();
  assert.equal(engineText('The picture is too large.'), '<The picture is too large.>');
  assert.equal(engineText('Could not fetch URL: The page redirects too often.'), '<The page redirects too often.>');
  assert.equal(engineText('Could not fetch URL: The page is larger than 20 MB.'), '<The page is larger than 20 MB.>');
  assert.equal(engineText("Error generating response: Model 'x:cloud' runs online, not on your PC. Questions from the phone are answered only by models on the PC. Choose another model."),
    '<This model runs online, not on your PC. Questions from the phone are answered only by models on the PC. Choose another model.>');
  assert.equal(engineText('A restore was interrupted and these files are in use: a.db, $& b.db. Close the programs that use them and start StarkLLM again.'),
    '<A restore was interrupted and these files are in use: a.db, $& b.db. Close the programs that use them and start StarkLLM again.>');
  for (const other of ['Something else', '', undefined, null, { code: 'x' }]) assert.equal(engineText(other), other);
});

test('these are the texts of the engine, and every one has its translations', () => {
  const py = [];
  const walk = (d) => { for (const e of fs.readdirSync(path.join(root, d), { withFileTypes: true })) { if (e.isDirectory()) walk(`${d}/${e.name}`); else if (e.name.endsWith('.py')) py.push(read(`${d}/${e.name}`)); } };
  walk('backend/app');
  const engine = py.join('\n').replace(/"\s*\n\s*f?"/g, '').replace(/\\"/g, '"');
  const src = read('frontend/src/utils/engineTexts.js');
  const fixed = [...src.matchAll(/^  '([^']+)':/gm)].map((m) => m[1]);
  assert.ok(fixed.length >= 11);
  for (const x of fixed) assert.ok(engine.includes(x), `not a text of the engine: ${x}`);
  for (const x of ['The page is larger than {', 'The server did not finish its answer within {', 'runs online, not on your PC. Questions from the phone are answered only by models on the PC. Choose another model.', 'A restore was interrupted and these files are in use: ']) assert.ok(engine.includes(x), x);
  const keys = [...src.matchAll(/t\('([^']+)'/g)].map((m) => m[1]);
  for (const f of fs.readdirSync(path.join(root, 'frontend/src/i18n')).filter((x) => x.endsWith('.json'))) {
    const dict = JSON.parse(read(`frontend/src/i18n/${f}`));
    assert.deepEqual(keys.filter((k) => !dict[k]), [], f);
  }
});

test('the places that show such a text use it', () => {
  for (const [file, call] of [['utils/indexingError.js', 'engineText(text)'], ['components/BackupRestoreSettings.jsx', 'engineError(data, '], ['components/EncryptedBackupSettings.jsx', 'engineText('], ['components/DocumentManager.jsx', 'engineError(err, '],
    ['components/Settings.jsx', 'engineError(err, '], ['components/LoginSignup.jsx', 'engineText(accountError('], ['App.jsx', 'engineText(refused.detail)']]) assert.ok(read(`frontend/src/${file}`).includes(call), file);
  assert.match(read('frontend/src/components/EncryptedBackupSettings.jsx'), /\n {2}migration: t\(/);
});

test('an error of the engine with a code is shown by its code, with its values; without one, as before', async () => {
  const { engineError } = await load();
  assert.equal(engineError({ detail: 'Uploaded file is empty (0 bytes).', code: 'upload_empty', params: {} }), '<The file is empty (0 bytes).>');
  assert.equal(engineError({ detail: 'File too large (61.2 MB). Maximum allowed size is 50 MB.', code: 'file_too_large', params: { size: '61.2', max: '50' } }, 'x'),
    '<The file is too large (61.2 MB). The largest allowed size is 50 MB.>');
  // the reason is a sentence the page knows: only that one
  assert.equal(engineError({ detail: 'Could not fetch URL: The page redirects too often.', code: 'url_fetch_failed', params: { error: 'The page redirects too often.' } }), '<The page redirects too often.>');
  assert.equal(engineError({ detail: 'Could not fetch URL: timed out', code: 'url_fetch_failed', params: { error: 'timed out' } }), '<The page could not be fetched: timed out>');
  // an unknown code (a newer engine), no code, no text
  assert.equal(engineError({ detail: 'Something new', code: 'not_known_here' }, 'fallback'), 'Something new');
  assert.equal(engineError({ detail: 'The picture is too large.' }, 'fallback'), '<The picture is too large.>');
  for (const body of [null, undefined, {}, { detail: { code: 'scam' } }, { detail: '' }]) assert.equal(engineError(body, 'fallback'), 'fallback');
});
