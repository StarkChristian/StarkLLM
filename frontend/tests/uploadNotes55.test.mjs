// Release test §55 (2.7.0 rc7, Arabic UI): the note "01-….png is ready" in the chat was shown as "….png-01": the file
// name in the upload notes was not isolated, so its neutral ends ("01-") joined the right-to-left text around it.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { isolate, FSI, PDI } from '../src/utils/bidi.js';
import { appSource } from './appSource.mjs';

const SRC = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const app = appSource();

test('every upload note in the chat isolates its file names', () => {
  const notes = [...app.matchAll(/t\('([^']*\{(?:name|existing)\}[^']*)',\s*\{([^}]*)\}\)/g)]
    .filter((m) => /Uploading|is ready|could not be (?:read|uploaded)|already in your documents|Reading \{name\}/.test(m[1]));
  assert.ok(notes.length >= 6, `upload notes found: ${notes.length}`);
  for (const [, text, args] of notes) {
    for (const key of ['name', 'existing']) {
      if (!text.includes(`{${key}}`)) continue;
      assert.match(args, new RegExp(`${key}:\\s*isolate\\(`), `${text}: {${key}} is not isolated`);
    }
  }
});

test('an isolated file name keeps its digits in front in a right-to-left sentence', () => {
  const name = '01-hayat-al-mithal-kahraba-miyah.png';
  const note = '{name} \u062c\u0627\u0647\u0632.'.replace('{name}', isolate(name));
  assert.equal(note.indexOf(FSI), 0);
  assert.equal(note.slice(1, 1 + name.length), name);
  assert.equal(note[1 + name.length], PDI);
});
