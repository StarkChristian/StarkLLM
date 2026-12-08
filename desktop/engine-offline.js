// The "fully offline" switch lives in the desktop app (netguard.js) and in the engine on this PC
// (backend/app/core/netguard.py). The switch of the app sets both: the person at the desktop app owns this PC (like the
// first-start question), so the engine accepts it as a request of the desktop app (engine-trust.js;
// backend/app/core/app_auth.py; backend/app/api/privacy.py, /privacy/offline/desktop).
//
// One rule keeps the two equal: "offline" wins.
//   on:  the app goes offline at once (cutting connections is always safe), then the engine is told.
//   off: the engine is asked first. When it refuses, it stays offline and so does the app. When it cannot be
//        reached (not started yet, or not installed: the first start needs the internet to get it), the app goes
//        online anyway, so nobody is locked out of the download; the page reconciles the two when the engine runs.
// Whatever happens to the engine is in the returned state (engine, engineError), never silently dropped.
const { appRequest } = require('./engine-trust');

const OFFLINE_PATH = '/api/v1/privacy/offline/desktop';
// The privacy switch (privacy-level.js) is the same switch with three levels: connected, offline, confidential.
const LEVEL_PATH = '/api/v1/privacy/level/desktop';
const RANK = { connected: 0, offline: 1, confidential: 2 };

// -> { ok: true, offline } | { ok: false, reason: 'unreachable' | 'refused', status, error }
async function setEngineOffline({ fetchFn, apiUrl, secret, on, timeoutMs = 5000 }) {
  let res;
  try {
    res = await appRequest({ apiUrl, secret, path: OFFLINE_PATH, method: 'PUT', body: { enabled: Boolean(on) }, fetchImpl: fetchFn, timeoutMs });
  } catch (e) { // nothing answers, or not our engine
    return { ok: false, reason: 'unreachable', status: null, error: String((e && e.message) || e) };
  }
  let body = null;
  try {
    body = await res.json();
  } catch (e) {
    // no JSON: the status says enough
  }
  if (!res.ok) return { ok: false, reason: 'refused', status: res.status, error: (body && body.detail) || `HTTP ${res.status}` };
  return { ok: true, offline: Boolean(body && body.offline) };
}

// The level for the engine, as a request of the desktop app like the switch above. An engine of an earlier version
// does not know the address: it gets on or off.
// -> { ok: true, offline, level } | { ok: false, reason: 'unreachable' | 'refused', status, error }
async function setEngineLevel({ fetchFn, apiUrl, secret, level, timeoutMs = 5000 }) {
  let res;
  try {
    res = await appRequest({ apiUrl, secret, path: LEVEL_PATH, method: 'PUT', body: { level }, fetchImpl: fetchFn, timeoutMs });
  } catch (e) { // nothing answers, or not our engine
    return { ok: false, reason: 'unreachable', status: null, error: String((e && e.message) || e) };
  }
  if (res.status === 404 || res.status === 405) {
    const r = await setEngineOffline({ fetchFn, apiUrl, secret, on: level !== 'connected', timeoutMs });
    return r.ok ? { ...r, level: r.offline ? 'offline' : 'connected' } : r;
  }
  let body = null;
  try {
    body = await res.json();
  } catch (e) {
    // no JSON: the status says enough
  }
  if (!res.ok) return { ok: false, reason: 'refused', status: res.status, error: (body && body.detail) || `HTTP ${res.status}` };
  const offline = Boolean(body && body.offline);
  return { ok: true, offline, level: (body && body.level) || (offline ? 'offline' : 'connected') };
}

// The same rule as switchOffline, for three levels: the more private side wins.
//   more private: the app at once, then the engine.   less private: the engine first; when it refuses, nothing changes.
// setEngine(level) -> what setEngineLevel returns.
// -> { level, offline (the app), engine, engineLevel (null when unknown), engineError, engineDetail, stopped }
// stopped: the features whose running transfers closing the switch ended (netguard.js, lastStopped)
async function switchLevel({ guard, level, setEngine }) {
  let r;
  let stopped = [];
  if (RANK[level] >= RANK[guard.getLevel()]) {
    guard.setLevel(level);
    if (guard.lastStopped) stopped = guard.lastStopped();
    r = await safely(setEngine, level);
  } else {
    r = await safely(setEngine, level);
    if (r.ok || r.reason === 'unreachable') guard.setLevel(level);
  }
  return {
    level: guard.getLevel(),
    offline: guard.isOffline(),
    engine: r.ok ? r.offline : null,
    engineLevel: r.ok ? r.level : null,
    engineError: r.ok ? null : r.reason,
    engineDetail: r.ok ? null : r.error || null,
    stopped
  };
}

// guard: the app's network guard; setEngine(on) -> what setEngineOffline returns.
// -> { offline (the app), engine (true/false, null when unknown), engineError (null, 'unreachable', 'refused'), engineDetail }
async function switchOffline({ guard, on, setEngine }) {
  const wanted = Boolean(on);
  let r;
  if (wanted) {
    guard.setOffline(true);
    r = await safely(setEngine, true);
  } else {
    r = await safely(setEngine, false);
    if (r.ok || r.reason === 'unreachable') guard.setOffline(false);
  }
  return {
    offline: guard.isOffline(),
    engine: r.ok ? r.offline : null,
    engineError: r.ok ? null : r.reason,
    engineDetail: r.ok ? null : r.error || null
  };
}

async function safely(setEngine, on) {
  try {
    return await setEngine(on);
  } catch (e) {
    return { ok: false, reason: 'unreachable', status: null, error: String((e && e.message) || e) };
  }
}

module.exports = { setEngineOffline, switchOffline, OFFLINE_PATH, setEngineLevel, switchLevel, LEVEL_PATH };
