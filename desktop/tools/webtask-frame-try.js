// Try the frame around the page while the AI works (webtask-frame.js, webtask.js) in real Electron: a web task with a
// stand-in for the local AI model on an invented page that is answered here (no internet). On a PC or under Xvfb:
//   xvfb-run -a -s "-screen 0 1280x1000x24" electron tools/webtask-frame-try.js
// SHOT_DIR=folder saves pictures of the screen; TRY_LANG=fa, TRY_DARK=1 and TRY_WIDTH=560 change how it looks.
// TRY_HOLD=60: the AI "thinks" for 60 seconds, so a person can click, type, scroll, touch and drag in the page by hand;
// nothing of it may reach the page (do not use Esc or "Take over" meanwhile).
// TRY_OPAQUE=1: the shield is not see-through, the page must stay in sight without it.
// TRY_CLICK=program: a program that clicks with the real mouse at the screen point it gets ("x y"); then the user's
// clicks are real ones. Prints "CHECK <name> ok|FAILED <detail>" per check; exits with 1 when a check failed.
const { app, ipcMain, BrowserWindow, WebContentsView, session, desktopCapturer, nativeTheme, screen } = require('electron');
const http = require('http');
const { execFileSync } = require('child_process');
const os = require('os');
const path = require('path');
const fs = require('fs');

const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'frame-try-'));
app.setPath('userData', dir);
const LANG = process.env.TRY_LANG || 'en';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let failed = 0;
function check(name, ok, detail = '') {
  if (!ok) failed++;
  console.log(`CHECK ${name} ${ok ? 'ok' : `FAILED ${detail}`}`);
}
async function until(fn, ms = 20000) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    try { if (await fn()) return true; } catch { /* not yet */ }
    await sleep(50);
  }
  return false;
}

// an invented shop: it counts what reaches it
const PAGE = `<!doctype html><meta charset="utf-8"><title>Garden shop</title>
<body style="font:16px sans-serif;margin:32px;background:#fff;color:#222"><h1>Garden shop</h1>
<p>Everything for the garden. Orders arrive in two days.</p>
<p><label>Search <input id="q" style="font:inherit;padding:6px"></label> <button id="find">Find</button> <button id="more">Delivery</button></p>
<p><label>Sort <select id="sort"><option>Name</option><option>Price</option></select></label></p>
<div style="height:900px;background:linear-gradient(#eef6ee,#cfe6cf);margin:16px 0"></div>
<p><button id="far">Show opening hours</button></p><div style="height:600px"></div>
<script>window.seen=[];for(const n of ['mousedown','wheel','keydown','input','change'])addEventListener(n,e=>seen.push(n+' '+(e.target.id||e.target.tagName)+(e.key?' '+e.key:'')),true);
addEventListener('mousedown',e=>{const r=e.target.getBoundingClientRect();window.last={x:e.clientX,y:e.clientY,inside:e.clientX>=r.left&&e.clientX<=r.right&&e.clientY>=r.top&&e.clientY<=r.bottom,id:e.target.id}},true);</script>`;

// the stand-in model: the next step is the one put into "next"; it thinks until there is one
let next = [];
function model() {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      let body = '';
      req.on('data', (c) => { body += c; });
      req.on('end', async () => {
        if (!req.url.endsWith('/chat')) { res.writeHead(200, { 'Content-Type': 'application/json' }); return res.end('{}'); } // what the model is, asked before the task
        const messages = JSON.parse(body || '{}').messages || [];
        const prompt = String((messages[messages.length - 1] || {}).content || '');
        while (!next.length) await sleep(50);
        const step = next.shift();
        const m = step.label && prompt.match(new RegExp(`\\[(\\d+)\\] \\w+ "[^"]*${step.label}[^"]*"`, 'i'));
        const call = { name: step.name, arguments: { ...step.args, ...(m ? { element: Number(m[1]) } : {}) } };
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ message: { role: 'assistant', content: '', tool_calls: [{ function: call }] } }));
      });
    });
    server.listen(0, '127.0.0.1', () => resolve(server));
  });
}

app.on('window-all-closed', () => {}); // the window is closed and opened again below
app.whenReady().then(async () => {
  const server = await model();
  process.env.STARKLLM_OLLAMA_URL = `http://127.0.0.1:${server.address().port}`;
  require('../netguard').initShared(dir);
  require('../i18n').setLanguage(LANG);
  if (process.env.TRY_OPAQUE) { const set = WebContentsView.prototype.setBackgroundColor; WebContentsView.prototype.setBackgroundColor = function () { return set.call(this, '#ffffffff'); }; }
  nativeTheme.themeSource = process.env.TRY_DARK ? 'dark' : 'light';
  const webtask = require('../webtask');
  const handlers = {};
  webtask.register({ handle: (ch, fn) => { handlers[ch] = fn; } }, { fromApp: () => true, log: () => {} });
  webtask.setAccount('tester');
  session.fromPartition(webtask.PARTITION).protocol.handle('https', () => new Response(PAGE, { headers: { 'Content-Type': 'text/html' } }));

  const events = [];
  const sender = { isDestroyed: () => false, getOwnerBrowserWindow: () => null, send: (_ch, e) => events.push(e) };
  const call = (name, ...args) => handlers[name]({ sender }, ...args);
  const win = () => BrowserWindow.getAllWindows().find((w) => !w.isDestroyed());
  const kids = () => win().contentView.children;
  const isShield = (v) => /webtask-overlay/.test(v.webContents.getURL());
  const page = () => kids().find((v) => !isShield(v));
  const shield = () => kids().find((v) => isShield(v) && v.getBounds().width > 8); // over the page
  const inBar = (js) => win().webContents.executeJavaScript(js);
  const inPage = (js) => page().webContents.executeJavaScript(js);
  const mode = () => inBar("document.getElementById('aiFrame').classList.contains('hide') ? 'off' : document.getElementById('aiFrame').classList.contains('user') ? 'user' : 'working'");
  const steps = (action) => events.filter((e) => e.type === 'step' && e.action === action).length;
  const reached = (action, n = 1) => until(() => steps(action) >= n);
  const thinking = async () => { await sleep(400); };
  const keyTo = (wc, keyCode) => { wc.sendInputEvent({ type: 'keyDown', keyCode }); wc.sendInputEvent({ type: 'char', keyCode }); wc.sendInputEvent({ type: 'keyUp', keyCode }); };
  const mouseTo = (wc, x, y) => { wc.sendInputEvent({ type: 'mouseDown', x, y, button: 'left', clickCount: 1 }); wc.sendInputEvent({ type: 'mouseUp', x, y, button: 'left', clickCount: 1 }); };
  const shot = async (name) => {
    if (!process.env.SHOT_DIR) return;
    const d = screen.getPrimaryDisplay().size;
    const s = await desktopCapturer.getSources({ types: ['screen'], thumbnailSize: d });
    fs.writeFileSync(path.join(process.env.SHOT_DIR, name), s[0].thumbnail.toPNG());
  };
  const start = async () => {
    events.length = 0;
    const r = await call('webtask:start', { task: 'Find the opening hours', model: 'stand-in', language: LANG });
    if (!r.ok) throw new Error(JSON.stringify(r));
    next.push({ name: 'open_url', args: { url: 'https://garden.example/' } });
    await until(() => page());
    if (process.env.TRY_WIDTH) win().setContentSize(Number(process.env.TRY_WIDTH), 800);
    await reached('open');
    await thinking();
  };
  // the tip of the AI's pointer in the window, or null
  const tip = () => shield().webContents.executeJavaScript("(() => { const p = document.getElementById('pointer'); if (p.classList.contains('hide')) return null; const r = p.getBoundingClientRect(); return { x: r.left, y: r.top }; })()");
  const boxOf = (id) => inPage(`(() => { const r = document.getElementById('${id}').getBoundingClientRect(); return { l: r.left, t: r.top, r: r.right, b: r.bottom }; })()`);
  const pointsAt = async (id) => {
    await sleep(100);
    const [p, b, z] = [await tip(), await boxOf(id), page().webContents.getZoomFactor()];
    return { ok: Boolean(p) && p.x >= b.l * z && p.x <= b.r * z && p.y >= b.t * z && p.y <= b.b * z, detail: JSON.stringify({ p, b, z }) };
  };
  const checkPointer = async (name, id) => { const r = await pointsAt(id); check(`the pointer is inside ${name}`, r.ok, r.detail); };
  const onClick = async () => { const l = await inPage('last'); const p = await tip(); const z = page().webContents.getZoomFactor(); return { ok: Boolean(p) && Math.abs(p.x - l.x * z) <= 1 && Math.abs(p.y - l.y * z) <= 1, detail: JSON.stringify({ l, p, z }) }; };
  const ended = () => until(() => events.some((e) => e.type === 'ended'));

  try {
    if (process.env.TRY_OPAQUE) {
      await start();
      await sleep(1000);
      check('not see-through: only the page, with its frame', kids().length === 1 && await mode() === 'working', `${kids().length} ${await mode()}`);
      await inPage('seen.length = 0; 1');
      const c = win().getContentBounds();
      const at = page().getBounds();
      if (process.env.TRY_CLICK) execFileSync(process.env.TRY_CLICK, [String(c.x + at.x + 60), String(c.y + at.y + 60)]);
      page().webContents.focus();
      keyTo(page().webContents, 'x');
      await sleep(400);
      check('the click and the key did not reach the page', !/mousedown|keydown/.test(await inPage('seen.join()')), await inPage('seen.join()'));
      check('the strip asks', await inBar("document.getElementById('aiStrip').classList.contains('nudge')"));
      next.push({ name: 'click', label: 'Find', args: {} });
      await reached('click');
      check('the task clicks', await inPage("last && last.id === 'find' && last.inside"), JSON.stringify(await inPage('last')));
      await shot('8-not-see-through.png');
      keyTo(page().webContents, 'Escape');
      check('Esc takes over', await until(async () => await mode() === 'user', 3000));
      await call('webtask:stop');
      next.push({ name: 'finish', args: { answer: 'x' } });
      await ended();
      check('stopped: no frame', await mode() === 'off');
      console.log(`RESULT ${failed ? `${failed} failed` : 'all ok'}`);
      return app.exit(failed ? 1 : 0);
    }
    // ── working ──
    await start();
    await until(() => shield(), 5000);
    check('working: frame and shield', await mode() === 'working' && Boolean(shield()), await mode());
    const b = page().getBounds();
    const size = win().getContentSize();
    const ring = await inBar("(() => { const r = document.getElementById('aiFrame').getBoundingClientRect(); return { x: r.left, y: r.top, r: r.right, b: r.bottom }; })()");
    check('the frame is around the page', ring.x === b.x - 8 && ring.y === b.y - 8 && ring.r === b.x + b.width + 8 && ring.b === b.y + b.height + 8, JSON.stringify({ ring, b, size }));
    check('the shield covers the page exactly', JSON.stringify(shield().getBounds()) === JSON.stringify(b), JSON.stringify(shield().getBounds()));
    check('nothing of it is in the page', await inPage("!document.documentElement.outerHTML.includes('aiFrame') && document.styleSheets.length === 0"));
    await shot('1-working.png');

    if (process.env.TRY_HOLD) {
      await inPage('seen.length = 0; 1');
      console.log(`HOLD ${process.env.TRY_HOLD} s: click, type, scroll, touch and drag in the page now`);
      await sleep(Number(process.env.TRY_HOLD) * 1000);
      check('by hand: nothing reached the page', (await inPage('seen.join()')) === '' && await inPage('scrollY') === 0, await inPage('seen.join()'));
    }

    // ── the user's clicks and keys do not reach the page, the task's do ──
    await inPage('seen.length = 0; document.activeElement.blur(); 1');
    page().webContents.focus();
    keyTo(page().webContents, 'x');
    mouseTo(shield().webContents, 200, 120);
    if (process.env.TRY_CLICK) {
      const c = win().getContentBounds();
      for (const dx of [80, 200, 400]) execFileSync(process.env.TRY_CLICK, [String(c.x + b.x + dx), String(c.y + b.y + 120)]);
      await sleep(300);
    }
    await until(() => inBar("document.getElementById('aiStrip').classList.contains('nudge')"), 3000);
    check('a click asks "take over?"', await inBar("document.getElementById('aiStrip').classList.contains('nudge')"));
    await shot('2-nudge.png');
    check('the user\'s click and key did not reach the page', (await inPage('seen.join()')) === '', await inPage('seen.join()'));
    next.push({ name: 'type_text', label: 'Search', args: { text: 'spade', press_enter: true } });
    await until(() => shield().webContents.executeJavaScript("document.getElementById('pointer').classList.contains('typing')"), 5000);
    await checkPointer('the field while the AI types', 'q');
    await shot('6-typing.png');
    await reached('type');
    const typed = await inPage("document.getElementById('q').value + '|' + seen.join()");
    check('the task types, with Enter, under the shield', typed.startsWith('spade|') && /keydown q Enter/.test(typed), typed);
    next.push({ name: 'click', label: 'Find', args: {} });
    await reached('click');
    { const r = await onClick(); check('the pointer is where the click was', r.ok, r.detail); }
    await checkPointer('the button', 'find');
    await shot('7-clicked.png');
    check('the task clicks under the shield, inside the element', await inPage("last && last.id === 'find' && last.inside"), JSON.stringify(await inPage('last')));
    next.push({ name: 'select_option', label: 'Sort', args: { option: 'Price' } });
    await reached('select');
    await checkPointer('the list', 'sort');
    check('the task selects', await inPage("document.getElementById('sort').value") === 'Price');
    page().webContents.setZoomFactor(1.5);
    next.push({ name: 'scroll', args: { direction: 'down' } });
    await reached('scroll');
    next.push({ name: 'click', label: 'opening hours', args: {} });
    await reached('click', 2);
    check('after scrolling, at 150 % zoom: the click is inside the element', await inPage("last && last.id === 'far' && last.inside"), JSON.stringify(await inPage('last')));
    { const r = await onClick(); check('the pointer is where the click was, scrolled and zoomed', r.ok, r.detail); }
    await checkPointer('the button, scrolled and zoomed', 'far');
    page().webContents.setZoomFactor(1);
    await inPage("document.documentElement.dir = 'rtl'; document.getElementById('far').style.marginInlineEnd = '300px'; 1");
    next.push({ name: 'click', label: 'opening hours', args: {} });
    await reached('click', 3);
    { const r = await onClick(); check('the pointer is where the click was, right to left', r.ok, r.detail); }
    await checkPointer('the button, right to left', 'far');
    await inPage("scrollTo(0, 0); document.body.insertAdjacentHTML('beforeend', '<div id=cover style=\"position:fixed;inset:0;background:#fffc\"></div>'); 1");
    next.push({ name: 'read_page', args: {} }); // the AI looks at the page again
    await reached('read');
    next.push({ name: 'click', label: 'Delivery', args: {} });
    await reached('click', 4);
    check('something covers the button: no pointer', await tip() === null, JSON.stringify(await tip()));
    await inPage("document.getElementById('cover').remove(); document.documentElement.dir = ''; 1");
    check('no layout jump between the steps', JSON.stringify(page().getBounds()) === JSON.stringify(b));

    // ── the keyboard: Tab goes to the strip, Esc takes over ──
    await inPage('scrollTo(0, 0); 1');
    next.push({ name: 'read_page', args: {} });
    await reached('read', 2);
    await thinking();
    page().webContents.focus();
    keyTo(page().webContents, 'Tab');
    check('Tab goes to "Take over"', await until(() => inBar("document.activeElement.id === 'aiTake'"), 3000), await inBar('document.activeElement.id'));
    keyTo(page().webContents, 'Escape');
    check('Esc: your turn, no shield', await until(async () => await mode() === 'user' && !shield(), 3000), await mode());
    check('the page did not jump', JSON.stringify(page().getBounds()) === JSON.stringify(b));
    await sleep(300);
    await shot('3-your-turn.png');
    await inPage('seen.length = 0; 1');
    keyTo(page().webContents, 'x');
    mouseTo(page().webContents, 60, 60);
    await sleep(300);
    check('your turn: clicks and keys reach the page', /keydown/.test(await inPage('seen.join()')) && /mousedown/.test(await inPage('seen.join()')), await inPage('seen.join()'));
    // a step the model chose before "Take over" is not done after it
    const before = steps('click');
    await inPage('seen.length = 0; 1');
    next.push({ name: 'click', label: 'Find', args: {} });
    await until(() => events.some((e) => e.type === 'paused'));
    check('a step chosen before "Take over" is not done after it', steps('click') === before && (await inPage('seen.join()')) === '', await inPage('seen.join()'));
    ipcMain.emit('webbar:act', { sender: win().webContents }, 'task-hand-back', {});
    check('handed back: working again', await until(async () => await mode() === 'working' && Boolean(shield()), 3000));

    // ── the task asks ──
    next.push({ name: 'ask_user', args: { question: 'Which shop do you mean?' } });
    await until(() => events.some((e) => e.type === 'ask'));
    check('a question: your turn, no shield', await until(async () => await mode() === 'user' && !shield(), 3000));
    await shot('4-question.png');
    await call('webtask:reply', events.find((e) => e.type === 'ask').qid, { ok: true, text: 'the first' });
    check('answered: working again', await until(async () => await mode() === 'working' && Boolean(shield()), 3000));

    // ── another tab ──
    ipcMain.emit('webbar:open', { sender: win().webContents }, 'other.example', true);
    next.push({ name: 'go_back', args: {} });
    check('another tab: no frame, no shield', await until(async () => kids().filter((v) => !isShield(v)).length === 2 && await mode() === 'off' && !shield(), 25000), await mode());
    ipcMain.emit('webbar:act', { sender: win().webContents }, 'next-tab', {});
    check('back in the tab of the task: your turn', await until(async () => await mode() === 'user', 5000), await mode());
    await call('webtask:resume');

    // ── the page crashes ──
    await until(async () => await mode() === 'working');
    const taskPage = kids().find((v) => v.getVisible() && !isShield(v));
    taskPage.webContents.forcefullyCrashRenderer();
    check('the page crashed: no frame, no shield', await until(async () => await mode() === 'off' && !shield(), 5000), await mode());
    taskPage.webContents.reload();
    check('the page is there again: working', await until(async () => await mode() === 'working' && Boolean(shield()), 8000), await mode());

    // ── the shield crashes: the page is free ──
    shield().webContents.forcefullyCrashRenderer();
    check('the shield crashed: the page is free', await until(() => !shield(), 5000));

    // ── the end ──
    next.push({ name: 'finish', args: { answer: 'done' } });
    await ended();
    check('finished: no frame, no shield, the whole page again', await until(async () => await mode() === 'off' && !shield() && taskPage.getBounds().x === 0, 3000), JSON.stringify(taskPage.getBounds()));
    await sleep(300);
    await shot('5-finished.png');

    // ── stop ──
    win().close();
    await until(() => !win());
    await start();
    ipcMain.emit('webbar:act', { sender: win().webContents }, 'task-stop', {});
    check('stopped: frame and shield go at once', await until(async () => await mode() === 'off' && !shield(), 1000), await mode());
    next.push({ name: 'finish', args: { answer: 'late' } });
    check('stopped', await ended() && events.some((e) => e.type === 'stopped'));
  } catch (e) {
    check('ran to the end', false, e.stack);
  }
  console.log(`RESULT ${failed ? `${failed} failed` : 'all ok'}`);
  app.exit(failed ? 1 : 0);
});
