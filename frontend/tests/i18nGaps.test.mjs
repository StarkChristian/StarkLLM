// §53: the i18n check finds English written into a component, a raw key of the network layers and a catalog text
// without a language (scripts/i18n-gaps.mjs).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { hardCodedEnglish, featureKeys, unnamedFeatures, unlocalizedCatalog } from '../scripts/i18n-gaps.mjs';
import { wrongAddress } from '../scripts/i18n-address.mjs';

test('English text in JSX, in a text attribute and in a label of a list is found', () => {
  const src = [
    "<span className={styles.modelValue}>Podcast • Briefing • Quiz</span>",
    "<button title=\"Pause\" onClick={go}>",
    "      badge: 'Storage',",
    "<span title={`Speed: ${s} tok/s`}>",
    "<Item label={`Text Model (${name})`} />",
    '<button className={styles.play} title={isPlaying ? "Pause" : "Play"}>',
  ].join('\n');
  assert.deepEqual(hardCodedEnglish(src).map((h) => h.line), [1, 2, 3, 4, 5, 6, 6]);
});

test('translated texts, names, code and addresses are not English to translate', () => {
  const src = [
    "<span>{t('Podcast • Briefing • Quiz')}</span>",
    "<h1 className={styles.brandName}>StarkLLM</h1>",
    "<kbd aria-hidden=\"true\">Ctrl K</kbd>",
    "<button onClick={() => exportAs('json')}><Download size={14} /> JSON</button>",
    "<input placeholder=\"https://example.com/article\" />",
    "<input placeholder=\"imap.example.org\" />",
    "      badge: t('Storage'),",
    "// <span>Some comment</span>",
    "<button className={danger ? 'btn-danger' : 'btn-primary'} />",
    "<a href=\"https://starkllm.com\">https://starkllm.com</a>",
  ].join('\n');
  assert.deepEqual(hardCodedEnglish(src), []);
});

test('English around a value is found, on the line of its tags and on a line of its own', () => {
  const found = (...lines) => hardCodedEnglish(lines.join('\n')).map((h) => h.line);
  assert.deepEqual(found('<div className={styles.empty}>No documents match "{search}"</div>'), [1]);
  assert.deepEqual(found('<span style={{ fontSize: 12 }}>Question {i + 1}</span>'), [1]);
  assert.deepEqual(found('<h2 id="x">', '  Preview: {doc.file_name}', '</h2>'), [2]);
  assert.deepEqual(found('<span>', '  Tip: Use {"{{variable_name}}"} to create variables.', '</span>'), [2]);
  assert.deepEqual(found("<div>{t('No documents match', { text })}</div>", '<b>StarkLLM {version}</b>', "<i>{open ? t('Hide') : t('Show')}</i>"), []);
  assert.deepEqual(found('<ul>', '  {items.map((x) => <li key={x}>{x}</li>)}', '</ul>'), []);
});

test('the check itself looks at every translated component (no control character in its patterns)', () => {
  const src = fs.readFileSync(new URL('../scripts/check-i18n.mjs', import.meta.url), 'utf8');
  assert.equal(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/.test(src), false);
});

test('a text in another form of address than the rest of the app is found', () => {
  const words = (code, text, key = 'Some text') => wrongAddress(code, { [key]: text }).map((w) => w.word);
  assert.deepEqual(words('de', 'StarkLLM fragt dich, bevor etwas gesendet wird.'), ['dich']);
  assert.deepEqual(words('fr', 'Tes documents restent sur ce PC.'), ['Tes']);
  assert.deepEqual(words('es', 'Este paso es para ti.'), ['ti']);
  assert.deepEqual(words('it', 'Mostrate questo codice solo al vostro telefono.'), ['vostro']);
  assert.deepEqual(words('tr', 'Bir \u015Fey g\u00F6ndermeden \u00F6nce sana sorar.'), ['sana']);
  assert.deepEqual(words('ar', '\u064A\u0645\u0643\u0646\u0643\u0645 \u0627\u0644\u0627\u062E\u062A\u064A\u0627\u0631').length, 1);
  assert.deepEqual(words('fa', '\u0627\u062C\u0631\u0627 \u0646\u06A9\u0646').length, 1);
  assert.deepEqual(words('zh', '\u4F60\u7684\u95EE\u9898').length, 1);
});

test('the polite form, words that only look alike and what the user says are no mistake', () => {
  for (const [code, text] of [
    ['de', 'StarkLLM fragt Sie, bevor Ihr Brief gesendet wird. Die Dirigentin, Dubai.'],
    ['fr', 'Vous pouvez choisir un ton formel. Le statut est actuel.'],
    ['es', 'Su pregunta se conserva. Usted elige la carpeta; el men\u00FA, la actitud.'],
    ['it', 'Le Sue risposte restano qui. Sei file; i premi; Aggiungi cartella; invii'],
    ['tr', 'Sorunuz g\u00F6nderilmedi. Kendine ait bir adresi yok. Kaydet'],
    ['ar', '\u064A\u0645\u0643\u0646\u0643 \u0627\u0644\u062A\u062D\u0643\u0645'],
    ['fa', '\u0634\u0645\u0627 \u0645\u06CC\u200C\u062A\u0648\u0627\u0646\u06CC\u062F; \u0628\u0627\u0632 \u06A9\u0631\u062F\u0646'],
    ['zh', '\u60A8\u7684\u95EE\u9898'],
    ['ja', '\u8CEA\u554F\u3057\u3066\u304F\u3060\u3055\u3044\u3002'],
  ]) assert.deepEqual(wrongAddress(code, { 'Some text': text }), [], code);
  assert.deepEqual(wrongAddress('de', { 'Explain the document "{name}" in simple words': 'Sag mir, wo du es gelesen hast.' }), []);
});

test('the keys of both network layers are read, and a key without a name is found', () => {
  const js = "const FEATURES = {\n  mcp: 'A tool server (MCP): calls',\n  connection_install: 'Download of a package',\n};\n";
  const py = 'FEATURES: Dict[str, str] = {\n    "model_download": "Download: model",\n    "web_search": "Web search",\n}\n';
  assert.deepEqual(featureKeys(js), ['mcp', 'connection_install']);
  assert.deepEqual(featureKeys(py), ['model_download', 'web_search']);
  const panel = "switch (key) {\n    case 'mcp': return t('x');\n    case 'model_download': return t('y');\n";
  assert.deepEqual(unnamedFeatures(panel, [...featureKeys(js), ...featureKeys(py)]), ['connection_install', 'web_search']);
});

test('a catalog text without one of the UI languages is found', () => {
  const catalog = {
    texts: { folder: { en: 'Folder', de: 'Ordner', fa: '\u067E\u0648\u0634\u0647' } },
    entries: [{ id: 'files', name: 'Files', description: { en: 'Reads', de: 'Liest', fa: ' ' } }],
  };
  assert.deepEqual(unlocalizedCatalog(catalog, ['en', 'de', 'fa']), ['entries/0/description: fa']);
  assert.deepEqual(unlocalizedCatalog(catalog, ['en', 'de']), []);
});

test('an English sentence the engine raises without a code is found; a code, a dict and a one-word answer are not', async () => {
  const { plainEngineErrors, engineErrorCodes, knownEngineCodes } = await import('../scripts/i18n-gaps.mjs');
  const py = [
    'raise HTTPException(status_code=400, detail="The file is empty.")',
    "raise HTTPException(409, f'Too many pins in {chat}.')",
    'raise HTTPException(',
    '    status_code=400,',
    '    detail=f"File too large ({size} MB)."',
    ')',
    'raise HTTPException(status_code=409, detail="offline")',
    'raise HTTPException(status_code=409, detail={"code": "scam"})',
    'raise UserError("upload_empty", status_code=400, detail="Uploaded file is empty (0 bytes).")',
    'raise UserError("file_too_large", status_code=413, detail=f"File too large ({s} MB).", params={"size": s})',
  ].join('\n');
  assert.deepEqual(plainEngineErrors(py), [{ line: 1, text: 'The file is empty.' }, { line: 2, text: 'Too many pins in' }, { line: 3, text: 'File too large (' }]);
  assert.deepEqual(engineErrorCodes(py), ['upload_empty', 'file_too_large']);
  assert.deepEqual(knownEngineCodes("const CODED = {\n  upload_empty: () => t('The file is empty (0 bytes).'),\n  file_too_large: (p) => t('x {size}', p),\n};\n"), ['upload_empty', 'file_too_large']);
});

test('every sentence of the engine has a code or stands in the list of those the user does not see, and every code has its sentence', async () => {
  const fs = await import('node:fs'); const path = await import('node:path'); const { fileURLToPath } = await import('node:url');
  const { plainEngineErrors, engineErrorCodes, knownEngineCodes } = await import('../scripts/i18n-gaps.mjs');
  const front = fileURLToPath(new URL('..', import.meta.url));
  const allowed = JSON.parse(fs.readFileSync(path.join(front, 'scripts', 'engine-errors-without-code.json'), 'utf8')).sentences;
  const known = knownEngineCodes(fs.readFileSync(path.join(front, 'src', 'utils', 'engineTexts.js'), 'utf8'));
  const plain = new Set(), codes = new Set();
  const walk = (d) => { for (const e of fs.readdirSync(d, { withFileTypes: true })) { const f = path.join(d, e.name); if (e.isDirectory()) walk(f); else if (e.name.endsWith('.py')) { const s = fs.readFileSync(f, 'utf8'); plainEngineErrors(s).forEach((x) => plain.add(x.text)); engineErrorCodes(s).forEach((c) => codes.add(c)); } } };
  walk(path.join(front, '..', 'backend', 'app'));
  assert.ok(codes.size > 80);
  assert.deepEqual([...plain].filter((x) => !allowed.includes(x)), []);
  assert.deepEqual(allowed.filter((x) => !plain.has(x)), [], 'a sentence that is gone leaves the list');
  assert.deepEqual([...codes].filter((c) => !known.includes(c)), []);
  assert.equal(new Set(known).size, known.length);
});
