// The desktop texts (dialogs, tray menu, start screen, start-up problems) in every interface language: each text the
// code asks for with t('...') or status('...') has a translation in every locales/<code>.json, placeholders match, and
// nothing is left over. The English text is the key, so English needs no file.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const os = require('os');
const i18n = require('../i18n');

const ROOT = path.join(__dirname, '..');
const SOURCES = ['main.js', 'privacy-level.js', 'updates.js', 'engine.js', 'diagnostics.js', 'ollama-install.js', 'native-engine.js', 'webtask.js', 'mcp.js', 'export-pdf.js', 'mac-menu.js', 'native-confirm.js', 'offline-choice.js', 'schedule-values.js', 'webtask-texts.js'];
SOURCES.push('webtask-bar-words.js', 'webtask-line.js', 'connection-folder.js', 'backup-schedule.js', 'keychain-gate.js', 'keychain-start.js');
const LITERAL = String.raw`('(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")`;
// t('...') and status('...') (also the two branches of status(cond ? 'a' : 'b'))
const CALLS = [new RegExp(String.raw`(?<![\w.])t\(\s*${LITERAL}`, 'g'), new RegExp(String.raw`(?<![\w.])status\(\s*(?:[\w.]+\s*\?\s*)?${LITERAL}(?:\s*:\s*${LITERAL})?`, 'g')];
const evalLiteral = (lit) => new Function(`return ${lit}`)();

function collectKeys() {
  const keys = new Set();
  for (const file of SOURCES) {
    const src = fs.readFileSync(path.join(ROOT, file), 'utf8');
    for (const rx of CALLS) {
      for (const m of src.matchAll(rx)) for (const lit of m.slice(1)) if (lit) keys.add(evalLiteral(lit));
    }
  }
  // the languages' own words in the splash screen and tray
  return [...keys];
}

SOURCES.push('page-menu.js', 'answer-notice.js', 'model-why.js');
// what the keys, the unlock page and the mail passwords answer the page with (Settings > Protection shows these messages)
SOURCES.push('data-key.js', 'key-recovery.js', 'unlock-flow.js', 'cloud-key.js', 'mail-secrets.js');

const placeholders = (s) => (s.match(/\{\w+\}/g) || []).sort().join();
const CODES = i18n.LANGUAGES.filter((c) => c !== 'en');

test('every desktop text has a translation in every language, with the same placeholders', () => {
  const keys = collectKeys();
  assert.ok(keys.length > 60, `found only ${keys.length} texts`);
  for (const code of CODES) {
    const dict = JSON.parse(fs.readFileSync(path.join(ROOT, 'locales', `${code}.json`), 'utf8'));
    const missing = keys.filter((k) => !(k in dict));
    const unused = Object.keys(dict).filter((k) => !keys.includes(k));
    const badPlaceholders = keys.filter((k) => k in dict && placeholders(k) !== placeholders(dict[k]));
    assert.deepEqual(missing, [], `${code}: missing`);
    assert.deepEqual(unused, [], `${code}: not used any more`);
    assert.deepEqual(badPlaceholders, [], `${code}: placeholders differ`);
  }
});

test('a language is chosen from the saved choice, else from Windows, else English', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-lang-'));
  assert.equal(i18n.init(dir, 'de-DE'), 'de');
  assert.equal(i18n.init(dir, 'pt-BR'), 'pt');
  assert.equal(i18n.init(dir, 'pt-PT'), 'pt');
  assert.equal(i18n.init(dir, 'ru-RU'), 'en');
  assert.equal(i18n.init(dir, 'ja-JP'), 'ja');
  assert.equal(i18n.init(dir, 'ar-SA'), 'ar');
  assert.equal(i18n.init(dir, 'fa-IR'), 'fa');
  assert.equal(i18n.init(dir, 'zh-CN'), 'zh');
  assert.equal(i18n.init(dir, 'tr'), 'tr');
  assert.equal(i18n.init(dir, undefined), 'en');
  assert.equal(i18n.save(dir, 'fr'), true);
  assert.equal(i18n.init(dir, 'de-DE'), 'fr'); // the saved choice wins
  assert.equal(i18n.save(dir, 'xx'), false);
  assert.equal(i18n.init(dir, 'de-DE'), 'fr');
  i18n.setLanguage('en');
});

test('texts are translated, values are filled in, and a missing translation shows English', () => {
  i18n.setLanguage('de');
  assert.equal(i18n.t('Quit StarkLLM'), 'StarkLLM beenden');
  assert.equal(i18n.t('StarkLLM {version} is available.', { version: '2.1.0' }), 'StarkLLM 2.1.0 ist verfügbar.');
  assert.equal(i18n.t('A text nobody translated {x}', { x: 1 }), 'A text nobody translated 1');
  i18n.setLanguage('xx'); // unknown: stays German
  assert.equal(i18n.language(), 'de');
  i18n.setLanguage('en');
  assert.equal(i18n.t('Quit StarkLLM'), 'Quit StarkLLM');
  assert.equal(i18n.format('Port {a} or {b}', { a: 1 }), 'Port 1 or {b}');
});

test('the log keeps English while the screen shows the language', () => {
  assert.equal(i18n.format('Using {model} (already installed)', { model: 'qwen' }), 'Using qwen (already installed)');
});

test('Arabic and Persian pages of the desktop app are right to left, the others left to right', () => {
  assert.equal(i18n.direction('ar'), 'rtl');
  assert.equal(i18n.direction('fa'), 'rtl');
  for (const code of ['en', 'de', 'zh', 'ja', 'tr']) assert.equal(i18n.direction(code), 'ltr');
  i18n.setLanguage('fa');
  assert.equal(i18n.direction(), 'rtl');
  i18n.setLanguage('en');
  assert.equal(i18n.direction(), 'ltr');
  // the start screen, the problems page, the unlock page and the browser bar set dir from the language
  const read = (f) => fs.readFileSync(path.join(ROOT, f), 'utf8');
  assert.match(read('main.js'), /documentElement\.dir = \$\{JSON\.stringify\(i18n\.direction\(\)\)\}/);
  assert.match(read('diagnostics.js'), /<html lang="\$\{language\(\)\}" dir="\$\{direction\(\)\}">/);
  assert.match(read('unlock.html'), /documentElement\.dir = \['ar', 'fa'\]\.includes\(lang\) \? 'rtl' : 'ltr'/);
  assert.match(read('webtask-bar.js'), /documentElement\.dir = \['ar', 'fa', 'he', 'ur'\]\.includes\(s\.lang\) \? 'rtl' : 'ltr'/);
});

test('the unlock page has its texts in every language of the app', () => {
  const html = fs.readFileSync(path.join(ROOT, 'unlock.html'), 'utf8');
  const block = html.slice(html.indexOf('const TEXT = {'), html.indexOf('// the language of the interface comes with the page'));
  const TEXT = new Function(`${block}; return TEXT;`)();
  const shape = (o) => Object.keys(o).sort().join() + '|' + Object.keys(o.errors).sort().join();
  for (const code of i18n.LANGUAGES) {
    assert.ok(TEXT[code], `unlock.html has no ${code}`);
    assert.equal(shape(TEXT[code]), shape(TEXT.en), `${code}: other texts than English`);
  }
});

test('the installer speaks the languages of the app', () => {
  const pkg = JSON.parse(fs.readFileSync(path.join(ROOT, 'package.json'), 'utf8'));
  const langs = pkg.build.nsis.installerLanguages.map((l) => l.split('_')[0]);
  // Persian: electron-builder asks NSIS for Persian.nlf, which NSIS names Farsi.nlf, so fa_IR breaks the build; the
  // installer shows English to Persian users, the app itself is in Persian.
  for (const code of i18n.LANGUAGES.filter((c) => c !== 'fa')) assert.ok(langs.includes(code), `installer without ${code}`);
  assert.ok(!langs.includes('fa'), 'fa_IR breaks the NSIS build (no Persian.nlf)');
});

module.exports = { collectKeys };

test('the calendar of dates is the language\'s own until the user chooses one', () => {
  i18n.setLanguage('fa');
  assert.equal(i18n.dateLocale(), 'fa-u-ca-persian');
  assert.equal(i18n.setCalendar('gregory'), true);
  assert.equal(i18n.dateLocale(), 'fa-u-ca-gregory');
  assert.equal(i18n.setCalendar('gregory'), false); // nothing changed
  assert.equal(i18n.setCalendar('mayan'), false);
  i18n.setCalendar('auto');
  i18n.setLanguage('en');
  assert.equal(i18n.dateLocale(), 'en');
});

// A message the screen shows is asked for with t(): the page shows the message of an answer ({ error, message }), the
// start-problem page shows a warning, a notification shows its body. English written straight into such a place stays
// English in every language (found in Settings > Protection, in the mail passwords and on the start-problem page).
const FOR_THE_LOG = new Set(['The key must be 32 bytes.']); // a mistake of the program, never of the user
function rawMessages(source) {
  const found = [];
  const sentence = String.raw`(['"\x60])([A-Z][a-z]+(?: (?:(?!\1).)*)?[.!?…])\1`;
  const places = [new RegExp(String.raw`new \w*Error\(\s*'[\w-]+'\s*,\s*${sentence}`, 'g'), new RegExp(String.raw`\b(?:message|detail|body)\s*:\s*(?:[^,{}?]+\|\|\s*)?${sentence}`, 'g'), new RegExp(String.raw`\bwarnings\.push\(\s*${sentence}`, 'g')];
  source.split('\n').forEach((line, i) => {
    if (/^\s*(\/\/|\*|\/\*)/.test(line)) return;
    for (const rx of places) for (const m of line.matchAll(rx)) if (!FOR_THE_LOG.has(m[2])) found.push({ line: i + 1, text: m[2] });
  });
  return found;
}

test('English written straight into a message is found, a text asked for with t() is not', () => {
  const found = (...lines) => rawMessages(lines.join('\n')).map((h) => h.line);
  assert.deepEqual(found(
    "throw new DataKeyError('no-key', 'There is no key on this PC.');",
    "return { error: 'failed', message: 'The engine did not answer.' };",
    "return { error: 'engine-refused', message: r.detail || `The engine refused the key (${r.status}).` };",
    'warnings.push(`The AI model ${name} could not be downloaded (${e.message}). Run "ollama pull ${name}" in a terminal.`);',
    "new Notification({ title, body: 'The backup could not be made.' }).show();"
  ), [1, 2, 3, 4, 5]);
  assert.deepEqual(found(
    "throw new DataKeyError('no-key', t('There is no key on this PC.'));",
    "return { error: 'failed', message: t('The engine did not answer.') };",
    "// message: 'The engine did not answer.'",
    "return { error: 'not allowed', message: e.message, detail: r.detail };",
    "throw new DataKeyError('bad-key', 'The key must be 32 bytes.');"
  ), []);
});

test('no file of the desktop app that shows texts has English written straight into a message', () => {
  // a file counts once it asks for texts (require('./i18n')), like the page's check (frontend/scripts/check-i18n.mjs)
  const files = fs.readdirSync(ROOT).filter((f) => f.endsWith('.js') && /require\('\.\/i18n'\)/.test(fs.readFileSync(path.join(ROOT, f), 'utf8')));
  for (const f of ['data-key.js', 'key-recovery.js', 'unlock-flow.js', 'cloud-key.js', 'mail-secrets.js', 'backup-schedule.js', 'engine.js', 'main.js']) assert.ok(files.includes(f), `${f} asks for its texts`);
  const raw = files.flatMap((f) => rawMessages(fs.readFileSync(path.join(ROOT, f), 'utf8')).map((h) => `${f}:${h.line}: ${h.text}`));
  assert.deepEqual(raw, []);
});

test('the start-problem page leads to Settings when the app can be opened, in the language of the app', () => {
  const { buildErrorPage } = require('../diagnostics');
  const d = (ok) => ({ docker: 'running', ollama: false, ollamaInstalled: true, missingModels: [], backend: ok, engine: { ok, stage: 'engine', logFile: 'engine.log', warnings: [] } });
  assert.match(buildErrorPage(d(true)), /href="starkllm-settings:">Settings</);
  assert.doesNotMatch(buildErrorPage(d(false)), /starkllm-settings:/); // the settings are a page of the engine: without it there is none
  i18n.setLanguage('de');
  try { assert.match(buildErrorPage(d(true)), /href="starkllm-settings:">Einstellungen</); } finally { i18n.setLanguage('en'); }
  // the link opens the app at the settings of the AI model: the page asks for it once (preload.js, App.jsx)
  const main = fs.readFileSync(path.join(ROOT, 'main.js'), 'utf8');
  assert.match(main, /what === 'settings'\) \{ wantedSettings = 'model'; showApp\(\); \}/);
  assert.match(fs.readFileSync(path.join(ROOT, 'preload.js'), 'utf8'), /wantedSettings: \(\) => ipcRenderer\.invoke\('app:wanted-settings'\)/);
});

test('a download that failed is told in the language of the app on the start-problem page', () => {
  i18n.setLanguage('fa');
  try {
    const text = i18n.t('The AI model {name} could not be downloaded ({error}). Run "ollama pull {name}" in a terminal.', { name: 'qwen2.5:7b', error: 'timeout' });
    assert.ok(text.includes('ollama pull qwen2.5:7b') && text.includes('timeout') && !text.includes('could not be downloaded'), text);
  } finally { i18n.setLanguage('en'); }
});
