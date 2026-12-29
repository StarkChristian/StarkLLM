// The app for the browser checks (a11y-check.mjs, theme-contrast.mjs): dist/ served with made-up answers for the /api
// calls (no backend, no model), and the ways to the pages, settings sections and dialogs.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const HERE = path.dirname(fileURLToPath(import.meta.url));
const MIME = { '.js': 'text/javascript', '.css': 'text/css', '.html': 'text/html', '.svg': 'image/svg+xml', '.png': 'image/png', '.json': 'application/json', '.ico': 'image/x-icon', '.woff2': 'font/woff2', '.webp': 'image/webp', '.jpg': 'image/jpeg' };
// a text in the given language, for finding a button by its name when the app is not in English
export const translator = (lang) => {
  const dict = lang === 'en' ? {} : JSON.parse(fs.readFileSync(path.join(HERE, '..', 'src', 'i18n', `${lang}.json`), 'utf8'));
  return (text) => dict[text] || text;
};

// ── made-up backend ──
const now = new Date().toISOString();
const today = now.slice(0, 10);
const inDays = (n) => new Date(Date.now() + n * 86400000).toISOString().slice(0, 10);
const workspaces = [{ id: 1, name: 'Letters', description: '' }, { id: 2, name: 'Tax 2026', description: '' }];
const chats = [
  { id: 11, title: 'What does the letter say?', created_at: now, updated_at: now },
  { id: 12, title: 'Insurance renewal', created_at: now, updated_at: now, is_pinned: true },
];
const session = {
  chat_id: 11, title: chats[0].title, messages: [
    { id: 101, role: 'user', content: 'What does the letter say?', timestamp: now },
    { id: 102, role: 'assistant', content: 'According to [letter-en.png], the letter asks you to **renew the contract** by 15 December.\n\n- Amount: 120 EUR\n- Customer number: K-123', timestamp: now, sources: { ws: ['letter-en.png (Photo, read from the image)', 'letter-en.png (Page 1)'], kb: [], used: true, mode: 'documents' } },
  ],
};
const fact = (value, text = value) => ({ value, page: 1, text });
const letter = (id, status, extra = {}) => ({
  scope: 'ws', id, workspace_id: 1, workspace: 'Letters', filename: `letter-${id}.png`, file_type: 'png', status, added: now,
  facts: {
    type: fact('invoice', 'Invoice'), sender: fact('Stadtwerke Aachen'), date: fact(inDays(-3)),
    references: [{ kind: 'customer', ...fact('K-123') }], amounts: [fact('120,00 EUR')],
    accounts: [{ kind: 'iban', ...fact('DE02 1203 0000 0000 2020 51') }],
    dates: [{ kind: 'payment', ...fact(inDays(17)), amount: '120,00 EUR' }],
  },
  ...extra,
});
const inbox = {
  today, new_count: 1,
  documents: [letter(5, 'new'), letter(6, 'done', { suspicious: true })],
  cases: [{ key: 'stadtwerke', name: 'Stadtwerke Aachen', documents: [{ scope: 'ws', id: 5 }, { scope: 'ws', id: 6 }], references: [{ kind: 'customer', value: 'K-123' }], suspicious: 1, next: { kind: 'payment', value: inDays(17), amount: '120,00 EUR' } }],
};
const deadlines = [{ key: 'd1', kind: 'payment', value: inDays(17), amount: '120,00 EUR', scope: 'ws', document_id: 5, workspace_id: 1, filename: 'letter-5.png', title: 'Stadtwerke invoice', page: 1, text: inDays(17) }];
const models = [{ name: 'qwen3:8b', size: 5200000000, modified_at: now, details: { parameter_size: '8B', family: 'qwen3' } }];

export function api(url, method) {
  const u = new URL(url); const p = u.pathname;
  if (method !== 'GET') return {};
  if (p.endsWith('/auth/me')) return { username: 'tester', default_model: 'qwen3:8b' };
  if (p.endsWith('/workspaces/')) return workspaces;
  if (p.includes('/chat/sessions/')) return chats;
  if (p.includes('/chat/session/')) return session;
  if (p.includes('/chat/folders/')) return [];
  if (p.endsWith('/chat/models')) return { models: models.map((m) => m.name), default: 'qwen3:8b' };
  if (p.endsWith('/chat/models/detailed')) return { models };
  if (p.endsWith('/chat/models/catalog')) return { models: [{ name: 'llama3.2:3b', description: 'Small and quick', size: '2.0 GB', tags: ['fast'] }] };
  if (p.includes('/system-status')) return { ollama: { status: 'online', latency_ms: 14 }, text_model: { status: 'online', name: 'qwen3:8b' }, embedding_model: { status: 'missing' }, available_models: ['qwen3:8b', 'llama3.2:3b'] };
  if (p.includes('/crypto-prices')) return { bitcoin: { usd: 91234.5, usd_24h_change: 1.8 } };
  if (p.includes('/market-prices')) return { chart: { result: [{ meta: { regularMarketPrice: 74.2, chartPreviousClose: 73.9 } }] } };
  if (p.endsWith('/dashboard/inbox')) return inbox;
  if (p.endsWith('/dashboard/deadlines')) return { today, deadlines, items: deadlines };
  if (p.endsWith('/version')) return { version: '2.7.0' };
  if (p.includes('/privacy/network-log')) return { entries: [{ time: now, host: 'example.org', outcome: 'blocked', reason: 'offline', source: 'engine' }], status: 'ok', features: {} };
  if (p.includes('/count')) return { count: 0 };
  if (p.includes('/documents/1') && !p.includes('/documents/1/')) return [{ id: 5, filename: 'letter-5.png', status: 'indexed', file_type: 'png', created_at: now, chunk_count: 3 }];
  return [];
}

// ── the ways to the pages ──
// Each step: a name, and how to get there from a freshly loaded app (dashboard).
export const nav = (name) => async (page) => { await page.getByRole('button', { name, exact: true }).first().click(); };
export const clickTitle = (title) => async (page) => { await page.locator(`[title="${title}"], [aria-label="${title}"]`).first().click(); };
// Settings: [page of the list, panel opened from it] (utils/settingsPages.js)
export const SETTINGS = [
  ['Look and language'], ['Look and language', 'Languages'], ['Look and language', 'Keyboard Shortcuts'],
  ['Answers and AI model'], ['Answers and AI model', 'About you and how to answer'], ['Answers and AI model', 'Instructions for this workspace'],
  ['Documents and letters'], ['Documents and letters', 'Reading photos and scans'], ['Documents and letters', 'Knowledge Base'], ['Documents and letters', 'Document search'],
  ['Privacy and permissions'], ['Protection and backup'], ['Protection and backup', 'Protection'], ['Protection and backup', 'Backup & Restore'],
  ['Apps and tools'], ['Apps and tools', 'Local Tools'], ['Apps and tools', 'Other apps'], ['Updates and about'],
];
export const openSettings = async (page, name, panel) => {
  await nav('Settings')(page); await page.waitForTimeout(400);
  await page.locator('nav.settings-list').getByRole('button', { name, exact: true }).click();
  if (panel) await page.locator('main button[data-row]').filter({ hasText: panel }).first().click();
};
// the help centre and the guided tour (2.8.1): checked in every theme, below
export const openHelp = async (page) => { await page.keyboard.press('F1'); await page.getByRole('dialog', { name: 'Help centre' }).waitFor(); };
export const HELP_VIEWS = [
  ['help/centre', openHelp],
  ['help/article', async (page) => { await openHelp(page); await page.getByRole('dialog', { name: 'Help centre' }).getByRole('button', { name: /^Backup/ }).first().click(); await page.locator('#help-article-title').waitFor(); }],
  ['help/search', async (page) => { await openHelp(page); await page.getByRole('searchbox', { name: 'Search help' }).fill('zzzz'); }],
  ['tour', async (page) => { await openHelp(page); await page.getByRole('button', { name: 'Start the tour again' }).click(); await page.locator('#tour-title').waitFor(); }],
  ['lucy/welcome', async (page) => { await page.evaluate(() => localStorage.setItem('starkllm_lucy_welcome', 'ready')); await page.reload(); await page.getByRole('button', { name: 'Got it' }).waitFor(); }],
  ['tour/privacy-step', async (page) => { await openHelp(page); await page.getByRole('button', { name: 'Start the tour again' }).click(); for (let i = 0; i < 3; i++) await page.getByRole('button', { name: 'Next' }).click(); }],
];
// "Report this answer" (ReportAnswer.jsx): the flag under the saved answer, a reason chosen so the button is enabled
export const openReport = async (page, tr = (text) => text) => {
  await nav(tr('Chat'))(page); await page.waitForTimeout(800);
  await page.locator(`button[aria-label="${tr('Report this answer')}"]`).first().click();
  const dialog = page.getByRole('dialog', { name: tr('Report this answer') });
  await dialog.waitFor();
  await dialog.getByRole('radio', { name: tr('Wrong or misleading') }).check();
};
// the dialogs saved as pictures with A11Y_SCREENS, for a look before merge (the PR template's screenshot)
// "What else can I do?" (WhatElse.jsx): the start page of the help centre, opened by the "?" of the sidebar (F1 opens
// the article of the page on screen instead)
export const openWhatElse = async (page, tr = (text) => text) => {
  await page.locator('[data-help-open]').click();
  await page.getByRole('dialog', { name: tr('Help centre') }).getByRole('heading', { name: tr('What else can I do?') }).waitFor();
};
// opts: dist (the build), language, onboarding (the first start), context (options of the browser context), storage
// (more localStorage entries), api (answers instead of api() for some calls: (url, method) => body, { status, body }
// or undefined), init ([function, argument]: one more script that runs before the app, e.g. a stand-in desktop bridge),
// onError (called with each error of the page)
export async function openApp(browser, theme, name, opts = {}) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce', bypassCSP: true, ...opts.context });
  await ctx.addInitScript(({ th, onboarded, lang, extra }) => {
    localStorage.setItem('token', 'mock');
    localStorage.setItem('username', 'tester');
    if (onboarded) localStorage.setItem('starkllm_onboarding_done', 'true');
    localStorage.setItem('ui_theme', th);
    localStorage.setItem('ui_theme_chosen', 'true'); // the theme under test is a deliberate choice, so the one-time move to Doodle Night leaves it alone
    localStorage.setItem('starkllm_language', lang);
    localStorage.setItem('starkllm_market_prices_consent', 'yes');
    localStorage.setItem('default_model', 'qwen3:8b');
    if (onboarded) localStorage.setItem('starkllm_lucy_guide_done', '1');
    for (const [k, v] of Object.entries(extra)) localStorage.setItem(k, v);
  }, { th: theme, onboarded: !opts.onboarding, lang: opts.language || 'en', extra: opts.storage || {} });
  if (opts.init) await ctx.addInitScript(...opts.init);
  await ctx.route('**/*', async (route) => {
    const req = route.request(); const url = req.url(); const p = new URL(url).pathname;
    if (p.startsWith('/api/')) {
      const own = opts.api && opts.api(url, req.method());
      if (own && own.status) return route.fulfill({ status: own.status, contentType: 'application/json', body: JSON.stringify(own.body ?? {}) });
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(own ?? api(url, req.method())) });
    }
    if (!url.startsWith('http://app.test')) return route.fulfill({ status: 404, body: '' });
    let f = path.join(opts.dist, p === '/' ? 'index.html' : decodeURIComponent(p));
    if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) f = path.join(opts.dist, 'index.html');
    return route.fulfill({ status: 200, contentType: MIME[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f) });
  });
  const page = await ctx.newPage();
  page.setDefaultTimeout(8000);
  page.on('pageerror', (e) => opts.onError && opts.onError(`${theme} ${name}: ${e.message}`));
  await page.goto('http://app.test/');
  await page.waitForTimeout(1200);
  return { ctx, page };
}
