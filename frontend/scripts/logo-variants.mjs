// The outlined copies of the StarkLLM mark (public/logo-f.svg) that the interface shows.
//
// The mark has dark violet bands (1.2:1 on the violet glow of the dark themes) and light ones (faint on the light
// themes), so it needs a thin edge: light on dark themes, dark on light themes. That edge used to be four stacked CSS
// drop-shadows without blur. The browser makes those from the pixels of the already drawn picture, so the edge was a
// staircase (and speckled with the graphics card on), worst on the 40 px mark of the sidebar. Here the edge is part of
// the drawing instead: one smooth line along the middle of the band, a little wider than the band, behind it.
//
//   node scripts/logo-variants.mjs            writes the files in public/
//   node scripts/logo-variants.mjs --check    exit 1 when a file in public/ is not what this script makes
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const PUBLIC = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'public');

// On dark themes a saturated violet, not a near-white: a white line along every band edge and around the holes read as
// a halo on the MSI (dark themes, 40 px sidebar and 104 px start screen). #9a3cff is still 3.3:1 or more on the dark
// grounds, and looks like the rim of the band itself.
export const LIGHT_EDGE = '#9a3cff';   // on dark themes
export const DARK_EDGE = '#3d0c8c';    // on light themes (the dark violet of the band)

// edge = how far the line reaches beyond the band, in units of the drawing (312.64 units = the width of the picture):
// 3.2 units are 1.1 px on the 104 px mark; the small mark (sidebar, 40 px) gets 6 units, 0.77 px.
// gap (small mark only): at 40 px the soft shadow under each crossing is 0.4 px and cannot be seen, so one cannot tell
// which band lies on top. There the shadow becomes a sharp dark line on both sides of the upper band instead.
export const VARIANTS = {
  'logo-f-on-dark.svg': { color: LIGHT_EDGE, edge: 3.2 },
  'logo-f-on-light.svg': { color: DARK_EDGE, edge: 2.4 },
  'logo-f-small-on-dark.svg': { color: LIGHT_EDGE, edge: 6, gap: 5 },
  'logo-f-small-on-light.svg': { color: DARK_EDGE, edge: 4.4, gap: 5 },
};
export const GAP_COLOR = '#1c0646';

const r2 = (n) => String(Math.round(n * 100) / 100);

// The middle line of the band as one closed curve. The band is drawn as 144 short pieces, each with a light half
// (gradient vla<i>p) and a dark half (vla<i>q); the middle between the two gradient starts lies on the middle line.
export function centreLine(svg) {
  const start = (id) => {
    const m = svg.match(new RegExp(`<linearGradient id="${id}"[^>]* x1="([-0-9.]+)" y1="([-0-9.]+)"`));
    return m && [Number(m[1]), Number(m[2])];
  };
  const pts = [];
  for (let i = 0; ; i += 1) {
    const p = start(`vla${i}p`); const q = start(`vla${i}q`);
    if (!p || !q) break;
    pts.push([(p[0] + q[0]) / 2, (p[1] + q[1]) / 2]);
  }
  if (pts.length < 100) throw new Error('logo-f.svg: the band pieces (vla<i>p / vla<i>q) were not found');
  const n = pts.length; const at = (i) => pts[((i % n) + n) % n];
  let d = `M${r2(pts[0][0])} ${r2(pts[0][1])}`;
  for (let i = 0; i < n; i += 1) {   // a smooth curve through the points (Catmull-Rom as cubic Bezier pieces)
    const [a, b, c, e] = [at(i - 1), at(i), at(i + 1), at(i + 2)];
    d += `C${r2(b[0] + (c[0] - a[0]) / 6)} ${r2(b[1] + (c[1] - a[1]) / 6)} ${r2(c[0] - (e[0] - b[0]) / 6)} ${r2(c[1] - (e[1] - b[1]) / 6)} ${r2(c[0])} ${r2(c[1])}`;
  }
  return `${d}Z`;
}

// half the width of the band: the two halves are 17.7 wide and their middles lie 8.5 from the middle line
export function bandHalfWidth(svg) {
  const w = Number((svg.match(/stroke="url\(#vla0p\)" stroke-width="([\d.]+)"/) || [])[1]);
  if (!w) throw new Error('logo-f.svg: the width of the band was not found');
  return 8.5 + w / 2;
}

const SHADOW = ' stroke="#000" stroke-opacity=".5" stroke-width="34" fill="none" filter="url(#vlbl)" transform="translate(1.92 6.52)"/>';

export function withEdge(svg, { color, edge, gap }) {
  const half = bandHalfWidth(svg);
  const line = `<path id="edge" d="${centreLine(svg)}" stroke="${color}" stroke-width="${r2(2 * (half + edge))}" stroke-linejoin="round" fill="none"/>`;
  let out = svg.replace('</defs>', `</defs>${line}`);
  if (out === svg) throw new Error('logo-f.svg: </defs> not found');
  if (gap) {
    const parts = out.split(SHADOW);
    if (parts.length !== 4) throw new Error('logo-f.svg: the three shadows under the crossings were not found');
    out = parts.join(` stroke="${GAP_COLOR}" stroke-opacity=".9" stroke-width="${r2(34 + 2 * gap)}" fill="none"/>`);
    out = out.replace(/<filter id="vlbl".*?<\/filter>/, '');
  }
  return out;
}

export function build() {
  const svg = fs.readFileSync(path.join(PUBLIC, 'logo-f.svg'), 'utf8');
  return Object.fromEntries(Object.entries(VARIANTS).map(([name, v]) => [name, withEdge(svg, v)]));
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const check = process.argv.includes('--check');
  let stale = 0;
  for (const [name, text] of Object.entries(build())) {
    const file = path.join(PUBLIC, name);
    if (check) {
      if (!fs.existsSync(file) || fs.readFileSync(file, 'utf8') !== text) { stale += 1; console.error(`${name} is out of date: run node scripts/logo-variants.mjs`); }
    } else { fs.writeFileSync(file, text); console.log(`${name}  ${text.length} bytes`); }
  }
  process.exit(stale ? 1 : 0);
}
