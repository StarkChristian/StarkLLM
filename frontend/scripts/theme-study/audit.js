'use strict';
// audit.js: reads the real computed colours of every theme (current + study) from the study build and measures them.
// Writes ~/theme-study/audit.json
const fs = require('fs');
const { chromium } = require('/home/modir/nightbuild/tour/tools/node_modules/playwright');
const HOME = process.env.HOME;
const DIST = HOME + '/wt-theme-study/frontend/dist';
const CURRENT = ['dark', 'light', 'black', 'amber', 'nord', 'emerald', 'pink', 'glass', 'doodle', 'doodle-night', 'flowers', 'matrix', 'stars'];
const VARS = ['bg-primary', 'bg-secondary', 'bg-tertiary', 'bg-card', 'sidebar-bg', 'text-primary', 'text-secondary', 'text-muted', 'text-accent',
  'accent', 'accent-bright', 'accent-glow', 'hero-glow', 'on-accent', 'success', 'warning', 'danger', 'danger-text', 'info', 'focus-ring', 'brand-mark', 'grad-accent', 'grad-glow'];

// ---------- colour maths ----------
const lin = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const unlin = (c) => (c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055);
const lum = ([r, g, b]) => 0.2126 * lin(r / 255) + 0.7152 * lin(g / 255) + 0.0722 * lin(b / 255);
const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
const over = (top, ground) => { const a = top[3] ?? 1; return [0, 1, 2].map((i) => top[i] * a + ground[i] * (1 - a)); };
const hexRgb = (h) => { if (h.length === 4) h = '#' + [...h.slice(1)].map((x) => x + x).join(''); return [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)); };
const toHex = (c) => '#' + c.slice(0, 3).map((v) => Math.round(Math.max(0, Math.min(255, v))).toString(16).padStart(2, '0')).join('');
function parse(s) {
  s = (s || '').trim();
  let m = s.match(/^rgba?\(([^)]+)\)$/);
  if (m) { const p = m[1].split(/[ ,/]+/).filter(Boolean).map(Number); return [p[0], p[1], p[2], p[3] ?? 1]; }
  m = s.match(/^color\(srgb ([^)]+)\)$/);
  if (m) { const p = m[1].split(/[ /]+/).filter(Boolean).map(Number); return [p[0] * 255, p[1] * 255, p[2] * 255, p[3] ?? 1]; }
  return null;
}
function oklab([r, g, b]) {
  const [R, G, B] = [r, g, b].map((v) => lin(v / 255));
  const l = Math.cbrt(0.4122214708 * R + 0.5363325363 * G + 0.0514459929 * B);
  const m = Math.cbrt(0.2119034982 * R + 0.6806995451 * G + 0.1073969566 * B);
  const s = Math.cbrt(0.0883024619 * R + 0.2817188376 * G + 0.6299787005 * B);
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
}
const lch = (c) => { const [L, a, b] = oklab(c); return { L, C: Math.hypot(a, b), h: ((Math.atan2(b, a) * 180) / Math.PI + 360) % 360 }; };
const hueDiff = (x, y) => { const d = Math.abs(x - y) % 360; return d > 180 ? 360 - d : d; };
const dE = (x, y) => { const [a, b] = [oklab(x), oklab(y)]; return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]); };
// Machado et al. 2009, severity 1.0, on linear RGB
const CVD = {
  protan: [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
  deutan: [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.01182, 0.04294, 0.968881]],
};
const sim = (c, k) => { const v = c.slice(0, 3).map((x) => lin(x / 255)); return CVD[k].map((row) => 255 * unlin(Math.max(0, Math.min(1, row[0] * v[0] + row[1] * v[1] + row[2] * v[2])))); };

// ---------- the marks ----------
const svgColours = (f) => [...new Set([...fs.readFileSync(DIST + f, 'utf8').matchAll(/#[0-9a-f]{6}\b/gi)].map((m) => m[0].toLowerCase()))].map(hexRgb);
const EDGE = { '/logo-f-on-light.svg': '#3d0c8c', '/logo-f-on-dark.svg': '#9a3cff' };
function markInfo(url) {
  const f = (url.match(/url\("?([^")]+)"?\)/) || [])[1] || '';
  const path = f.replace(/^https?:\/\/[^/]+/, '');
  const cols = svgColours(path);
  // the colour one sees: the middle of the light half of the band (median lightness of the colours)
  const sorted = [...cols].sort((a, b) => lum(a) - lum(b));
  const face = sorted[Math.floor(sorted.length * 0.6)];
  const name = { '/logo-gold.svg': 'gold', '/logo-f-on-light.svg': 'violet', '/logo-f-on-dark.svg': 'violet (light edge)', '/marks/mark-silver.svg': 'silver', '/marks/mark-white.svg': 'white', '/marks/mark-ink.svg': 'ink', '/marks/mark-bronze.svg': 'bronze' }[path] || path;
  return { path, name, cols, face, edge: EDGE[path] ? hexRgb(EDGE[path]) : null };
}

(async () => {
  const token = fs.readFileSync(HOME + '/theme-study/eng/token', 'utf8').trim();
  const study = JSON.parse(process.argv[2] || '[]');
  const ids = [...CURRENT, ...study];
  const b = await chromium.launch({ executablePath: HOME + '/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome' });
  const c = await b.newContext({ viewport: { width: 1440, height: 900 } });
  await c.addInitScript(({ token }) => { localStorage.setItem('token', token); localStorage.setItem('starkllm_onboarding_done', 'true'); }, { token });
  const p = await c.newPage();
  await p.goto('http://127.0.0.1:8441/', { waitUntil: 'networkidle' });
  const out = {};
  for (const id of ids) {
    const raw = await p.evaluate(({ id, VARS }) => {
      const de = document.documentElement; de.setAttribute('data-theme', id);
      const cs = getComputedStyle(de); const probe = document.createElement('div'); document.body.appendChild(probe);
      const r = {};
      for (const v of VARS) {
        const val = cs.getPropertyValue('--' + v).trim(); r[v] = { raw: val };
        if (!/url|gradient/.test(val)) { probe.style.color = ''; probe.style.color = `var(--${v})`; r[v].c = getComputedStyle(probe).color; }
      }
      probe.remove(); return r;
    }, { id, VARS });
    const col = (k) => parse(raw[k].c);
    const P = col('bg-primary');
    const card = over(col('bg-card'), P); const sidebar = over(col('sidebar-bg'), P); const tert = over(col('bg-tertiary'), P);
    const hero = over(col('hero-glow'), P);
    const grads = [...(raw['grad-accent'].raw.matchAll(/#(?:[0-9a-f]{6}|[0-9a-f]{3})\b|rgba?\([^)]+\)/gi))].map((m) => (m[0].startsWith('#') ? hexRgb(m[0]) : parse(m[0])));
    const mark = markInfo(raw['brand-mark'].raw);
    const markOn = (g) => (mark.edge ? contrast(mark.edge, g) : Math.min(...mark.cols.map((x) => contrast(x, g))));
    const dangerBadge = over([239, 68, 68, 0.14], card);
    const m = {
      text_page: contrast(col('text-primary'), P), text_card: contrast(col('text-primary'), card), text_sidebar: contrast(col('text-primary'), sidebar),
      secondary_card: contrast(col('text-secondary'), card),
      muted_page: contrast(col('text-muted'), P), muted_card: contrast(col('text-muted'), card), muted_tertiary: contrast(col('text-muted'), tert),
      accent_text_card: contrast(col('accent-bright'), card), link_page: contrast(col('accent-bright'), P),
      accent_ui_page: contrast(col('accent'), P),
      button: Math.min(...grads.map((g) => contrast(col('on-accent'), g))),
      mark_page: markOn(P), mark_sidebar: markOn(sidebar), mark_card: markOn(card), mark_hero: markOn(hero),
      danger_card: contrast(col('danger-text'), card), danger_badge: contrast(col('danger-text'), dangerBadge), danger_page: contrast(col('danger'), P),
      warning_card: contrast(col('warning'), card),
      focus_page: contrast(col('focus-ring'), P), focus_card: contrast(col('focus-ring'), card),
    };
    // hues (OKLCH)
    const markL = lch(mark.face); const glowRaw = col('hero-glow'); const glowL = lch(glowRaw); const accL = lch(col('accent')); const pageL = lch(P); const cardL = lch(card);
    const chromatic = (x, lim = 0.035) => x.C >= lim;
    const hues = {
      mark: markL, glow: { ...glowL, alpha: glowRaw[3] }, accent: accL, page: pageL, card: cardL,
      mark_vs_glow: chromatic(markL) && chromatic(glowL) && glowRaw[3] > 0.01 ? hueDiff(markL.h, glowL.h) : null,
      mark_vs_accent: chromatic(markL) && chromatic(accL) ? hueDiff(markL.h, accL.h) : null,
      mark_vs_page: chromatic(markL) && chromatic(pageL, 0.012) ? hueDiff(markL.h, pageL.h) : null,
      gradient_hues: grads.map((g) => Math.round(lch(g).h)),
    };
    const d = col('danger-text'), w = col('warning'), s = col('success');
    const cvd = {};
    for (const k of ['none', 'protan', 'deutan']) {
      const f = (x) => (k === 'none' ? x : sim(x, k));
      cvd[k] = { danger_warning: dE(f(d), f(w)), danger_success: dE(f(d), f(s)), dL_danger_warning: Math.abs(lch(f(d)).L - lch(f(w)).L) };
    }
    const problems = [];
    if (hues.mark_vs_glow !== null && hues.mark_vs_glow < 60) problems.push('glow_same_hue_as_mark');
    if (hues.mark_vs_page !== null && hues.mark_vs_page < 45) problems.push('ground_same_hue_as_mark');
    if (hues.mark_vs_accent !== null && hues.mark_vs_accent < 40) problems.push('accent_same_hue_as_mark');
    if (glowRaw[3] > 0.16) problems.push('strong_glow');
    const hset = new Set([...grads, col('accent'), mark.face].map(lch).filter((x) => x.C > 0.06).map((x) => Math.round(x.h / 40)));
    if (hset.size >= 4) problems.push('many_accent_hues');
    for (const [k, v] of Object.entries(m)) {
      const need = /^(text|secondary|muted|accent_text|link|danger|button)/.test(k) ? 4.5 : 3;
      if (v < need) problems.push(`${k}<${need}`);
    }
    if (Math.min(cvd.protan.danger_warning, cvd.deutan.danger_warning) < 0.08) problems.push('danger_warning_close_cvd');
    out[id] = { study: study.includes(id), mark: mark.name, colours: Object.fromEntries(Object.entries(raw).map(([k, v]) => [k, v.c ? toHex(parse(v.c)) + (parse(v.c)[3] < 1 ? `/${parse(v.c)[3].toFixed(2)}` : '') : v.raw.slice(0, 90)])),
      grounds: { page: toHex(P), card: toHex(card), sidebar: toHex(sidebar), hero: toHex(hero) }, m, hues, cvd, problems };
    console.log(id.padEnd(15), mark.name.padEnd(20), problems.join(' '));
  }
  fs.writeFileSync(HOME + '/theme-study/audit.json', JSON.stringify(out, null, 1));
  await b.close();
})();
