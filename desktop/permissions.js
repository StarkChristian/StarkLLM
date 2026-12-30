// The Electron side of permissions-core.js (docs/design/safe-agent.md, section 5): one set of levels per signed-in
// StarkLLM account, the calls of the settings page, and the dialog of the app before a change that lets Lucy do more.
// Only that dialog's yes counts for loosening; tightening needs no question. No page, task, AI model, phone or tool
// server can change a level: there is no other way in than these calls from the app's own page and the cards of the app.
const path = require('path');
const { app } = require('electron');
const keychain = require('./keychain-gate');
const core = require('./permissions-core');

let account = '';
let current = null;
let sealed = false;
let hooks = { legacy: () => ({}), mirror: () => {} };
// gives the two rows of the web to the engine on this PC (deep research reads them there): set by main.js
let pushWeb = null;
const tellEngine = () => { if (pushWeb && account) Promise.resolve().then(() => pushWeb(account, levels().web())).catch(() => {}); };

const sealer = () => { try { return keychain.shared().sealer(); } catch { return null; } };

// the levels of the signed-in account (a Mac's key store may open later: then the saved levels are read)
function levels() {
  if (current && !sealed && (() => { try { return keychain.shared().available(); } catch { return false; } })()) current = null;
  if (!current) {
    const s = sealer();
    sealed = Boolean(s);
    let dir = '';
    try { dir = path.join(app.getPath('userData'), 'permissions'); } catch { dir = ''; } // no profile folder: this session only
    current = core.createPermissions({ dir, account, seal: s && s.seal, unseal: s && s.unseal, legacy: hooks.legacy, mirror: hooks.mirror });
  }
  return current;
}

function setAccount(user) {
  const next = String(user || '');
  if (next === account && current) return;
  account = next;
  current = null;
  tellEngine();
}

// the rows "Search the web" and "Read web pages" of the permissions page, kept by the engine for deep research:
// main.js hands over fn(account, web), which sends them to the engine
function setWebPush(fn) {
  pushWeb = typeof fn === 'function' ? fn : null;
  tellEngine();
}

// a change from the settings page: a loosening asks in a dialog of the app first; another account signed in meanwhile
// cancels it
async function change(confirm, subject, cls, level) {
  const owner = account;
  let r = levels().set(subject, cls, level);
  if (r.needsConfirm) {
    const where = subject && (subject.host || subject.origin || subject.name || subject.id || subject.what) || '';
    if (!confirm || !confirm.loosenPermission || (await confirm.loosenPermission({ where: String(where), cls, level: r.after })) !== true) return { error: 'cancelled' };
    if (account !== owner) return { error: 'cancelled' };
    r = levels().set(subject, cls, level, { confirmed: true });
  }
  return r;
}

// The answer of a site card in the chat ("Always allow this site", "Never on this site"): the user's own click on a card
// of the app, so it counts as their yes.
function fromCard(host, rule) {
  return levels().set({ kind: 'site', host }, 'read', rule === 'allow' ? 'allow' : rule === 'block' ? 'never' : '', { confirmed: true });
}

// The older list of site rules in Settings ({ host: 'allow' | 'block' }): removing a "never" loosens and asks.
async function siteRule(confirm, host, rule) {
  const r = await change(confirm, { kind: 'site', host }, 'read', rule === 'allow' ? 'allow' : rule === 'block' ? 'never' : '');
  return r.ok ? { ok: true, rules: levels().siteRules() } : { error: r.error || 'invalid' };
}

// allowed: the wrapper that accepts calls from the app's own page only; legacy() and mirror(): the older site rules
function register(ipcMain, { allowed, confirm, log = () => {}, legacy, mirror }) {
  hooks = { legacy: legacy || hooks.legacy, mirror: mirror || hooks.mirror };
  current = null;
  const view = () => { const p = levels(); return { persistent: p.persistent, unreadable: p.unreadable, rows: p.list() }; };
  ipcMain.handle('permissions:list', allowed(async () => view()));
  ipcMain.handle('permissions:levels', allowed(async (_event, subjects) => ({ levels: levels().levelsOf(subjects) })));
  ipcMain.handle('permissions:reset', allowed(async (_event, subject) => {
    const owner = account;
    let r = levels().reset(subject);
    if (r.needsConfirm) {
      const where = subject && (subject.host || subject.origin || subject.id) || '';
      if (!confirm || !confirm.loosenPermission || (await confirm.loosenPermission({ where: String(where), cls: 'read', level: r.after })) !== true) return { error: 'cancelled' };
      if (account !== owner) return { error: 'cancelled' };
      r = levels().reset(subject, { confirmed: true });
    }
    if (!r.ok) return { error: r.error || 'invalid' };
    log('a permission was reset by the user');
    tellEngine();
    return { ok: true, ...view() };
  }));
  ipcMain.handle('permissions:set', allowed(async (_event, subject, cls, level) => {
    const r = await change(confirm, subject, String(cls || ''), typeof level === 'string' ? level : 'invalid');
    if (!r.ok) return { error: r.error || 'invalid' };
    log(r.loosens ? 'a permission was widened by the user' : 'a permission was narrowed by the user');
    tellEngine();
    return { ok: true, ...view() };
  }));
}

module.exports = { register, setAccount, setWebPush, levels, fromCard, siteRule };
