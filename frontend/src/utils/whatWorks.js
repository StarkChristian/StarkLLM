// What works at the connection level (backend/app/services/what_works.py). While connected, the list looks ahead: what
// will work when it is closed.
export async function loadWhatWorks(token, { offline, language }) {
  const desktop = typeof window !== 'undefined' && Boolean(window.starkllmDesktop);
  const q = new URLSearchParams({ language, desktop: String(desktop) });
  if (!offline) q.set('level', 'confidential');
  const res = await fetch(`/api/v1/privacy/what-works?${q}`, { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const body = await res.json();
  if (!body || !Array.isArray(body.rows)) throw new Error('not a list'); // an older engine
  return body;
}
