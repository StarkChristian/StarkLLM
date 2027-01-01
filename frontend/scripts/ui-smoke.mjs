// Smoke test of the screens new in 2.10, in every language of the app (release checklist, item 8): Talk, the Scan
// window, PDF forms, the deadline cards, the question before a secret is saved, rewind and the temporary chat,
// "Remember this", the app lock (its setting and the lock page of the desktop app).
// Like scripts/a11y-check.mjs it serves dist/ with made-up answers for the /api calls (no engine, no model). For each
// language and screen it saves a screenshot and looks for: text cut off, English text left over, the right-to-left
// layout in Arabic and Persian, and buttons lying on top of each other.
//
//   npx vite build && node scripts/ui-smoke.mjs                 (screenshots in ui-smoke/, report in ui-smoke/report.md)
//   LANGS=de,fa SCREENS=talk,scan node scripts/ui-smoke.mjs     (only these)
//   SMOKE_OUT=/tmp/smoke node scripts/ui-smoke.mjs              (another folder)
//
// It reports and exits 0: the screenshots are for a person to look at. Needs playwright (with chromium), as the
// accessibility check (NODE_PATH=<dir with playwright>); CI runs it in .github/workflows/ui-smoke.yml.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..');
const DIST = path.join(ROOT, 'dist');
const DESKTOP = path.resolve(ROOT, '..', 'desktop');
const OUT = path.resolve(process.env.SMOKE_OUT || path.join(ROOT, 'ui-smoke'));
const ALL_LANGS = fs.readdirSync(path.join(ROOT, 'src', 'i18n')).filter((f) => /^[a-z]{2}\.json$/.test(f)).map((f) => f.slice(0, 2));
const LANGS = (process.env.LANGS || ['en', ...ALL_LANGS].join(',')).split(',').filter(Boolean);
const RTL = new Set(['ar', 'fa']);
const MIME = { '.js': 'text/javascript', '.css': 'text/css', '.html': 'text/html', '.svg': 'image/svg+xml', '.png': 'image/png', '.json': 'application/json', '.ico': 'image/x-icon', '.woff2': 'font/woff2', '.webp': 'image/webp', '.jpg': 'image/jpeg' };

if (!fs.existsSync(path.join(DIST, 'index.html'))) {
  console.error(`no build in ${DIST}: run npx vite build first`);
  process.exit(2);
}

const readJson = (f) => { try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch { return {}; } };
const APP_TEXT = Object.fromEntries(LANGS.map((l) => [l, l === 'en' ? {} : readJson(path.join(ROOT, 'src', 'i18n', `${l}.json`))]));
const DESKTOP_TEXT = Object.fromEntries(LANGS.map((l) => [l, l === 'en' ? {} : readJson(path.join(DESKTOP, 'locales', `${l}.json`))]));
// the text of the app window in a language, as t() gives it ({name} values filled in)
const tr = (lang, key, values = {}) => {
  const s = (APP_TEXT[lang] && APP_TEXT[lang][key]) || key;
  return s.replace(/\{(\w+)\}/g, (m, k) => (k in values ? String(values[k]) : m));
};

// ── made-up backend ──
const now = new Date().toISOString();
const today = now.slice(0, 10);
const inDays = (n) => new Date(Date.now() + n * 86400000).toISOString().slice(0, 10);
const workspaces = [{ id: 1, name: 'Letters', description: '' }];
const chats = [{ id: 11, title: 'Insurance letter', created_at: now, updated_at: now }];
const session = {
  chat_id: 11, title: chats[0].title, messages: [
    { id: 101, role: 'user', content: 'Insurance letter?', timestamp: now },
    { id: 102, role: 'assistant', content: 'Contract K-123: 120,00 EUR, 15.12.2026.', timestamp: now, sources: { ws: [], kb: [], used: false, mode: 'documents' } },
  ],
};
const fact = (value) => ({ value, page: 1, text: value });
const letter = (id, filename, type = 'pdf') => ({
  scope: 'ws', id, workspace_id: 1, workspace: 'Letters', filename, file_type: type, status: 'new', added: now,
  facts: { sender: fact('Stadtwerke Aachen'), date: fact(inDays(-3)), dates: [{ kind: 'payment', ...fact(inDays(17)), amount: '120,00 EUR' }] },
});
const inbox = { today, new_count: 1, documents: [letter(5, 'anmeldung.pdf')], cases: [] };
const deadlines = [
  { key: 'd1', kind: 'payment', value: inDays(17), amount: '120,00 EUR', scope: 'ws', document_id: 5, workspace_id: 1, filename: 'anmeldung.pdf', title: 'Stadtwerke Aachen', page: 1, text: inDays(17) },
  { key: 'd2', kind: 'notice', value: inDays(30), scope: 'ws', document_id: 5, workspace_id: 1, filename: 'anmeldung.pdf', title: 'Stadtwerke Aachen', page: 1, text: inDays(30) },
];
const source = { scope: 'ws', id: 5, workspace_id: 1, filename: 'anmeldung.pdf', page: 1 };
const hints = {
  on: true, off: 2, more: 1, hints: [
    { key: 'h1', kind: 'notice_ahead', name: 'Stadtwerke Aachen', date: inDays(12), days: 12, action: 'cancel', source },
    { key: 'h2', kind: 'payment_ahead', name: 'Stadtwerke Aachen', date: inDays(3), days: 3, source },
  ],
};
const form = {
  title: 'Anmeldung', pages: 4, left_out: 0, fields: [
    { id: 'p1-f1', kind: 'text', label: 'Einzugsdatum', name: 'Einzugsdatum', page: 1, value: '', required: true },
    { id: 'p1-f2', kind: 'text', label: 'Familienname', name: 'Familienname', page: 1, value: 'Mustermann' },
    { id: 'p1-f3', kind: 'checkbox', label: 'Alleinige Wohnung', name: 'Alleinige Wohnung', page: 1, value: false },
    { id: 'p1-f4', kind: 'choice', label: 'Geschlecht', name: 'Geschlecht', page: 1, options: ['m', 'w', 'd'], value: '' },
    { id: 'p2-f1', kind: 'text', label: 'Ort', name: 'Ort', page: 2, value: '', read_only: true },
  ],
};
// text of the made-up data: names and numbers of letters, not words of the app
const DATA_TEXT = ['Letters', 'Insurance letter', 'Insurance letter?', 'Stadtwerke Aachen', 'anmeldung.pdf', 'Anmeldung', 'Einzugsdatum', 'Familienname', 'Mustermann', 'Alleinige Wohnung', 'Geschlecht', 'Ort', 'tester', 'qwen3:8b', 'StarkLLM', 'K-123'];

function api(url, method) {
  const p = new URL(url).pathname;
  if (method !== 'GET') {
    if (p.endsWith('/chat/memory/1')) return [422, { detail: { code: 'secret' } }];   // the question before a secret
    if (p.includes('/chat/temporary/')) return [200, { id: 12, title: '', created_at: now, updated_at: now }];
    if (p.endsWith('/chat/rewind')) return [200, { part_id: 77 }];
    return [200, {}];
  }
  if (p.endsWith('/auth/me')) return [200, { username: 'tester', default_model: 'qwen3:8b' }];
  if (p.endsWith('/workspaces/') || p.endsWith('/workspaces')) return [200, workspaces];
  if (p.includes('/chat/sessions/')) return [200, chats];
  if (p.includes('/chat/session/')) return [200, session];
  if (p.endsWith('/chat/temporary')) return [200, { enabled: true }];
  if (p.endsWith('/chat/models')) return [200, { models: ['qwen3:8b'], default: 'qwen3:8b' }];
  if (p.includes('/chat/memory/') && p.endsWith('/settings')) return [200, { memory: false }];
  if (p.includes('/system-status')) return [200, { ollama: { status: 'online' }, text_model: { status: 'online', name: 'qwen3:8b' }, embedding_model: { status: 'online' }, available_models: ['qwen3:8b'] }];
  if (p.endsWith('/dashboard/inbox')) return [200, inbox];
  if (p.endsWith('/dashboard/deadlines')) return [200, { today, deadlines, items: deadlines }];
  if (p.endsWith('/hints')) return [200, hints];
  if (p.endsWith('/version')) return [200, { version: '2.10.0', chat_rewind: true }];
  if (p.endsWith('/documents/5/content')) return [200, { id: 5, filename: 'anmeldung.pdf', file_type: 'pdf', page_count: 4, content: 'Anmeldung', pages: [{ page: 1, text: 'Anmeldung' }] }];
  if (p.endsWith('/documents/5/form')) return [200, form];
  if (p.endsWith('/documents/5/file')) return [404, {}];
  if (p.includes('/count')) return [200, { count: 0 }];
  if (p.includes('/scanner')) return [200, { scanners: [], devices: [] }];
  if (p.includes('/voice/')) return [200, {}];
  return [200, []];
}

// ── the screens ──
const sleep = (page, ms) => page.waitForTimeout(ms);
const nav = (lang, key) => async (page) => { await page.getByRole('button', { name: tr(lang, key), exact: true }).first().click(); await sleep(page, 700); };
const button = (page, lang, key, values) => page.getByRole('button', { name: tr(lang, key, values) }).first();
// "Form (5)": the number is written in the digits of the language (Persian, Arabic, Hindi), so only the word is matched
const formButton = (page, L) => page.getByRole('button', { name: new RegExp(`^${tr(L, 'Form ({count})').split('{count}')[0].replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`) }).first();
const lastAnswer = async (page) => { const m = page.locator('[class*="message"]').filter({ hasText: 'Contract K-123' }).last(); await m.hover(); };
const SCREENS = [
  ['talk', async (page, L) => { await nav(L, 'Chat')(page); await button(page, L, 'Talk').click(); await sleep(page, 600); }],
  ['scan', async (page, L) => { await nav(L, 'Inbox')(page); await button(page, L, 'Scan a letter').click(); await sleep(page, 900); }],
  ['form', async (page, L) => {
    await nav(L, 'Inbox')(page); await page.locator('button[class*="docTitle"]').first().click(); await sleep(page, 1200);
    await formButton(page, L).click(); await sleep(page, 500);
  }],
  ['form-fill', async (page, L) => {
    await nav(L, 'Inbox')(page); await page.locator('button[class*="docTitle"]').first().click(); await sleep(page, 1200);
    await formButton(page, L).click(); await sleep(page, 500);
    await button(page, L, 'Fill in').click(); await sleep(page, 700);
  }],
  ['deadline-cards-home', async () => {}],
  ['deadline-cards-inbox', async (page, L) => { await nav(L, 'Inbox')(page); await page.getByRole('tab', { name: new RegExp(tr(L, 'Deadlines')) }).click(); await sleep(page, 700); }],
  ['remember-this', async (page, L) => { await nav(L, 'Chat')(page); await lastAnswer(page); await button(page, L, 'Remember this').click(); await sleep(page, 600); }],
  ['secret-question', async (page, L) => {
    await nav(L, 'Chat')(page); await lastAnswer(page); await button(page, L, 'Remember this').click(); await sleep(page, 500);
    await page.getByRole('dialog').getByRole('textbox').fill('PIN 4711'); await button(page, L, 'Save to memory').click(); await sleep(page, 700);
  }],
  ['rewind-menu', async (page, L) => { await nav(L, 'Chat')(page); await lastAnswer(page); await button(page, L, 'Go back or start a new chat from here').click(); await sleep(page, 400); }],
  ['rewind-note', async (page, L) => {
    await nav(L, 'Chat')(page); await lastAnswer(page); await button(page, L, 'Go back or start a new chat from here').click(); await sleep(page, 300);
    await page.getByRole('menuitem', { name: tr(L, 'Rewind to here') }).click(); await sleep(page, 900);
  }],
  ['temporary-chat', async (page, L) => {
    await nav(L, 'Chat')(page); await page.getByRole('switch', { name: new RegExp(tr(L, 'Temporary chat')) }).click(); await sleep(page, 900);
  }, { emptyChat: true }],
  ['app-lock-setting', async (page, L) => {
    await nav(L, 'Settings')(page); await page.locator('nav.settings-list').getByRole('button', { name: tr(L, 'Protection and backup'), exact: true }).click();
    await page.locator('main button[data-row]').filter({ hasText: tr(L, 'Protection') }).first().click(); await sleep(page, 700);
  }, { appLock: true }],
];
const WANTED = (process.env.SCREENS || '').split(',').filter(Boolean);

// ── what is looked for on each screen (runs in the page) ──
function inspect({ lang, rtl, english, data }) {
  const shown = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none' && Number(s.opacity) > 0.05; };
  const label = (e) => (e.getAttribute('aria-label') || e.innerText || e.getAttribute('title') || e.tagName).trim().replace(/\s+/g, ' ').slice(0, 60);
  const root = [...document.querySelectorAll('[role="dialog"],[role="alertdialog"]')].filter(shown).pop() || document.body;
  const problems = [];
  // 1. text cut off: a box that hides part of its text, or a box that sticks out of the window
  const W = window.innerWidth; const H = window.innerHeight;
  for (const e of root.querySelectorAll('button,a,label,h1,h2,h3,h4,p,li,span,th,td,[role="tab"],[role="menuitem"],[role="switch"],summary,option')) {
    if (!shown(e) || !e.innerText || !e.innerText.trim()) continue;
    const s = getComputedStyle(e);
    const hides = /hidden|clip/.test(s.overflowX + s.overflowY) || s.textOverflow === 'ellipsis' || s.webkitLineClamp !== 'none';
    if (e.closest('[class*="message"],[class*="scroll"],textarea,pre,code')) continue;
    if (hides && (e.scrollWidth > e.clientWidth + 2 || e.scrollHeight > e.clientHeight + 2) && e.clientWidth > 0) problems.push(['cut-off', label(e)]);
    const r = e.getBoundingClientRect();
    if (r.right > W + 2 || r.left < -2 || (r.bottom > H + 2 && root !== document.body && !e.closest('[class*="scroll"]'))) problems.push(['outside-window', label(e)]);
  }
  // 2. English left over: a text of the app shown in English although the language has its own words for it
  if (lang !== 'en') {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const seen = new Set();
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      const s = n.textContent.trim();
      if (s.length < 3 || seen.has(s) || data.includes(s) || !n.parentElement || !shown(n.parentElement)) continue;
      seen.add(s);
      if (english.includes(s)) problems.push(['english', s.slice(0, 80)]);
    }
    for (const e of root.querySelectorAll('[aria-label],[title],[placeholder]')) {
      for (const a of ['aria-label', 'title', 'placeholder']) {
        const v = (e.getAttribute(a) || '').trim();
        if (v && english.includes(v) && !data.includes(v)) problems.push(['english', `${a}="${v.slice(0, 70)}"`]);
      }
    }
  }
  // 3. right to left: the page and the open window are written right to left, the side bar is on the right
  if (rtl) {
    if (document.documentElement.dir !== 'rtl') problems.push(['rtl', `<html dir="${document.documentElement.dir}">`]);
    if (getComputedStyle(root).direction !== 'rtl') problems.push(['rtl', 'the open window is written left to right']);
    const side = document.querySelector('#app-nav > aside');
    if (side && shown(side) && side.getBoundingClientRect().left < W / 2) problems.push(['rtl', 'the side bar is on the left']);
  }
  // 4. buttons on top of each other; only the part that can be seen counts (a card scrolled out of its box is hidden
  // by the box, not drawn over the next one)
  // the nearest parent that makes its own layer (z-index, opacity, transform, ...): what keeps a covered menu below
  const layer = (e) => {
    const chain = [];
    for (let up = e; up && up !== document.documentElement; up = up.parentElement) {
      const s = getComputedStyle(up);
      const why = [s.position !== 'static' && s.zIndex !== 'auto' && `z-index ${s.zIndex}`, Number(s.opacity) < 1 && 'opacity', s.transform !== 'none' && 'transform',
        s.filter !== 'none' && 'filter', s.backdropFilter && s.backdropFilter !== 'none' && 'backdrop-filter', s.isolation === 'isolate' && 'isolation',
        /paint|layout|strict|content/.test(s.contain) && `contain ${s.contain}`, s.willChange !== 'auto' && `will-change ${s.willChange}`].filter(Boolean);
      if (why.length) chain.push(`${up.tagName.toLowerCase()}.${String(up.className).slice(0, 40)} (${why.join(', ')})`);
    }
    return chain.length ? chain.join(' < ') : 'the page';
  };
  const seen = (e) => {
    const r = e.getBoundingClientRect();
    let box = { left: r.left, top: r.top, right: r.right, bottom: r.bottom };
    for (let up = e.parentElement; up && up !== document.documentElement; up = up.parentElement) {
      const s = getComputedStyle(up);
      if (!/auto|scroll|hidden|clip/.test(s.overflowX + s.overflowY)) continue;
      const c = up.getBoundingClientRect();
      box = { left: Math.max(box.left, c.left), top: Math.max(box.top, c.top), right: Math.min(box.right, c.right), bottom: Math.min(box.bottom, c.bottom) };
    }
    return box;
  };
  const hits = [...root.querySelectorAll('button,a[href],input,select,textarea,[role="button"],[role="switch"],[role="tab"],[role="menuitem"]')].filter(shown);
  for (let i = 0; i < hits.length; i++) {
    for (let j = i + 1; j < hits.length; j++) {
      const a = hits[i]; const b = hits[j];
      if (a.contains(b) || b.contains(a)) continue;
      const p = seen(a); const q = seen(b);
      const w = Math.min(p.right, q.right) - Math.max(p.left, q.left); const h = Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top);
      if (w <= 3 || h <= 3) continue;
      // which one is seen at the middle of the shared part: an open menu or list lying over the page is meant
      const top = document.elementFromPoint(Math.max(p.left, q.left) + w / 2, Math.max(p.top, q.top) + h / 2);
      const popup = (e) => e && e.closest('[role="menu"],[role="listbox"],[role="tooltip"],[role="dialog"],[role="alertdialog"]');
      const above = top && a.contains(top) ? a : top && b.contains(top) ? b : null;
      const below = above === a ? b : above === b ? a : null;
      if (above && popup(above) && popup(above) !== popup(below)) continue;
      problems.push(['overlap', `"${label(a)}" / "${label(b)}" (on top: ${above ? `"${label(above)}"` : top ? `${top.tagName.toLowerCase()}.${String(top.className).slice(0, 40)}` : 'nothing'}${below ? `; the one below is in the layers ${layer(below)}; the one on top in ${layer(above)}` : ''})`]);
    }
  }
  return { problems, dialog: root !== document.body };
}

// ── run ──
const report = {}; const errors = [];
async function openApp(browser, lang, opts = {}) {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, reducedMotion: 'reduce', bypassCSP: true, locale: lang, timezoneId: 'Europe/Berlin' });
  await ctx.addInitScript(({ lg, appLock }) => {
    localStorage.setItem('token', 'mock'); localStorage.setItem('username', 'tester');
    localStorage.setItem('starkllm_onboarding_done', 'true'); localStorage.setItem('starkllm_lucy_guide_done', '1');
    localStorage.setItem('ui_theme', 'dark'); localStorage.setItem('ui_theme_chosen', 'true');
    localStorage.setItem('starkllm_language', lg); localStorage.setItem('default_model', 'qwen3:8b');
    localStorage.setItem('starkllm_market_prices_consent', 'no');
    if (appLock) {
      const status = { kind: 'windows', available: 'available', enabled: true, minutes: 5, locked: false };
      window.starkllmDesktop = { ...(window.starkllmDesktop || {}), appLock: { status: async () => status, setEnabled: async () => status, setMinutes: async () => status } };
    }
  }, { lg: lang, appLock: !!opts.appLock });
  await ctx.route('**/*', async (route) => {
    const req = route.request(); const url = req.url(); const p = new URL(url).pathname;
    if (p.startsWith('/api/')) {
      let [status, body] = api(url, req.method());
      if (opts.emptyChat && p.includes('/chat/sessions/')) body = [];
      if (opts.emptyChat && p.includes('/chat/session/')) body = { chat_id: null, messages: [] };
      return route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) });
    }
    if (!url.startsWith('http://app.test')) return route.fulfill({ status: 404, body: '' });
    let f = path.join(DIST, p === '/' ? 'index.html' : decodeURIComponent(p));
    if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) f = path.join(DIST, 'index.html');
    return route.fulfill({ status: 200, contentType: MIME[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f) });
  });
  const page = await ctx.newPage();
  page.setDefaultTimeout(6000);
  page.on('pageerror', (e) => errors.push(`${lang}: ${e.message.split('\n')[0]}`));
  await page.goto('http://app.test/');
  await sleep(page, 1200);
  return { ctx, page };
}

const englishOf = (texts) => Object.entries(texts).filter(([k, v]) => v && v !== k && k.length >= 3).map(([k]) => k);
async function shoot(lang, name, page, english) {
  const file = path.join(OUT, lang, `${name}.png`);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  await page.screenshot({ path: file });
  const r = await page.evaluate(inspect, { lang, rtl: RTL.has(lang), english, data: DATA_TEXT });
  const uniq = [...new Map(r.problems.map((x) => [x.join('|'), x])).values()];
  (report[lang] ||= {})[name] = uniq;
}

// the lock page of the desktop app (desktop/hello-lock.html), with the texts of desktop/locales
const LOCK_KEYS = ['StarkLLM is locked', 'Your chats and documents stay hidden until you unlock.', 'Unlock with Windows Hello', 'Waiting for Windows Hello...', 'Not unlocked. Try again.'];
async function lockPage(browser, lang) {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, reducedMotion: 'reduce' });
  const d = (k) => (DESKTOP_TEXT[lang] && DESKTOP_TEXT[lang][k]) || k;
  const T = { lang, dir: RTL.has(lang) ? 'rtl' : 'ltr', title: d(LOCK_KEYS[0]), intro: d(LOCK_KEYS[1]), button: d(LOCK_KEYS[2]), waiting: d(LOCK_KEYS[3]), errors: { canceled: d(LOCK_KEYS[4]), failed: d(LOCK_KEYS[4]) } };
  await ctx.addInitScript((texts) => { window.helloLock = { onAsk: () => {}, texts: async () => texts, unlock: async () => 'canceled' }; }, T);
  await ctx.route('**/*', (route) => {
    const p = new URL(route.request().url()).pathname;
    const f = path.join(DESKTOP, p === '/' ? 'hello-lock.html' : decodeURIComponent(p));
    if (!f.startsWith(DESKTOP) || !fs.existsSync(f)) return route.fulfill({ status: 404, body: '' });
    return route.fulfill({ status: 200, contentType: MIME[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f) });
  });
  const page = await ctx.newPage();
  try {
    await page.goto('http://lock.test/'); await sleep(page, 600);
    await shoot(lang, 'app-lock-page', page, englishOf(DESKTOP_TEXT[lang]));
    if (lang !== 'en') for (const k of LOCK_KEYS) if (!DESKTOP_TEXT[lang][k]) (report[lang]['app-lock-page'] ||= []).push(['english', `desktop/locales/${lang}.json has no "${k}"`]);
  } catch (e) { errors.push(`${lang} app-lock-page: ${e.message.split('\n')[0]}`); }
  await ctx.close();
}

fs.rmSync(OUT, { recursive: true, force: true });
const browser = await chromium.launch();
for (const lang of LANGS) {
  const english = englishOf(APP_TEXT[lang]);
  for (const [name, go, opts = {}] of SCREENS) {
    if (WANTED.length && !WANTED.includes(name)) continue;
    const { ctx, page } = await openApp(browser, lang, opts);
    try {
      await go(page, lang);
      await sleep(page, 400);
    } catch (e) {
      const why = e.message.split('\n').filter((l) => /intercepts|outside of the viewport|not visible|not stable|resolved to|waiting for/.test(l)).slice(-3).map((l) => l.trim().slice(0, 160));
      (report[lang] ||= {})[name] = [['not-opened', [e.message.split('\n')[0].slice(0, 100), ...why].join(' | ')]];
      await page.screenshot({ path: path.join(OUT, lang, `${name}-NOT-OPENED.png`) }).catch(() => {});
      await ctx.close();
      continue;
    }
    await shoot(lang, name, page, english).catch((e) => errors.push(`${lang} ${name}: ${e.message.split('\n')[0]}`));
    await ctx.close();
  }
  if (!WANTED.length || WANTED.includes('app-lock-page')) await lockPage(browser, lang);
  const n = Object.values(report[lang] || {}).flat().length;
  console.log(`${lang}: ${Object.keys(report[lang] || {}).length} screens, ${n} findings`);
}
await browser.close();

// ── report ──
const lines = ['# UI smoke test of the 2.10 screens', '', `Languages: ${LANGS.join(', ')}. Screenshots: <lang>/<screen>.png.`, ''];
for (const lang of LANGS) {
  lines.push(`## ${lang}`, '');
  const screens = report[lang] || {};
  const found = Object.entries(screens).filter(([, p]) => p.length);
  if (!found.length) lines.push('No findings.', '');
  for (const [name, list] of found) {
    lines.push(`- **${name}**`);
    for (const [kind, what] of list.slice(0, 15)) lines.push(`  - ${kind}: ${what}`);
    if (list.length > 15) lines.push(`  - … ${list.length - 15} more`);
  }
  lines.push('');
}
if (errors.length) lines.push('## Script errors on the page', '', ...[...new Set(errors)].slice(0, 60).map((e) => `- ${e}`), '');
fs.mkdirSync(OUT, { recursive: true });
fs.writeFileSync(path.join(OUT, 'report.md'), lines.join('\n'));
fs.writeFileSync(path.join(OUT, 'report.json'), JSON.stringify({ report, errors }, null, 1));
console.log(lines.join('\n'));
