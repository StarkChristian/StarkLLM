// §53: left-to-right islands (file names, senders, IDs, model names, amounts) in the Arabic and Persian UI, and the
// text of a document that keeps its own direction.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { isolate, joinIsolated, FSI, PDI } from '../src/utils/bidi.js';

const SRC = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (rel) => fs.readFileSync(path.join(SRC, rel), 'utf8');

test('isolate wraps a value in FIRST STRONG ISOLATE ... POP DIRECTIONAL ISOLATE, once', () => {
  assert.equal(isolate('01-ornek-elektrik-faturasi.png'), `${FSI}01-ornek-elektrik-faturasi.png${PDI}`);
  assert.equal(isolate(isolate('Elif Yıldız')), `${FSI}Elif Yıldız${PDI}`);
  assert.equal(isolate(''), '');
  assert.equal(isolate(null), '');
  assert.equal(isolate(undefined), '');
  assert.equal(isolate(42), `${FSI}42${PDI}`);
});

test('joinIsolated keeps the neutral ends of each part with that part ("…png · Elif Yıldız-01" in §53)', () => {
  const line = joinIsolated(['01-ornek-elektrik-faturasi.png', 'Elif Yıldız', '', null]);
  assert.equal(line, `${FSI}01-ornek-elektrik-faturasi.png${PDI} · ${FSI}Elif Yıldız${PDI}`);
  // without the isolates, the leading "01-" is a neutral run next to right-to-left text: the bidi algorithm moves it
  assert.ok(line.startsWith(FSI) && line.endsWith(PDI));
});

test('the document text in the source viewer and the passages of an answer take their own direction', () => {
  const viewer = read('components/DocumentViewerModal.jsx');
  assert.match(viewer, /<div className="doc-text" dir="auto">\{renderHighlightedContent\(currentText, searchQuery\)\}<\/div>/);
  const sources = read('components/SourcesModal.jsx');
  assert.match(sources, /<blockquote[^>]*doc-text[^>]*dir="auto"/);
  assert.match(sources, /<bdi>\{e\.file\}<\/bdi>/);
  // each paragraph by its own first letters, not the whole text by the UI's direction
  assert.match(read('index.css'), /\.doc-text\s*\{\s*unicode-bidi:\s*plaintext;\s*text-align:\s*start;\s*\}/);
});

test('file names, senders and source names are isolated where §53 found them reordered', () => {
  const inbox = read('components/Inbox.jsx');
  assert.match(inbox, /<bdi>\{doc\.filename\}<\/bdi>/); // "01-ornek-elektrik-faturasi.png · Elif Yıldız"
  assert.match(inbox, /<bdi>\{part\}<\/bdi>/); // the title "Omeksehir Elektrik Perakende Satis A.S. · Invoice · date"
  assert.match(inbox, /file: isolate\(doc\.duplicate_of\.filename\)/);
  assert.match(read('components/SourceChipText.js'), /h\('bdi', \{ dir: 'auto' \}, s\.file\)/); // the source chips ("tax-…-09"; rc3Polish.test.mjs)
  const tax = read('components/TaxPackDialog.jsx');
  assert.match(tax, /<bdi>\{r\.sender \|\| r\.filename\}<\/bdi>/);
  assert.match(tax, /<bdi>\{w\.name\}<\/bdi>/);
  assert.match(read('components/Deadlines.jsx'), /<bdi>\{d\.filename\}<\/bdi>/);
});
