// Calls to the document bank of the engine (/api/v1/docbank). The bank session lives in this window's memory only:
// it is never written to any storage of the browser, so closing or reloading the window locks the bank.
let session = null;
const listeners = new Set();

function setSession(value) {
  if (session === value) return;
  session = value;
  for (const fn of [...listeners]) fn(Boolean(session));
}

export const bankIsOpen = () => Boolean(session);

/** Calls fn(open) whenever the bank opens or locks; returns the function that stops it. */
export function onBankOpenChange(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

/** The desktop app's side of the lock (Windows confirms the user); null in a plain browser. */
export function desktopBank() {
  return (typeof window !== 'undefined' && window.starkllmDesktop && window.starkllmDesktop.docbank) || null;
}

/** One call. -> { ok, status, data, code, field }; code is the engine's stable word ("docbank_locked", "bad_field"). */
export async function bankCall(token, path, { method = 'GET', json, form, blob = false } = {}) {
  const headers = { Authorization: `Bearer ${token}` };
  if (session) headers['X-Docbank-Session'] = session;
  if (json !== undefined) headers['Content-Type'] = 'application/json';
  let res;
  try {
    res = await fetch(`/api/v1/docbank${path}`, { method, headers, body: form || (json !== undefined ? JSON.stringify(json) : undefined), cache: 'no-store' });
  } catch (_) {
    return { ok: false, status: 0, data: null, code: 'no_connection' };
  }
  if (res.ok) return { ok: true, status: res.status, data: blob ? await res.blob() : await res.json().catch(() => ({})) };
  const body = await res.json().catch(() => ({}));
  const detail = body && typeof body.detail === 'object' && body.detail ? body.detail : {};
  const code = detail.code || body.code || (res.status === 423 ? 'docbank_locked' : `http_${res.status}`);
  if (code === 'docbank_locked' || code === 'protection_locked') setSession(null);
  return { ok: false, status: res.status, data: body, code, field: detail.field || '' };
}

/** Open the bank. With the lock "device" Windows asks first (confirmText is the sentence in Windows' dialog).
 *  -> { ok } or { ok: false, reason: 'cancelled' | 'refused' | 'no_desktop' | <engine code> } */
export async function openBank(token, lockMode, confirmText) {
  let ticket = null;
  if (lockMode === 'device') {
    const bridge = desktopBank();
    if (!bridge) return { ok: false, reason: 'no_desktop' };
    let answer = null;
    try { answer = await bridge.confirm(confirmText); } catch (_) { answer = null; }
    if (!answer || !answer.ok) return { ok: false, reason: (answer && answer.reason) || 'refused' };
    ticket = answer.ticket;
  }
  const r = await bankCall(token, '/open', { method: 'POST', json: { ticket } });
  if (!r.ok) return { ok: false, reason: r.code };
  setSession(r.data.session);
  return { ok: true, idleSeconds: r.data.idle_seconds };
}

export async function lockBank(token) {
  const had = session;
  setSession(null);
  if (had && token) await bankCall(token, '/lock', { method: 'POST' });
}
