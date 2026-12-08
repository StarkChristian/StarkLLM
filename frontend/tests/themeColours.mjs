// The colours each theme really has: the custom properties of index.css, a11y.css and themes-extra.css in the order
// main.jsx loads them, for <html data-theme="<id>" data-scheme="<light|dark>">, with var() and color-mix() resolved.
// Used by tests/themeRules.test.mjs (not a test itself).
import { readFileSync } from 'node:fs';
import { schemeOf } from '../src/utils/themeIds.js';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
const FILES = ['../src/index.css', '../src/a11y.css', '../src/themes-extra.css'];

// top-level rules only: comments and @media blocks (forced colours, print, small windows) are left out
function rules(css) {
  let s = css.replace(/\/\*[\s\S]*?\*\//g, '');
  let out = '';
  for (let i = 0; i < s.length; i += 1) {
    if (s.startsWith('@media', i) || s.startsWith('@supports', i) || s.startsWith('@keyframes', i)) {
      let depth = 0; let j = s.indexOf('{', i);
      for (; j < s.length; j += 1) { if (s[j] === '{') depth += 1; else if (s[j] === '}') { depth -= 1; if (depth === 0) break; } }
      i = j; continue;
    }
    out += s[i];
  }
  return [...out.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => ({ selectors: splitSelectors(m[1].trim()), body: m[2] }));
}
function splitSelectors(sel) {
  const parts = []; let depth = 0; let cur = '';
  for (const ch of sel) {
    if (ch === '(') depth += 1; else if (ch === ')') depth -= 1;
    if (ch === ',' && depth === 0) { parts.push(cur.trim()); cur = ''; } else cur += ch;
  }
  parts.push(cur.trim());
  return parts.flatMap((p) => { const m = p.match(/^:is\((.*)\)$/); return m ? splitSelectors(m[1]) : [p]; });
}
const applies = (sel, id, scheme) => sel === ':root' || sel === 'html' || sel === `[data-theme="${id}"]`
  || sel === `:root[data-theme="${id}"]` || sel === `[data-scheme="${scheme}"]`;

const ALL = FILES.flatMap((f) => rules(read(f)));

/** the declared custom properties of a theme (unresolved) */
export function declared(id) {
  const scheme = schemeOf(id); const vars = {};
  for (const r of ALL) {
    if (!r.selectors.some((s) => applies(s, id, scheme))) continue;
    for (const m of r.body.matchAll(/--([\w-]+)\s*:\s*([^;]+);/g)) vars[m[1]] = m[2].trim();
  }
  return vars;
}

// ---------- colours ----------
export const hexRgb = (h) => { if (h.length === 4) h = `#${[...h.slice(1)].map((x) => x + x).join('')}`; return [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)); };
export function parse(c) {
  c = c.trim();
  let m = c.match(/^#([0-9a-f]{3}|[0-9a-f]{6})([0-9a-f]{2})?$/i);
  if (m) return [...hexRgb(`#${m[1]}`), m[2] ? parseInt(m[2], 16) / 255 : 1];
  m = c.match(/^rgba?\(([^)]+)\)$/);
  if (m) { const p = m[1].split(/[\s,/]+/).filter(Boolean).map(Number); return [p[0], p[1], p[2], p[3] ?? 1]; }
  if (c === 'transparent') return [0, 0, 0, 0];
  m = c.match(/^color-mix\(in srgb,\s*(.+)\)$/);
  if (m) {
    const [a, b] = splitSelectors(m[1]).map((x) => { const q = x.match(/^(.*?)\s+([\d.]+)%$/); return q ? [q[1], Number(q[2]) / 100] : [x, null]; });
    let [pa, pb] = [a[1], b[1]];
    if (pa === null && pb === null) { pa = 0.5; pb = 0.5; } else if (pa === null) pa = 1 - pb; else if (pb === null) pb = 1 - pa;
    const [x, y] = [parse(a[0]), parse(b[0])];
    const alpha = x[3] * pa + y[3] * pb;
    const ch = [0, 1, 2].map((i) => (alpha ? (x[i] * x[3] * pa + y[i] * y[3] * pb) / alpha : 0));
    return [...ch, alpha];
  }
  throw new Error(`not a colour: ${c}`);
}
/** a custom property with var() resolved (text) */
export function value(vars, name, seen = new Set()) {
  if (seen.has(name)) throw new Error(`loop at --${name}`);
  const v = vars[name];
  if (v === undefined) return undefined;
  return v.replace(/var\(--([\w-]+)(?:,\s*([^()]*(?:\([^()]*\))?[^()]*))?\)/g, (_, n, fb) => {
    const r = value(vars, n, new Set([...seen, name]));
    if (r !== undefined) return r;
    if (fb !== undefined) return fb.trim();
    throw new Error(`--${name}: --${n} is not set`);
  });
}
export const colour = (vars, name) => parse(value(vars, name));
export const over = (top, ground) => [0, 1, 2].map((i) => top[i] * top[3] + ground[i] * (1 - top[3]));
const lin = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const unlin = (c) => (c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055);
export const lum = ([r, g, b]) => 0.2126 * lin(r / 255) + 0.7152 * lin(g / 255) + 0.0722 * lin(b / 255);
export const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
function oklab([r, g, b]) {
  const [R, G, B] = [r, g, b].map((v) => lin(v / 255));
  const l = Math.cbrt(0.4122214708 * R + 0.5363325363 * G + 0.0514459929 * B);
  const m = Math.cbrt(0.2119034982 * R + 0.6806995451 * G + 0.1073969566 * B);
  const s = Math.cbrt(0.0883024619 * R + 0.2817188376 * G + 0.6299787005 * B);
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
}
export const lch = (c) => { const [L, a, b] = oklab(c); return { L, C: Math.hypot(a, b), h: ((Math.atan2(b, a) * 180) / Math.PI + 360) % 360 }; };
export const hueDiff = (x, y) => { const d = Math.abs(x - y) % 360; return d > 180 ? 360 - d : d; };
export const deltaE = (x, y) => { const [a, b] = [oklab(x), oklab(y)]; return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]); };
// colour blindness (Machado et al. 2009, severity 1.0, on linear RGB)
const CVD = {
  protan: [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
  deutan: [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.01182, 0.04294, 0.968881]],
};
export const simulate = (c, kind) => { const v = c.slice(0, 3).map((x) => lin(x / 255)); return CVD[kind].map((row) => 255 * unlin(Math.max(0, Math.min(1, row[0] * v[0] + row[1] * v[1] + row[2] * v[2])))); };

// ---------- the mark ----------
const EDGES = { '/logo-f-on-light.svg': '#3d0c8c', '/logo-f-small-on-light.svg': '#3d0c8c', '/logo-f-on-dark.svg': '#9a3cff', '/logo-f-small-on-dark.svg': '#9a3cff' };
export function mark(vars, name = 'brand-mark') {
  const file = value(vars, name).match(/url\("?([^")]+)"?\)/)[1];
  const cols = [...new Set([...read(`../public${file}`).matchAll(/#[0-9a-f]{6}\b/gi)].map((m) => m[0].toLowerCase()))].map(hexRgb);
  const sorted = [...cols].sort((a, b) => lum(a) - lum(b));
  // the colour one sees: the light half of the band; an edged mark is told apart from its ground by its edge
  return { file, cols, face: sorted[Math.floor(sorted.length * 0.6)], edge: EDGES[file] ? hexRgb(EDGES[file]) : null };
}
export const markContrast = (m, ground) => (m.edge ? contrast(m.edge, ground) : Math.min(...m.cols.map((c) => contrast(c, ground))));

/** everything the rules look at, for one theme */
export function themeColours(id) {
  const v = declared(id);
  const page = colour(v, 'bg-primary');
  const card = over(colour(v, 'bg-card'), page);
  const glow = colour(v, 'hero-glow');
  const danger = colour(v, 'danger');
  return {
    vars: v, page, card,
    sidebar: over(colour(v, 'sidebar-bg'), page),
    tertiary: over(colour(v, 'bg-tertiary'), page),
    hero: over(glow, page), glow,
    badge: over([...danger.slice(0, 3), 0.14], card),
    text: ['text-primary', 'text-secondary', 'text-muted'].map((k) => [k, colour(v, k)]),
    accentText: colour(v, 'accent-bright'), accent: colour(v, 'accent'),
    onAccent: colour(v, 'on-accent'),
    buttonStops: [...value(v, 'grad-accent').matchAll(/#(?:[0-9a-f]{6}|[0-9a-f]{3})\b|rgba?\([^)]+\)/gi)].map((m) => parse(m[0])),
    dangerText: colour(v, 'danger-text'), danger, warning: colour(v, 'warning'), success: colour(v, 'success'),
    focus: colour(v, 'focus-ring'),
    mark: mark(v), markSmall: mark(v, 'brand-mark-small'),
  };
}
