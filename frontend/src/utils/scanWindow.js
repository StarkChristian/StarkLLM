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

export const POLL_MS = 1000;
