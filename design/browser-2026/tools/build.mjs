// Builds the three self-contained pages from src/: node design/browser-2026/tools/build.mjs
import { readFileSync, writeFileSync } from 'node:fs';

const root = new URL('../', import.meta.url);
const read = (p) => readFileSync(new URL(p, root), 'utf8').replace(/\r\n/g, '\n');
const logo = `data:image/svg+xml;base64,${Buffer.from(read('../../frontend/public/favicon.svg')).toString('base64')}`;
for (const [draft, title] of [['a-familiar', 'A Familiar'], ['b-side', 'B Side'], ['c-lucy', 'C With Lucy']]) {
  const js = [`const FA = ${read('src/fa.json').trim()};`, read('src/common.js').replace('__LOGO__', () => logo), read(`src/${draft}.js`)].join('\n');
  // the policy lets the page load nothing at all, so a draft cannot make a request
  writeFileSync(new URL(`${draft}.html`, root), `<!doctype html>
<!-- built by tools/build.mjs from src/; change the files there -->
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:">
<title>${title}</title>
<style>
${read('src/base.css')}${read(`src/${draft}.css`)}</style></head><body><script>
${js}</script></body></html>
`);
}
