// Every entry of the Settings of 2.8.2 has a place in the register (design/settings-2026/README.md, "Every entry of
// today, old place to new place"), and the register, the names and the components agree.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { SETTINGS, settingsHere, settingById } from '../src/utils/settingsRegister.js';
import { searchSettings, fold } from '../src/utils/settingsSearch.js';

const SRC = new URL('../src/', import.meta.url);
const read = (f) => readFileSync(new URL(f, SRC), 'utf8');
// the parts of the page Languages: is the feature in this version? (read as text: the file imports components)
const PARTS = Object.fromEntries([...read('components/languageParts.js').matchAll(/^ {2}(\w+): (\w+),$/gm)].map((m) => [m[1], m[2] !== 'null']));
const PAGES = ['look', 'answers', 'documents', 'privacy', 'safety', 'apps', 'phone', 'account', 'about'];

// [old page, the text the page showed, where it went, new page, expert]. Entries of 2.8.2; this list only grows.
const OLD = [
  ['ui', 'Font Size', 'font-size', 'look'],
  ['ui', 'Color Theme & Palette', 'theme', 'look'],
  ['ui', 'Show Lucy, the helper robot', 'lucy', 'look'],
  ['language', 'Language & Locale', 'language', 'look'],
  ['language', 'The AI answers in the language of your question, whatever the interface language.', 'language', 'look'],
  ['language', 'Calendar', 'calendar', 'look'],
  ['language', 'Languages I speak', 'spoken-languages', 'look'],
  ['language', 'Speech model for dictation', 'speech-model', 'look'],
  ['language', 'Reading aloud', 'voices', 'look'],
  ['shortcuts', 'Keyboard Shortcuts', 'shortcuts', 'look'],
  ['account', 'Username', 'username', 'account'],
  ['account', 'Change Password', 'password', 'account'],
  ['account', 'This StarkLLM runs with the published example key (SECRET_KEY). Set a key of your own before you keep personal documents in it.', 'password', 'account'],
  ['instructions', 'Profile Context', 'about-you', 'answers'],
  ['instructions', 'Custom Instructions', 'instructions', 'answers'],
  ['workspace-prompt', 'Workspace System Prompt', 'workspace-instructions', 'answers'],
  ['model', 'Local Ollama Model', 'model', 'answers'],
  ['model', 'AI Inference Provider', 'provider', 'answers', true],
  ['model', 'Quick Presets', 'provider', 'answers', true],
  ['model', 'Base URL', 'provider', 'answers', true],
  ['model', 'API Key', 'provider', 'answers', true],
  ['model', 'Model ID', 'provider', 'answers', true],
  ['model', 'Privacy Note:', 'provider', 'answers', true],
  ['model', 'Temperature ({value})', 'temperature', 'answers', true],
  ['model', 'Top P ({value})', 'top-p', 'answers', true],
  ['model', 'Max Tokens', 'max-tokens', 'answers', true],
  ['model', 'Reset to Defaults', 'reset-model', 'answers', true],
  ['chat', 'Summarize long chats automatically', 'long-chats', 'answers'],
  ['chat', 'Summarize when the memory is {percent} % full', 'summary-at', 'answers', true],
  ['chat', 'Newest turns always kept word for word', 'keep-turns', 'answers', true],
  ['chat', 'Context size for {model}', 'context-size', 'answers', true],
  ['chat', 'Context sizes of other models', 'context-size', 'answers', true],
  ['chat', 'Tell me when an answer is ready', 'answer-notice', 'answers'],
  ['rag', 'Hybrid Search (Vector + TF-IDF)', 'hybrid-search', 'documents', true],
  ['rag', 'Query Rewriting', 'query-rewriting', 'documents', true],
  ['rag', 'Context Compression', 'context-compression', 'documents', true],
  ['rag', 'Better search with a reranker (optional)', 'reranker', 'documents'],
  ['kb', 'Supported File Types', 'file-types', 'documents'],
  ['ocr', 'Reading photos and scans', 'reading-languages', 'documents'],
  ['watch', 'Letters from a folder', 'letters-folder', 'documents'],
  ['watch', 'Watched folders', 'letters-folder', 'documents'],
  ['watch', 'Import history', 'letters-folder', 'documents'],
  ['mail', 'Letters from e-mail', 'letters-mail', 'documents'],
  ['letters', 'Your details for letters', 'letter-details', 'documents'],
  ['privacy', 'Privacy mode', 'privacy-mode', 'privacy'],
  ['privacy', 'What each mode blocks', 'mode-blocks', 'privacy'],
  ['privacy', 'Cookie banners in web tasks', 'cookie-banners', 'privacy'],
  ['privacy', 'No site rules yet.', 'site-rules', 'privacy'],
  ['privacy', 'Show the terminal in the + menu', 'terminal', 'privacy'],
  ['privacy', 'Local tools on this computer', 'local-tools', 'privacy'],
  ['privacy', 'Scheduled web tasks', 'scheduled-tasks', 'privacy'],
  ['privacy', 'Clear list', 'connection-log', 'privacy'],
  ['privacy', 'Delete its cookies and sign-ins', 'browser-data', 'privacy'],
  ['protection', 'Turn on protection', 'protection', 'safety'],
  ['protection', 'Turn off protection', 'protection', 'safety'],
  ['protection', 'What this means for you', 'protection', 'safety'],
  ['protection', 'Safety copy', 'protection', 'safety'],
  ['protection', 'Unlock with recovery key', 'recovery-key', 'safety'],
  ['protection', 'Your recovery key', 'recovery-key', 'safety'],
  ['protection', 'Start-up passphrase', 'passphrase', 'safety'],
  ['protection', 'Windows drive encryption (recommended as well)', 'drive-encryption', 'safety'],
  ['protection', 'Locked search index', 'locked-index', 'safety', true],
  ['system', 'Automatic backup', 'automatic-backup', 'safety'],
  ['system', 'Make a backup', 'make-backup', 'safety'],
  ['system', 'Test a backup file', 'test-backup', 'safety'],
  ['system', 'Restore from a backup', 'restore-backup', 'safety'],
  ['system', 'Older backup (.zip)', 'older-backup', 'safety', true],
  ['connections', 'Your connections', 'connections', 'apps'],
  ['connections', 'Stop all connections', 'stop-connections', 'apps'],
  ['connections', 'Install from a .mcpb file', 'mcpb-file', 'apps', true],
  ['connections', 'Show the call log', 'call-log', 'apps', true],
  ['mcp', 'Enable Local MCP Host', 'tool-host', 'apps', true],
  ['mcp', 'list_workspace_files', 'builtin-tools', 'apps', true],
  ['mcp', 'search_local_kb', 'builtin-tools', 'apps', true],
  ['mcp', 'fetch_cited_chunk', 'builtin-tools', 'apps', true],
  ['mcp', 'Configured Servers (Local Only)', 'builtin-tools', 'apps', true],
  ['mcp', 'Tool servers (MCP) on this computer', 'tool-servers', 'apps', true],
  ['mcp', 'Your own n8n', 'n8n', 'apps'],
  ['dev-api', 'Allow other apps', 'other-apps', 'apps'],
  ['dev-api', 'Keys', 'app-keys', 'apps'],
  ['dev-api', 'Addresses', 'app-addresses', 'apps', true],
  ['dev-api', 'Set up a program', 'app-addresses', 'apps', true],
  ['phone', 'Allow a phone on the home network', 'phone', 'phone'],
  ['phone', 'Pair a phone', 'pair-phone', 'phone'],
  ['phone', 'Paired phones', 'paired-phones', 'phone'],
  ['phone', 'Phones away from home', 'phone-away', 'phone'],
  ['phone', 'Try a direct connection first (faster; the relay stays the fallback)', 'phone-direct', 'phone', true],
  ['phone', 'Open a port on the router for direct connections (UPnP / NAT-PMP)', 'router-port', 'phone', true],
  ['about', 'Version {version}', 'version', 'about'],
  ['about', 'Apache License 2.0', 'version', 'about'],
  ['about', 'Check for updates', 'updates', 'about'],
  ['about', 'Contact Email', 'contact', 'about'],
];

// names that became plainer (the old text, the text of today)
const RENAMED = {
  'Color Theme & Palette': 'Colour theme', 'Language & Locale': 'Language of the app', 'Profile Context': 'About you', 'Custom Instructions': 'How StarkLLM should answer',
  'Local Ollama Model': 'AI model', 'AI Inference Provider': 'AI provider', 'Base URL': 'Address', 'API Key': 'Key', 'Model ID': 'Model',
  'Privacy Note:': 'Not local: your questions and the document passages found for them are sent to {host}. The chat shows this while it is active.',
  'Temperature ({value})': 'Creativity', 'Top P ({value})': 'Variety of words', 'Max Tokens': 'Longest answer', 'Reset to Defaults': 'Back to the usual values',
  'Summarize when the memory is {percent} % full': '{percent} % full', 'Newest turns always kept word for word': 'Newest questions kept word for word',
  'Context size for {model}': 'How much the AI reads at once',
  'Hybrid Search (Vector + TF-IDF)': 'Search by words and by meaning', 'Query Rewriting': 'Put the question into other words', 'Context Compression': 'Leave out repeated sentences',
  'Enable Local MCP Host': 'The AI may ask for tools', list_workspace_files: 'List your files', search_local_kb: 'Search your documents', fetch_cited_chunk: 'Read a passage',
  'Configured Servers (Local Only)': 'They run inside StarkLLM and send nothing out of this computer.',
};
// what the pages show: their own texts, and the name of each setting drawn with <SettingRow id> or nameOf (settingsTexts.js)
const PANELS = readdirSync(new URL('components/', SRC)).filter((f) => f.endsWith('.jsx')).map((f) => read(`components/${f}`)).join('\n');
const SETTING_NAMES = Object.fromEntries([...read('utils/settingsTexts.js').matchAll(/^ {2}'?([\w-]+)'?: \[t\('([^']+)'\)/gm)].map((m) => [m[1], m[2]]));
// a setting whose part is not in this version (components/languageParts.js) is not shown, and the search leaves it out
const missing = (id) => settingById(id).needs in PARTS && !PARTS[settingById(id).needs];
const drawn = (id) => PANELS.includes(`<SettingRow id="${id}"`) || PANELS.includes(`['${id}', 'rag_`);   // the list in SettingsDocumentSearch.jsx

test('no entry of the old Settings is lost: each has its place, and its text is still shown', () => {
  for (const [old, text, id, page, expert = false] of OLD) {
    const s = settingById(id);
    assert.ok(s, `${old} > ${text}: no setting ${id}`);
    assert.deepEqual([s.old, s.page, Boolean(s.expert)], [old, page, expert], `${old} > ${text}`);
    const now = RENAMED[text] || text;
    assert.ok(missing(id) || PANELS.includes(`t('${now}'`) || (SETTING_NAMES[id] === now && drawn(id)), `"${now}" is not shown anywhere any more`);
  }
  const mapped = new Set(OLD.map((o) => o[2]));
  const added = ['search-key', 'answer-language', 'call-me', 'font', 'app-lock', 'model-by-language', 'model-tip'];   // settings that came after 2.8.2
  assert.deepEqual(SETTINGS.filter((s) => !mapped.has(s.id) && !added.includes(s.id)).map((s) => s.id), [], 'a setting without an entry in the list above');
});

test('the register is sound: ids once, known pages, and a name with search words for each', () => {
  assert.equal(new Set(SETTINGS.map((s) => s.id)).size, SETTINGS.length);
  const texts = read('utils/settingsTexts.js');
  const named = [...texts.matchAll(/^ {2}'?([\w-]+)'?: \[t\('[^']+'\), t\('[^']+'\)/gm)].map((m) => m[1]);
  assert.deepEqual([...named].sort(), SETTINGS.map((s) => s.id).sort());
  for (const s of SETTINGS) assert.ok(PAGES.includes(s.page), s.page);
});

test('only what exists here is listed', () => {
  const browser = settingsHere({ admin: true }).map((s) => s.id);
  for (const id of ['phone', 'n8n', 'site-rules', 'automatic-backup', 'updates']) assert.equal(browser.includes(id), false, id);
  assert.ok(browser.includes('make-backup') && browser.includes('theme'));
  const app = settingsHere({ admin: false, desktop: true, web: true, phone: true, connections: true }).map((s) => s.id);
  assert.ok(app.includes('phone') && !app.includes('make-backup') && !app.includes('automatic-backup'));
});

test('the search finds single settings by everyday words, names first', () => {
  const items = [
    { id: 'theme', label: 'Colour theme', place: 'Look', words: 'dark, light' },
    { id: 'drive', label: 'Windows drive encryption', place: 'Protection', words: 'BitLocker' },
    { id: 'protection', label: 'Protection', place: 'Safety', words: 'encryption' },
  ];
  const ids = (q) => searchSettings(items, q).map((i) => i.id);
  assert.deepEqual(ids('dark'), ['theme']);
  assert.deepEqual(ids('bitlocker'), ['drive']);
  assert.deepEqual(ids('protection'), ['protection', 'drive']);
  assert.deepEqual(ids('encryption windows'), ['drive']);
  assert.deepEqual(ids('xyz'), []);
  assert.equal(searchSettings(items, '  '), null);
});

test('letters are compared however they are typed', () => {
  assert.equal(fold('Schriftgr\u00f6\u00dfe'), 'schriftgrosse');
  assert.equal(fold('I\u015e\u0131K'), 'isik');
  assert.equal(fold('\u0643\u064a'), fold('\u06a9\u06cc'));
  assert.equal(fold('\u067e\u0633\u200c\u0632\u0645\u06cc\u0646\u0647'), fold('\u067e\u0633\u0632\u0645\u06cc\u0646\u0647'));
});

test('a name that a page does not show word for word is marked there, so the search can go to it', () => {
  const lost = SETTINGS.filter((s) => !missing(s.id) && !PANELS.includes(`t('${SETTING_NAMES[s.id]}')`) && !drawn(s.id) && !new RegExp(`data-setting="[^"]*\\b${s.id}\\b`).test(PANELS));
  assert.deepEqual(lost.map((s) => s.id), []);
});

test('the same setting can be chosen in the search a second time', () => {
  // the effect that goes to it runs on a new value only: an object made at each choice, not the id
  const page = read('components/Settings.jsx');
  assert.match(page, /if \(hit\.setting\) \{[^}]*setTarget\(\{ id: hit\.setting \}\)/);
  assert.match(page, /jumpToSetting\(\(\) => content\.current, target\.id, /);
});
