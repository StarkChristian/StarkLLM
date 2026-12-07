'use strict';
// shoot.js <outdir> <theme,theme,...> [scenes]: screenshots of the study build (127.0.0.1:8441) per theme, 1440x900.
// scenes: dash,chat,inbox,settings,fa  (mock data: the invented letters of the tour engine, copied)
const fs = require('fs'); const path = require('path');
const { chromium } = require('/home/modir/nightbuild/tour/tools/node_modules/playwright');
const HOME = process.env.HOME;
const [out, themesArg, scenesArg] = process.argv.slice(2);
const themes = themesArg.split(','); const scenes = (scenesArg || 'dash,chat,inbox,settings,fa').split(',');
fs.mkdirSync(out, { recursive: true });
const token = fs.readFileSync(HOME + '/theme-study/eng/token', 'utf8').trim();
const VAZIR = fs.readFileSync(HOME + '/docker-apps/cloud-vps/report-fa/vazirmatn-arabic-wght-normal.woff2').toString('base64');
const NAMES = { dark: 'Midnight Indigo', pink: 'Cyberpunk Rose', black: 'OLED Pitch Black', glass: 'Liquid Glass', emerald: 'Matrix Emerald', amber: 'Sunset Volcano',
  nord: 'Arctic Frost', light: 'Daylight Minimal', doodle: 'Doodle Chat', 'doodle-night': 'Doodle Night', flowers: 'Flower Meadow', matrix: 'Matrix Code', stars: 'Starry Night',
  midnight: /^\s*Midnight\s*Study/, daylight: /^\s*Daylight\s*Study/, oled: 'True Black', ember: 'Ember', fjord: 'Fjord', forest: 'Forest', paper: 'Paper', 'contrast-dark': 'High Contrast Dark',
  'contrast-light': 'High Contrast Light', rose: 'Rose Dusk', mist: 'Mist', 'doodle-plus': /^\s*Doodle\s*Study/ };
const log = (...a) => console.log(new Date().toISOString().slice(11, 19), ...a);

async function ctx(browser, theme, lang) {
  const c = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: lang === 'fa' ? 'fa-IR' : 'en-GB', timezoneId: 'Europe/Berlin', reducedMotion: 'reduce' });
  await c.addInitScript(({ token, theme, lang }) => {
    localStorage.setItem('starkllm_language', lang); localStorage.setItem('starkllm_onboarding_done', 'true');
    localStorage.setItem('token', token); localStorage.setItem('ui_theme', theme);
    localStorage.setItem('starkllm_lucy_guide_done', '1'); localStorage.setItem('starkllm_lucy_hidden', 'true');
  }, { token, theme, lang });
  // the scam warning line under the answer (document_checks.py gives it with the answer; the stored chat has none)
  await c.route('**/api/v1/chat/session/1', async (route) => {
    const r = await route.fetch(); const j = await r.json();
    for (const m of j.messages || []) if (m.role === 'assistant') m.warnings = [{ kind: 'scam_signs', file: 'Parcel-customs-fee.pdf', signs: ['payment_link', 'voucher_payment', 'foreign_account', 'urgency'] }];
    await route.fulfill({ response: r, json: j });
  });
  // the AI engine (Ollama) does not run on this server: the status says it does, as on a normal PC
  await c.route('**/api/v1/dashboard/system-status', (route) => route.fulfill({ json: {
    backend: { status: 'online', latency_ms: 1, error: null }, ollama: { status: 'online', latency_ms: 3, url: 'http://127.0.0.1:11434', error: null },
    text_model: { name: 'qwen2.5:7b', status: 'online', error: null }, embedding_model: { name: 'nomic-embed-text', status: 'online', error: null },
    available_models: ['qwen2.5:7b', 'nomic-embed-text'], protection: { enabled: true, locked: false } } }));
  const p = await c.newPage();
  p.on('pageerror', (e) => log('PAGEERROR', String(e).slice(0, 160)));
  await p.goto('http://127.0.0.1:8441/', { waitUntil: 'networkidle' });
  await p.addStyleTag({ content: `@font-face{font-family:"VazirStudy";src:url(data:font/woff2;base64,${VAZIR}) format("woff2");font-weight:100 900;}
    :root{--font-script:"VazirStudy";} *{caret-color:transparent!important}` });
  await p.waitForTimeout(2500);
  return { c, p };
}
async function shot(p, f) {
  await p.mouse.move(1435, 895);
  await p.evaluate(() => document.activeElement && document.activeElement.blur && document.activeElement.blur());
  await p.waitForTimeout(700);
  await p.screenshot({ path: f, type: 'png' });
  log('saved', path.basename(f));
}
async function nav(p, label) {
  await p.locator('aside button, aside a, nav button').filter({ hasText: new RegExp(`^\s*${label}`) }).first().click({ timeout: 8000 });
  await p.waitForTimeout(1500);
}
(async () => {
  const browser = await chromium.launch({ executablePath: HOME + '/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome' });
  for (const th of themes) {
    try {
      if (scenes.some((s) => s !== 'fa')) {
        const { c, p } = await ctx(browser, th, 'en');
        if (scenes.includes('dash')) await shot(p, `${out}/${th}-dash.png`);
        if (scenes.includes('chat')) {
          await nav(p, 'Chat');
          await p.locator('aside').getByText('Is the parcel letter genuine?').first().click({ timeout: 8000 });
          await p.waitForTimeout(2000);
          await shot(p, `${out}/${th}-chat.png`);
        }
        if (scenes.includes('inbox')) { await nav(p, 'Inbox'); await shot(p, `${out}/${th}-inbox.png`); }
        if (scenes.includes('deadl')) {
          // Inbox > Deadlines: the overdue ones first, in red
          await nav(p, 'Inbox');
          await p.locator('main button, [role=tab]').filter({ hasText: /^\s*Deadlines\s*\d*\s*$/ }).first().click({ timeout: 8000 });
          await p.waitForTimeout(1500);
          await shot(p, `${out}/${th}-deadl.png`);
        }
        if (scenes.includes('settings')) {
          await nav(p, 'Settings');
          await p.locator('button').filter({ hasText: /^\s*Appearance\s*$/ }).first().click({ timeout: 8000 });
          await p.waitForTimeout(1000);
          const card = p.locator('button, [role=button], [role=radio]').filter({ hasText: NAMES[th] || th }).first();
          if (await card.count()) await card.evaluate((e) => e.scrollIntoView({ block: 'center' }));
          await p.waitForTimeout(800);
          await shot(p, `${out}/${th}-settings.png`);
        }
        await c.close();
      }
      if (scenes.includes('fa')) {
        const { c, p } = await ctx(browser, th, 'fa');
        await shot(p, `${out}/${th}-fa.png`);
        await c.close();
      }
    } catch (e) { log('FAIL', th, String(e).slice(0, 200)); }
  }
  await browser.close();
})();
