// Try the n8n tutor (n8n-tutor-core.js) outside the app: a real Chromium (Playwright) and a real n8n, with the same
// runner, plan, data file and page scripts as the app window. A click is a real mouse click at the middle of the
// element and typing is inserted text, like webtask.js does it. For development and for checking a new n8n version;
// not part of the app.
//
//   node tools/n8n-tutor-try.js --n8n http://127.0.0.1:5678 [--time 07:00] [--url https://www.tagesschau.de/xml/rss2/]
//        [--name "Morning news"] [--lang de] [--state storage.json] [--chromium /path/to/chrome] [--shots DIR]
//
// Needs the npm package "playwright" where Node can find it (NODE_PATH). --state: a Playwright storage state of a
// browser that is signed in to that n8n (made by the person who runs this); without it n8n shows its sign-in, and the
// tutor stops there as in the app when the user does not sign in. Nothing is switched on in n8n.
const path = require('path');
const { runTutor } = require('../n8n-tutor-core');
const { PAGE_SCRIPT } = require('../webtask-page');
const { TUTOR_SCRIPT } = require('../n8n-tutor-page');

function arg(name, dflt) {
  const i = process.argv.indexOf(`--${name}`);
  if (i < 0) return dflt;
  const v = process.argv[i + 1];
  return v === undefined || v.startsWith('--') ? true : v;
}

async function main() {
  const { chromium } = require('playwright');
  const base = new URL(arg('n8n', 'http://127.0.0.1:5678')).origin;
  const launch = { headless: true };
  if (arg('chromium')) launch.executablePath = arg('chromium');
  const br = await chromium.launch(launch);
  const ctx = await br.newContext({ viewport: { width: 1400, height: 900 }, locale: 'en-US', ...(arg('state') ? { storageState: arg('state') } : {}) });
  const page = await ctx.newPage();
  const shots = arg('shots', '');
  let shot = 0;
  const look = async (expr) => {
    await page.evaluate(PAGE_SCRIPT);
    await page.evaluate(TUTOR_SCRIPT);
    return page.evaluate(expr);
  };
  const json = (x) => JSON.stringify(x === undefined ? null : x);
  const settle = () => page.waitForTimeout(600);
  const driver = {
    async open(url) { await page.goto(url, { waitUntil: 'domcontentloaded' }); await page.waitForTimeout(1500); },
    url: async () => page.url(),
    state: (signinId) => look(`window.__starkllmTutor.state(${json(signinId)})`),
    find: (target, text) => look(`window.__starkllmTutor.find(${json(target)}, ${json(text)})`),
    count: async (target, text) => Number(await look(`window.__starkllmTutor.count(${json(target)}, ${json(text)})`)) || 0,
    text: async (target, text) => String((await look(`window.__starkllmTutor.text(${json(target)}, ${json(text)})`)) || ''),
    async click(n) {
      const r = await page.evaluate(`window.__starkllm.rect(${Number(n)})`);
      if (!r) throw new Error('the element is no longer on the page');
      await page.mouse.move(r.x, r.y, { steps: 5 });
      await page.mouse.click(r.x, r.y);
      await settle();
      return { done: true };
    },
    async type(n, value, enter) {
      const info = await page.evaluate(`window.__starkllm.focusField(${Number(n)})`);
      if (!info) throw new Error('the field is no longer on the page');
      await page.keyboard.insertText(String(value));
      if (enter) await page.keyboard.press('Enter');
      await settle();
      return info;
    },
  };
  const tutor = { template: 'news_text', base, values: { time: arg('time', '07:00'), url: arg('url', 'https://www.tagesschau.de/xml/rss2/'), name: arg('name', '') } };
  const r = await runTutor({
    tutor, localTool: base, lang: arg('lang', 'en'), page: driver, pace: 0,
    ask: async (q) => { console.log(`[asks the user: ${q.type}] ${q.text}`); return { ok: false }; },
    emit: async (e) => {
      if (e.type === 'step' && e.detail) console.log(`- ${e.detail}`);
      else if (e.type !== 'step') console.log(`[${e.type}] ${e.text || ''}`);
      if (shots && e.type !== 'stopped') await page.screenshot({ path: path.join(shots, `tutor-${String(++shot).padStart(2, '0')}.png`) }).catch(() => {});
    },
  });
  console.log(`status: ${r.status}`);
  await br.close();
  process.exitCode = r.status === 'done' ? 0 : 1;
}

main().catch((e) => { console.error(e); process.exit(2); });
