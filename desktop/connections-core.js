// Connections (docs/connections.md): the catalog of apps StarkLLM can connect to through MCP, the forms made from it,
// the risk tier of each tool, the pins of each tool's name, description and schema, and the rule that no connection
// listens on every network interface. No Electron here: desktop/test/connections.test.js tests all of it.
const fs = require('fs');
const path = require('path');
const argRules = require('./arg-rules');
const resultRules = require('./result-rules');
const crypto = require('crypto');
const { classify, hostOf } = require('./netguard');

const LANGS = ['en', 'de', 'es', 'fr', 'it', 'pt', 'ru', 'hi', 'id', 'uk', 'tr', 'zh', 'ja', 'ar', 'fa']; // the UI languages (frontend/src/i18n)
const TIERS = ['read', 'write', 'exec'];
const FIELD_KINDS = ['folder', 'secret', 'url', 'text', 'number', 'checkbox'];
const CATEGORIES = ['files', 'documents', 'notes', 'research', 'mail', 'calendar', 'home', 'automation', '3d', 'images', 'video', 'developer', 'office', 'system', 'bundle'];
// words of the search on the Connections page (the page has them in every language): what an entry is for
const TAGS = ['documents', 'pdf', 'letters', 'folders', 'mail', 'calendar', 'notes', 'research', 'photos', 'images', 'video', '3d', 'spreadsheets', 'office', 'code', 'smart-home', 'automation', 'screen'];
const NETWORK = ['offline', 'lan', 'cloud'];
const RUNTIMES = ['npm', 'uv', 'builtin', 'none'];
const PLATFORMS = ['win32', 'darwin', 'linux']; // every entry names the systems it is offered on
const CATALOG_FILE = path.join(__dirname, 'connections', 'catalog.json');
const CONNECTORS_DIR = path.join(__dirname, 'connectors');
// an exact version: 1.2.3, 2026.11.27, 1.0.0-rc.1 (no ranges, no "latest")
// one exact version: 2.4.1, 2026.11.27, a Python pre-release (0.0.1a9, 1.2.0rc1) or an npm one (1.0.0-beta.2); never ^ ~ >= latest
const EXACT_VERSION = /^\d+(\.\d+){1,3}((a|b|rc)\d+)?(-[0-9A-Za-z.]+)?$/;
const ID = /^[a-z0-9][a-z0-9-]{1,39}$/;

function loadCatalog(file = CATALOG_FILE) {
  return JSON.parse(fs.readFileSync(file, 'utf8'));
}

// a text of the catalog in one language: a plain string (a brand name), "@name" (a shared text), or { en, de, ... }
function text(value, lang, texts = {}) {
  let v = value;
  if (typeof v === 'string' && v.startsWith('@')) v = texts[v.slice(1)];
  if (v == null) return '';
  if (typeof v === 'string') return v;
  return v[lang] || v.en || '';
}

function isLocalized(value, texts) {
  let v = value;
  if (typeof v === 'string' && v.startsWith('@')) v = texts[v.slice(1)];
  if (typeof v === 'string') return v.trim().length > 0;
  return Boolean(v) && LANGS.every((l) => typeof v[l] === 'string' && v[l].trim().length > 0);
}

// ── no connection may listen on every interface (0.0.0.0, ::) ──
const ALL_INTERFACES = /(^|[^0-9.])0\.0\.0\.0([^0-9.]|$)|^\[?::\]?$|^\[::\](:\d+)?$/;

// the address of a connection: this PC, or (only where the catalog allows it) the home network; an address on the
// internet only for a program that connects there itself (allowInternet: Nextcloud on the user's own server), and then
// only with https
function checkUrl(url, { allowLan = false, allowInternet = false } = {}) {
  let u;
  try {
    u = new URL(String(url || ''));
  } catch {
    return 'invalid-url';
  }
  if (u.protocol !== 'http:' && u.protocol !== 'https:') return 'invalid-url';
  if (u.username || u.password) return 'invalid-url';
  const host = hostOf(u.href);
  if (host === '0.0.0.0' || host === '::' || host === '0:0:0:0:0:0:0:0') return 'binds-all';
  const zone = classify(host);
  if (zone === 'this_pc') return null;
  if (zone === 'lan' && allowLan) return null;
  if (zone === 'internet' && allowInternet) return u.protocol === 'https:' ? null : 'needs-https';
  return zone === 'lan' ? 'lan-not-allowed' : 'not-local';
}

// true when the answer to an internet field is an address on the internet (said in the install question, shown in the list)
function onInternet(entry, values = {}) {
  if (!entry || !entry.allowInternet) return false;
  return (entry.fields || []).some((f) => {
    if (!f.internet || !values[f.id]) return false;
    try { return classify(hostOf(new URL(String(values[f.id])).href)) === 'internet'; } catch { return false; }
  });
}

// a configuration that would make a server listen on every interface is refused
function checkBinding({ args = [], env = {}, url = '', allowLan = false } = {}) {
  for (const a of args) if (ALL_INTERFACES.test(String(a).trim())) return 'binds-all';
  // "--host 0", "--host=*", "--bind 0:0:0:0:0:0:0:0": other ways to say the same
  const every = (v) => /^\[?(0|0x0+|\*|\+|0*(:0*){7}|::0*|0(\.0){0,3})\]?(:\d+)?$/i.test(String(v).trim());
  const list = args.map((x) => String(x).trim());
  for (let k = 0; k < list.length; k++) {
    const m = list[k].match(/^--?(?:[\w-]*(?:host|bind|listen|address|addr|interface)[\w-]*|b)(?:=(.*))?$/i);
    if (m && every(m[1] === undefined ? list[k + 1] || 'x' : m[1])) return 'binds-all';
  }
  for (const [k, v] of Object.entries(env || {})) {
    if (ALL_INTERFACES.test(String(v).trim())) return 'binds-all';
    // HOST=:: and the like
    if (/(^|_)(HOST|BIND|LISTEN|ADDRESS|ADDR)$/i.test(k) && /^\[?::\]?$/.test(String(v).trim())) return 'binds-all';
  }
  if (url) return checkUrl(url, { allowLan });
  return null;
}

// ── catalog validation ──
function validateCatalog(cat) {
  const errors = [];
  const err = (id, msg) => errors.push(`${id}: ${msg}`);
  if (!cat || !Array.isArray(cat.entries)) return ['catalog: no entries'];
  const texts = cat.texts || {};
  for (const [k, v] of Object.entries(texts)) if (!isLocalized(v, {})) err(`texts.${k}`, 'needs en, de, es, fr, it, pt, ru, hi, id, tr');
  const ids = new Set();
  for (const e of cat.entries) {
    const id = (e && e.id) || '?';
    if (!ID.test(id)) err(id, 'bad id');
    if (ids.has(id)) err(id, 'duplicate id');
    ids.add(id);
    if (!['ready', 'planned'].includes(e.status)) err(id, 'status must be ready or planned');
    if (!isLocalized(e.name, texts)) err(id, 'name');
    if (!isLocalized(e.description, texts)) err(id, 'description needs six languages');
    if (!CATEGORIES.includes(e.category)) err(id, `category ${e.category}`);
    if (!NETWORK.includes(e.network)) err(id, `network ${e.network}`);
    if (!e.publisher || !e.license) err(id, 'publisher and license');
    if (e.lastUpdate && !/^\d{4}-\d{2}-\d{2}$/.test(e.lastUpdate)) err(id, 'lastUpdate is YYYY-MM-DD');
    if (e.needsApp != null && !isLocalized(e.needsApp, texts)) err(id, 'needsApp needs six languages');
    for (const s of e.steps || []) if (!isLocalized(s, texts)) err(id, 'a step needs six languages');
    if (!Array.isArray(e.platforms) || !e.platforms.length || e.platforms.some((p) => !PLATFORMS.includes(p))) err(id, 'platforms');
    if (!Array.isArray(e.tags) || !e.tags.length || e.tags.some((t) => !TAGS.includes(t)) || new Set(e.tags).size !== e.tags.length) err(id, 'tags');
    // the online services that its blocked tools would use: the page says that they cannot be turned on
    if (e.blockedOnline != null && (!isLocalized(e.blockedOnline, texts) || !(e.blockedTools || []).length)) err(id, 'blockedOnline needs blocked tools and every language');
    if (e.advanced && !isLocalized(e.advancedWarning, texts)) err(id, 'an advanced entry needs a warning in six languages');
    if (e.status === 'planned') continue;
    const p = e.package || {};
    if (!RUNTIMES.includes(p.runtime)) err(id, `runtime ${p.runtime}`);
    if (p.runtime === 'npm' || p.runtime === 'uv') {
      if (!p.name || !/^(@[a-z0-9][\w.-]*\/)?[a-z0-9][\w.-]*(\[[a-z0-9,_-]+\])?$/i.test(p.name)) err(id, 'package name');
      if (!EXACT_VERSION.test(String(p.version || ''))) err(id, `version "${p.version}" is not pinned exactly`);
      if (!p.bin || !/^[\w.-]+$/.test(p.bin)) err(id, 'bin');
      if (p.python && !/^3\.\d{1,2}$/.test(p.python)) err(id, 'python version');
      if (p.runtime === 'uv' && !p.python) err(id, 'uv packages name their Python version');
      const NAME = /^[A-Z_][A-Z0-9_]{0,63}$/;
      if (p.pythonEnv && !NAME.test(p.pythonEnv)) err(id, 'pythonEnv must be a variable name');
      if (p.dataDirEnv != null && ([].concat(p.dataDirEnv).some((n) => !NAME.test(n)) || ![].concat(p.dataDirEnv).length)) err(id, 'dataDirEnv must be a variable name or a list of them');
      // a setup run by the python of the environment, with variables of its own, that may download from one host
      if (p.setupPython != null && (p.setupPython !== true || p.runtime !== 'uv' || !(p.setup || []).length)) err(id, 'setupPython is true, for a uv entry with setup steps');
      if (p.setupEnv != null && (typeof p.setupEnv !== 'object' || Array.isArray(p.setupEnv) || Object.entries(p.setupEnv).some(([k, v]) => !NAME.test(k) || typeof v !== 'string'))) err(id, 'setupEnv maps variable names to text');
      if (p.setupDownloads != null && !SETUP_HOSTS.includes(p.setupDownloads)) err(id, `setupDownloads is one of ${SETUP_HOSTS.join(', ')}`);
      // what the page and the question before installing say: about how much is downloaded and how much space it takes
      if (p.sizeMb != null && (typeof p.sizeMb !== 'object' || ['download', 'disk'].some((k) => !Number.isInteger(p.sizeMb[k]) || p.sizeMb[k] < 1 || p.sizeMb[k] > 20000))) err(id, 'sizeMb is { download, disk } in MB');
      // the flag that gets the time zone of this PC at each start (local-timezone.js)
      if (p.timezoneArg != null && !/^--[a-z][a-z-]{1,40}$/.test(p.timezoneArg)) err(id, 'timezoneArg is a flag such as --local-timezone');
    }
    if (p.runtime === 'builtin' && (!p.script || !/^[\w.-]+\.js$/.test(p.script) || !fs.existsSync(path.join(CONNECTORS_DIR, p.script)))) err(id, 'builtin script missing');
    for (const s of p.setup || []) if (!Array.isArray(s) || s.some((a) => typeof a !== 'string' || /[{}]/.test(a))) err(id, 'setup steps are fixed argument lists');
    if (!['stdio', 'http'].includes(e.transport)) err(id, 'transport');
    if (e.transport === 'http' && !e.url) err(id, 'http needs url');
    if (e.transport === 'stdio' && p.runtime === 'none') err(id, 'stdio needs a runtime');
    // fields
    const fieldIds = new Set();
    for (const f of e.fields || []) {
      if (!f.id || !/^[A-Za-z][A-Za-z0-9]{0,30}$/.test(f.id)) err(id, `field id ${f.id}`);
      if (fieldIds.has(f.id)) err(id, `field ${f.id} twice`);
      fieldIds.add(f.id);
      if (!FIELD_KINDS.includes(f.kind)) err(id, `field ${f.id} kind ${f.kind}`);
      if (!isLocalized(f.label, texts)) err(id, `field ${f.id} label needs six languages`);
      if (f.hint && !isLocalized(f.hint, texts)) err(id, `field ${f.id} hint needs six languages`);
      if (f.unlocks && (f.kind !== 'checkbox' || !TIERS.includes(f.unlocks))) err(id, `field ${f.id} unlocks`);
      if (f.kind === 'secret' && !f.env && !f.header) err(id, `secret ${f.id} goes nowhere (env or header)`);
      if (f.env && !/^[A-Z_][A-Z0-9_]{0,63}$/.test(f.env)) err(id, `field ${f.id} env name`);
      if (f.internet && (f.kind !== 'url' || !f.lan || !e.allowInternet)) err(id, `field ${f.id} internet needs a url field with lan and allowInternet`);
    }
    const placeholders = (s) => [...String(s).matchAll(/\{(\w+)\}/g)].map((m) => m[1]);
    for (const a of e.args || []) {
      for (const ph of placeholders(a)) {
        if (!fieldIds.has(ph)) err(id, `argument {${ph}} has no field`);
        const f = (e.fields || []).find((x) => x.id === ph);
        if (f && f.kind === 'secret') err(id, `secret ${ph} must not be an argument (the command line is visible to other programs)`);
      }
    }
    for (const v of Object.values(e.env || {})) {
      for (const ph of placeholders(v)) {
        const f = (e.fields || []).find((x) => x.id === ph);
        if (!f) err(id, `env {${ph}} has no field`);
        else if (f.kind === 'secret') err(id, `secret ${ph} belongs in the field's env, not in a template`);
      }
    }
    if (e.url && placeholders(e.url).some((ph) => !fieldIds.has(ph))) err(id, 'url placeholder');
    if (e.url && !placeholders(e.url).length) {
      const why = checkUrl(e.url, { allowLan: Boolean(e.allowLan) });
      if (why) err(id, `url ${why}`);
    }
    if (e.allowLan && e.network !== 'lan') err(id, 'allowLan needs network "lan" (a privacy row)');
    // the internet only for a program of its own that is handed the address, never for an HTTP connection of StarkLLM
    if (e.allowInternet && (!e.allowLan || e.transport !== 'stdio' || e.url || !(e.fields || []).some((f) => f.internet))) {
      err(id, 'allowInternet needs allowLan, a program (stdio) and an internet field (a privacy row)');
    }
    const bind = checkBinding({ args: e.args || [], env: e.env || {} });
    if (bind) err(id, bind);
    // tiers
    const tiers = e.tiers || {};
    for (const t of TIERS) if (!Array.isArray(tiers[t])) err(id, `tiers.${t} must be a list`);
    if (!TIERS.includes(e.defaultTier)) err(id, 'defaultTier');
    if (!Array.isArray(e.blockedTools)) err(id, 'blockedTools must be a list');
    if (!Array.isArray(e.untrustedOutput)) err(id, 'untrustedOutput must be a list');
    // rules for single arguments (arg-rules.js): a file inside the chosen folders, nothing else
    for (const m of argRules.checkRules(e)) err(id, m);
    for (const m of resultRules.checkEmptyRules(e)) err(id, m);
  }
  return errors;
}

// ── forms ──
// the fields of an entry as the Settings page shows them, in one language
function formFor(entry, lang = 'en', texts = {}) {
  return (entry.fields || []).map((f) => {
    const out = { id: f.id, kind: f.kind, label: text(f.label, lang, texts), required: Boolean(f.required) };
    if (f.hint) out.hint = text(f.hint, lang, texts);
    if (f.default !== undefined) out.default = f.default;
    if (f.kind === 'url') out.placeholder = String(f.default || 'http://127.0.0.1:8000');
    if (f.lan) out.lan = true;
    if (f.internet) out.internet = true;
    if (f.unlocks) out.unlocks = f.unlocks;
    return out;
  });
}

const BAD_TEXT = /[\u0000-\u001f\u007f]/;
// Windows paths (C:\..., \\server\share) or absolute POSIX paths
const ABSOLUTE = /^([A-Za-z]:[\\/]|\\\\[^\\/]+[\\/][^\\/]+|\/)/;

// the user's answers -> the parts of a server entry; secrets come back apart and never enter the entry.
// chosen(folder): whether the folder was chosen in the folder dialog of this run (a typed one is refused)
function applyForm(entry, values = {}, { chosen = () => false } = {}) {
  const errors = [];
  const v = {};
  const secrets = {};
  const unlocked = [];
  for (const f of entry.fields || []) {
    let x = values[f.id];
    if (x === undefined || x === null || x === '') x = f.default;
    if (f.kind === 'checkbox') {
      v[f.id] = x === true || x === 'true';
      if (v[f.id] && f.unlocks) unlocked.push(f.unlocks);
      continue;
    }
    if (x === undefined || x === null || x === '') {
      if (f.required) errors.push({ field: f.id, error: 'required' });
      continue;
    }
    const s = String(x).trim();
    if (BAD_TEXT.test(s) || s.length > 2000) { errors.push({ field: f.id, error: 'invalid' }); continue; }
    if (f.kind === 'secret') { secrets[f.id] = s; continue; }
    if (f.kind === 'folder') {
      // the command shell expands %VAR% and !VAR!; a folder with them is refused (mcp-client.js says why)
      if (!ABSOLUTE.test(s) || /[%!"<>|]/.test(s) || !chosen(s)) { errors.push({ field: f.id, error: 'folder' }); continue; }
      // handed over as a list: a comma or semicolon would split the path; network folders are refused by the server itself
      if (f.plain && (/[,;]/.test(s) || /^[\\/]{2}/.test(s))) { errors.push({ field: f.id, error: 'folder-plain' }); continue; }
    }
    if (f.kind === 'number') {
      const n = Number(s);
      if (!Number.isInteger(n) || n < 1 || n > 65535) { errors.push({ field: f.id, error: 'number' }); continue; }
    }
    if (f.kind === 'url') {
      const why = checkUrl(s, { allowLan: Boolean(f.lan && entry.allowLan), allowInternet: Boolean(f.internet && entry.allowInternet) });
      if (why) { errors.push({ field: f.id, error: why }); continue; }
    }
    if (f.kind === 'text' && s.length > 500) { errors.push({ field: f.id, error: 'invalid' }); continue; }
    v[f.id] = s;
  }
  const fill = (tpl) => String(tpl).replace(/\{(\w+)\}/g, (_, k) => (v[k] === undefined ? '' : String(v[k])));
  const args = (entry.args || []).map(fill);
  const env = {};
  for (const [k, val] of Object.entries(entry.env || {})) env[k] = fill(val);
  const secretEnv = {};
  const secretHeaders = {};
  for (const f of entry.fields || []) {
    if (f.kind === 'checkbox' && f.env) env[f.env] = v[f.id] ? 'true' : 'false';
    else if (f.kind !== 'secret' && f.env && v[f.id] !== undefined) env[f.env] = String(v[f.id]);
    if (f.kind === 'secret' && secrets[f.id] !== undefined) {
      if (f.env) secretEnv[f.env] = f.id;
      if (f.header) secretHeaders[f.header] = { field: f.id, format: f.format || '{value}' };
    }
  }
  const url = entry.url ? fill(entry.url) : '';
  const bind = checkBinding({ args, env, url, allowLan: Boolean(entry.allowLan) });
  if (bind) errors.push({ field: url ? 'url' : '', error: bind });
  return { ok: errors.length === 0, errors, args, env, url, secretEnv, secretHeaders, secrets, unlocked, values: v };
}

// ── risk tiers ──
const glob = (pattern) => new RegExp(`^${String(pattern).replace(/[.+?^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*')}$`);
const matches = (list, name) => (list || []).some((p) => glob(p).test(name));

// "blocked" (can never be turned on), "read", "write" or "exec" (exec, send or delete)
// An exact name wins; among patterns the most dangerous tier wins; else the entry's default.
function tierOf(entry, toolName) {
  const name = String(toolName || '');
  if (matches(entry.blockedTools, name)) return 'blocked';
  const tiers = entry.tiers || {};
  for (const t of ['exec', 'write', 'read']) if ((tiers[t] || []).includes(name)) return t;
  for (const t of ['exec', 'write', 'read']) if ((tiers[t] || []).some((p) => p.includes('*') && glob(p).test(name))) return t;
  return TIERS.includes(entry.defaultTier) ? entry.defaultTier : 'exec';
}

// A tool of a server outside the catalog (a .mcpb bundle, a server added by hand): nothing says what it does, so each
// call is asked in the dialog of the main process. Neither the name nor the server's own hints (readOnlyHint ...) change that.
const guessTier = () => 'exec';

const isUntrustedOutput = (entry, toolName) => matches(entry.untrustedOutput, String(toolName || ''));

// ── pins: a tool's name, description and input schema, hashed when the connection is installed ──
function canonical(value) {
  if (Array.isArray(value)) return `[${value.map(canonical).join(',')}]`;
  if (value && typeof value === 'object') return `{${Object.keys(value).sort().map((k) => `${JSON.stringify(k)}:${canonical(value[k])}`).join(',')}}`;
  return JSON.stringify(value === undefined ? null : value);
}

function hashTool(tool) {
  const t = tool || {};
  return crypto.createHash('sha256').update(canonical({ name: t.name || '', description: t.description || '', inputSchema: t.inputSchema || t.parameters || {} })).digest('hex');
}

function pinTools(rawTools) {
  const pins = Object.create(null); // a tool may be called __proto__ or constructor
  for (const t of rawTools || []) if (t && t.name) pins[t.name] = hashTool(t);
  return pins;
}

// what a tool says about itself: shown when it changed, and kept (cut when it is long) to show what it was
const cut = (text, max) => (text.length > max ? `${text.slice(0, max)}… (${text.length})` : text);
const toolText = (t) => ({ description: String(t.description || ''), schema: canonical(t.inputSchema || t.parameters || {}) });
function pinnedTexts(rawTools) {
  const out = Object.create(null);
  for (const t of rawTools || []) if (t && t.name) out[t.name] = { description: cut(toolText(t).description, 4000), schema: cut(toolText(t).schema, 20000) };
  return out;
}
const pinned = (rawTools) => ({ pins: pinTools(rawTools), pinned: pinnedTexts(rawTools) });

// what changed since the pins were taken: changed and added tools need the user's look again
function comparePins(pins, rawTools) {
  const now = pinTools(rawTools);
  const known = (n) => Boolean(pins) && Object.prototype.hasOwnProperty.call(pins, n);
  const changed = [];
  const added = [];
  for (const [name, h] of Object.entries(now)) {
    if (!known(name)) added.push(name);
    else if (pins[name] !== h) changed.push(name);
  }
  const removed = Object.keys(pins || {}).filter((n) => !(n in now));
  return { changed, added, removed, current: now };
}

// false for an app that exists only on another system (Windows control, Excel and Word through COM)
const onPlatform = (entry, platform = process.platform) => !entry.platforms || entry.platforms.includes(platform);

// true for an entry that downloads or starts a program; false for one that only talks to an address
const startsProgram = (entry) => entry.transport === 'stdio' || ['npm', 'uv', 'builtin'].includes((entry.package || {}).runtime);

// Where an entry works, for the marks of the Connections page: 'yes' (now), 'later' or 'no'. A connection that starts a
// program works on a Mac only once those are switched on there (platform-features.js); the phone uses the connections of
// the computer later (docs/connections.md, "The iPhone app").
function platformMarks(entry, { macPrograms = false } = {}) {
  // a planned entry works nowhere yet: "later" where it is meant to come
  if (entry.status === 'planned') {
    const later = (p) => (onPlatform(entry, p) ? 'later' : 'no');
    return { windows: later('win32'), mac: later('darwin'), phone: 'later' };
  }
  const mac = !onPlatform(entry, 'darwin') ? 'no' : startsProgram(entry) && !macPrograms ? 'later' : 'yes';
  return { windows: onPlatform(entry, 'win32') ? 'yes' : 'no', mac, phone: 'later' };
}

// where the program of an entry is downloaded from when it is installed ('' when nothing is downloaded)
const SOURCES = { npm: 'npmjs.com', uv: 'pypi.org' };
const sourceOf = (entry) => SOURCES[(entry.package || {}).runtime] || '';
// where the setup of an entry downloads from (runtimes.js HOSTS), named on the page and in the question before installing
const SETUP_HOSTS = ['pypi', 'huggingface'];
const SETUP_SOURCES = { pypi: 'pypi.org', huggingface: 'huggingface.co' };
const setupSourceOf = (entry) => SETUP_SOURCES[(entry.package || {}).setupDownloads] || '';

// the catalog as the Connections page shows it, in one language. all: also the entries of other systems, marked with
// here: false (they cannot be installed here)
function catalogView(cat, lang = 'en', platform = process.platform, { all = false, macPrograms = false } = {}) {
  const texts = cat.texts || {};
  return cat.entries.filter((e) => all || onPlatform(e, platform)).map((e) => ({
    id: e.id,
    here: onPlatform(e, platform),
    marks: platformMarks(e, { macPrograms }),
    startsProgram: startsProgram(e),
    source: sourceOf(e),
    setupSource: setupSourceOf(e),
    sizeMb: e.package && e.package.sizeMb ? { ...e.package.sizeMb } : null,
    status: e.status,
    advanced: Boolean(e.advanced),
    name: text(e.name, lang, texts),
    description: text(e.description, lang, texts),
    category: e.category,
    tags: [...(e.tags || [])],
    blockedOnline: e.blockedOnline ? text(e.blockedOnline, lang, texts) : '',
    publisher: e.publisher,
    license: e.license,
    lastUpdate: e.lastUpdate || '',
    homepage: e.homepage || '',
    network: e.network,
    internet: Boolean(e.allowInternet),
    package: e.package && e.package.name ? `${e.package.name}@${e.package.version}` : (e.package && e.package.requires) || '',
    runtime: (e.package && e.package.runtime) || 'none',
    needsApp: e.needsApp ? text(e.needsApp, lang, texts) : '',
    steps: (e.steps || []).map((s) => text(s, lang, texts)),
    advancedWarning: e.advancedWarning ? text(e.advancedWarning, lang, texts) : '',
    readOnlyByDefault: Boolean(e.readOnlyByDefault),
    fields: formFor(e, lang, texts),
  }));
}

// ── the arguments of a tool call (§52) ──
// The folders a connection may read: the answers to the folder fields of its form, kept at installation. Connections
// installed before 2.7.0 rc4 have none kept: their absolute arguments are the folders (catalog arguments come from
// the form, and only a folder field must be an absolute path).
function rootsOf(server) {
  const s = server || {};
  const list = Array.isArray(s.roots) ? s.roots : s.kind === 'catalog' ? (s.args || []).filter((a) => ABSOLUTE.test(String(a))) : [];
  return [...new Set(list.map((r) => String(r || '').trim()).filter(Boolean))].slice(0, 10);
}

// required arguments that name a folder: filled with the connection's folder when it has exactly one
const PATH_ARGS = ['path', 'directory'];
const isEmpty = (v) => v === undefined || v === null || (typeof v === 'string' && !v.trim());

// A required argument the model left out (list_directory without "path" in §52, try 1): a path or directory is filled
// with the only folder of the connection; anything else is reported as missing, so the tool does not run with it.
// -> { args, filled: [names], missing: [names] }
function fillToolArgs(parameters, args, roots) {
  const schema = parameters && typeof parameters === 'object' ? parameters : {};
  const props = schema.properties && typeof schema.properties === 'object' ? schema.properties : {};
  const required = Array.isArray(schema.required) ? schema.required.filter((r) => typeof r === 'string') : [];
  const out = args && typeof args === 'object' && !Array.isArray(args) ? { ...args } : {};
  const only = Array.isArray(roots) && roots.length === 1 ? roots[0] : '';
  const filled = [];
  const missing = [];
  for (const key of required) {
    if (!isEmpty(out[key])) continue;
    const type = props[key] && props[key].type;
    if (only && PATH_ARGS.includes(key.toLowerCase()) && (type === undefined || type === 'string')) {
      out[key] = only;
      filled.push(key);
    } else {
      missing.push(key);
    }
  }
  return { args: out, filled, missing };
}

// Excel and Word refuse every change without "confirm": true. StarkLLM asks the user in a dialog before each call of such a
// tool ("exec"), and the dialog shows this argument: their yes is the confirmation. Only when the model left it out, and only
// for a tool of the catalog; an explicit false stays.
function confirmArg(parameters, args, { tier, rules }) {
  const prop = parameters && parameters.properties && parameters.properties.confirm;
  const given = args && typeof args === 'object' && !Array.isArray(args) ? args : {};
  if (!rules || tier !== 'exec' || !prop || prop.type !== 'boolean' || given.confirm !== undefined) return args;
  return { ...given, confirm: true };
}

// the result the model gets instead of a run: what is missing and what it may use, so it can call again
function missingArgsText(tool, missing, roots) {
  const list = (roots || []).length ? ` The folders this tool may read: ${roots.join('; ')}.` : '';
  return `Error: the tool ${tool} did not run because the required argument${missing.length > 1 ? 's' : ''} ` +
    `${missing.map((m) => `"${m}"`).join(', ')} ${missing.length > 1 ? 'are' : 'is'} missing.${list} ` +
    'Call the tool again with every required argument, or ask the user.';
}

module.exports = {
  LANGS, TIERS, FIELD_KINDS, TAGS, CATALOG_FILE, EXACT_VERSION,
  loadCatalog, validateCatalog, text, formFor, applyForm, checkUrl, checkBinding, onInternet,
  tierOf, guessTier, isUntrustedOutput, hashTool, pinTools, pinned, pinnedTexts, toolText, comparePins, canonical, catalogView, platformMarks, sourceOf, setupSourceOf, onPlatform, startsProgram, glob,
  rootsOf, fillToolArgs, confirmArg, missingArgsText, PATH_ARGS,
};
