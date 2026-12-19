// Builds the two self-contained drafts from src/: node design/settings-2026/tools/build.mjs
// The colours come from frontend/src/index.css, the Persian texts from the app (src/i18n/fa.json) and src/fa-new.json.
import { readFileSync, writeFileSync } from 'node:fs';

const root = new URL('../', import.meta.url);
const read = (p) => readFileSync(new URL(p, root), 'utf8').replace(/\r\n/g, '\n');
const css = read('../../frontend/src/index.css');
// the block that starts with this selector; only plain values, no pictures (the marks are put in below)
const tokens = (start) => {
  const i = css.indexOf(`\n${start} {`);
  return css.slice(css.indexOf('{', i) + 1, css.indexOf('\n}', i)).replace(/\/\*[\s\S]*?\*\//g, '').split(';').map((l) => l.trim()).filter((l) => l.startsWith('--') && !l.includes('url(')).join(';\n');
};
const theme = `:root {\n${tokens(':root')}; }\n[data-theme=light] {\n${tokens('[data-theme="light"]')}; }\n`;
const svg = (name) => `data:image/svg+xml;base64,${Buffer.from(read(`../../frontend/public/${name}.svg`)).toString('base64')}`;
const ascii = (o) => JSON.stringify(o).replace(/[^\x20-\x7e]/g, (c) => `\\u${c.charCodeAt(0).toString(16).padStart(4, '0')}`);
const app = JSON.parse(read('../../frontend/src/i18n/fa.json'));
const own = JSON.parse(read('src/fa-new.json'));
const clash = Object.keys(own).filter((k) => app[k]);
if (clash.length) console.log('already in the app, take out of fa-new.json:', clash);

for (const [draft, title] of [['a-calm', 'Settings, draft A: Calm'], ['b-window', 'Settings, draft B: Window']]) {
  const code = `${read('src/common.js')}${read(`src/${draft}.js`)}`;
  const used = Object.fromEntries(Object.entries(app).filter(([k]) => code.includes(`'${k}'`)));
  const js = [`const FA = ${ascii({ ...used, ...own })};`, `const ICONS = ${JSON.stringify(JSON.parse(read('src/icons.json')))};`, `const LOGO = { light: '${svg('logo-f-small-on-light')}', dark: '${svg('logo-gold')}' };`, code].join('\n');
  // the policy lets the page load nothing at all, so a draft cannot make a request
  writeFileSync(new URL(`${draft}.html`, root), `<!doctype html>
<!-- built by tools/build.mjs from src/; change the files there -->
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:">
<title>${title}</title>
<style>
${theme}${read('src/base.css')}${read(`src/${draft}.css`)}</style></head><body><script>
${js}</script></body></html>
`);
}
