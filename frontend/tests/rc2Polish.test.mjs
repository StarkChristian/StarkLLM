// 2.8 rc2 smoke test findings: the terminal chip in Confidential, the source chip in the language of the answer, chat
// titles cut at a word, and the speed line without the load time and without fixed notices.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { terminalToggle } from '../src/utils/privacyToggles.js';
import { chatTitleOf } from '../src/utils/webTask.js';
import { engineSpeed, estimatedSpeed } from '../src/utils/speedStats.js';

const read = (p) => fs.readFileSync(new URL(p, import.meta.url), 'utf8');
const LANGS = ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'tr', 'zh'];

test('the terminal chip is off in Confidential only (fully offline it works in its folder)', () => {
  const t = (s) => s;
  assert.deepEqual(terminalToggle('connected', t), { disabled: false, reason: '' });
  assert.deepEqual(terminalToggle('offline', t), { disabled: false, reason: '' });
  const conf = terminalToggle('confidential', t);
  assert.equal(conf.disabled, true);
  assert.match(conf.reason, /Confidential/);
  for (const lang of LANGS) {
    const cat = JSON.parse(read(`../src/i18n/${lang}.json`));
    assert.ok(cat[conf.reason] && cat[conf.reason] !== conf.reason, `${lang}: ${conf.reason}`);
  }
});

test('the terminal of the + menu is off with the reason in Confidential, and the app does not use the terminal', () => {
  const bar = read('../src/components/InputBar.jsx');
  assert.ok(bar.includes('const terminalOff = terminalToggle(privacyLevel, t);'));
  // one item for choosing a folder and turning it on or off; its second line gives the reason (AddMenu.jsx)
  assert.match(bar, /description: t\('Works in one folder you choose and asks before every change\.'\), disabled: terminalOff\.reason \}/);
  const app = read('../src/App.jsx');
  assert.ok(app.includes("useTerminal={useTerminal && privacyLevel !== 'confidential'}"));
  assert.ok(app.includes("useTerminal: useTerminal && privacyLevel !== 'confidential', terminalFolder }) === 'task'"));
});

// sources.js with stand-ins for the i18n module: t() marks the interface language, tIn() the answer's
async function loadSources() {
  const src = read('../src/utils/sources.js')
    .replace("import { t, tIn } from '../i18n';", "const fill = (x, v = {}) => x.replace(/\\{(\\w+)\\}/g, (m, k) => v[k]); const t = (x, v) => 'ui:' + fill(x, v); const tIn = (l, x, v) => l + ':' + fill(x, v);")
    .replace("import { list } from './locale';", 'const list = (a) => a.join(", ");')
    .replace("export { citedSources } from './citedSources.js';", '');
  return import('data:text/javascript;base64,' + Buffer.from(src).toString('base64'));
}

test('the place in a source follows the language of the answer', async () => {
  const { readableSource } = await loadSources();
  assert.equal(readableSource('rc2-test-anbar.txt (Chunk 1)', 'fa'), 'rc2-test-anbar.txt \u00b7 fa:Part 1');
  assert.equal(readableSource('letter.pdf (Page 2 (OCR))', 'fa'), 'letter.pdf \u00b7 fa:Page 2, fa:read from the image');
  assert.equal(readableSource('notes.md (Chunk 3)'), 'notes.md \u00b7 ui:Part 3', 'without a language: the interface');
});

test('the source chip label is in the language of the answer, in its direction, isolated with its colon', () => {
  const area = read('../src/components/ChatArea.jsx');
  // the chip's markup itself: rc3Polish.test.mjs
  assert.ok(area.includes('lang={lang} dir={directionOf(lang)} />'));
  assert.ok(area.includes("<SourceChip label={tIn(lang, 'Documents')} labels={shown.ws} lang={lang} />"));
  assert.ok(area.includes("<SourceChip label={tIn(lang, 'Knowledge base')} labels={shown.kb} lang={lang} />"));
  assert.ok(!area.includes("{t('Documents')}:"));
});

test('a chat title is cut at a word with an ellipsis, without a list mark in front', () => {
  const paris = '\u067e\u0627\u06cc\u062a\u062e\u062a \u0641\u0631\u0627\u0646\u0633\u0647 \u06a9\u062c\u0627\u0633\u062a\u061f';
  assert.equal(chatTitleOf(paris), paris);
  assert.equal(chatTitleOf(`\u2022 ${paris}`), paris);
  assert.equal(chatTitleOf(`1. ${paris}`), paris);
  assert.equal(chatTitleOf('-5 degrees in Berlin?'), '-5 degrees in Berlin?');
  const long = 'Please compare the rent in the contract with the rent in the last three letters';
  const title = chatTitleOf(long);
  assert.ok(title.endsWith('\u2026') && title.length <= 51);
  assert.ok(long.startsWith(title.slice(0, -1)) && long[title.length - 1] === ' ');
  assert.equal(chatTitleOf('x'.repeat(80)), `${'x'.repeat(50)}\u2026`);
});

test('the sidebar title has its own box for the ellipsis', () => {
  const bar = read('../src/components/Sidebar.jsx');
  assert.ok(bar.includes('<span ref={ref} className={styles.chatTitleText} title={text}>')); // rc3Polish.test.mjs
  const css = read('../src/components/Sidebar.module.css');
  const rule = css.slice(css.indexOf('.chatTitleText {'));
  assert.match(rule.slice(0, rule.indexOf('}')), /text-overflow: ellipsis;[\s\S]*white-space: nowrap;/);
});

test('the speed line: the model\'s own numbers when the engine has them, else from the first piece to the last', () => {
  assert.deepEqual(engineSpeed({ tokens: 7, seconds: 0.5 }), { tokPerSec: '14.0', tokens: 7, timeSec: '0.5', exact: true });
  assert.equal(engineSpeed(undefined), null);
  assert.equal(engineSpeed({ tokens: 0, seconds: 1 }), null);
  // rc2: 7 tokens after 8 s of loading the model read "0.8 tok/s"; counted from the first piece it is the writing speed
  const e = estimatedSpeed('one two three four five', 8000, 8500);
  assert.equal(e.tokens, 7);
  assert.equal(e.tokPerSec, '14.0');
  // rc2: a fixed notice arrives in one piece ("600 tok/s"): no line
  assert.equal(estimatedSpeed('I run on this PC and have no live news.', 100, 100), null);
  assert.equal(estimatedSpeed('text', null, null), null);
});

test('the app takes no speed for a fixed notice and prefers the engine\'s numbers', () => {
  const app = read('../src/App.jsx');
  assert.ok(app.includes("response.headers.get('X-Answer-Kind') === 'rule'"));
  assert.ok(app.includes('primaryOk && !ruleAnswer ? estimatedSpeed(fullText, firstPieceAt, lastPieceAt) : null'));
  assert.ok(app.includes('engineSpeed(saved.sources.speed)') && app.includes('engineSpeed(m.sources.speed)'));
  assert.ok(!app.includes('streamStartTime'));
});
