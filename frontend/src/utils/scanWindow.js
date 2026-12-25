// The Scan window (components/ScanDialog.jsx, docs/design/eyes.md 2.2): the error code of an answer, the starting
// choices for a scanner and the order of the pages. No imports, so the tests can load it; the texts are in
// utils/scanTexts.js.

/** The error code of a failed request: the engine's {detail: {code}}, else by the HTTP status. */
export function errorCode(status, body) {
  const code = body && body.detail && typeof body.detail === 'object' ? body.detail.code : '';
  if (code) return code;
  if (status === 403) return 'admin';
  if (status === 404) return 'ended';
  return 'bad_answer';
}

/** The starting choices for a scanner: the feeder when it has one (letters often have several pages), grey. */
export function startChoices(abilities) {
  const a = abilities || {};
  return {
    source: a.feeder ? 'Feeder' : 'Platen',
    color: 'Grayscale8',
    duplex: false,
  };
}

/** The ids in a new order: one page moved by delta places (-1 earlier, +1 later); unchanged at the ends. */
export function moved(ids, id, delta) {
  const from = ids.indexOf(id);
  const to = from + delta;
  if (from < 0 || to < 0 || to >= ids.length) return ids;
  const out = ids.slice();
  out.splice(from, 1);
  out.splice(to, 0, id);
  return out;
}

/** What the user typed as the scanner's address, for the engine: "192.168.1.40", "scanner.local:8080", "[fe80::1]:443"
 *  or "http://192.168.1.40:8080/eSCL" give { host, port?, https?, rs? }; anything else is passed on as the host and the
 *  engine says whether it is a home-network address. */
export function parseAddress(text) {
  const raw = String(text || '').trim();
  const url = raw.match(/^(https?):\/\/(\[[^\]]+\]|[^/:?#\s]+)(?::(\d{1,5}))?(\/[^?#\s]*)?$/i);
  if (url) {
    const https = url[1].toLowerCase() === 'https';
    const out = { host: url[2].replace(/^\[|\]$/g, ''), port: url[3] ? Number(url[3]) : (https ? 443 : 80), https };
    const rs = (url[4] || '').replace(/^\/+|\/+$/g, '');
    if (rs) out.rs = rs;
    return out;
  }
  const v6 = raw.match(/^\[([^\]]+)\](?::(\d{1,5}))?$/);
  if (v6) return v6[2] ? { host: v6[1], port: Number(v6[2]) } : { host: v6[1] };
  const hostPort = raw.match(/^([^:\s/[\]]+):(\d{1,5})$/);
  if (hostPort) return { host: hostPort[1], port: Number(hostPort[2]) };
  return { host: raw };
}

export const POLL_MS = 1000;
