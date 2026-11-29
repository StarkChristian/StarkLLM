// §53: the i18n check finds English written into a component, a raw key of the network layers and a catalog text
// without a language (scripts/i18n-gaps.mjs).
import test from 'node:test';
import assert from 'node:assert/strict';
import { hardCodedEnglish, featureKeys, unnamedFeatures, unlocalizedCatalog } from '../scripts/i18n-gaps.mjs';

test('English text in JSX, in a text attribute and in a label of a list is found', () => {
  const src = [
    "<span className={styles.modelValue}>Podcast • Briefing • Quiz</span>",
    "<button title=\"Pause\" onClick={go}>",
    "      badge: 'Storage',",
    "<span title={`Speed: ${s} tok/s`}>",
    '<button className={styles.play} title={isPlaying ? "Pause" : "Play"}>',
  ].join('\n');
  assert.deepEqual(hardCodedEnglish(src).map((h) => h.line), [1, 2, 3, 4, 5, 5]);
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
    "<a href=\"https://starkllm.com\">https://starkllm.com</a>",
  ].join('\n');
  assert.deepEqual(hardCodedEnglish(src), []);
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
