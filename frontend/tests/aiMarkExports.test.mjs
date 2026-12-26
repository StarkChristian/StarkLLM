// docs/design/ai-notices.md, step 3: no export path may exist without a decision.
// Every place that makes a file (a download, a saved blob) is listed here as "marked" (it carries the AI mark)
// or "not AI text" (the content is the user's own data or only dates, tables, logs). A new place fails this test
// until someone writes down which of the two it is.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const src = path.join(here, '..', 'src');
const backend = path.join(here, '..', '..', 'backend', 'app');
const read = (p) => fs.readFileSync(p, 'utf8');

const MARKED = {
  'utils/chatExport.js': 'Markdown, JSON, HTML and text of a chat',
  'utils/exportDocs.js': 'the page for PDF and the Word request',
  'components/StudioModal.jsx': 'the saved Studio file',
};
const NOT_AI_TEXT = {
  'App.jsx': 'preview of an image the user picked',
  'components/InputBar.jsx': 'preview of an image the user picked',
  'components/Dashboard.jsx': 'calendar file of dates (fixed rules, no AI)',
  'components/Deadlines.jsx': 'calendar file of dates (fixed rules, no AI)',
  'components/DocumentViewerModal.jsx': 'a table of the user\'s own document',
  'components/MemoryManager.jsx': 'the user\'s own memory list',
  'components/BackupRestoreSettings.jsx': 'backup of the user\'s data',
  'components/PrivacyPanel.jsx': 'network log',
  'components/OcrSettings.jsx': 'diagnostic download',
  'hooks/useReadAloud.js': 'audio from the engine, marked there (WAV information)',
  'hooks/useDictation.js': 'the user\'s own recording',
  'utils/download.js': 'the shared download helper (callers are listed here)',
  'utils/privacy.js': 'network log helper',
  'utils/saveBackup.js': 'backup of the user\'s data',
  'utils/sessionEnd.js': 'preview of an image the user picked',
  'utils/taxPack.js': 'tax pack made from the user\'s documents by fixed rules',
};

function files(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const p = path.join(dir, e.name);
    return e.isDirectory() ? files(p) : /\.(jsx?|mjs)$/.test(e.name) ? [p] : [];
  });
}
const MAKES_FILE = /createObjectURL|downloadFile\(|\.download\s*=|[^a-zA-Z.]download\(/;

test('every place that makes a file is classified as marked or not AI text', () => {
  const found = files(src).filter((p) => MAKES_FILE.test(read(p))).map((p) => path.relative(src, p).replaceAll('\\', '/'));
  const known = new Set([...Object.keys(MARKED), ...Object.keys(NOT_AI_TEXT)]);
  const unknown = found.filter((f) => !known.has(f));
  assert.deepEqual(unknown, [], `New place that makes a file: say in tests/aiMarkExports.test.mjs whether it carries the AI mark.`);
});

test('the classified places still exist (no stale entries)', () => {
  for (const f of [...Object.keys(MARKED), ...Object.keys(NOT_AI_TEXT)]) {
    assert.ok(fs.existsSync(path.join(src, f)), `${f} is listed but missing`);
  }
});

test('marked places use the one mark function', () => {
  for (const f of Object.keys(MARKED)) {
    assert.match(read(path.join(src, f)), /aiMark|markMetaTags|markFrontMatter/, `${f} has no mark`);
  }
});

test('the engine marks what it writes: Word file, spoken audio', () => {
  assert.match(read(path.join(backend, 'services', 'docx_export.py')), /ai_generated/);
  assert.match(read(path.join(backend, 'services', 'voice_service.py')), /AI|ai_generated/i);
  assert.match(read(path.join(backend, 'api', 'voice.py')), /X-AI-Generated/);
});

test('the PDF writer of the desktop app adds the AI information', () => {
  const pdf = read(path.join(here, '..', '..', 'desktop', 'export-pdf.js'));
  assert.match(pdf, /aiPdfInfo/);
  assert.match(pdf, /AI-generated/);
});
