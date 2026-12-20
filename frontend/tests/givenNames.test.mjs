import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import {
  MY_DOCUMENTS, NEW_CHAT, exportedTitle, isGivenTitle, savedFileName, searchChats, searchEverything, shownChatTitle, shownWorkspaceName, storedNames, withShownNames,
} from '../src/utils/givenNames.js';
import { freeWorkspaceName } from '../src/utils/workspaceNames.js';
import { buildChatExport } from '../src/utils/chatExport.js';
import { formatCount, formatValues, localeFor } from '../src/i18n/locales.js';
import { fileBase } from '../src/utils/exportDocs.js';

const dict = (code) => JSON.parse(readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
const CODES = ['de', 'fr', 'es', 'it', 'tr', 'ar', 'fa', 'zh', 'ja'];
// as t() of the app: the words of the language, and a number in its digits
const tr = (code) => {
  const d = code === 'en' ? {} : dict(code);
  return (key, values) => Object.entries(formatValues(values || {}, localeFor(code, [], 'auto'))).reduce((text, [k, v]) => text.replace(`{${k}}`, v), d[key] ?? key);
};
const de = tr('de');
const en = tr('en');

test('names the app gave are shown in every language, names of the user as they are', () => {
  for (const code of CODES) {
    const t = tr(code);
    assert.notEqual(shownChatTitle('New Chat', t), 'New Chat', code);
    assert.notEqual(shownChatTitle('Untitled Chat', t), 'Untitled Chat', code);
    assert.equal(shownChatTitle(null, t), shownChatTitle('Untitled Chat', t), code);
    assert.ok(!/Workspace/.test(shownWorkspaceName('Workspace 3', t)) && / [3\u06F3\u0663]$/.test(shownWorkspaceName('Workspace 3', t)), code);
    for (const own of ['New chat', 'New Chat about taxes', 'Steuer 2026', 'new chat']) assert.equal(shownChatTitle(own, t), own);
    for (const own of ['Workspace', 'My Workspace 3', 'Workspace 3b', 'workspace 3', 'Workspace Berlin']) assert.equal(shownWorkspaceName(own, t), own);
  }
  assert.equal(shownChatTitle('New Chat', en), 'New Chat');
  assert.ok(isGivenTitle('') && !isGivenTitle('New Chat 2'));
  assert.deepEqual(withShownNames([{ id: 1, name: 'Workspace 1', shared: 1 }, { id: 2, name: 'Haus' }], de), [{ id: 1, name: 'Arbeitsbereich 1', shared: 1 }, { id: 2, name: 'Haus' }]);
  assert.deepEqual(withShownNames(undefined, de), []);
});

test('the first workspace and an unnamed chat are shown in the language of now, whatever the language they were stored in', () => {
  for (const [key, forms, shown] of [['My documents', MY_DOCUMENTS, shownWorkspaceName], ['New Chat', NEW_CHAT, shownChatTitle]]) {
    assert.deepEqual([key, ...CODES.map((c) => dict(c)[key])].filter((name) => !forms.has(name)), [], 'a translation changed: add the new form, keep the old one');
    for (const code of CODES) for (const name of forms) assert.equal(shown(name, tr(code)), dict(code)[key], `${name} in ${code}`);
    for (const name of forms) assert.equal(shown(name, en), key);
  }
  assert.equal(shownWorkspaceName('Meine Dokumente', tr('fa')), dict('fa')['My documents']);
  for (const own of ['Meine Dokumente 2026', 'meine dokumente', 'My Documents', 'Dokumente', 'Documents']) assert.equal(shownWorkspaceName(own, tr('fa')), own);
  assert.equal(shownChatTitle('Image', de), 'Foto');
  assert.ok(!isGivenTitle('Image') && isGivenTitle('Neuer Chat'));
});

test('the phones know the same stored forms, and have the same words for them', () => {
  const read = (f) => readFileSync(new URL(`../../mobile/${f}`, import.meta.url), 'utf8');
  const list = (text, name) => JSON.parse(`[${new RegExp(`${name}\\b[^=]*= *(?:setOf\\(|\\[)([^)\\]]*)`).exec(text)[1].replace(/\\u\{([0-9A-F]{4})\}/gi, '\\u$1').trim().replace(/,$/, '')}]`);
  const kt = read('android/app/src/main/java/com/starkllm/app/data/GivenNames.kt');
  const swift = read('ios/Packages/StarkCore/Sources/StarkCore/GivenNames.swift');
  for (const [text, docs, chat] of [[kt, 'MY_DOCUMENTS', 'NEW_CHAT'], [swift, 'myDocuments', 'newChat']]) {
    assert.deepEqual(new Set(list(text, docs)), MY_DOCUMENTS);
    assert.deepEqual(new Set(list(text, chat)), NEW_CHAT);
  }
  const ios = JSON.parse(read('ios/StarkLLM/Resources/Localizable.xcstrings')).strings.my_documents.localizations;
  for (const code of CODES) {
    assert.ok(read(`android/app/src/main/res/values-${code}/strings.xml`).includes(`<string name="my_documents">${dict(code)['My documents']}</string>`), code);
    assert.equal(ios[code === 'zh' ? 'zh-Hans' : code].stringUnit.value, dict(code)['My documents'], code);
  }
});

test('the number of a workspace is written like the other counts of the app, in all three apps', async () => {
  const fa = tr('fa');
  const word = fa('Workspace');
  assert.equal(shownWorkspaceName('Workspace 13', fa), `${word} \u06F1\u06F3`);
  assert.equal(shownWorkspaceName('Workspace 13', de), 'Arbeitsbereich 13');
  for (const code of CODES) assert.equal(shownWorkspaceName('Workspace 4', tr(code)), `${dict(code).Workspace} ${formatCount(4, localeFor(code, [], 'auto'))}`, code);
  // found with either digits
  for (const typed of [`${word} \u06F1\u06F3`, `${word} 13`]) {
    assert.deepEqual(storedNames(typed, fa), ['Workspace 13']);
    const all = await searchEverything(typed, fa, async (q) => ({ workspaces: q === 'Workspace 13' ? [{ id: 2, name: q }] : [] }));
    assert.deepEqual(all.workspaces, [{ id: 2, name: `${word} \u06F1\u06F3` }]);
  }
  const read = (f) => readFileSync(new URL(`../../mobile/${f}`, import.meta.url), 'utf8');
  assert.match(read('android/app/src/main/java/com/starkllm/app/ui/Names.kt'), /workspace_numbered, Words\.number\(it, /);
  assert.match(read('ios/StarkLLM/L.swift'), /format\("workspace_numbered", number\(\$0\)\)/);
});

test('an unnamed workspace gets a name that is free also as it is shown', () => {
  const shown = (name) => shownWorkspaceName(name, de);
  assert.equal(freeWorkspaceName([{ name: 'a' }], shown), 'Workspace 2');
  assert.equal(freeWorkspaceName([{ name: 'a' }, { name: 'Arbeitsbereich 3' }], shown), 'Workspace 4');
});

test('a search for the shown name finds the stored one', async () => {
  assert.deepEqual(storedNames('neuer', de), ['New Chat']);
  assert.deepEqual(storedNames('Arbeitsbereich 3', de), ['Workspace 3']);
  assert.deepEqual(storedNames('arbeits', de), ['Workspace']);
  assert.deepEqual(storedNames('Steuer', de), []);
  assert.deepEqual(storedNames('new', en), []);
  const chats = [{ id: 1, title: 'New Chat' }, { id: 2, title: 'Neuer Vertrag' }, { id: 3, title: 'New Chat rules' }];
  const spaces = [{ id: 7, name: 'Workspace 3' }, { id: 8, name: 'Workspace Berlin' }];
  const asked = [];
  const list = (all, key, q) => all.filter((x) => x[key].toLowerCase().includes(q.toLowerCase()));
  const found = await searchChats('neuer', de, async (q) => { asked.push(q); return list(chats, 'title', q); });
  assert.deepEqual(found.map((c) => c.id), [2, 1]);
  assert.deepEqual(asked, ['neuer', 'New Chat']);
  assert.equal(await searchChats('neuer', de, async () => null), null);
  const ask = async (q) => ({ chats: list(chats, 'title', q).map((c) => ({ ...c, workspace_name: 'Workspace 3' })), workspaces: list(spaces, 'name', q), documents: [{ id: 1, workspace_name: 'Workspace 3' }] });
  const all = await searchEverything('Arbeitsbereich', de, ask);
  assert.deepEqual(all.workspaces, [{ id: 7, name: 'Arbeitsbereich 3' }]);
  assert.equal(all.documents[0].workspace_name, 'Arbeitsbereich 3');
  const mine = await searchEverything('my doc', en, ask, withShownNames([{ id: 9, name: 'Meine Dokumente' }, { id: 8, name: 'Workspace Berlin' }], en));
  assert.deepEqual(mine.workspaces, [{ id: 9, name: 'My documents', type: 'workspace' }]);
  const neu = await searchEverything('neuer chat', de, ask);
  assert.deepEqual(neu.chats, [{ id: 1, title: 'Neuer Chat', workspace_name: 'Arbeitsbereich 3' }]);
});

test('an export is named and labelled in the language of the user', () => {
  const messages = [{ role: 'user', content: '\u0627\u062c\u0627\u0631\u0647  \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f' }, { role: 'assistant', content: 'ok', wsSources: ['a.pdf'] }];
  assert.equal(exportedTitle('New Chat', [], de), 'Neuer Chat');
  assert.equal(exportedTitle('Untitled Chat', messages, de), '\u0627\u062c\u0627\u0631\u0647 \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f');
  assert.equal(exportedTitle('Miete', messages, de), 'Miete');
  assert.match(fileBase(exportedTitle('', messages, de)), /\u0627\u062c\u0627\u0631\u0647/);
  const words = { user: de('You'), sources: de('Sources'), workspace: de('Workspace'), knowledge: de('Knowledge Base'), exported: de('Exported from StarkLLM'), print: de('Print or save as PDF') };
  for (const format of ['md', 'html', 'txt']) {
    const { content } = buildChatExport(messages, 'Miete', format, { words, lang: 'de', aiNote: 'x' });
    assert.ok(!/Exported from|Sources:|\bUser\b|Assistant|Workspace|Print/.test(content), format);
    assert.ok(content.includes('Aus StarkLLM exportiert'), format);
  }
  assert.equal(savedFileName(de('Deadlines'), 'ics'), 'StarkLLM Fristen.ics');
  assert.equal(savedFileName('a/b:c', 'csv', '2026-12-20'), 'StarkLLM abc 2026-12-20.csv');
});

test('no part of the page shows a stored chat title or workspace list without the helper', () => {
  const dir = new URL('../src/components/', import.meta.url);
  const files = readdirSync(dir).filter((f) => f.endsWith('.jsx')).map((f) => [f, readFileSync(new URL(f, dir), 'utf8')]);
  files.push(['App.jsx', readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8')]);
  for (const [name, text] of files) {
    assert.ok(!/\b(chat|c)\??\.title \|\| /.test(text), `${name}: a chat title without shownChatTitle`);
    assert.ok(!/t\('Untitled/.test(text), name);
    assert.ok(!/\{item\.workspace\}|item\.name \|\|.*Untitled/.test(text), `${name}: a name in the trash without the helper`);
    if (/fetch\('\/api\/v1\/(workspaces\/?|household)'/.test(text)) assert.ok(/withShownNames\(/.test(text), name);
    assert.ok(!/(download = |, )['`][\w-]+\.(ics|md|csv|json|zip)['`]/.test(text), `${name}: an English file name`);
  }
});
