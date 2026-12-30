// Mixed directions in answers (utils/answerBidi.js): every block of an answer has its own direction, lists and tables
// theirs, and the runs of the other direction inside a block are isolated. The cases are the sample answers of
// tests/fixtures/mixedDirectionSamples.mjs: Persian and Arabic answers with English terms, numbers with units, file
// names, paths, web addresses, inline code, lists and tables, and an English answer that quotes Persian. Arabic and
// Persian are written as \u escapes: only the translation files hold Arabic script (scripts/check-languages.py).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  answerDirection, blockDirection, decideDirection, isolateRtlInCode, isolatedRuns, lastStrong, latinRuns, quotedRuns,
  rtlFileRuns, rtlRuns,
} from '../src/utils/answerBidi.js';
import { sample } from './fixtures/mixedDirectionSamples.mjs';
import { PAGE, page, renderer } from '../scripts/make-direction-check.mjs';

const SRC = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (rel) => fs.readFileSync(path.join(SRC, rel), 'utf8');
const html = (id) => { const s = sample(id); return renderer(s.ui).render(s.text); };
// a left-to-right run; a short one (at most 40 characters) is not broken at its hyphens
const ltr = (s) => `<bdi dir="ltr"${s.length <= 40 ? ' class="keep-together"' : ''}>${s}</bdi>`;
const code = (s) => `<code dir="ltr" class="keep-together">${s}</code>`;
const runs = (find, s, ...more) => find(s, ...more).map(({ start, end }) => s.slice(start, end));

// Persian
const HOW = '\u0686\u0637\u0648\u0631'; // how
const WORKS = '\u06a9\u0627\u0631 \u0645\u06cc\u200c\u06a9\u0646\u062f'; // works
const QM = '\u061f';
const INSTALL = '\u0631\u0627 \u0646\u0635\u0628 \u06a9\u0646\u06cc\u062f'; // install (it)
const MEMORY = '\u062d\u0627\u0641\u0638\u0647'; // memory
const HELLO = '\u0633\u0644\u0627\u0645'; // hello
const IN = '\u062f\u0631';
const AND = '\u0648';
const YEAR = '\u0633\u0627\u0644'; // year
const FILE = '\u0641\u0627\u06cc\u0644';
const AMOUNT = '\u0645\u0628\u0644\u063a 250 \u06cc\u0648\u0631\u0648'; // the amount of 250 euros
// Arabic
const CONTRACT = '\u0639\u0642\u062f \u0627\u0644\u0625\u064a\u062c\u0627\u0631'; // the rental contract

test('the last letter of a text, like the first, ignores digits and punctuation', () => {
  assert.equal(lastStrong(`${HELLO} 12.`), 'rtl');
  assert.equal(lastStrong(`${HELLO} Docker (2)!`), 'ltr');
  assert.equal(lastStrong('12 ?!'), '');
});

test('a block keeps the direction of its context unless its words clearly read the other way', () => {
  // a Persian sentence with a Latin name in front, in a Persian answer
  assert.equal(decideDirection(`StarkLLM ${HOW} ${WORKS}${QM}`, 'rtl'), 'rtl');
  assert.equal(decideDirection(`Visual Studio Code ${INSTALL}.`, 'rtl'), 'rtl');
  assert.equal(decideDirection(`Windows Package Manager ${AND} Visual Studio Code ${INSTALL}.`, 'rtl'), 'rtl');
  // a Persian sentence full of English terms stays right to left
  assert.equal(decideDirection(`${IN} Docker Desktop ${AND} Visual Studio Code ${AND} Windows Terminal ${HOW} ${WORKS}${QM}`, 'rtl'), 'rtl');
  // an English sentence, also one that starts with a Persian word
  assert.equal(decideDirection('Run the installer as administrator.', 'rtl'), 'ltr');
  assert.equal(decideDirection(`${HOW} is the Persian word for how.`, 'rtl'), 'ltr');
  // the same in the English page
  assert.equal(decideDirection(`StarkLLM ${HOW} ${WORKS}${QM}`, 'ltr'), 'rtl');
  assert.equal(decideDirection(`The word ${HELLO} appears 3 times.`, 'ltr'), 'ltr');
  // one or two words do not turn a block; neither do a file name, an address, a version or a term with digits
  assert.equal(decideDirection('Docker Desktop', 'rtl'), 'rtl');
  assert.equal(decideDirection(`${HELLO}!`, 'ltr'), 'ltr');
  assert.equal(decideDirection(`report-2026.pdf https://example.org/a v2.7.2 ${INSTALL}`, 'ltr'), 'rtl');
  assert.equal(decideDirection(`Docker Desktop 4.36 ${INSTALL}.`, 'ltr'), 'rtl');
  assert.equal(decideDirection('12 %', 'rtl'), '');
  // a quotation does not decide: an English sentence that quotes a longer Persian one
  assert.equal(decideDirection(`It says "${AMOUNT} ${INSTALL} ${AND} ${HOW} ${WORKS}" here.`, 'rtl'), 'ltr');
});

test('a block of one or two foreign words keeps the side of the answer and its own order', () => {
  assert.deepEqual(blockDirection('Ollama', 'rtl'), { dir: 'rtl', inner: 'ltr' });
  assert.deepEqual(blockDirection('Thank you!', 'rtl'), { dir: 'rtl', inner: 'ltr' });
  assert.deepEqual(blockDirection('9.3 GB', 'rtl'), { dir: 'rtl', inner: 'ltr' });
  assert.deepEqual(blockDirection(`${HELLO}!`, 'ltr'), { dir: 'ltr', inner: 'rtl' });
  assert.deepEqual(blockDirection('87%', 'rtl'), { dir: 'rtl', inner: '' });
  assert.deepEqual(blockDirection(`${MEMORY}: 16 GB`, 'rtl'), { dir: 'rtl', inner: '' });
  assert.deepEqual(blockDirection('Fast, good for short questions', 'rtl'), { dir: 'ltr', inner: '' });
});

test('the answer: its blocks vote, short blocks do not, a tie is the page', () => {
  assert.equal(answerDirection(sample('fa-lists').text, 'ltr'), 'rtl');
  assert.equal(answerDirection(sample('fa-lists').text, 'rtl'), 'rtl');
  assert.equal(answerDirection(sample('en-quotes-fa').text, 'rtl'), 'ltr');
  assert.equal(answerDirection(sample('en-quotes-fa').text, 'ltr'), 'ltr');
  assert.equal(answerDirection('Yes.', 'rtl'), 'rtl');
  assert.equal(answerDirection(['Docker', 'Ollama', '16 GB'], 'rtl'), 'rtl');
  assert.equal(answerDirection('', 'rtl'), 'rtl');
  assert.equal(answerDirection('', 'ltr'), 'ltr');
});

test('Latin terms with digits or signs are found whole; plain words and plain numbers are left alone', () => {
  const find = (s) => runs(latinRuns, s);
  assert.deepEqual(find(`${IN} Windows 11 ${AND} 16 GB RAM ${AND} RTX 3060.`), ['Windows 11', '16 GB RAM', 'RTX 3060']);
  assert.deepEqual(find(`qwen3:14b ${AND} gemma3 (4b) ${AND} C++ Redistributable (x64) ${INSTALL}`), ['qwen3:14b', 'gemma3 (4b)', 'C++ Redistributable (x64)']);
  assert.deepEqual(find(`USB-C ${AND} Wi-Fi 6 ${AND} TCP/IP ${AND} Ctrl+C ${AND} .NET 8 ${AND} C#`), ['USB-C', 'Wi-Fi 6', 'TCP/IP', 'Ctrl+C', '.NET 8', 'C#']);
  assert.deepEqual(find(`42 tok/s ${AND} 100 km/h ${AND} 10:30 AM ${AND} -5 \u00b0C ${AND} 80 \u00b0C`), ['42 tok/s', '100 km/h', '10:30 AM', '-5 \u00b0C', '80 \u00b0C']);
  // a number in front of a word that is no unit belongs to the sentence
  assert.deepEqual(find(`${YEAR} 2026 Windows 11 ${INSTALL}`), ['Windows 11']);
  // sums, signed numbers and telephone numbers
  assert.deepEqual(find(`2 + 2 = 4 ${AND} -5 ${AND} +49 30 1234567`), ['2 + 2 = 4', '-5', '+49 30 1234567']);
  // plain words, plain numbers, dates and times in digits: the browser shows them right already
  assert.deepEqual(find(`Visual Studio Code ${AND} StarkLLM ${AND} 2026 ${AND} 1404/09/12 ${AND} 10:30 ${AND} 3-5`), []);
  // a number with its percent, per-mille, degree or currency sign: after an Arabic letter "87%" was drawn as "%87"
  assert.deepEqual(find(`${IN} 87% ${AND} 2.5 % ${AND} 3\u2030 ${AND} 20\u00b0 ${AND} $5 ${AND} 12,50 \u20ac ${AND} -3%`), ['87%', '2.5 %', '3\u2030', '20\u00b0', '$5', '12,50 \u20ac', '-3%']);
  // the ending of an Arabic file name stays with the name
  assert.deepEqual(find(`${CONTRACT}.docx`), []);
});

test('right-to-left words in a left-to-right block: with their numbers and their own "!" or "?"', () => {
  assert.deepEqual(runs(rtlRuns, `The word ${HELLO} appears 3 times, and ${AMOUNT} once.`), [HELLO, AMOUNT]);
  assert.deepEqual(runs(rtlRuns, `He shouted ${HELLO}! twice.`), [`${HELLO}!`]);
  assert.deepEqual(runs(rtlRuns, 'No such words here: 12, C++.'), []);
});

test('a quotation that reads the other way is one run, with its punctuation', () => {
  const quote = `${HELLO} ${HOW} ${WORKS}!`;
  assert.deepEqual(quotedRuns(`It says "${quote}" here.`, 'ltr').map((r) => r.dir), ['rtl']);
  assert.deepEqual(runs(quotedRuns, `It says \u201c${quote}\u201d here.`, 'ltr'), [quote]);
  assert.deepEqual(runs(quotedRuns, `${FILE} \u00abPlease pay by 12 December 2026.\u00bb ${INSTALL}`, 'rtl'), ['Please pay by 12 December 2026.']);
  // a quotation in the direction of its block is no run; a Persian one with a Latin name in front neither
  assert.deepEqual(quotedRuns('He said "pay now" twice.', 'ltr'), []);
  assert.deepEqual(quotedRuns(`\u00abStarkLLM ${HOW} ${WORKS}${QM}\u00bb`, 'rtl'), []);
  // inside the quotation nothing else is isolated a second time
  assert.equal(isolatedRuns(`It says "${AMOUNT}!" here.`, 'ltr').length, 1);
});

test('Persian paragraph: English terms, numbers with units and a version are isolated, the paragraph is right to left', () => {
  const out = html('fa-terms');
  assert.match(out, /^<p dir="rtl">/);
  for (const run of ['Windows 11', '16 GB RAM', 'RTX 3060', 'qwen3:14b', '9.3 GB', '2.7.2']) assert.ok(out.includes(ltr(run)), `${run}: ${out}`);
  assert.ok(out.includes(` ${ltr('2.7.2')}).</p>`), out); // the bracket and the full stop stay outside the run
  assert.ok(!out.includes(ltr('StarkLLM')), out); // a plain word needs no isolation
});

test('Persian paragraph: inline code, a Windows path, a file name and a web address', () => {
  const out = html('fa-files');
  assert.match(out, /^<p dir="rtl">/);
  assert.ok(out.includes(code('settings.json')), out);
  assert.ok(out.includes(code('npm run build')), out);
  assert.ok(out.includes(ltr('C:\\Users\\test\\AppData\\Roaming\\StarkLLM')), out);
  assert.ok(out.includes(ltr('05-tax-office-statement.pdf')), out);
  assert.ok(out.includes('<a href="https://example.org/docs/install?lang=fa" dir="ltr" class="keep-together">https://example.org/docs/install?lang=fa</a>.'), out);
});

test('Persian lists: the list and its items are right to left, an English item is left to right with its marker inside', () => {
  const out = html('fa-lists');
  assert.ok(out.includes('<ol dir="rtl">') && out.includes('<ul dir="rtl">'), out);
  assert.ok(out.includes(`<li dir="rtl">${ltr('Docker Desktop 4.36')} `), out);
  assert.ok(out.includes('<li dir="ltr" class="other-direction">Run the installer as administrator and restart the PC.</li>'), out);
  assert.ok(out.includes(ltr('C++ Redistributable (x64)')), out);
  assert.ok(out.includes(`: ${ltr('16 GB')}</li>`), out);
  assert.ok(out.includes(`<li dir="rtl">${ltr('Ollama')}</li>`), out); // one Latin word: the side of the list
  assert.ok(out.includes(`: ${ltr('42 tok/s')}</li>`), out);
  assert.equal((out.match(/<li dir="rtl">/g) || []).length, 6);
});

test('Persian table: the table and its cells are right to left, an English cell left to right', () => {
  const out = html('fa-table');
  assert.ok(out.includes('<table dir="rtl">'), out);
  assert.equal((out.match(/<th dir="rtl">/g) || []).length, 3);
  assert.ok(out.includes(`<td dir="rtl">${ltr('qwen3:14b')}</td>`), out);
  assert.ok(out.includes(`<td dir="rtl">${ltr('9.3 GB')}</td>`), out);
  assert.ok(out.includes(`<td dir="rtl">${ltr('gemma3 (4b)')}</td>`), out);
  assert.ok(out.includes('<td dir="ltr">Fast, good for short questions</td>'), out);
  assert.match(out, /<td dir="rtl">[^<]* <bdi dir="ltr" class="keep-together">87%<\/bdi> [^<]*<\/td>/); // not "%87"
  // every cell starts at the side of its table, also a cell that reads the other way
  const css = read('index.css');
  assert.match(css, /\.bidi-text table\[dir="rtl"\] :is\(td, th\) \{ text-align: right; \}/);
  assert.match(css, /\.bidi-text table\[dir="ltr"\] :is\(td, th\) \{ text-align: left; \}/);
});

test('Persian heading with a Latin name in front, an English block quote, a quoted English sentence, an amount', () => {
  const out = html('fa-heading-quote');
  assert.match(out, /^<h2 dir="rtl">StarkLLM /);
  assert.ok(out.includes('<blockquote dir="ltr">\n<p dir="ltr">All documents stay on your PC.</p>'), out);
  assert.ok(out.includes(`\u00ab${ltr('Please pay by 12 December 2026.')}\u00bb`), out);
  assert.ok(out.includes(ltr('84,20 EUR')), out);
});

test('Persian lines: a telephone number, temperatures and a sum keep their order', () => {
  const out = html('fa-numbers');
  for (const run of ['+49 30 1234567', '-5 \u00b0C', '80 \u00b0C', '2 + 2 = 4']) assert.ok(out.includes(ltr(run)), `${run}: ${out}`);
  assert.equal((out.match(/<p dir="rtl">/g) || []).length, 3);
});

test('a code block is not touched (CSS keeps it left to right); the paragraphs around it are right to left', () => {
  const out = html('fa-code');
  // the Persian text inside the code is isolated: it does not take ": ", 2 + 2" into its run
  assert.match(out, /<pre><code class="language-python"># total\nprint\(&quot;<bdi dir="rtl">[^<&:]+<\/bdi>:&quot;, 2 \+ 2\)\n<\/code><\/pre>/);
  assert.ok(!/<pre[^>]*>[\s\S]*<bdi dir="ltr"/.test(out), out);
  assert.equal((out.match(/<p dir="rtl">/g) || []).length, 2);
  assert.ok(out.includes(code('4')), out);
  const css = read('index.css');
  assert.match(css, /\.bidi-text :is\(pre, code, kbd, samp, \.code-block-wrapper\) \{ direction: ltr; unicode-bidi: isolate; \}/);
  assert.match(css, /\.bidi-text pre \{ text-align: left; \}/);
});

test('Arabic answer: paragraph, list and table', () => {
  const out = html('ar-answer');
  assert.match(out, /^<p dir="rtl">/);
  for (const run of ['Windows 11', '16 GB RAM', '~/Documents/StarkLLM', '2.7.2', 'support@example.org', 'invoice-2026-11.pdf', '1.2 MB', '84 KB', '2026-11-30']) {
    assert.ok(out.includes(ltr(run)), `${run}: ${out}`);
  }
  assert.ok(out.includes(`${code('ollama pull qwen3:14b')}.`), out);
  assert.ok(out.includes('<a href="https://example.org/ar/download" dir="ltr" class="keep-together">'), out);
  assert.ok(out.includes('<ul dir="rtl">') && out.includes('<table dir="rtl">'), out);
  // an Arabic file name is one right-to-left run: name, dot, ending (the ending is drawn at the left)
  assert.ok(out.includes(`<td dir="rtl"><bdi dir="rtl">${CONTRACT}.docx</bdi></td>`), out);
});

test('English answer that quotes Persian: left to right in the English and in the Persian page, the quotations isolated', () => {
  for (const id of ['en-quotes-fa', 'en-quotes-fa-in-fa-ui']) {
    const out = html(id);
    assert.match(out, /^<p dir="ltr">The letter opens with \u201c<bdi dir="rtl">[^<]+!<\/bdi>\u201d and then asks/, id);
    assert.match(out, /payment: \u00ab<bdi dir="rtl">[^<]+ 250 [^<]+ 12 [^<]+\.<\/bdi>\u00bb The word <bdi dir="rtl">[^<]+<\/bdi> appears 3 times\.<\/p>/, id);
    assert.match(out, /<blockquote dir="rtl">\n<p dir="rtl">/, id);
    assert.ok(out.includes('<ul dir="ltr">'), id);
    assert.match(out, /<li dir="ltr">The sender is <bdi dir="rtl">[^<]+<\/bdi> \(the landlord\)\.<\/li>/, id);
    assert.match(out, /<li dir="ltr"><bdi dir="rtl">[^<]+<\/bdi> means \u201cpayment\u201d\.<\/li>/, id);
  }
});

test('a Persian answer in the English page is right to left', () => {
  const out = html('fa-in-en-ui');
  assert.match(out, /^<p dir="rtl">/);
  assert.ok(out.includes('<ol dir="rtl">') && out.includes('<ul dir="rtl">'), out);
  assert.ok(out.includes('<li dir="ltr" class="other-direction">Run the installer'), out);
});

test('a short English answer in the Persian page keeps its own order', () => {
  assert.equal(renderer('rtl').render('Thank you!').trim(), '<p dir="rtl"><bdi dir="ltr" class="keep-together">Thank you!</bdi></p>');
  assert.equal(renderer('ltr').render('Thank you!').trim(), '<p dir="ltr">Thank you!</p>');
});

test('links: Latin text or an address is left to right in a right-to-left block, Persian text right to left in an English one', () => {
  assert.ok(renderer('rtl').render(`${FILE} [the guide](https://example.org/a) ${INSTALL}`).includes('<a href="https://example.org/a" dir="ltr">the guide</a>'));
  assert.ok(renderer('rtl').render(`${FILE} [${HELLO}](https://example.org/a) ${INSTALL}`).includes(`<a href="https://example.org/a">${HELLO}</a>`));
  assert.ok(renderer('ltr').render(`Open the page [${HELLO}](https://example.org/a) and read it.`).includes(`<a href="https://example.org/a" dir="rtl">${HELLO}</a>`));
});

test('nested lists and a list item with two paragraphs', () => {
  const out = renderer('rtl').render(`- ${FILE} ${INSTALL} ${AND} ${HELLO} ${HOW} ${WORKS}\n  - Run the installer as administrator.\n  - ${MEMORY}: 16 GB\n\n1. ${HELLO} ${HOW} ${WORKS}\n\n   Read the second paragraph in English.\n`);
  assert.match(out, /^<ul dir="rtl">\n<li dir="rtl">[^<]+\n<ul dir="ltr">\n<li dir="ltr">Run the installer as administrator\.<\/li>\n<li dir="rtl" class="other-direction">/);
  assert.match(out, /<ol dir="rtl">\n<li dir="rtl">\n<p dir="rtl">[^<]+<\/p>\n<p dir="ltr">Read the second paragraph in English\.<\/p>/);
});

test('an Arabic file name with a Latin ending is one right-to-left run in both kinds of block', () => {
  assert.deepEqual(runs(rtlFileRuns, `Open ${CONTRACT}.docx and ${HELLO} now.`), [`${CONTRACT}.docx`]);
  assert.deepEqual(runs(rtlFileRuns, `${HELLO}.txt, report.pdf`), [`${HELLO}.txt`]);
  assert.ok(renderer('ltr').render(`Please open the file ${CONTRACT}.docx now.`).includes(`<bdi dir="rtl">${CONTRACT}.docx</bdi> now.`));
  assert.ok(renderer('rtl').render(`${FILE} ${CONTRACT}-2.pdf ${INSTALL}`).includes(`${CONTRACT}-2.pdf</bdi>`));
});

test('code keeps its order: right-to-left text inside it is isolated, in a block and in a line', () => {
  const line = `print("${HELLO} ${HOW}:", 2 + 2)  # ${MEMORY} 3`;
  const block = renderer('rtl').render('```\n' + line + '\n```');
  assert.ok(block.includes(`print(&quot;<bdi dir="rtl">${HELLO} ${HOW}</bdi>:&quot;, 2 + 2)  # <bdi dir="rtl">${MEMORY}</bdi> 3`), block);
  assert.ok(renderer('ltr').render('    ' + line).includes(`<bdi dir="rtl">${MEMORY}</bdi> 3`)); // an indented code block
  const inline = renderer('rtl').render(`${FILE} \`echo "${HELLO}" 5\` ${INSTALL}`);
  assert.ok(inline.includes(`<code dir="ltr" class="keep-together">echo &quot;<bdi dir="rtl">${HELLO}</bdi>&quot; 5</code>`), inline);
  // highlighted code: tags and attributes are left alone, code without such text is not touched
  assert.equal(isolateRtlInCode(`<pre><code class="hljs"><span title="${HELLO}">"${HELLO}"</span>, 2</code></pre>`),
    `<pre><code class="hljs"><span title="${HELLO}">"<bdi dir="rtl">${HELLO}</bdi>"</span>, 2</code></pre>`);
  assert.equal(isolateRtlInCode('<pre><code>print(2 + 2)</code></pre>'), '<pre><code>print(2 + 2)</code></pre>');
});

test('a short left-to-right run is not broken at its hyphens; a long one may wrap', () => {
  const out = html('fa-files');
  assert.ok(out.includes('<bdi dir="ltr" class="keep-together">05-tax-office-statement.pdf</bdi>'), out);
  const long = `C:\\Users\\test\\${'very-long-folder-name\\'.repeat(4)}file.txt`;
  assert.ok(renderer('rtl').render(`${FILE} ${long} ${INSTALL}`).includes(`<bdi dir="ltr">${long}</bdi>`));
  assert.match(read('index.css'), /\.bidi-text \.keep-together \{ white-space: nowrap; \}/);
});

test('a long file name stays whole, with the square brackets the model writes around it (Persian and Arabic)', () => {
  const name = '09-bundessteuerzentrale-vollstreckung.txt'; // 41 characters: one more than a short run
  const whole = `<bdi dir="ltr" class="keep-whole">[${name}]</bdi>`;
  const md = renderer('rtl');
  for (const words of [`${FILE} [${name}] ${INSTALL}.`, `${CONTRACT} [${name}] ${CONTRACT}.`]) {
    assert.ok(md.render(words).includes(whole), md.render(words));
    assert.ok(md.render(`- ${words}\n- ${words}`).includes(whole), 'in a list');
    assert.ok(md.render(`| ${FILE} | ${YEAR} |\n|---|---|\n| ${words} | 2026 |`).includes(whole), 'in a table');
  }
  // without brackets, and a short one with them
  assert.ok(md.render(`${FILE} ${name} ${INSTALL}.`).includes(`<bdi dir="ltr" class="keep-whole">${name}</bdi>`));
  assert.ok(md.render(`${FILE} [a-b.pdf] ${INSTALL}.`).includes('<bdi dir="ltr" class="keep-together">[a-b.pdf]</bdi>'));
  // a real link, a code block and other words in brackets stay as they are
  const link = md.render(`${FILE} [${name}](https://example.org/a) ${INSTALL}`);
  assert.ok(link.includes(`>${name}</a>`) && !link.includes('keep-whole'), link);
  assert.ok(md.render(`${FILE}\n\n\`\`\`\n[${name}]\n\`\`\``).includes(`[${name}]\n</code>`));
  assert.ok(!md.render(`${FILE} [Docker] ${INSTALL}`).includes('>[Docker]<'));
  assert.match(read('index.css'), /\.bidi-text \.keep-whole \{ display: inline-block; max-width: 100%; overflow-wrap: anywhere;/);
});

// While an answer is streamed the renderer sees it grow word by word.
function streamed(text, ui) {
  const words = text.split(' ');
  const dirs = [];
  for (let n = 1; n <= words.length; n += 1) {
    const m = /^<(?:p|h\d|ol|ul|table|blockquote) dir="(rtl|ltr)"/.exec(renderer(ui).render(words.slice(0, n).join(' ')));
    dirs.push(m ? m[1] : '');
  }
  return dirs;
}
const changes = (dirs) => dirs.filter((d, i) => i > 0 && d !== dirs[i - 1]).length;

test('streaming: a Persian answer in the Persian page never changes direction, also with a Latin word in front', () => {
  for (const id of ['fa-terms', 'fa-files', 'fa-heading-quote', 'ar-answer']) {
    const dirs = streamed(sample(id).text.split('\n')[0], 'rtl');
    assert.ok(dirs.every((d) => d === 'rtl'), `${id}: ${dirs.join(' ')}`);
  }
  assert.ok(streamed(`StarkLLM ${HOW} ${WORKS}${QM}`, 'rtl').every((d) => d === 'rtl'));
  assert.ok(streamed(`Visual Studio Code ${INSTALL} ${AND} Docker Desktop 4.36 ${INSTALL}.`, 'rtl').every((d) => d === 'rtl'));
});

test('streaming: an answer in the other language than the page turns once, at its third word', () => {
  const english = streamed(sample('en-quotes-fa').text.split('\n')[0], 'rtl');
  assert.deepEqual(english.slice(0, 4), ['rtl', 'rtl', 'ltr', 'ltr']);
  assert.equal(changes(english), 1, english.join(' '));
  const persian = streamed(sample('fa-terms').text, 'ltr');
  assert.equal(changes(persian), 1, persian.join(' '));
  assert.ok(persian.slice(3).every((d) => d === 'rtl'), persian.join(' '));
  // and the first words are already in their own order while the block still has the page's side
  assert.equal(renderer('rtl').render('The letter').trim(), '<p dir="rtl"><bdi dir="ltr" class="keep-together">The letter</bdi></p>');
});

test('the chat, the summary and the studio use this renderer and the class its CSS rules belong to', () => {
  const chat = read('components/ChatArea.jsx');
  assert.match(chat, /import \{ answerDirections \} from '\.\.\/utils\/answerBidi';/);
  assert.match(chat, /\nanswerDirections\(md\);/);
  assert.equal((chat.match(/<RenderedText [^\n]*md=\{md\}/g) || []).length, 3);
  assert.match(read('components/RenderedText.jsx'), /className="bidi-text" dangerouslySetInnerHTML=\{\{ __html: md\.render\(/);
  for (const file of ['components/SummaryModal.jsx', 'components/StudioModal.jsx']) {
    const source = read(file);
    assert.match(source, /const md = answerDirections\(/, file);
    const shown = (source.match(/dangerouslySetInnerHTML=\{\{ __html: md\.render\(/g) || []).length;
    assert.equal((source.match(/ bidi-text`\}/g) || []).length, shown, file);
  }
  const css = read('index.css');
  assert.match(css, /\.bidi-text :is\(p, li, h1, h2, h3, h4, h5, h6, blockquote, td, th, ul, ol, table\)\[dir\] \{ unicode-bidi: isolate; \}/);
  assert.match(css, /\.bidi-text li\.other-direction \{ list-style-position: inside; \}/);
  assert.match(css, /\.bidi-text :is\(a, bdi\)\[dir="rtl"\] \{ direction: rtl; unicode-bidi: isolate; \}/);
});

test('the page to check by eye is up to date and holds no Arabic script (character references instead)', () => {
  const saved = fs.readFileSync(PAGE, 'utf8').replace(/\r\n/g, '\n');
  assert.equal(saved, page(), 'run: node scripts/make-direction-check.mjs');
  assert.ok(!/[\u0080-\uffff]/.test(saved));
  assert.ok(saved.includes('&#x633;&#x644;&#x627;&#x645;')); // the Persian word for hello, as references
});

// a long answer is rendered again with every piece that arrives: the rules here must not slow that down
test('long mixed text is rendered in a moment', () => {
  const fa = sample('fa-terms').text;
  const cases = {
    'Persian paragraphs': `${fa}\n\n`.repeat(1000),
    'one Persian paragraph': `${fa} `.repeat(1000),
    'open quotations': `"${fa.slice(0, 30)} `.repeat(5000),
    'Latin terms': 'ab-1 '.repeat(40000),
    numbers: '1 2, 3 '.repeat(30000),
    signs: 'a+'.repeat(60000),
    brackets: '(a '.repeat(30000),
  };
  for (const [name, text] of Object.entries(cases)) {
    for (const ui of ['rtl', 'ltr']) {
      const t0 = Date.now();
      renderer(ui).render(text);
      assert.ok(Date.now() - t0 < 1500, `${name} (${ui}): ${Date.now() - t0} ms`);
    }
  }
});

// the iOS app ports this rule (StarkCore/AnswerDirection.swift) and checks itself against fixtures/answerDirection.json:
// the file must be what the rule gives today (made again as fixtures/answerDirectionCases.mjs says)
test('the shared cases of the iOS port are those of this rule', async () => {
  const { json } = await import('./fixtures/answerDirectionCases.mjs');
  const file = fs.readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), 'fixtures', 'answerDirection.json'), 'utf8').replace(/\r\n/g, '\n');
  assert.equal(file, json(), 'fixtures/answerDirection.json is out of date: make it again (fixtures/answerDirectionCases.mjs)');
});
