// A notice of Windows (or macOS) for deadlines of the user's letters: once when a deadline is 3 days away or closer,
// and once more on the day itself. Never more than one notice for a deadline on one day.
// The deadlines come from the engine (GET /api/v1/dashboard/deadlines: found by rules in the letters, no model asked).
// Deadlines marked done and money the user gets are left out. The notice never names the letter, the sender or an amount,
// because notices stay in the notification centre and can stand on the lock screen: it says how many, when, and whether
// it is a deadline, an appointment or a payment (the kind the engine found). A click opens the list of deadlines.
// On by default; the switch is in Settings > Answers and AI model, kept in this file on this PC.
// No Electron here: its parts are passed in, for tests.
const fs = require('fs');
const path = require('path');
const { t } = require('./i18n');

const SOON_DAYS = 3;
const FILE = 'deadline-notices.json';

// The words a kind of the engine gets (services/deadlines_service.DEADLINE_KINDS): an objection is a deadline; a kind
// this file does not know, or none, gets neutral words
function group(kind) {
  const plain = String(kind || '').split(':')[0];
  if (plain === 'deadline' || plain === 'objection') return 'deadline';
  return plain === 'appointment' || plain === 'payment' ? plain : 'other';
}

// The deadlines that need a notice now (days left and kind of each), the marks to keep (sent: { key: { due, soon, today } }, the dates
// of the notices) and the workspace of the most urgent one, where a click on the notice goes (null: knowledge base or none)
function pick(deadlines, today, sent = {}) {
  const marks = {};
  for (const [key, m] of Object.entries(sent || {})) if (m && typeof m.due === 'string' && m.due >= today) marks[key] = m; // past ones are forgotten
  const due = [];
  const kinds = [];
  let urgent = null;
  for (const d of Array.isArray(deadlines) ? deadlines : []) {
    if (!d || d.done || d.incoming || typeof d.key !== 'string' || !Number.isInteger(d.days)) continue;
    if (d.days < 0 || d.days > SOON_DAYS) continue;
    const stage = d.days === 0 ? 'today' : 'soon';
    const mark = marks[d.key] || { due: String(d.date || today) };
    if (mark[stage] || mark.soon === today || mark.today === today) continue;   // told already, or told today
    marks[d.key] = { ...mark, [stage]: today };
    due.push(d.days);
    kinds.push(group(d.kind));
    if (!urgent || d.days < urgent.days) urgent = d;
  }
  const ws = urgent && Number(urgent.workspace_id);
  return { due, kinds, sent: marks, workspaceId: Number.isSafeInteger(ws) && ws > 0 ? ws : null };
}

// The words of the notice: only how many, when and of which kind, never what. One kind for all of them: its own words;
// different kinds, or one the engine did not name: neutral words
const MANY = {
  deadline: (count) => t('{count} deadlines in the next 3 days', { count }),
  appointment: (count) => t('{count} appointments in the next 3 days', { count }),
  payment: (count) => t('{count} payments are due in the next 3 days', { count }),
  other: (count) => t('{count} things in your letters are due in the next 3 days', { count }),
};
const ONE = {
  deadline: (days) => (days === 0 ? t('A deadline is today') : days === 1 ? t('A deadline is tomorrow') : t('A deadline is in {days} days', { days })),
  appointment: (days) => (days === 0 ? t('An appointment is today') : days === 1 ? t('An appointment is tomorrow') : t('An appointment is in {days} days', { days })),
  payment: (days) => (days === 0 ? t('A payment is due today') : days === 1 ? t('A payment is due tomorrow') : t('A payment is due in {days} days', { days })),
  other: (days) => (days === 0 ? t('Something in your letters is due today') : days === 1 ? t('Something in your letters is due tomorrow') : t('Something in your letters is due in {days} days', { days })),
};
function words(days, kinds = []) {
  const named = days.map((_, i) => (Object.hasOwn(ONE, kinds[i]) ? kinds[i] : 'other'));
  const kind = named.every((k) => k === named[0]) ? named[0] : 'other';
  const title = days.length > 1 ? MANY[kind](days.length) : ONE[kind](days[0]);
  return { title, body: t('Click here to see your deadlines.') };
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
  const show = (days, kinds, workspaceId) => {
    if (!Notification.isSupported()) return false;
    try {
      if (notice) notice.close();
      notice = new Notification(words(days, kinds));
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
      const { due, kinds, sent, workspaceId } = pick(data.deadlines, data.today, state.sent);
      if (due.length && !show(due, kinds, workspaceId)) return 0;  // not shown: try again at the next check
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

module.exports = { SOON_DAYS, group, pick, words, createDeadlineNotice, register };
