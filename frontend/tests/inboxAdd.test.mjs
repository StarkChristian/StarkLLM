// The Inbox has no add button of its own: on the empty tab "New" it says how a letter gets in and offers the
// Dashboard's upload ("Add a letter or document", App.jsx handleFileUpload); after an upload it says the letter
// is being read and will appear under New (components/Inbox.jsx, utils/inboxAdd.js).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { readingNote } from '../src/utils/inboxAdd.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (...p) => fs.readFileSync(path.join(src, ...p), 'utf8');
const tt = (s) => s;
const HINT = 'To add a letter, press "Add a letter or document" or drop the file on this window. Letters can also come in by themselves, from the folder your scanner saves to or from e-mail: see Settings, "Letters from a folder" and "Letters from e-mail".';
const ONE = 'Reading your letter… it will appear under New.';
const MANY = 'Reading your letters… they will appear under New.';

test('the note after an upload: one letter, several letters, or the upload failed', () => {
  assert.equal(readingNote(null, tt), '');
  assert.equal(readingNote({ files: 1, before: 0 }, tt), ONE);
  assert.equal(readingNote({ files: 3, before: 2 }, tt), MANY);
  assert.equal(readingNote({ failed: true }, tt), 'Upload failed');
});

test('the Inbox reuses the upload of the Dashboard and adds no upload code of its own', () => {
  const app = read('App.jsx');
  assert.match(app, /<Inbox [^\n]*onUpload=\{activeWorkspace \? handleFileUpload : null\} \/>/);
  const inbox = read('components', 'Inbox.jsx');
  assert.doesNotMatch(inbox, /fetch\([^)]*upload/i, 'no upload request in the Inbox');
  assert.match(inbox, /await onUpload\(f\)/);
  assert.match(inbox, /<input ref=\{fileRef\} type="file" multiple accept=\{UPLOAD_ACCEPT\} hidden onChange=\{addLetters\} \/>/);
  // the button only on the empty tab New, only with a workspace, and not while letters are being read
  assert.match(inbox, /action=\{tab === 'new' && onUpload && !reading \? \{ label: t\('Add a letter or document'\), onClick: \(\) => fileRef\.current && fileRef\.current\.click\(\) \}/);
  assert.ok(inbox.includes(`{tab === 'new' && <p className={styles.hint}>{t('${HINT}')}</p>}`));
  // the note is announced and goes once the list has more documents than before the upload
  assert.match(inbox, /\{reading && <p className=\{styles\.hint\} role="status">\{readingNote\(reading, t\)\}<\/p>\}/);
  assert.match(inbox, /docs\.length > reading\.before\) setReading\(null\)/);
});

test('the hint names the real button and settings pages, in every language', () => {
  assert.ok(read('components', 'Dashboard.jsx').includes("t('Add a letter or document')"));
  const settings = read('components', 'Settings.jsx');
  for (const name of ['Letters from a folder', 'Letters from e-mail']) assert.ok(settings.includes(`t('${name}')`), name);
  for (const lang of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'pt', 'tr', 'zh']) {
    const all = JSON.parse(read('i18n', `${lang}.json`));
    for (const k of [HINT, ONE, MANY]) assert.ok(all[k], `${lang}: ${k.slice(0, 30)}`);
    for (const name of ['Add a letter or document', 'Letters from a folder', 'Letters from e-mail']) {
      assert.ok(all[HINT].includes(all[name]), `${lang}: the hint quotes "${all[name]}"`);
    }
    assert.ok(all[ONE].includes(all.New) && all[MANY].includes(all.New), `${lang}: the note names the tab "${all.New}"`);
    assert.doesNotMatch(all[HINT] + all[ONE] + all[MANY], /\bPC\b/, `${lang}: says computer, not PC`);
  }
});
