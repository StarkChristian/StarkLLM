import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (p) => fs.readFileSync(new URL(p, import.meta.url), 'utf8');
const src = read('../src/utils/indexingError.js').replace("import { UI_LOCALE, list } from './locale';", "const UI_LOCALE = 'en', list = (x) => x.join(', ');")
  .replace("import { ocrLanguageName } from './ocrLanguages';", "const ocrLanguageName = (c) => c;").replace("import { t } from '../i18n';", "const t = (x, v) => 'T:' + x.replace(/\\{(\\w+)\\}/g, (_, k) => v[k]);")
  .replace("import { engineText } from './engineTexts';", 'const engineText = (x) => x;');
const { indexingError, missingLanguages } = await import('data:text/javascript,' + encodeURIComponent(src));

// what the engine writes (backend/app/services)
const ENGINE = [
  'The picture model llava:latest can hardly read writing, so this picture was not read. Install qwen2.5vl:7b in the Model Hub (recommended for this PC), then re-index the document.',
  'This file could not be opened: it is damaged or incomplete, or another kind of file that was renamed. Please save or download it again.',
  'The file is protected with a password, so StarkLLM cannot read its text. Save a copy without the password and upload it again.',
  'This file could not be opened as PDF: it may be damaged, or another kind of file that was renamed to .pdf.',
  "No text content could be extracted from 'a.txt'",
  'No text content could be extracted from this document',
  "Ollama is not reachable, so the document could not be embedded. Start Ollama (and run 'ollama pull nomic-embed-text'), then upload the file again.",
  'Ollama took too long to embed this document. Try again, or use a smaller file.',
  "The embedding model is not installed in Ollama. Run 'ollama pull nomic-embed-text', then upload the file again.",
  'Indexing was interrupted and the file is no longer on this computer. Delete this entry and upload the file again.',
  'The writing on this picture is in a language StarkLLM does not read here yet [ara,fas,urd]. Add the right one in Settings > Reading photos and scans, then re-index the document.',
  'The writing on this picture could not be read. Check the reading languages in Settings > Reading photos and scans, or add a clearer photo.',
];

test('a picture in a language without its reading file offers the languages', () => {
  assert.deepEqual(missingLanguages(ENGINE.at(-2)), { state: 'missing', languages: ['ara', 'fas', 'urd'] });
  assert.match(indexingError(ENGINE.at(-2)), /ara, fas, urd/);
  assert.equal(missingLanguages(ENGINE[0]), null);
});

test('the reasons of the engine are known in the language of the app', () => {
  for (const text of ENGINE) assert.match(indexingError(text), /^T:/, text);
  assert.match(indexingError(ENGINE[0]), /^T:The picture model llava:latest can hardly read writing\. Please install qwen2\.5vl:7b in the Model Hub;/);
  assert.match(indexingError(ENGINE[3]), /opened as PDF.*renamed to \.pdf/);
  assert.match(indexingError('The search index was made with another embedding model (768 numbers per passage, now 1024), so this'), /768 numbers.*now 1024/);
});

test('an unknown reason is shown as it is, none stays empty', () => {
  assert.equal(indexingError('something new'), 'something new');
  for (const none of [null, undefined, '']) assert.equal(indexingError(none), '');
});

test('they are still what the engine writes', () => {
  const py = ['llm_service', 'rag_service', 'garbled_ocr'].map((f) => read(`../../backend/app/services/${f}.py`)).join('') + read('../../backend/app/api/documents.py');
  const flat = py.replace(/"\s*\n\s*"/g, '');
  for (const start of ['This file could not be opened: it is damaged', 'The file is protected with a password', 'Ollama is not reachable', 'Ollama took too long',
    'The embedding model is not installed', 'No text content could be extracted', 'The writing on this picture is in a language StarkLLM does not read here yet', 'The writing on this picture could not be read', 'can hardly read writing, so this picture was not read. Install ', 'Indexing was interrupted and the file is no longer'])
    assert.ok(flat.includes(start), start);
});

test('every place that shows the reason goes through it', () => {
  for (const f of ['hooks/useWorkspaceDocs.js', 'components/DocumentManager.jsx', 'components/KnowledgeBase.jsx', 'components/DocumentHealthModal.jsx'])
    assert.match(read(`../src/${f}`), /indexingError\(/, f);
});
