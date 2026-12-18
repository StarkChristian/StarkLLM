// 2.7.0 rc4 test (§53): after an Arabic question the terminal ("I found the bug in total.ps1, but you did not allow me
// to change the file…") and a web task ("According to the Arabic Wikipedia article on Aachen Cathedral…") answered in
// English. The runner only knew six interface languages and never looked at the task itself.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const { taskLanguage, nativeReminder } = require('../task-language');
const { buildMessages } = require('../webtask-core');

test('the language of the task, by its script or its words', () => {
  const cases = [
    ['\u0623\u0635\u0644\u062d \u0627\u0644\u062e\u0637\u0623 \u0641\u064a total.ps1 \u0641\u064a \u0645\u062c\u0644\u062f \u0627\u0644\u0645\u0634\u0631\u0648\u0639', 'Arabic'],
    ['\u0645\u062a\u0649 \u0628\u062f\u0623 \u0628\u0646\u0627\u0621 \u0643\u0627\u062a\u062f\u0631\u0627\u0626\u064a\u0629 \u0622\u062e\u0646\u061f \u0627\u0628\u062d\u062b \u0641\u064a \u0648\u064a\u0643\u064a\u0628\u064a\u062f\u064a\u0627 \u0627\u0644\u0639\u0631\u0628\u064a\u0629.', 'Arabic'],
    ['\u062e\u0637\u0627\u06cc \u0641\u0627\u06cc\u0644 total.ps1 \u0631\u0627 \u067e\u06cc\u062f\u0627 \u06a9\u0646 \u0648 \u062f\u0631\u0633\u062a\u0634 \u06a9\u0646.', 'Persian'],
    ['在维基百科上查一下亚琛大教堂是哪一年开始建造的。', 'Chinese'],
    ['アーヘン大聖堂の建設はいつ始まりましたか？', 'Japanese'],
    ['保険の更新で、保険料は今年と比べていくら高くなりますか？', 'Japanese'],
    ['Finde den Fehler in total.ps1 und behebe ihn.', 'German'],
    ['Find the bug in total.ps1 and fix it.', 'English'],
    ['Bu klasördeki hatayı bulun ve düzeltin.', 'Turkish'],
  ];
  for (const [task, lang] of cases) assert.strictEqual(taskLanguage(task), lang, task);
  assert.strictEqual(taskLanguage('total.ps1'), null, 'too short to tell: the interface language is used');
});

test('any kana makes a task Japanese, also when it is mostly kanji or Latin', () => {
  assert.strictEqual(taskLanguage('保険料更新通知確認的'), 'Chinese');
  assert.strictEqual(taskLanguage('保険料更新通知確認の件'), 'Japanese');
  assert.strictEqual(taskLanguage('Harbourline Insurance renewal 2027 の保険料'), 'Japanese');
  assert.strictEqual(taskLanguage('迈克尔・杰克逊的出生地是哪里？'), 'Chinese', 'the middle dot alone is not kana');
});

test('the final answer and the questions of the task are asked for in its language, also in the language itself', () => {
  const terminal = { folderName: 'invoice-project', shell: 'PowerShell', memory: () => '' };
  for (const [lang, native] of [['Arabic', '\u0623\u062c\u0628 \u0628\u0627\u0644\u0644\u063a\u0629 \u0627\u0644\u0639\u0631\u0628\u064a\u0629'], ['Persian', '\u0628\u0647 \u0641\u0627\u0631\u0633\u06cc'], ['Chinese', '请用中文回答'], ['Japanese', '日本語']]) {
    for (const opts of [{}, { terminal }]) {
      const [system, user] = buildMessages({ task: 'x', language: lang, history: [], snap: null, overview: 'a', ...opts });
      assert.match(system.content, new RegExp(`answer of finish in ${lang}`));
      assert.ok(user.content.includes(native), `${lang}: the native reminder at the end of each step`);
      assert.ok(user.content.trim().endsWith(')'));
    }
    assert.ok(nativeReminder(lang));
  }
  assert.strictEqual(nativeReminder('Klingon'), '');
});

test('the runner uses the task\'s language before the interface language, and knows the new interface languages', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'webtask.js'), 'utf8');
  // a short follow-up ("ja") takes the language of the task before it, then the interface's (MSI B1)
  assert.match(src, /const language = taskLanguage\(task\) \|\| \(opts\.previous && taskLanguage\(String\(opts\.previous\.task \|\| ''\)\)\) \|\| LANGUAGE_NAMES\[/);
  assert.match(src, /language: taskLanguage\(s\.task\) \|\| LANGUAGE_NAMES\[s\.language\]/);
  for (const code of ['ar', 'fa', 'zh', 'ja']) assert.match(src, new RegExp(`${code}: '`));
});
