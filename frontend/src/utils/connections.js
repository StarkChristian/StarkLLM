// Settings › Connections (docs/connections.md): only in the desktop app, which installs and starts the connections.
import { formatBytes as formatBytesIn } from '../i18n/locales.js';
export const connectionsBridge = () => (typeof window !== 'undefined' && window.starkllmDesktop && window.starkllmDesktop.connections) || null;
export const hasConnections = () => Boolean(connectionsBridge());

// the first values of a generated form: the field's default, else empty (a checkbox: off)
export function initialValues(fields) {
  const v = {};
  for (const f of fields || []) {
    if (f.kind === 'checkbox') v[f.id] = f.default === true;
    else if (f.kind === 'secret') v[f.id] = '';
    else v[f.id] = f.default === undefined || f.default === null ? '' : String(f.default);
  }
  return v;
}

// the required fields that are still empty (the desktop app checks again)
export function missingRequired(fields, values) {
  return (fields || []).filter((f) => f.required && f.kind !== 'checkbox' && !String((values || {})[f.id] ?? '').trim()).map((f) => f.id);
}

// 12345 -> "12 KB", in the locale's digits
export function formatBytes(n, locale = 'en') {
  return formatBytesIn(n, locale, { fixed: true });
}

// the order of the tool list: what reads first, what runs or deletes last, what is always off at the end
const RANK = { read: 0, write: 1, exec: 2, blocked: 3 };
export const sortTools = (tools) => [...(tools || [])].sort((a, b) => (RANK[a.tier] ?? 2) - (RANK[b.tier] ?? 2) || String(a.name).localeCompare(String(b.name)));

// the servers of one page: Settings › Connections shows catalog and bundle entries, Local Tools the ones added by hand
export const serversOfKinds = (servers, kinds) => (servers || []).filter((s) => kinds.includes(s.kind || 'manual'));

// ── the Connections page (components/ConnectionsDirectory.jsx) ──
// its filter chips: a group is one or more catalog categories; a category no group names is under "More"
export const GROUPS = [
  { id: 'documents', categories: ['files', 'documents'] },
  { id: 'mail', categories: ['mail', 'calendar'] },
  { id: 'notes', categories: ['notes', 'research'] },
  { id: 'office', categories: ['office'] },
  { id: 'automation', categories: ['home', 'automation'] },
  { id: 'creative', categories: ['3d', 'images', 'video'] },
  { id: 'more', categories: [] },
];
export const groupOf = (category) => (GROUPS.find((g) => g.categories.includes(category)) || GROUPS[GROUPS.length - 1]).id;
// the chips worth showing: "All" and each group that has an entry
export const groupsPresent = (entries) => GROUPS.filter((g) => (entries || []).some((e) => groupOf(e.category) === g.id)).map((g) => g.id);

// an entry that can be installed and used on this computer (the "Only what works on this computer" switch)
export const worksHere = (e) => e.here !== false && !e.offHere && e.status === 'ready';

// search: every word must appear in the name, description, publisher, needed app, category or tags (also in the
// words of the page's language: tagText); case and accents do not count
const fold = (s) => String(s || '').toLocaleLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g, '');
// a word is found where a word of the text starts ("letter" is not inside "program" in Persian); Chinese and Japanese
// have no spaces between words: found anywhere
const CJK = /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}]/u;
const escape = (w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const finds = (text, w) => (CJK.test(w) ? text.includes(w) : new RegExp(`(^|[\\s\\p{P}\\p{S}\\u200c])${escape(w)}`, 'u').test(text));
export function filterEntries(entries, { query = '', group = 'all', hereOnly = false, tagText = () => '' } = {}) {
  const words = fold(query).split(/\s+/).filter(Boolean);
  return (entries || []).filter((e) => (group === 'all' || groupOf(e.category) === group) && (!hereOnly || worksHere(e))
    && words.every((w) => finds(fold([e.name, e.description, e.publisher, e.needsApp, e.category, ...(e.tags || []), ...(e.tags || []).map(tagText)].join(' ')), w)));
}

// a small colour tile with the first letters of the name instead of a logo of another company: the same entry always
// gets the same colour
export function tileOf(id, name) {
  let h = 0;
  for (const ch of String(id)) h = (h * 31 + ch.codePointAt(0)) % 360;
  const letters = String(name || id).replace(/[^\p{L}\p{N} ]/gu, '').split(/\s+/).filter(Boolean);
  const text = letters.length > 1 ? letters[0][0] + letters[1][0] : String(letters[0] || id).slice(0, 2);
  return { text: text.toUpperCase(), hue: h };
}
