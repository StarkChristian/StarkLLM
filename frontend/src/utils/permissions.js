// Who may do what (desktop/permissions-core.js, docs/design/safe-agent.md section 5): what the settings page needs
// besides the desktop calls. The rules themselves are decided in the desktop app; the page only shows them and passes
// the user's choice on. A widening is asked once more in a dialog of the app.

export const permissionsBridge = () => (typeof window !== 'undefined' && window.starkllmDesktop && window.starkllmDesktop.permissions) || null;

export const CLASSES = ['read', 'prepare', 'outward'];

// the levels a cell offers; an empty list: the cell is fixed in this version and shown as text
export function choicesFor(kind, cls) {
  if (cls === 'read') return kind === 'site' || kind === 'connection' || kind === 'web' ? ['allow', 'ask', 'never'] : [];
  if (cls === 'prepare') return kind === 'connection' ? ['ask', 'never'] : [];
  if (cls === 'outward') return kind === 'site' || kind === 'connection' ? ['ask', 'never'] : [];
  return [];
}

// why a cell is fixed: a key of the page's texts
export function fixedWhy(kind, cls, levels) {
  if (levels && levels.read === 'never' && cls !== 'read') return 'closed';
  if (kind === 'site' && cls === 'prepare') return 'fields';
  return '';
}

// the two rows of the web that are not about one site (deep research): reading only
export const WEB_SUBJECTS = [{ kind: 'web', what: 'search' }, { kind: 'web', what: 'read' }];

// a site the user typed: "https://www.Example.org/x" or "example.org" -> "example.org"; '' when it is no site address
export function hostFromText(text) {
  let s = String(text || '').trim().toLowerCase();
  if (!s || s.length > 260 || /\s/.test(s)) return '';
  if (!/^[a-z][a-z0-9+.-]*:\/\//.test(s)) s = `https://${s}`;
  let host = '';
  try {
    const u = new URL(s);
    if (u.protocol !== 'http:' && u.protocol !== 'https:') return '';
    if (u.username || u.password) return '';
    host = u.hostname;
  } catch { return ''; }
  host = host.replace(/\.+$/, '').replace(/^www\./, '');
  if (!/^[a-z0-9-]+(\.[a-z0-9-]+)+$/.test(host) || /^[\d.]+$/.test(host) || host === 'localhost' || host.endsWith('.localhost')) return '';
  return host;
}

// the rows of the page: the sites the user set something for (and ones just typed), then the connections
export function rowsOf(list, typed, connections) {
  const rows = Array.isArray(list && list.rows) ? list.rows : [];
  const sites = rows.filter((r) => r && r.subject && r.subject.kind === 'site')
    .map((r) => ({ key: r.key, subject: r.subject, name: r.subject.host, levels: r.levels, set: true }));
  for (const t of Array.isArray(typed) ? typed : []) {
    if (t && t.key && !sites.some((s) => s.key === t.key)) sites.push({ ...t, set: false });
  }
  sites.sort((a, b) => a.name.localeCompare(b.name));
  const conns = (Array.isArray(connections) ? connections : []).filter((c) => c && c.key && c.levels)
    .map((c) => ({ key: c.key, subject: c.subject, name: c.name, levels: c.levels, set: rows.some((r) => r.key === c.key) }));
  return { sites, connections: conns };
}
