// The key of an online AI service (Settings > Model; docs/cloud-key.md). In the desktop app it goes to the key store of the
// computer (desktop/cloud-key.js), one per account: this page hands it over once and only learns that one is saved and
// for which address; the engine gets it from the desktop app. A page in a plain browser has no such place: the key stays
// in the memory of the page until it is closed or loaded again.
//
// Earlier versions kept the key in this window's storage (OLD). It is handed over once, to the account signed in then,
// and leaves the storage only after the key store confirmed it. Without a key store it stays until the user removes or
// replaces it, so nobody loses a key without being told.
const OLD = 'llm_api_key';
export const DEFAULT_ADDRESS = 'https://api.openai.com/v1';

const env = { win: () => (typeof window === 'undefined' ? null : window) };
const bridge = () => env.win()?.starkllmDesktop?.cloudKey || null;
const read = (name) => { try { return env.win().localStorage.getItem(name) || ''; } catch { return ''; } };
const drop = () => { try { env.win().localStorage.removeItem(OLD); } catch { /* no storage */ } };

let held = null;    // { token, key, address }: a page without the desktop app
let moving = null;  // the one hand-over that is running

export function originOf(address) {
  try { return new URL(String(address || '').trim() || DEFAULT_ADDRESS).origin; } catch { return ''; }
}
export const hostOf = (address) => originOf(address).replace(/^https?:\/\//, '');

// the key of an earlier version goes to the key store; a key that is saved there already is not replaced
export function moveOldKey(token) {
  if (!token || !bridge() || !read(OLD)) return Promise.resolve(false);
  if (!moving) {
    moving = (async () => {
      const b = bridge();
      const now = await b.status(token);
      if (!now || !now.ok) return false;
      if (now.saved === 'store') { drop(); return true; }
      const r = await b.save(token, read(OLD), read('llm_base_url') || DEFAULT_ADDRESS);
      if (!r || !r.ok || r.saved !== 'store') return false;
      drop();
      return true;
    })().catch(() => false).finally(() => { moving = null; });
  }
  return moving;
}

// { place, address }: place is 'store', 'app' (until the app ends), 'page' (until the page is closed), 'old' (the storage
// of an earlier version) or '' (no key); safe: there is a key store
export async function keyStatus(token) {
  const b = bridge();
  if (!b) {
    if (held && held.token === token) return { place: 'page', address: held.address, safe: false };
    return { place: read(OLD) ? 'old' : '', address: read(OLD) ? read('llm_base_url') || DEFAULT_ADDRESS : '', safe: false };
  }
  await moveOldKey(token);
  const s = await b.status(token).catch(() => null);
  if (!s || !s.ok) return { place: read(OLD) ? 'old' : '', address: '', safe: true };
  if (read(OLD)) return { place: 'old', address: s.address || '', safe: Boolean(s.available) };
  return { place: s.saved === 'session' ? 'app' : s.saved, address: s.address || '', safe: Boolean(s.available) };
}

// true when the key is kept (in the key store, or until the app or the page is closed)
export async function saveKey(token, key, address) {
  const text = String(key || '').trim();
  if (!/^[\x21-\x7e]{1,4096}$/.test(text)) return false;
  const b = bridge();
  if (b) {
    const r = await b.save(token, text, String(address || '').trim() || DEFAULT_ADDRESS).catch(() => null);
    if (!r || !r.ok) return false;
  } else {
    held = { token, key: text, address: String(address || '').trim() || DEFAULT_ADDRESS };
  }
  drop();
  return true;
}

export async function removeKey(token) {
  held = null;
  const b = bridge();
  const r = b ? await b.remove(token).catch(() => null) : { ok: true };
  if (!r || !r.ok) return false;
  drop();
  return true;
}

// Before a question: in the desktop app the engine gets the key from there and the request carries none (undefined).
// A page in a browser puts its own key on it, for the address it was entered for only.
export async function keyForRequest(token) {
  const address = read('llm_base_url');
  if ((read('llm_provider') || 'ollama') === 'ollama' && !address) return undefined;
  const b = bridge();
  if (b) {
    await moveOldKey(token);
    const r = await b.deliver(token).catch(() => null);
    if (r && r.ok && r.saved) return undefined;
    return read(OLD) || undefined;
  }
  if (held && held.token === token) return originOf(held.address) === originOf(address) ? held.key : undefined;
  return read(OLD) || undefined;
}

// signing out: what is kept for this session only is gone; a saved key waits for the next sign-in
export function forgetSession(token) {
  held = null;
  try { Promise.resolve(bridge()?.signedOut(token)).catch(() => {}); } catch { /* not the desktop app */ }
}
