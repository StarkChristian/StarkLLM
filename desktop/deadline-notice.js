// A notice of Windows (or macOS) for deadlines of the user's letters: once when a deadline is 3 days away or closer,
// and once more on the day itself. Never more than one notice for a deadline on one day.
// The deadlines come from the engine (GET /api/v1/dashboard/deadlines: found by rules in the letters, no model asked).
// Deadlines marked done and money the user gets are left out. Notices stay in the notification centre and can stand on
// the lock screen, where anybody can read them: the notice says only "A deadline is near", never the kind (appointment,
// payment), the day, the letter, the sender or an amount. A click opens the list of deadlines in the app: the details
// are shown only there.
// On by default; the switch is in Settings > Answers and AI model, kept in this file on this PC.
// No Electron here: its parts are passed in, for tests.
const fs = require('fs');
const path = require('path');
const { t } = require('./i18n');

const SOON_DAYS = 3;
const FILE = 'deadline-notices.json';

// The deadlines that need a notice now (days left of each), the marks to keep (sent: { key: { due, soon, today } }, the dates
// of the notices) and the workspace of the most urgent one, where a click on the notice goes (null: knowledge base or none)
function pick(deadlines, today, sent = {}) {
  const marks = {};
  for (const [key, m] of Object.entries(sent || {})) if (m && typeof m.due === 'string' && m.due >= today) marks[key] = m; // past ones are forgotten
  const due = [];
  let urgent = null;
  for (const d of Array.isArray(deadlines) ? deadlines : []) {
    if (!d || d.done || d.incoming || typeof d.key !== 'string' || !Number.isInteger(d.days)) continue;
    if (d.days < 0 || d.days > SOON_DAYS) continue;
    const stage = d.days === 0 ? 'today' : 'soon';
    const mark = marks[d.key] || { due: String(d.date || today) };
    if (mark[stage] || mark.soon === today || mark.today === today) continue;   // told already, or told today
    marks[d.key] = { ...mark, [stage]: today };
    due.push(d.days);
    if (!urgent || d.days < urgent.days) urgent = d;
  }
  const ws = urgent && Number(urgent.workspace_id);
  return { due, sent: marks, workspaceId: Number.isSafeInteger(ws) && ws > 0 ? ws : null };
}

// The words of the notice: always the same neutral ones. Windows shows a notice on the lock screen with all its text and
// gives an app no way to keep a part of it for the unlocked screen, so nothing of the deadline is in it: not what kind
// it is (a deadline, an appointment, a payment), not how many there are, not the day. The list in the app has all of it.
function words() {
  return { title: t('A deadline is near'), body: t('Click here to see your deadlines.') };
}

function createDeadlineNotice({ Notification, dir, getApi, fetchImpl = fetch, getWindow, openWindow, log = () => {}, fsImpl = fs }) {
  const file = path.join(dir, FILE);
  let notice = null; // kept, or a click on it would be lost when memory is cleaned up
  const load = () => {
    try { return JSON.parse(fsImpl.readFileSync(file, 'utf8')) || {}; } catch { return {}; }
  };
  const save = (state) => {
    try {
      fsImpl.mkdirSync(dir, { recursive: true });
      fsImpl.writeFileSync(file, JSON.stringify(state));
    } catch (e) {
      log(`deadline notices: ${e.message}`);
    }
  };
  const show = (workspaceId) => {
    if (!Notification.isSupported()) return false;
    try {
      if (notice) notice.close();
      notice = new Notification(words());
      notice.on('click', () => {
        notice = null;
        openWindow();
        const win = getWindow();
        if (win && !win.isDestroyed()) win.webContents.send('deadlines:open', { workspaceId });
      });
      notice.show();
      return true;
    } catch (e) {
      log(`deadline notice: ${e.message}`); // a missing notice must not matter
      return false;
    }
  };
  return {
    on: () => load().off !== true,
    setOn(on) {
      const state = load();
      if (on) delete state.off; else state.off = true;
      save(state);
      return on !== false;
    },
    // -> the number of deadlines told about
    async tick() {
      const state = load();
      if (state.off) return 0;
      const api = await getApi();
      if (!api) return 0;
      const res = await fetchImpl(`${api.url}/api/v1/dashboard/deadlines`, { headers: { Authorization: `Bearer ${api.token}` } });
      if (!res.ok) return 0;
      const data = await res.json();
      if (!data || typeof data.today !== 'string') return 0;
      const { due, sent, workspaceId } = pick(data.deadlines, data.today, state.sent);
      if (due.length && !show(workspaceId)) return 0;  // not shown: try again at the next check
      if (due.length || JSON.stringify(sent) !== JSON.stringify(state.sent || {})) save({ ...state, sent });
      return due.length;
    },
  };
}

const FIRST_CHECK_MS = 3 * 60 * 1000;   // not while the app is still starting; until the engine is there getApi() gives null
const EVERY_MS = 30 * 60 * 1000;

function register(ipcMain, { fromApp, timers = { setTimeout, setInterval }, ...parts }) {
  const notice = createDeadlineNotice(parts);
  ipcMain.handle('deadline-notice:get', (event) => (fromApp(event) ? notice.on() : null));
  ipcMain.handle('deadline-notice:set', (event, on) => (fromApp(event) ? notice.setOn(on === true) : null));
  const tick = () => notice.tick().catch((e) => (parts.log || (() => {}))(`deadline notices: ${e.message}`));
  timers.setTimeout(tick, FIRST_CHECK_MS);
  timers.setInterval(tick, EVERY_MS);
  return notice;
}

module.exports = { SOON_DAYS, pick, words, createDeadlineNotice, register };
