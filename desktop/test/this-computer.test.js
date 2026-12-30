// "PC" in the app's texts is "Mac" on a Mac: every text of the app and of the desktop app, in every language.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');
const { macWords } = require('../this-computer');
const i18n = require('../i18n');

const ROOT = path.join(__dirname, '..', '..');
const LANGUAGE_FILES = [path.join(ROOT, 'desktop', 'locales'), path.join(ROOT, 'frontend', 'src', 'i18n')]
  .flatMap((dir) => fs.readdirSync(dir).filter((f) => f.endsWith('.json')).map((f) => path.join(dir, f)));
const PAIRS = LANGUAGE_FILES.flatMap((file) => Object.entries(JSON.parse(fs.readFileSync(file, 'utf8'))).map(([en, text]) => [file, en, text]));

test.afterEach(() => { i18n.setPlatform('win32'); i18n.setLanguage('en'); });

test('the word and its Turkish endings', () => {
  assert.strictEqual(macWords('Die Antwort entsteht auf diesem PC, nicht auf anderen PCs.'), 'Die Antwort entsteht auf diesem Mac, nicht auf anderen Macs.');
  assert.strictEqual(macWords('この PC に、このPCから'), 'この Mac に、このMacから');
  assert.strictEqual(macWords("PC'de, PC'deki, PC'den, PC'ye, PC'nizde, PC'nizdeki"), "Mac'te, Mac'teki, Mac'ten, Mac'e, Mac'inizde, Mac'inizdeki");
  assert.strictEqual(macWords('PCR, EPC, this_pc'), 'PCR, EPC, this_pc');
});

test('no text of the app says PC on a Mac, and the rest of the text stays', () => {
  assert.ok(PAIRS.length > 20000);
  for (const [file, en, text] of PAIRS) {
    for (const was of [en, text]) {
      const now = macWords(was);
      assert.doesNotMatch(now, /(?<![A-Za-z])PCs?(?![A-Za-z])/, `${file}: ${was}`);
      // an ending the rule does not know would stay after the word ("Mac'de")
      if (file.endsWith('tr.json') && was === text && was.includes('PC')) assert.doesNotMatch(now, /Mac'(?!te|teki|ten|e|inizde|inizdeki)/, was);
      if (!was.includes('PC')) assert.strictEqual(now, was);
    }
  }
});

test('Windows and Linux show every text as it stands in the language file', () => {
  for (const platform of ['win32', 'linux']) {
    i18n.setPlatform(platform);
    for (const [file, en, text] of PAIRS.filter(([f]) => f.includes(`${path.sep}desktop${path.sep}locales`))) {
      assert.strictEqual(i18n.tIn(path.basename(file, '.json'), en), text || en);
    }
  }
});

test('on a Mac t() and tIn() keep "computer" and never change a value in it', () => {
  i18n.setPlatform('darwin');
  i18n.setLanguage('de');
  assert.strictEqual(i18n.t('{name} can run programs or change your computer.', { name: 'PC Tools' }), 'PC Tools kann Programme ausführen oder Ihren Computer verändern.');
  assert.match(i18n.tIn('en', '{name} can run programs or change your computer.', { name: 'PC Tools' }), /^PC Tools .* your computer\.$/);
});

test('the window of the app follows the same rule', async () => {
  const page = await import(pathToFileURL(path.join(ROOT, 'frontend', 'src', 'i18n', 'thisComputer.js')).href);
  for (const [, en, text] of PAIRS) {
    assert.strictEqual(page.macWords(en), macWords(en));
    assert.strictEqual(page.macWords(text), macWords(text));
  }
});

test('the help pages on a Mac: the word, and lines of their own where they were about Windows', async () => {
  const { macHelp } = await import(pathToFileURL(path.join(ROOT, 'frontend', 'src', 'i18n', 'thisComputer.js')).href);
  const help = path.join(ROOT, 'frontend', 'help');
  const own = JSON.parse(fs.readFileSync(path.join(help, 'mac.json'), 'utf8'));
  // these lines name both systems and are right on a Mac as they are
  const BOTH = ['chat:76', 'web-tasks:7', 'talk:74'];
  const shape = (lang) => JSON.stringify(Object.entries(own[lang]).map(([a, edits]) => [a, edits.map((e) => e[0])]));
  assert.deepStrictEqual(Object.keys(own).sort(), [...i18n.LANGUAGES].sort());
  for (const lang of i18n.LANGUAGES) {
    assert.strictEqual(shape(lang), shape('en'), lang);
    for (const file of fs.readdirSync(path.join(help, lang)).filter((f) => f.endsWith('.md'))) {
      const article = file.replace('.md', '');
      const was = fs.readFileSync(path.join(help, lang, file), 'utf8');
      const edits = own[lang][article] || [];
      for (const [line, piece] of edits) {
        // the help page was changed: bring help/mac.json up to date
        if (piece) assert.ok(was.split('\n')[line - 1].includes(piece), `${lang}/${file}:${line}: ${piece}`);
      }
      macHelp(was, edits).split('\n').forEach((line, i) => {
        if (BOTH.includes(`${article}:${i + 1}`)) return;
        assert.doesNotMatch(line, /Windows|\u0648\u06cc\u0646\u062f\u0648\u0632|(?<![A-Za-z])PCs?(?![A-Za-z])|Mac'd|Ctrl\+|Strg\+/, `${lang}/${file}:${i + 1}: ${line}`);
      });
    }
  }
});

test('texts about Windows itself have a Mac text in every language', () => {
  const read = (...p) => JSON.parse(fs.readFileSync(path.join(ROOT, ...p), 'utf8'));
  for (const [own, usual] of [[read('desktop', 'locales-mac.json'), read('desktop', 'locales', 'de.json')],
    [read('frontend', 'src', 'i18n', 'mac', 'texts.json'), read('frontend', 'src', 'i18n', 'de.json')]]) {
    for (const [key, texts] of Object.entries(own)) {
      assert.ok(key in usual, `no text of the app any more: ${key}`);
      assert.deepStrictEqual(Object.keys(texts).sort(), [...i18n.LANGUAGES].sort(), key);
      for (const text of Object.values(texts)) assert.doesNotMatch(text, /Windows|BitLocker|(?<![A-Za-z])PC(?![A-Za-z])/, key);
    }
  }
  const key = Object.keys(read('desktop', 'locales-mac.json'))[0];
  assert.match(i18n.tIn('de', key), /Tray-Men/);
  i18n.setPlatform('darwin');
  assert.match(i18n.tIn('de', key), /Men\u00fcleiste/);
  assert.match(i18n.t(key), /menu bar/);
});

test('the unlock page: its own texts have no endings, so the plain word is enough', () => {
  const html = fs.readFileSync(path.join(__dirname, '..', 'unlock.html'), 'utf8');
  assert.doesNotMatch(html, /PC'\w/);
  assert.match(html, /onMac \? text\.replace/);
});
