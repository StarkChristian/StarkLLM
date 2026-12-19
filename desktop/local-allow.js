// Local tools the user allowed for StarkLLM's browser (Settings > Privacy and permissions): a list of exact addresses on this
// PC, each one scheme + host + port, typed by the user. Pure rules, no Electron (tested in test/local-allow.test.js);
// webtask.js keeps the list, opens such a tool in a tab with a storage of its own, and netguard.js asks mayRequest()
// for every request of that tab. The storage of ordinary web pages never asks this list: pages of the internet do not
// reach this PC, whatever is listed.
//
// Version 1: this PC only (127.0.0.0/8, [::1] and the name "localhost"), written exactly so. No home network, no
// other names, no paths, no wildcards.
const fs = require('fs');

const MAX_ENTRIES = 20;
const TYPED = /^(https?):\/\/(127\.\d{1,3}\.\d{1,3}\.\d{1,3}|\[::1\]|localhost)(?::(\d{1,5}))?\/?$/i;
const HOSTS = /^(127\.\d{1,3}\.\d{1,3}\.\d{1,3}|\[::1\]|localhost)$/;

// The text the user typed -> { origin } or { error }:
//   'invalid'  not an address of the form http://127.0.0.1:5678
//   'not-this-pc'  a web address, but not one of this PC written as 127.x.x.x, [::1] or localhost
//   'path'  something after the port (a path, a query, a name and password)
function parseEntry(text) {
  const s = String(text == null ? '' : text).trim();
  if (!s || s.length > 80 || /[\s\\@*?#]/.test(s)) return { error: /[@*?#]/.test(s) ? 'path' : 'invalid' };
  const m = s.match(TYPED);
  if (!m) {
    let u = null;
    try { u = new URL(s); } catch (e) { return { error: 'invalid' }; }
    if (!/^https?:$/.test(u.protocol)) return { error: 'invalid' };
    if (!HOSTS.test(hostText(s))) return { error: 'not-this-pc' };
    return { error: 'path' };
  }
  let u;
  try { u = new URL(s); } catch (e) { return { error: 'invalid' }; }
  // what the browser makes of it must be what was typed: no other spelling of a number, no other host
  if (u.hostname !== m[2].toLowerCase() || u.username || u.password || u.search || u.hash || u.pathname !== '/') return { error: 'invalid' };
  if (m[3] !== undefined && (Number(m[3]) < 1 || Number(m[3]) > 65535)) return { error: 'invalid' };
  if (/^127\./.test(u.hostname) && u.hostname.split('.').some((p) => Number(p) > 255 || String(Number(p)) !== p)) return { error: 'invalid' };
  return { origin: u.origin };
}

// the host as it was typed (not as a parser reads it)
function hostText(s) {
  const m = String(s).match(/^[a-z]+:\/\/(\[[^\]]*\]|[^/:?#]*)/i);
  return m ? m[1].toLowerCase() : '';
}

const portOf = (origin) => { const u = new URL(origin); return Number(u.port) || (u.protocol === 'https:' ? 443 : 80); };

// StarkLLM's own addresses (its engine, its page, the AI models, the phone link) are never a "local tool": a page
// that reaches them could read the user's documents. The port counts, under every name of this PC.
function isOwnAddress(origin, ownPorts = []) {
  const p = portOf(origin);
  return ownPorts.map(Number).filter(Boolean).includes(p);
}

// http://127.0.0.1:5678/x and ws://127.0.0.1:5678/y belong to the same tool
function originOfRequest(url) {
  try {
    const u = new URL(String(url));
    const scheme = { 'http:': 'http:', 'https:': 'https:', 'ws:': 'http:', 'wss:': 'https:' }[u.protocol];
    if (!scheme) return '';
    return new URL(`${scheme}//${u.host}`).origin;
  } catch (e) {
    return '';
  }
}

const originsOf = (list) => (Array.isArray(list) ? list : []).map((e) => (e && typeof e === 'object' ? e.origin : e)).filter((o) => typeof o === 'string');

// is this exact address in the list (and still one this version accepts)?
function isListed(list, origin) {
  return Boolean(origin) && originsOf(list).includes(origin) && parseEntry(origin).origin === origin;
}

// A request of a tab that was opened for a local tool: only to that tool itself, and only while it is listed. Nothing
// else: no other port, no other name of this PC, no home network, no internet; a request without a tab is refused.
function mayRequest({ url, tabOrigin, list }) {
  const o = originOfRequest(url);
  return Boolean(o) && Boolean(tabOrigin) && o === tabOrigin && isListed(list, o);
}

// The address the answer came from, for a tab of a local tool: this PC, or it does not count.
function isLoopbackAddress(ip) {
  const a = String(ip || '').replace(/^\[|\]$/g, '').toLowerCase();
  return a === '::1' || (/^127\.\d{1,3}\.\d{1,3}\.\d{1,3}$/.test(a) && a.split('.').every((p) => Number(p) <= 255));
}

// A task works in a local tool only when the user's own words name its address, exactly as listed. What the AI model
// or a page says never decides this. One tool per task: with two named, none.
function taskOrigin(task, list) {
  const text = String(task || '').toLowerCase();
  const found = new Set();
  for (const o of originsOf(list)) {
    if (!isListed(list, o)) continue;
    const exact = o.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    // "…:5678" is not part of "…:56789", "http://localhost" not of "http://localhost:3000" or "http://localhost.example"
    const end = /:\d+$/.test(o) ? String.raw`(?![\p{L}\p{N}])` : String.raw`(?![\p{L}\p{N}\-@]|:\d|\.[\p{L}\p{N}])`;
    if (new RegExp(String.raw`(?<![\p{L}\p{N}])` + exact + end, 'u').test(text)) found.add(o);
  }
  return found.size === 1 ? [...found][0] : '';
}

// Buttons of a local tool that start, switch on, publish, delete or bring in something: the user's yes comes first,
// besides the words that need a yes on every site (webtask-core.js). In the languages of the interface.
const TOOL_WORDS = [
  'execute', 'run', 'rerun', 're-run', 'test workflow', 'test step', 'test', 'start', 'restart', 'stop', 'trigger', 'activate', 'deactivate', 'active', 'inactive',
  'enable', 'disable', 'publish', 'unpublish', 'deploy', 'delete', 'remove', 'clear', 'reset', 'import', 'export', 'install', 'uninstall', 'update', 'upgrade',
  'credential', 'credentials', 'api key', 'token', 'secret', 'command', 'code', 'share', 'invite', 'send', 'duplicate', 'archive', 'restore', 'shut down', 'shutdown',
  'ausfuhren', 'starten', 'neu starten', 'stoppen', 'testen', 'aktivieren', 'deaktivieren', 'veroffentlichen', 'loschen', 'entfernen', 'importieren', 'exportieren', 'installieren', 'zurucksetzen', 'senden', 'teilen',
  'ejecutar', 'iniciar', 'detener', 'probar', 'activar', 'desactivar', 'publicar', 'eliminar', 'borrar', 'importar', 'exportar', 'instalar', 'enviar', 'compartir',
  'executer', 'lancer', 'demarrer', 'arreter', 'tester', 'activer', 'desactiver', 'publier', 'supprimer', 'importer', 'exporter', 'installer', 'envoyer', 'partager',
  'esegui', 'eseguire', 'avvia', 'avviare', 'ferma', 'prova', 'attiva', 'attivare', 'disattiva', 'pubblica', 'elimina', 'eliminare', 'importa', 'esporta', 'installa', 'invia', 'condividi',
  'calistir', 'baslat', 'durdur', 'dene', 'etkinlestir', 'devre disi', 'yayinla', 'sil', 'kaldir', 'ice aktar', 'disa aktar', 'yukle', 'gonder', 'paylas',
];
const TOOL_PARTS = ['\u0627\u062c\u0631\u0627', '\u0634\u0631\u0648\u0639', '\u062a\u0648\u0642\u0641', '\u0622\u0632\u0645\u0627\u06cc\u0634', '\u0641\u0639\u0627\u0644', '\u063a\u06cc\u0631\u0641\u0639\u0627\u0644', '\u0627\u0646\u062a\u0634\u0627\u0631', '\u062d\u0630\u0641', '\u067e\u0627\u06a9', '\u0648\u0627\u0631\u062f \u06a9\u0631\u062f\u0646', '\u062f\u0631\u0648\u0646‌\u0631\u06cc\u0632\u06cc', '\u0646\u0635\u0628', '\u0627\u0631\u0633\u0627\u0644',
  '\u062a\u0634\u063a\u064a\u0644', '\u062a\u0646\u0641\u064a\u0630', '\u0628\u062f\u0621', '\u0625\u064a\u0642\u0627\u0641', '\u0627\u064a\u0642\u0627\u0641', '\u0627\u062e\u062a\u0628\u0627\u0631', '\u062a\u0641\u0639\u064a\u0644', '\u062a\u0639\u0637\u064a\u0644', '\u0646\u0634\u0631', '\u062d\u0630\u0641', '\u0625\u0632\u0627\u0644\u0629', '\u0627\u0633\u062a\u064a\u0631\u0627\u062f', '\u062a\u0635\u062f\u064a\u0631', '\u062a\u062b\u0628\u064a\u062a', '\u0625\u0631\u0633\u0627\u0644', '\u0645\u0634\u0627\u0631\u0643\u0629',
  '执行', '运行', '启动', '停止', '测试', '激活', '启用', '停用', '禁用', '发布', '删除', '移除', '导入', '导出', '安装', '发送', '分享',
  '実行', '開始', '停止', 'テスト', '有効', '無効', '公開', '削除', 'インポート', 'エクスポート', 'インストール', '送信', '共有'];
const fold = (s) => String(s || '').normalize('NFKD').replace(/\p{M}/gu, '').replace(/ı/g, 'i').toLowerCase();
const TOOL_RE = new RegExp('(?<![\\p{L}\\p{N}])(' + TOOL_WORDS.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|') + ')(?![\\p{L}\\p{N}])', 'u');

function needsYesInTool(label) {
  const s = fold(label);
  if (!s.trim()) return false;
  return TOOL_RE.test(s) || TOOL_PARTS.some((w) => String(label).includes(w));
}

// ── The list on disk: { "<account>": [{ origin, added, used }] } ──
function readAll(file) {
  try {
    const all = JSON.parse(fs.readFileSync(file, 'utf8'));
    return all && typeof all === 'object' && !Array.isArray(all) ? all : {};
  } catch (e) {
    return {};
  }
}

// the entries of one account; what this version would not accept is left out (a file changed by hand, an older one)
function readList(file, account = '') {
  const list = readAll(file)[String(account)];
  return (Array.isArray(list) ? list : [])
    .filter((e) => e && typeof e.origin === 'string' && parseEntry(e.origin).origin === e.origin)
    .slice(0, MAX_ENTRIES)
    .map((e) => ({ origin: e.origin, added: String(e.added || ''), used: String(e.used || '') }));
}

function writeList(file, account, list) {
  const all = readAll(file);
  all[String(account)] = list.slice(0, MAX_ENTRIES);
  const tmp = `${file}.tmp`;
  fs.writeFileSync(tmp, JSON.stringify(all, null, 1));
  fs.renameSync(tmp, file);
}

// the storage of one tool: its own, so that two tools on the same host do not share cookies
function partitionOf(origin) {
  return `persist:starkllm-local-${String(origin).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')}`;
}

module.exports = { MAX_ENTRIES, parseEntry, isOwnAddress, originOfRequest, isListed, mayRequest, isLoopbackAddress, taskOrigin, needsYesInTool, readList, writeList, partitionOf };
