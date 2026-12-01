// The "fully offline" switch lives in the desktop app (netguard.js) and in the engine on this PC
// (backend/app/core/netguard.py). The switch of the app sets both: the person at the desktop app owns this PC (like the
// first-start question), so the engine accepts it with the key derived from its SECRET_KEY, the same key as the
// desktop session (backend/app/api/auth.py, desktop_key; backend/app/api/privacy.py, /privacy/offline/desktop).
//
// One rule keeps the two equal: "offline" wins.
//   on:  the app goes offline at once (cutting connections is always safe), then the engine is told.
//   off: the engine is asked first. When it refuses, it stays offline and so does the app. When it cannot be
//        reached (not started yet, or not installed: the first start needs the internet to get it), the app goes
//        online anyway, so nobody is locked out of the download; the page reconciles the two when the engine runs.
// Whatever happens to the engine is in the returned state (engine, engineError), never silently dropped.
const crypto = require('crypto');
const netlevel = require('./netlevel');

const OFFLINE_PATH = '/api/v1/privacy/offline/desktop';

function desktopKey(secret) {
  return crypto.createHmac('sha256', secret).update('starkllm-desktop-session').digest('hex');
}

// -> { ok: true, offline } | { ok: false, reason: 'unreachable' | 'refused', status, error }
async function setEngineOffline({ fetchFn, apiUrl, key, on, timeoutMs = 5000 }) {
  let res;
  try {
    res = await fetchFn(`${apiUrl}${OFFLINE_PATH}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-Desktop-Key': key },
      body: JSON.stringify({ enabled: Boolean(on) }),
      signal: AbortSignal.timeout(timeoutMs)
    });
  } catch (e) {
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

// ---- the connection levels (netlevel.js): the same rule, with "the stricter one wins" instead of "offline wins" ----
const LEVEL_PATH = '/api/v1/privacy/level/desktop';

// -> { ok: true, offline, level } | { ok: false, reason, status, error }. tighten: the engine never opens anything.
// An engine without levels (an older one in Docker) answers 404: it is told on or off.
async function setEngineLevel({ fetchFn, apiUrl, key, level, tighten = false, timeoutMs = 5000 }) {
  let res;
  try {
    res = await fetchFn(`${apiUrl}${LEVEL_PATH}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-Desktop-Key': key },
      body: JSON.stringify({ level, tighten }),
      signal: AbortSignal.timeout(timeoutMs)
    });
  } catch (e) {
    return { ok: false, reason: 'unreachable', status: null, error: String((e && e.message) || e) };
  }
  if (res.status === 404) {
    const r = await setEngineOffline({ fetchFn, apiUrl, key, on: level !== 'connected', timeoutMs });
    return r.ok ? { ...r, level: r.offline ? 'confidential' : 'connected' } : r;
  }
  let body = null;
  try {
    body = await res.json();
  } catch (e) {
    // no JSON: the status says enough
  }
  if (!res.ok) return { ok: false, reason: 'refused', status: res.status, error: (body && body.detail) || `HTTP ${res.status}` };
  return { ok: true, offline: Boolean(body && body.offline), level: netlevel.known(body && body.level), stopped: (body && body.stopped) || [] };
}

// setEngine(level, tighten) -> what setEngineLevel returns. Closing (or the same level): the app at once, then the
// engine, and the app follows an engine that is stricter. Opening: the engine is asked first (see above).
async function switchLevel({ guard, level, setEngine }) {
  let r;
  const stopped = [];
  if (level !== 'connected' && netlevel.rank(level) >= netlevel.rank(guard.level())) {
    guard.setLevel(level);
    stopped.push(...guard.lastStopped());
    r = await safely((l) => setEngine(l, true), level);
    if (r.ok) {
      const wanted = netlevel.stricter(level, r.level);
      if (wanted !== level) stopped.push(...(guard.setLevel(wanted) && guard.lastStopped()));
      stopped.push(...(r.stopped || []));
    }
  } else {
    r = await safely((l) => setEngine(l, false), level);
    if (r.ok || r.reason === 'unreachable') guard.setLevel(level);
  }
  return {
    level: guard.level(),
    offline: guard.isOffline(),
    engine: r.ok ? r.offline : null,
    engineLevel: r.ok ? r.level : null,
    engineError: r.ok ? null : r.reason,
    engineDetail: r.ok ? null : r.error || null,
    stopped: [...new Set(stopped)].sort() // the features whose running transfers were ended
  };
}

// Where the confirmed home networks are, for the level "home" of the engine. It forgets them after a short while.
const HOME_PATH = '/api/v1/privacy/home-network/desktop';
async function setEngineHome({ fetchFn, apiUrl, key, subnets, timeoutMs = 5000 }) {
  const res = await fetchFn(`${apiUrl}${HOME_PATH}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', 'X-Desktop-Key': key },
    body: JSON.stringify({ subnets }),
    signal: AbortSignal.timeout(timeoutMs)
  });
  return res.ok;
}

async function safely(setEngine, on) {
  try {
    return await setEngine(on);
  } catch (e) {
    return { ok: false, reason: 'unreachable', status: null, error: String((e && e.message) || e) };
  }
}

module.exports = { desktopKey, setEngineOffline, switchOffline, OFFLINE_PATH, setEngineLevel, switchLevel, LEVEL_PATH, setEngineHome, HOME_PATH };
