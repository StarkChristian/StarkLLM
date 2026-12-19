// Web search with the user's own key of a search service (Settings > Answers and AI model > For experts; docs/search-key.md).
// The key goes to the key store of the computer like the key of an online AI service (cloudKey.js): this page hands it
// over once and only learns that one is saved and for which service. Without the desktop app there is no such place, so
// there is no own key.
export const SEARCH_SERVICES = [
  { id: 'brave', name: 'Brave Search', page: 'https://brave.com/search/api/' },
  { id: 'mojeek', name: 'Mojeek', page: 'https://www.mojeek.com/services/search/web-search-api/' },
];
export const searchServiceName = (id) => SEARCH_SERVICES.find((s) => s.id === id)?.name || '';

const bridge = () => (typeof window === 'undefined' ? null : window.starkllmDesktop?.searchKey) || null;
const fine = (r) => (r && r.ok ? r : null);

// { here, service, safe }: here: the desktop app is there; service: of the saved key, ''; safe: there is a key store
export async function searchKeyStatus(token) {
  const b = bridge();
  const s = b && fine(await b.status(token).catch(() => null));
  return { here: Boolean(b), service: s && s.saved ? s.address : '', safe: !s || Boolean(s.available) };
}

export async function saveSearchKey(token, key, service) {
  const text = String(key || '').trim();
  const b = bridge();
  if (!b || !searchServiceName(service) || !/^[\x21-\x7e]{1,4096}$/.test(text)) return false;
  return Boolean(fine(await b.save(token, text, service).catch(() => null)));
}

export async function removeSearchKey(token) {
  const b = bridge();
  return Boolean(b && fine(await b.remove(token).catch(() => null)));
}

// before a question with web search: the engine may have been started again since
export async function deliverSearchKey(token) {
  const b = bridge();
  const r = b && fine(await b.deliver(token).catch(() => null));
  return Boolean(r && r.taken);
}

// one search with the saved key -> '' (it works) or why not: key, quota, busy, unreachable, offline, failed
export async function testSearchKey(token) {
  await deliverSearchKey(token);
  try {
    const r = await fetch('/api/v1/search-key/test', { method: 'POST', headers: { Authorization: `Bearer ${token}` } });
    const d = r.ok ? await r.json() : { reason: 'failed' };
    return d.ok ? '' : d.reason || 'failed';
  } catch {
    return 'failed';
  }
}

export function forgetSearchSession(token) {
  try { Promise.resolve(bridge()?.signedOut(token)).catch(() => {}); } catch { /* not the desktop app */ }
}

// what the engine says about the service asked for this answer: { service, reason, found } or null
export function webServiceOf(headers) {
  try {
    const own = JSON.parse(decodeURIComponent(headers.get('X-Web-Service') || 'null'));
    return own && searchServiceName(own.service) ? own : null;
  } catch {
    return null;
  }
}

// The pages an export or a copy may hold: the services do not allow keeping what they found.
export const keptWebSources = (msg) => (msg.webService && !msg.webService.reason ? [] : msg.webSources || []);
