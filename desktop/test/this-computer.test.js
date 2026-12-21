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

test('on a Mac t() and tIn() change the text, never a value in it', () => {
  i18n.setPlatform('darwin');
  i18n.setLanguage('de');
  assert.strictEqual(i18n.t('{name} can run programs or change your PC.', { name: 'PC Tools' }), 'PC Tools kann Programme ausführen oder Ihren Mac verändern.');
  assert.match(i18n.tIn('en', '{name} can run programs or change your PC.', { name: 'PC Tools' }), /^PC Tools .* your Mac\.$/);
});

test('the window of the app follows the same rule', async () => {
  const page = await import(pathToFileURL(path.join(ROOT, 'frontend', 'src', 'i18n', 'thisComputer.js')).href);
  for (const [, en, text] of PAIRS) {
    assert.strictEqual(page.macWords(en), macWords(en));
    assert.strictEqual(page.macWords(text), macWords(text));
  }
});

test('the help pages say Mac, except where a line is about Windows', async () => {
  const { macHelp } = await import(pathToFileURL(path.join(ROOT, 'frontend', 'src', 'i18n', 'thisComputer.js')).href);
  const help = path.join(ROOT, 'frontend', 'help');
  let pages = 0;
  for (const lang of fs.readdirSync(help).filter((d) => !d.includes('.'))) {
    for (const file of fs.readdirSync(path.join(help, lang)).filter((f) => f.endsWith('.md'))) {
      const was = fs.readFileSync(path.join(help, lang, file), 'utf8').split('\n');
      const now = macHelp(was.join('\n')).split('\n');
      pages += 1;
      was.forEach((line, i) => {
        if (line.includes('Windows')) assert.strictEqual(now[i], line);
        else assert.doesNotMatch(now[i], /(?<![A-Za-z])PCs?(?![A-Za-z])|Mac'd/, `${lang}/${file}: ${line}`);
      });
    }
  }
  assert.ok(pages > 200);
});

test('the unlock page: its own texts have no endings, so the plain word is enough', () => {
  const html = fs.readFileSync(path.join(__dirname, '..', 'unlock.html'), 'utf8');
  assert.doesNotMatch(html, /PC'\w/);
  assert.match(html, /onMac \? text\.replace/);
});
