// Writes ../a.html, ../b.html and ../c.html: each is one file without any request to the network.
//     node design/chat-dots-2026/src/build.mjs
import fs from 'node:fs';

const at = (p) => new URL(p, import.meta.url);
const read = (p) => fs.readFileSync(at(p), 'utf8').replace(/\r\n/g, '\n');
const data = (p, type) => `url("data:${type};base64,${fs.readFileSync(at(p)).toString('base64')}")`;
const front = '../../../frontend/';

// the colours of the two default themes (Doodle Night, Paper) come from the app itself
const block = (css, head) => {
  const i = css.indexOf(`\n${head} {`);
  if (i < 0) throw new Error(`not found: ${head}`);
  return css.slice(i, css.indexOf('\n}', i) + 2);
};
const index = read(`${front}src/index.css`);
const extra = read(`${front}src/themes-extra.css`);
const css = [
  block(index, ':root'), block(index, '[data-theme="doodle-night"]'), block(extra, '[data-theme="paper"]'),
  `:root{--logo:${data('logo-dark.png', 'image/png')};--lucy:${data(`${front}public/lucy-avatar.svg`, 'image/svg+xml')}}`,
  `[data-theme="paper"]{--logo:${data('logo-light.png', 'image/png')}}`,
  read('page.css'),
].join('\n').replace(/--brand-mark[\w-]*:[^;]+;/g, '');

for (const V of ['A', 'B', 'C']) {
  let html = read('page.html');
  for (const x of ['A', 'B', 'C']) html = html.replace(`%C${x}%`, x === V ? 'aria-current="page"' : '');
  html = html.replaceAll('%V%', V);
  for (const [k, v] of [['%CSS%', css], ['%TEXTS%', read('texts.json').trim()], ['%JS%', read('page.js')]]) html = html.replace(k, () => v);
  fs.writeFileSync(at(`../${V.toLowerCase()}.html`), html);
}
