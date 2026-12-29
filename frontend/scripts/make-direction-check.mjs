// Makes tests/fixtures/mixed-direction-check.html: the sample answers of tests/fixtures/mixedDirectionSamples.mjs,
// rendered by the renderer of the chat (markdown-it with utils/answerBidi.js) and styled by the direction rules of
// src/index.css. A static page without script: open it in a browser (Edge or Chrome on Windows) and compare each
// answer with the line "Look for" above it. Arabic script is written as character references, so the file holds
// ASCII only (scripts/check-languages.py).
//
//   node scripts/make-direction-check.mjs          writes the page
//   tests/answerDirection.test.mjs                 fails when the page is older than the renderer or the samples
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import MarkdownIt from 'markdown-it';
import { answerDirections } from '../src/utils/answerBidi.js';
import { SAMPLES } from '../tests/fixtures/mixedDirectionSamples.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
export const PAGE = path.join(HERE, '..', 'tests', 'fixtures', 'mixed-direction-check.html');

const escapeHtml = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const ascii = (s) => s.replace(/[\u0080-\u{10ffff}]/gu,(c) => `&#x${c.codePointAt(0).toString(16)};`);

/** The renderer of the chat, without the parts that need the app (code highlighting, the image rule). */
export function renderer(ui) {
  const md = new MarkdownIt({ html: false, linkify: true, typographer: true });
  md.linkify.set({ fuzzyLink: false, fuzzyEmail: false });
  return answerDirections(md, ui);
}

function directionRules() {
  const css = fs.readFileSync(path.join(HERE, '..', 'src', 'index.css'), 'utf8').replace(/\r\n/g, '\n');  // the same page from a Windows checkout with CRLF line ends
  const m = /\/\* answer-direction:start[^\n]*\n([\s\S]*?)\/\* answer-direction:end \*\//.exec(css);
  if (!m) throw new Error('src/index.css: the rules between answer-direction:start and answer-direction:end are missing');
  return m[1].trim();
}

export function page() {
  const cases = SAMPLES.map((s, n) => `
<section>
<h2>${n + 1}. ${escapeHtml(s.title)}</h2>
<p class="look"><b>Look for:</b> ${escapeHtml(s.look)}</p>
<p class="look">Page direction: ${s.ui === 'rtl' ? 'right to left (Arabic or Persian interface)' : 'left to right'}</p>
<div class="page" dir="${s.ui}"><div class="bubble"><div dir="auto" class="bidi-text">
${renderer(s.ui).render(s.text).trim()}
</div></div></div>
</section>`).join('\n');
  return ascii(`<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>StarkLLM: mixed directions in answers (check by eye)</title>
<style>
body { font: 16px/1.6 'Segoe UI', Tahoma, system-ui, sans-serif; margin: 24px auto; max-width: 860px; padding: 0 16px; color: #1c2430; background: #f5f6f8; }
h1 { font-size: 1.4rem; }
section { margin: 28px 0; }
section > h2 { font-size: 1.05rem; margin: 0 0 4px; }
.look { margin: 2px 0; font-size: 0.9rem; color: #45505f; }
.page { margin-top: 10px; }
.bubble { background: #fff; border: 1px solid #d5d9e0; border-radius: 10px; padding: 6px 18px; }
table { border-collapse: collapse; margin: 12px 0; width: 100%; }
th, td { border: 1px solid #d5d9e0; padding: 6px 10px; text-align: start; }
pre { background: #eef0f4; padding: 10px 12px; border-radius: 6px; overflow: auto; }
code { background: #eef0f4; padding: 1px 4px; border-radius: 4px; }
pre code { background: none; padding: 0; }
blockquote { margin-inline: 0; padding-inline-start: 14px; border-inline-start: 3px solid #b8c0cc; color: #45505f; }
/* the rules of src/index.css */
${directionRules()}
</style>
</head>
<body>
<h1>Mixed directions in answers</h1>
<p>Each box is an answer as the chat shows it. Read the line "Look for" and compare. Made by <code>frontend/scripts/make-direction-check.mjs</code>; do not edit by hand.</p>
${cases}
</body>
</html>
`);
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  fs.mkdirSync(path.dirname(PAGE), { recursive: true });
  fs.writeFileSync(PAGE, page());
  console.log(`written: ${path.relative(process.cwd(), PAGE)}`);
}
