// Contrast of every theme as it is drawn (docs/accessibility.md): each visible text against the pixels really behind
// it (half-transparent layers, gradients and the pattern backgrounds included), in every theme, language and main
// view, normal and with the mouse over the buttons. The API is made up (a11y-app.mjs), no engine or model is needed.
//
//   npx vite build && node scripts/theme-contrast.mjs        (exit 1 when a text, icon or field edge is below WCAG AA)
//   THEMES=paper,ember LANGS=en,fa VIEWS=chat,settings node scripts/theme-contrast.mjs   (only these; VIEWS: prefixes)
//   CONTRAST_OUT=<dir>         results.json, report.md and a picture of each kind of failure (default: contrast-report)
//   CONTRAST_SET=ci            the views CI checks in every theme (CI_VIEWS below), English plus Persian and Chinese
//   CONTRAST_WORKERS=4         pages at the same time
//   CONTRAST_REPORT_ONLY=1     print and write, but exit 0
//
// A text needs 4.5:1, a large one (24 px, or 18.66 px bold) 3:1, against the background that 90 % of its area has;
// the icon of a button without text 3:1; the edge or the ground of a field 3:1 against what is around it. Disabled
// controls are listed but do not fail (WCAG 1.4.3 leaves them out). A surface of 160x60 px or more that is near white
// in a dark theme (luminance > 0.4) or near black in a light one (< 0.05) is listed as a brightness jump.
// Needs playwright with chromium, like a11y-check.mjs (CI installs it; locally NODE_PATH=<dir with playwright>).
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { THEME_IDS, schemeOf } from '../src/utils/themeIds.js';
import { HERE, translator, nav, openApp } from './a11y-app.mjs';
import { collect, sample, HIDE, STILL } from './theme-contrast-page.mjs';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const DIST = path.resolve(process.argv[2] || path.join(HERE, '..', 'dist'));
const OUT = path.resolve(process.env.CONTRAST_OUT || 'contrast-report');
const ALL_LANGS = ['en', ...fs.readdirSync(path.join(HERE, '..', 'src', 'i18n')).filter((f) => /^[a-z]{2}\.json$/.test(f)).map((f) => f.slice(0, 2))];
const SET = process.env.CONTRAST_SET || 'full';
const THEMES = (process.env.THEMES || THEME_IDS.join(',')).split(',').filter(Boolean);
const LANGS = (process.env.LANGS || (SET === 'ci' ? 'en,fa,zh' : ALL_LANGS.join(','))).split(',').filter(Boolean);
const ONLY = (process.env.VIEWS || '').split(',').filter(Boolean);
const WORKERS = Number(process.env.CONTRAST_WORKERS || 4);

// ── the views: [name, way there (page, tr), options]; core: also checked in every language, not only English ──
const settle = (ms) => (page) => page.waitForTimeout(ms);
const chat = async (page, tr) => { await nav(tr('Chat'))(page); await page.locator('[role="log"]').first().waitFor(); await page.waitForTimeout(500); };
const settings = (name, panel) => async (page, tr) => {
  await nav(tr('Settings'))(page); await page.waitForTimeout(400);
  await page.locator('nav.settings-list').getByRole('button', { name: tr(name), exact: true }).click();
  if (panel) await page.locator('main button[data-row]').filter({ hasText: tr(panel) }).first().click();
};
const help = async (page, tr) => { await page.keyboard.press('F1'); await page.getByRole('dialog', { name: tr('Help centre') }).waitFor(); };
// a rich answer: a link, inline code, a code block and a table (the made-up chat of a11y-app.mjs has none)
const RICH = 'Here is what I found in [the letter](https://example.org/letter).\n\nUse `K-123` as the reference.\n\n```python\ndef total(items):\n    return sum(i.amount for i in items)  # 120 EUR\n```\n\n| Item | Amount |\n|---|---|\n| Electricity | 80 EUR |\n| Water | 40 EUR |\n\n> Pay by 15 December.';
const richApi = (url, method) => {
  const p = new URL(url).pathname;
  if (method === 'GET' && p.includes('/chat/session/')) {
    const now = new Date().toISOString();
    return { chat_id: 11, title: 'What does the letter say?', messages: [
      { id: 101, role: 'user', content: 'What does the letter say?', timestamp: now },
      { id: 102, role: 'assistant', content: RICH, timestamp: now, sources: { ws: ['letter-en.png (Page 1)'], kb: [], used: true, mode: 'documents' } },
    ] };
  }
  return undefined;
};
const empty = (url, method) => {
  const p = new URL(url).pathname;
  if (method !== 'GET') return undefined;
  if (p.includes('/chat/sessions/') || p.includes('/documents/') || p.endsWith('/dashboard/inbox') || p.endsWith('/dashboard/deadlines')) return p.endsWith('/dashboard/inbox') ? { today: '', new_count: 0, documents: [], cases: [] } : [];
  return undefined;
};
const failing = (url, method) => (method !== 'GET' ? { status: 500, body: { detail: 'no' } } : undefined);
// the four kinds of note: a real error note (a switch that could not be saved), copied as success, warning and info
const toasts = async (page, tr) => {
  await settings('Answers and AI model', 'Instructions for this workspace')(page, tr);
  await page.locator('main [role="switch"]').first().evaluate((el) => el.click());
  const t = page.locator('[aria-live="polite"] > div').first(); await t.waitFor();
  await page.evaluate(() => {
    const one = document.querySelector('[aria-live="polite"] > div');
    const cls = [...one.classList].find((c) => /error/i.test(c));
    const hash = cls.split('_').slice(-2, -1)[0]; // CSS modules: _error_<hash>_<line>
    for (const kind of ['success', 'warning', 'info']) {
      const rule = [...document.styleSheets].flatMap((s) => { try { return [...s.cssRules]; } catch { return []; } })
        .map((r) => r.selectorText || '').find((sel) => new RegExp(`^\\._?${kind}_${hash}_\\d+$`).test(sel));
      if (!rule) continue;
      const copy = one.cloneNode(true); copy.classList.replace(cls, rule.slice(1)); one.parentElement.appendChild(copy);
    }
  });
};
const phone = { context: { viewport: { width: 375, height: 812 } } };
// Connections lives in the desktop app: a stand-in bridge with the real catalog (desktop/connections-core.js) and one
// installed connection, so the page shows its cards, chips and the list of the installed ones
const core = require(path.join(HERE, '..', '..', 'desktop', 'connections-core.js'));
const CATALOG = JSON.parse(fs.readFileSync(path.join(HERE, '..', '..', 'desktop', 'connections', 'catalog.json'), 'utf8'));
const desktop = (lang) => [({ entries }) => {
  const ok = async () => ({});
  window.starkllmDesktop = {
    connections: { catalog: async () => ({ entries, secretStore: 'windows', offline: false }), onProgress: () => () => {}, pickFolder: async () => ({ canceled: true }), install: async () => ({ error: 'cancelled' }), pendingBundle: async () => null, hasPendingBundle: async () => ({ pending: false }), onOpenBundle: () => () => {}, chooseBundle: async () => ({ canceled: true }), previewDroppedBundle: ok, installBundle: ok },
    mcp: { list: async () => ({ servers: [{ id: 'c1', name: entries[0].name, kind: 'catalog', catalogId: entries[0].id, transport: 'stdio', running: true, tools: [{ name: 'read_file', description: 'Read a file', tier: 'read', enabled: true }], enabledTools: ['read_file'], changedTools: [], envNames: [], roots: ['C:\\Users\\Anna\\Letters'] }] }),
      audit: async () => ({ entries: [] }), stopAll: ok, start: ok, stop: ok, remove: ok, setTool: ok, add: ok, acceptChanges: ok },
  };
}, { entries: core.catalogView(CATALOG, lang, 'win32').map((e) => ({ ...e, runtimeReady: true })) }];
const VIEWS = [
  ['dashboard', settle(300), { core: true }],
  ['inbox', async (p, tr) => { await nav(tr('Inbox'))(p); await p.waitForTimeout(500); }],
  ['inbox/cases', async (p, tr) => { await nav(tr('Inbox'))(p); await p.waitForTimeout(500); await p.getByRole('tab').nth(1).click(); await p.getByRole('button', { name: /Stadtwerke/ }).first().click(); }],
  ['inbox/deadlines', async (p, tr) => { await nav(tr('Inbox'))(p); await p.waitForTimeout(500); await p.getByRole('tab').nth(2).click(); }],
  ['chat', chat, { core: true, api: richApi }],
  ['chat/empty', async (p, tr) => { await nav(tr('Chat'))(p); await p.waitForTimeout(500); }, { api: empty }],
  ['chat/phone', async (p, tr) => { await p.getByRole('button', { name: tr('Open menu') }).click(); await chat(p, tr); }, { ...phone, api: richApi, core: true }],
  ['chat/add-menu', async (p, tr) => { await chat(p, tr); await p.getByRole('button', { name: tr('Add to your message, or choose a mode') }).click(); await p.getByRole('menu').first().waitFor(); }, { core: true }],
  ['chat/mode-chip', async (p, tr) => { await chat(p, tr); await p.getByRole('switch', { name: tr('Knowledge Base') }).click(); await p.getByRole('button', { name: tr('Add to your message, or choose a mode') }).click(); await p.getByRole('menuitemcheckbox', { name: tr('Compare models') }).click(); await p.getByRole('combobox', { name: tr('Second model') }).waitFor(); }],
  ['chat/find', async (p, tr) => { await chat(p, tr); await p.keyboard.press('Control+f'); await p.getByRole('search').getByRole('textbox').fill('letter'); await p.waitForTimeout(300); }],
  ['chat/sources', async (p, tr) => { await chat(p, tr); await p.locator('button[class*="sourceGroup"]').first().click(); await p.getByRole('dialog').waitFor(); }],
  ['chat/side-question', async (p, tr) => { await chat(p, tr); await p.locator(`[title="${tr('Side questions')}"], [aria-label="${tr('Side questions')}"]`).first().click(); await p.getByRole('dialog').waitFor(); }],
  ['chat/report-answer', async (p, tr) => { await chat(p, tr); await p.locator(`button[aria-label="${tr('Report this answer')}"]`).first().click(); await p.getByRole('dialog').waitFor(); }],
  ['knowledge-base', async (p, tr) => { await nav(tr('Knowledge Base'))(p); await p.waitForTimeout(500); }, { core: true }],
  ['knowledge-base/empty', async (p, tr) => { await nav(tr('Knowledge Base'))(p); await p.waitForTimeout(500); }, { api: empty }],
  ['connections', async (p, tr) => { await nav(tr('Connections'))(p); await p.waitForTimeout(800); }, { core: true, desktop: true }],
  ['look-picker', async (p, tr) => { await p.getByRole('button', { name: tr('Color Theme') }).click(); await p.getByRole('group', { name: tr('Color Theme') }).waitFor(); }, { core: true }],
  ['toasts', toasts, { core: true, api: failing }],
  ['search', async (p) => { await p.keyboard.press('Control+k'); await p.getByRole('dialog').waitFor(); }],
  ['model-hub', async (p, tr) => { await p.locator(`[title="${tr('Open StarkLLM Model Hub')}"]`).first().click(); await p.getByRole('dialog').waitFor(); }],
  ['new-workspace', async (p, tr) => { await chat(p, tr); await p.locator(`[title="${tr('New Workspace')}"]`).first().click(); await p.getByRole('dialog').waitFor(); }],
  ['help', help, { core: true }],
  ['help/article', async (p, tr) => { await help(p, tr); await p.getByRole('dialog').getByRole('button', { name: new RegExp(`^${tr('Backup')}`) }).first().click(); await p.locator('#help-article-title').waitFor(); }],
  ['tour', async (p, tr) => { await help(p, tr); await p.getByRole('button', { name: tr('Start the tour again') }).click(); await p.locator('#tour-title').waitFor(); }, { core: true }],
  ['onboarding', settle(500), { onboarding: true }],
  ['settings/search', async (p, tr) => { await nav(tr('Settings'))(p); await p.getByRole('searchbox').first().fill('backup'); await p.waitForTimeout(400); }],
  ...[['Look and language', null, true], ['Look and language', 'Languages'], ['Look and language', 'Keyboard Shortcuts'], ['Answers and AI model', null, true],
    ['Answers and AI model', 'About you and how to answer'], ['Documents and letters'], ['Documents and letters', 'Reading photos and scans'],
    ['Documents and letters', 'Knowledge Base'], ['Privacy and permissions', null, true], ['Protection and backup'], ['Protection and backup', 'Protection'],
    ['Protection and backup', 'Backup & Restore'], ['Apps and tools'], ['Apps and tools', 'Local Tools'], ['Apps and tools', 'Other apps'], ['Apps and tools', 'Connections', false, true], ['Updates and about']]
    .map(([s, panel, core, dt]) => [`settings/${s}${panel ? ` › ${panel}` : ''}`, settings(s, panel), { core: Boolean(core), desktop: Boolean(dt) }]),
];
// CONTRAST_SET=ci: the views of the contrast job of .github/workflows/checks.yml, in every theme; in Persian and Chinese
// (right to left, and Chinese characters) the first three
const CI_VIEWS = ['dashboard', 'chat', 'settings/Look and language', 'chat/add-menu', 'chat/phone', 'look-picker', 'toasts', 'help', 'model-hub', 'onboarding',
  'settings/Privacy and permissions', 'knowledge-base/empty'];
const CI_LANG_VIEWS = CI_VIEWS.slice(0, 3);

const jobs = [];
for (const theme of THEMES) for (const lang of LANGS) for (const [name, go, o = {}] of VIEWS) {
  if (ONLY.length && !ONLY.some((v) => name.startsWith(v))) continue;
  if (SET === 'ci' ? !(lang === 'en' ? CI_VIEWS : CI_LANG_VIEWS).includes(name) : lang !== 'en' && !o.core) continue;
  jobs.push({ theme, lang, name, go, o });
}

fs.mkdirSync(path.join(OUT, 'shots'), { recursive: true });
const failures = []; const notes = []; const errors = []; const pictured = new Set();
let checked = 0; let textsMeasured = 0; let shots = 0;

// one state of a view (normal, or with :hover forced on every control): collect, picture without text, sample
// where things stand (what scrolls, and the blocks of the page): the picture must be taken where the texts were found
const scrolled = (page) => page.evaluate(() => [window.scrollY, ...[...document.querySelectorAll('body *')].filter((e) => e.scrollTop || e.scrollLeft).map((e) => `${e.scrollTop},${e.scrollLeft}`),
  ...[...document.querySelectorAll('pre, p, li, td, h1, h2, h3, button, input, textarea')].slice(0, 400).map((e) => { const r = e.getBoundingClientRect(); return `${Math.round(r.left)},${Math.round(r.top)}`; })].join('|'));
async function measureState(page, state, tries = 0) {
  // a chat still scrolling to its end moves the texts between finding them and the picture: wait until it stands
  let stand = '';
  for (let i = 0; i < 20; i += 1) { const now = await scrolled(page); if (now === stand) break; stand = now; await page.waitForTimeout(150); }
  const data = await page.evaluate(collect);
  // the marks of the find bar and the like (CSS custom highlights) are drawn with their own text colour: left out too
  const marks = await page.evaluate(() => [...(window.CSS?.highlights?.keys() || [])].map((n) => `::highlight(${n}) { background-color: transparent !important; color: transparent !important; }`).join('\n'));
  const hide = await page.addStyleTag({ content: HIDE + marks });
  await page.waitForTimeout(60);
  const shot = await page.screenshot({ animations: 'disabled' });
  if (process.env.CONTRAST_DEBUG) fs.writeFileSync(path.join(OUT, `ground-${Date.now()}-${state}.png`), shot);   // the picture without text
  const png = `data:image/png;base64,${shot.toString('base64')}`;
  await hide.evaluate((el) => el.remove());
  if (tries < 3 && (await scrolled(page)) !== stand) return measureState(page, state, tries + 1);
  const r = await page.evaluate(sample, { png, data });
  if (state === 'hover') r.texts = r.texts.filter((t) => t.kind === 'button' || t.kind === 'link');
  return { ...r, scheme: data.scheme };
}

const key = (job, f) => `${job.theme}|${f.what}|${f.sig}|${f.fgHex || f.border || ''}|${f.bg || f.outside || ''}`;
async function picture(page, job, list) {
  const fresh = list.filter((f) => !pictured.has(key(job, f)));
  if (!fresh.length) return;
  await page.evaluate((boxes) => {
    for (const b of boxes) {
      const d = document.createElement('div'); d.setAttribute('data-tc-mark', '');
      Object.assign(d.style, { position: 'fixed', left: `${b.l - 3}px`, top: `${b.t - 3}px`, width: `${b.r - b.l + 6}px`, height: `${b.b - b.t + 6}px`, outline: '2px solid #ff0040', outlineOffset: '0', zIndex: 2147483647, pointerEvents: 'none' });
      document.body.appendChild(d);
    }
  }, fresh.map((f) => f.box));
  const vp = page.viewportSize();
  for (const f of fresh) {
    pictured.add(key(job, f));
    const x = Math.max(0, Math.floor(f.box.l - 80)); const y = Math.max(0, Math.floor(f.box.t - 50));
    const clip = { x, y, width: Math.min(vp.width - x, Math.ceil(f.box.r - f.box.l) + 160), height: Math.min(vp.height - y, Math.ceil(f.box.b - f.box.t) + 100) };
    f.shot = `shots/${String(shots++).padStart(4, '0')}-${job.theme}-${job.lang}-${job.name.replace(/[^a-z0-9]+/gi, '-')}.jpg`;
    await page.screenshot({ path: path.join(OUT, f.shot), clip, type: 'jpeg', quality: 82 });
  }
  await page.evaluate(() => document.querySelectorAll('[data-tc-mark]').forEach((d) => d.remove()));
}

function judge(job, state, r) {
  const out = []; const where = { theme: job.theme, lang: job.lang, view: job.name, state };
  for (const t of r.texts) {
    textsMeasured++;
    const box = t.rects[0];
    if (t.ratio < t.need) out.push({ ...where, what: t.disabled ? 'disabled text' : t.kind === 'placeholder' ? 'placeholder' : 'text', fail: !t.disabled, sig: t.sig, kind: t.kind, text: t.text, ratio: t.ratio, min: t.min, need: t.need, fgHex: t.fgHex, bg: t.bg, size: t.size, box });
    if (t.selRatio && t.selRatio < 4.5) out.push({ ...where, what: 'selected text', fail: true, sig: t.sig, text: t.text, ratio: t.selRatio, need: 4.5, fgHex: t.selFg, bg: t.selBg, box });
  }
  for (const ic of r.icons) if (ic.ratio < 3) out.push({ ...where, what: ic.disabled ? 'disabled icon' : 'icon', fail: !ic.disabled, sig: ic.sig, text: ic.name, ratio: ic.ratio, need: 3, fgHex: ic.fgHex, bg: ic.bg, box: ic.box });
  if (state === 'normal') {
    for (const f of r.fields) if (f.ratio < 3) out.push({ ...where, what: 'field edge', fail: !f.disabled, sig: f.sig, text: f.placeholder, ratio: f.ratio, need: 3, border: f.border, inside: f.inside, outside: f.outside, box: f.box });
    const dark = schemeOf(job.theme) === 'dark';
    for (const s of r.surfaces) {
      if (dark ? s.lum > 0.4 : s.lum < 0.05) out.push({ ...where, what: dark ? 'bright surface' : 'dark surface', fail: false, sig: s.sig, ratio: s.lum, need: dark ? 0.4 : 0.05, bg: s.color, box: s.box });
    }
  }
  return out;
}

async function run(job) {
  const { ctx, page } = await openApp(browser, job.theme, job.name, { dist: DIST, language: job.lang, onboarding: job.o.onboarding, context: job.o.context, api: job.o.api, init: job.o.desktop ? desktop(job.lang) : undefined, onError: (e) => errors.push(e) });
  try {
    await job.go(page, translator(job.lang));
    await page.addStyleTag({ content: STILL });
    await page.mouse.move(0, 0);
    await page.waitForTimeout(700);
    const normal = await measureState(page, 'normal');
    const found = judge(job, 'normal', normal);
    await picture(page, job, found);
    // with the mouse over the buttons: :hover forced on every control at once (DevTools protocol)
    const cdp = await ctx.newCDPSession(page);
    const { root } = await cdp.send('DOM.getDocument', { depth: -1 });
    const { nodeIds } = await cdp.send('DOM.querySelectorAll', { nodeId: root.nodeId, selector: 'button, a[href], [role="button"], [role="menuitem"], [role="menuitemcheckbox"], [role="tab"], [role="option"], summary' });
    await cdp.send('CSS.enable');
    for (const nodeId of nodeIds.slice(0, 400)) await cdp.send('CSS.forcePseudoState', { nodeId, forcedPseudoClasses: ['hover'] }).catch(() => {});
    await page.waitForTimeout(150);
    const hover = await measureState(page, 'hover');
    const foundHover = judge(job, 'hover', hover).filter((f) => !found.some((g) => g.sig === f.sig && g.text === f.text));
    await picture(page, job, foundHover);
    for (const f of [...found, ...foundHover]) (f.fail ? failures : notes).push(f);
    checked++;
  } catch (e) {
    errors.push(`${job.theme} ${job.lang} ${job.name}: could not open (${e.message.split('\n')[0]})`);
  }
  await ctx.close();
}

const browser = await chromium.launch();
const t0 = Date.now(); let next = 0;
await Promise.all(Array.from({ length: Math.min(WORKERS, jobs.length) }, async () => {
  while (next < jobs.length) {
    const job = jobs[next++];
    await run(job);
    if ((checked + 1) % 50 === 0) console.log(`  ${checked}/${jobs.length} views, ${Math.round((Date.now() - t0) / 1000)} s`);
  }
}));
await browser.close();

fs.writeFileSync(path.join(OUT, 'results.json'), JSON.stringify({ themes: THEMES, langs: LANGS, checked, textsMeasured, failures, notes, errors }, null, 1));
const { report } = await import('./theme-contrast-report.mjs');
fs.writeFileSync(path.join(OUT, 'report.md'), report({ themes: THEMES, langs: LANGS, checked, textsMeasured, failures, notes, errors }));
const kinds = new Set(failures.map((f) => `${f.theme}|${f.what}|${f.sig}`));
console.log(`themes ${THEMES.length}, languages ${LANGS.length}, views ${checked} of ${jobs.length}, texts measured ${textsMeasured}`);
console.log(`below WCAG AA: ${failures.length} (${kinds.size} kinds), notes (disabled, brightness): ${notes.length}, pages not opened: ${errors.filter((e) => e.includes('could not open')).length}`);
for (const e of errors.slice(0, 20)) console.log(`  ${e}`);
console.log(`report: ${path.join(OUT, 'report.md')}`);
const unchecked = errors.filter((e) => e.includes('could not open')).length;
process.exit((failures.length || unchecked) && !process.env.CONTRAST_REPORT_ONLY ? 1 : 0);
