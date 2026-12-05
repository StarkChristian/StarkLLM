// Settings > Backup after a protected restore, the real component in a real window (frontend/tests/ui/restored-key.jsx):
//   cd frontend && npx vite build --config tests/ui/vite.config.js --outDir /tmp/ui
//   electron desktop/tools/restored-key-try.js /tmp/ui     (under xvfb-run on a server)
const { app, BrowserWindow } = require('electron');
const path = require('path');

const dir = process.argv[process.argv.length - 1];
let failed = 0;
const check = (name, ok, got) => { if (!ok) failed += 1; console.log(`${ok ? 'ok    ' : 'FAILED'} ${name}${ok ? '' : `: ${JSON.stringify(got)}`}`); };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

async function page(query) {
  const win = new BrowserWindow({ show: false, width: 900, height: 1200, webPreferences: { sandbox: true, contextIsolation: true } });
  win.errors = [];
  win.webContents.on('console-message', (e) => { if (e.level === 'error') win.errors.push(e.message); });
  await win.loadFile(path.join(dir, 'restored-key.html'), { query });
  await wait(800);
  const run = (code) => win.webContents.executeJavaScript(code);
  return { run, errors: win.errors, close: () => win.destroy(), look: () => run('({ text: document.body.innerText, calls: state.calls, waiting: state.waiting })') };
}

const RESTORE = `(() => {
  const set = (el, v) => { Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, v); el.dispatchEvent(new Event('input', { bubbles: true })); };
  const f = document.querySelectorAll('input[type=file]')[1];
  const d = new DataTransfer(); d.items.add(new File(['x'], 'b.starkbackup')); f.files = d.files;
  const box = document.querySelector('input[type=checkbox]');
  const pass = [...document.querySelectorAll('input[type=password]')].pop();
  set(pass, 'a long passphrase'); box.click();
  setTimeout(() => document.querySelector('.btn-danger').click(), 100);
})()`;

app.whenReady().then(async () => {
  let p = await page({});
  let r = await p.look();
  check('nothing is waiting: nothing is asked', r.calls.length === 0 && r.text.length > 100 && !r.text.includes('RECOVERY'), r);
  p.close();

  p = await page({ waiting: '1' });
  r = await p.look();
  check('the waiting key is stored, then confirmed, then used', r.calls.join() === '/restored-key,store KEY,/key-stored,unlock', r.calls);
  check('its recovery key is on the screen', r.text.includes('RECOVERY-KEY-1') && !r.waiting, r.text.slice(0, 300));
  check('the page is still there, without an error', r.text.includes('Make a backup') && p.errors.length === 0, p.errors);
  p.close();

  p = await page({ waiting: '1', pending: '1' });
  r = await p.look();
  check('a restore for the next start: stored, not unlocked; the page says to start again', r.calls.join() === '/restored-key,store KEY,/key-stored' && r.text.includes('open it again to finish'), r);
  p.close();

  p = await page({ waiting: '1', storeFails: '1' });
  r = await p.look();
  check('it cannot be stored: said on the page, the engine keeps it', r.text.includes('no place for the key') && r.waiting && r.calls.join() === '/restored-key,store KEY', r);
  p.close();

  p = await page({});
  await p.run(RESTORE); await wait(1500);
  r = await p.look();
  check('an ordinary restore: the key once, the recovery key once', r.calls.join() === '/restore,store KEY,/key-stored,unlock' && r.text.includes('RECOVERY-KEY-1') && r.text.includes('Restore test passed'), r);
  p.close();

  p = await page({ lost: '1' });
  await p.run(RESTORE); await wait(1500);
  r = await p.look();
  check('its answer is lost: an error, the key waits', r.waiting && r.calls.join() === '/restore' && r.text.includes('Failed to fetch'), r);
  await p.run('open2()'); await wait(1200);
  r = await p.look();
  check('the page opened again: stored and shown', !r.waiting && r.text.includes('RECOVERY-KEY-1') && p.errors.length === 0, { r, e: p.errors });
  p.close();

  console.log(`DONE ${failed} failed`);
  app.exit(failed ? 1 : 0);
}).catch((e) => { console.log(`FAILED ${e.stack}`); app.exit(1); });
app.on('window-all-closed', () => {});
