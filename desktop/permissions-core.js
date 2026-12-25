// One place that decides what Lucy may do on a site, in a local tool or with a connection (docs/design/safe-agent.md,
// section 5). No Electron: desktop/test/permissions-core.test.js tests it.
//
// An action has a class: 'read' (look, open, list), 'prepare' (fill an ordinary field, put something in place switched
// off), 'outward' (send, submit, publish, pay, buy, book, delete, run) or 'user' (passwords, payment data, codes,
// CAPTCHAs, consent: only the user does those). The user sets a level per place and class: 'allow', 'ask' or 'never'.
// Some cells are fixed in code, whatever is stored:
//  * 'user' is always the user's own step;
//  * 'outward' is never 'allow': the highest level is 'ask'; an unknown class counts as 'outward';
//  * nobody there to answer (a routine, a scheduled run): 'ask' becomes 'never', and 'outward' is always 'never';
//  * adult sites are never opened; a site whose reading is 'never' is closed for every class;
//  * a local tool is used only when the user's own task names it (local-allow.js), and never unattended;
//  * a connection's tools that change something ask at least (this version: no "allow" for them).
// Only the user changes a level (the settings page, a card of the app). A change that loosens (never -> ask -> allow)
// returns needsConfirm until the caller passes confirmed: true after the user's yes in a dialog of the app; a change
// that tightens takes effect at once.
//
// The levels belong to the StarkLLM account and are kept in one file per account in the profile folder, encrypted like
// the browser's lists (seal/unseal). Without encryption they last until StarkLLM closes. The older site rules
// ('webtask-sites.json', { host: 'allow' | 'block' }) are taken over once per account and kept up to date for an older
// version through `mirror`.
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const { siteKind } = require('./webtask-sitewords');

const CLASSES = ['read', 'prepare', 'outward', 'user'];
const LEVELS = ['allow', 'ask', 'never'];
const KINDS = ['site', 'local', 'connection', 'web'];
// the two rows of the web that are not about one site (deep research, design #986): reading only
const WEB = ['search', 'read'];
const RANK = { never: 0, ask: 1, allow: 2 };
const MAX_ROWS = 2000;
const VERSION = 1;

const plainHost = (h) => String(h || '').trim().toLowerCase().replace(/^\[|\]$/g, '').replace(/\.+$/, '');
const validHost = (h) => /^[a-z0-9.-]{1,253}$/.test(h) && !h.startsWith('.') && !h.includes('..');
const validOrigin = (o) => /^https?:\/\/(localhost|127(\.\d{1,3}){3}|\[::1\]):\d{1,5}$/.test(o);
const validId = (id) => /^[A-Za-z0-9._:@/-]{1,120}$/.test(id);

// { kind, host | origin | id } -> 'site:example.org' | 'local:http://127.0.0.1:5678' | 'connection:files', or ''
function keyOf(subject) {
  const s = subject && typeof subject === 'object' ? subject : {};
  if (s.kind === 'site') {
    const h = plainHost(s.host).replace(/^www\./, '');
    return validHost(h) ? `site:${h}` : '';
  }
  if (s.kind === 'local') {
    const o = String(s.origin || '').trim().toLowerCase();
    return validOrigin(o) ? `local:${o}` : '';
  }
  if (s.kind === 'connection') {
    const id = String(s.id || '').trim();
    return validId(id) ? `connection:${id}` : '';
  }
  if (s.kind === 'web') return WEB.includes(s.what) ? `web:${s.what}` : '';
  return '';
}

function subjectOf(key) {
  const i = key.indexOf(':');
  const kind = key.slice(0, i);
  const rest = key.slice(i + 1);
  if (kind === 'site') return { kind, host: rest };
  if (kind === 'local') return { kind, origin: rest };
  if (kind === 'web') return { kind, what: rest };
  return { kind, id: rest };
}

// the stored row of a site: the most exact host counts, a rule also holds for the subdomains
function siteRow(rows, host) {
  let h = plainHost(host).replace(/^www\./, '');
  while (h) {
    if (rows[`site:${h}`]) return { row: rows[`site:${h}`], key: `site:${h}` };
    const dot = h.indexOf('.');
    if (dot < 0) break;
    h = h.slice(dot + 1);
  }
  return { row: null, key: '' };
}

// what holds when the user set nothing
function defaultLevel(subject, cls) {
  if (subject.kind === 'site') {
    if (cls === 'read') return siteKind(subject.host) ? 'ask' : 'allow'; // banks, payment, health, government ask first
    if (cls === 'prepare') return 'allow';
    return 'ask';
  }
  if (subject.kind === 'local') return cls === 'outward' ? 'ask' : 'allow';
  if (subject.kind === 'web') return cls === 'read' ? 'ask' : 'never'; // the search words are shown before they go out
  return 'ask'; // connections: every tool asks until the user allows it (tool-policy.js adds its own rules)
}

const lower = (a, b) => (RANK[a] <= RANK[b] ? a : b);

// The pure decision. rows: the stored levels by key.
function decideIn(rows, { subject, cls, unattended = false, named = false } = {}) {
  const key = keyOf(subject);
  const c = CLASSES.includes(cls) ? cls : 'outward';
  if (c === 'user') return { level: 'user', fixed: true, why: 'user-only' };
  if (!key) return { level: 'never', fixed: true, why: 'unknown-place' };
  const s = subjectOf(key);
  if (s.kind === 'site' && siteKind(s.host) === 'adult') return { level: 'never', fixed: true, why: 'adult' };
  if (s.kind === 'web' && c !== 'read') return { level: 'never', fixed: true, why: 'read-only' };
  if (s.kind === 'local' && (!named || unattended)) return { level: 'never', fixed: true, why: unattended ? 'unattended' : 'not-named' };
  const found = s.kind === 'site' ? siteRow(rows, s.host).row : rows[key] || null;
  const stored = (cl) => (found && LEVELS.includes(found[cl]) ? found[cl] : '');
  const levelOf = (cl) => stored(cl) || defaultLevel(s, cl);
  let level = levelOf(c);
  let why = stored(c) ? 'set-by-you' : 'default';
  const fixed = false;
  // a place that may not even be read is closed for everything
  if (c !== 'read' && levelOf('read') === 'never') { level = 'never'; why = 'closed'; }
  if (c === 'prepare' && s.kind === 'connection' && level === 'allow') level = 'ask';
  if (c === 'outward') {
    if (level === 'allow') level = 'ask';
    if (unattended) return { level: 'never', fixed: true, why: 'unattended' };
  }
  if (unattended && level === 'ask') return { level: 'never', fixed: true, why: 'unattended' };
  return { level, fixed, why };
}

function fileOf(dir, account) {
  const h = crypto.createHash('sha256').update(`starkllm-permissions:${String(account)}`).digest('hex').slice(0, 32);
  return path.join(dir, `${h}.bin`);
}

function cleanRows(raw) {
  const out = {};
  if (!raw || typeof raw !== 'object') return out;
  for (const [k, v] of Object.entries(raw)) {
    if (Object.keys(out).length >= MAX_ROWS) break;
    const s = keyOf(subjectOf(String(k)));
    if (!s || s !== k || !v || typeof v !== 'object') continue;
    const row = {};
    for (const cl of ['read', 'prepare', 'outward']) if (LEVELS.includes(v[cl])) row[cl] = cl === 'outward' && v[cl] === 'allow' ? 'ask' : v[cl];
    if (Object.keys(row).length) out[k] = { ...row, at: typeof v.at === 'string' ? v.at.slice(0, 40) : '' };
  }
  return out;
}

// dir: the folder in the profile; account: the signed-in StarkLLM account; seal/unseal: the computer's key store, or
// null; legacy(): the older site rules { host: 'allow' | 'block' }; mirror(host, 'allow' | 'block' | null): keeps them
// up to date for an older version
function createPermissions({ dir = '', account = '', seal = null, unseal = null, legacy = () => ({}), mirror = () => {}, fsx = fs, now = () => new Date() } = {}) {
  const file = dir && account ? fileOf(dir, account) : '';
  const persistent = Boolean(file && seal && unseal);
  let data = { v: VERSION, adopted: false, rows: {} };
  let unreadable = false;
  if (persistent) {
    try {
      const raw = JSON.parse(unseal(fsx.readFileSync(file)));
      data = { v: VERSION, adopted: raw.adopted === true, rows: cleanRows(raw.rows) };
    } catch (e) {
      unreadable = Boolean(e && e.code !== 'ENOENT'); // a damaged file: the defaults, never 'allow'
    }
  }

  function save() {
    if (!persistent) return false;
    try {
      fsx.mkdirSync(dir, { recursive: true });
      fsx.writeFileSync(`${file}.tmp`, seal(JSON.stringify(data)));
      fsx.renameSync(`${file}.tmp`, file);
      return true;
    } catch { return false; } // kept until StarkLLM closes
  }

  // the older site rules, once per account (without encryption at every start: they are the only lasting copy)
  if (!data.adopted || !persistent) {
    let old = {};
    try { old = legacy() || {}; } catch { old = {}; }
    for (const [host, rule] of Object.entries(old && typeof old === 'object' ? old : {})) {
      const k = keyOf({ kind: 'site', host });
      if (!k || data.rows[k] || (rule !== 'allow' && rule !== 'block')) continue;
      data.rows[k] = { read: rule === 'allow' ? 'allow' : 'never', at: '' };
    }
    data.adopted = true;
    save();
  }

  const decide = (q) => decideIn(data.rows, q || {});

  // the level as it is now for this exact place and class (stored or default), without the rules for unattended runs
  function current(subject, cls) {
    const k = keyOf(subject);
    const row = k ? data.rows[k] : null;
    if (row && LEVELS.includes(row[cls])) return row[cls];
    return defaultLevel(subjectOf(k), cls);
  }

  // level: 'allow' | 'ask' | 'never', or '' to go back to the default. confirmed: the user said yes in a dialog of the app.
  function set(subject, cls, level, { confirmed = false } = {}) {
    const k = keyOf(subject);
    if (!k || !['read', 'prepare', 'outward'].includes(cls)) return { error: 'invalid' };
    if (level !== '' && !LEVELS.includes(level)) return { error: 'invalid' };
    if (level === 'allow' && (cls === 'outward' || (cls === 'prepare' && k.startsWith('connection:')))) return { error: 'fixed' };
    if (k.startsWith('web:') && cls !== 'read') return { error: 'fixed' };
    if (!data.rows[k] && Object.keys(data.rows).length >= MAX_ROWS) return { error: 'too-many' };
    const before = current(subjectOf(k), cls);
    const after = level || defaultLevel(subjectOf(k), cls);
    const loosens = RANK[after] > RANK[before];
    if (loosens && confirmed !== true) return { needsConfirm: true, before, after };
    const row = { ...(data.rows[k] || {}) };
    if (level) row[cls] = level; else delete row[cls];
    delete row.at;
    if (Object.keys(row).length) data.rows[k] = { ...row, at: now().toISOString() };
    else delete data.rows[k];
    save();
    if (k.startsWith('site:') && cls === 'read') {
      const r = data.rows[k] && data.rows[k].read;
      try { mirror(subjectOf(k).host, r === 'allow' ? 'allow' : r === 'never' ? 'block' : null); } catch { /* the newer file counts */ }
    }
    return { ok: true, before, after, loosens };
  }

  // back to the defaults for a place: one question when that lets Lucy do more in any kind of action
  function reset(subject, { confirmed = false } = {}) {
    const k = keyOf(subject);
    if (!k) return { error: 'invalid' };
    if (!data.rows[k]) return { ok: true, loosens: false };
    const s = subjectOf(k);
    const loosens = ['read', 'prepare', 'outward'].some((cl) => RANK[defaultLevel(s, cl)] > RANK[current(s, cl)]);
    if (loosens && confirmed !== true) return { needsConfirm: true, before: current(s, 'read'), after: defaultLevel(s, 'read') };
    const hadRead = Boolean(data.rows[k].read);
    delete data.rows[k];
    save();
    if (hadRead && s.kind === 'site') { try { mirror(s.host, null); } catch { /* the newer file counts */ } }
    return { ok: true, loosens };
  }

  // the levels in force for places the page shows (connections, a site just typed), whether set or not
  function levelsOf(subjects) {
    return (Array.isArray(subjects) ? subjects.slice(0, 200) : []).map((s) => {
      const k = keyOf(s);
      if (!k) return { key: '', levels: null };
      const p = subjectOf(k);
      return { key: k, levels: { read: current(p, 'read'), prepare: current(p, 'prepare'), outward: current(p, 'outward') } };
    });
  }

  // the places the user set something for, for the settings page
  function list() {
    return Object.entries(data.rows).map(([k, row]) => ({
      subject: subjectOf(k),
      key: k,
      levels: { read: current(subjectOf(k), 'read'), prepare: current(subjectOf(k), 'prepare'), outward: current(subjectOf(k), 'outward') },
      set: { read: row.read || '', prepare: row.prepare || '', outward: row.outward || '' },
      at: row.at || '',
    }));
  }

  // what webtask-core.js `siteRule` expects: 'allow' or 'block' when the user set the site's reading, else ''
  function siteRule(host) {
    const { row } = siteRow(data.rows, host);
    if (!row || !row.read) return '';
    return row.read === 'allow' ? 'allow' : row.read === 'never' ? 'block' : '';
  }

  // the older shape { host: 'allow' | 'block' }, for the settings list that shows site rules
  function siteRules() {
    const out = {};
    for (const [k, row] of Object.entries(data.rows)) {
      if (!k.startsWith('site:') || !row.read || row.read === 'ask') continue;
      out[k.slice(5)] = row.read === 'allow' ? 'allow' : 'block';
    }
    return out;
  }

  // what a connection's tool of a tier ('read' | 'write' | 'exec' | 'blocked') may do: '' (the rules of tool-policy.js),
  // 'allow' (reading without the card) or 'never' (closed)
  function standing(serverId, tier) {
    const cls = tier === 'read' ? 'read' : tier === 'write' ? 'prepare' : 'outward';
    const d = decide({ subject: { kind: 'connection', id: String(serverId || '') }, cls });
    return d.level === 'never' || (d.level === 'allow' && cls === 'read') ? d.level : '';
  }

  // a question of a web task before sending, paying or deleting on a site the user closed for that: answered "no" at once
  function outwardClosed(url) {
    let host = '';
    try { host = new URL(String(url || '')).hostname; } catch { return false; }
    return Boolean(host) && decide({ subject: { kind: 'site', host }, cls: 'outward' }).level === 'never';
  }

  // the two rows of the web as the engine keeps them (permissions.js gives them to it): { search, read }
  function web() {
    return { search: current({ kind: 'web', what: 'search' }, 'read'), read: current({ kind: 'web', what: 'read' }, 'read') };
  }

  return { persistent, unreadable, decide, current, set, reset, levelsOf, list, siteRule, siteRules, standing, outwardClosed, web, save };
}

module.exports = { CLASSES, LEVELS, KINDS, WEB, RANK, keyOf, subjectOf, defaultLevel, decideIn, createPermissions, fileOf };
