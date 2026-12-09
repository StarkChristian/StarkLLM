// The "fully offline" switch lives in two places: the engine (backend/app/core/netguard.py) and, in the desktop app,
// the app itself (desktop/netguard.js). One rule keeps them equal: "offline" wins. Whichever side is offline, the other
// is switched offline too; turning it off turns both off.

import { isLevel, rank, morePrivate } from './privacyLevel.js';

const OFFLINE_EVENT = 'starkllm:offline';

const desktop = () => (typeof window !== 'undefined' ? window.starkllmDesktop : undefined);
const auth = (token) => ({ Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' });

async function engineStatus(token) {
  const res = await fetch('/api/v1/privacy/status', { headers: auth(token) });
  return res.ok ? res.json() : null;
}

// Why the switch did not change. code: 'not_allowed' (the engine refused: only the administrator, or the account that
// turned it on, may turn it off), 'engine_unreachable' (the desktop app could not reach the engine), 'failed'.
export class OfflineSwitchError extends Error {
  constructor(code, message) {
    super(message || code);
    this.name = 'OfflineSwitchError';
    this.code = code;
  }
}

async function engineSet(token, enabled) {
  const res = await fetch('/api/v1/privacy/offline', { method: 'PUT', headers: auth(token), body: JSON.stringify({ enabled }) });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new OfflineSwitchError(res.status === 403 ? 'not_allowed' : 'failed', body.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

// the features whose running transfers the last change of the switch ended (desktop app; PrivacyPanel, featureLabel)
let stopped = [];
export const lastStopped = () => stopped;
const keepStopped = (r) => { stopped = r && Array.isArray(r.stopped) ? r.stopped : []; };

function announce(offline) {
  window.dispatchEvent(new CustomEvent(OFFLINE_EVENT, { detail: offline }));
}

// Reads both sides and makes them equal; returns { offline, desktop (bool or null), engine (bool or null) }.
export async function readOffline(token) {
  let engine = null;
  let app = null;
  try { const s = await engineStatus(token); engine = s ? Boolean(s.offline) : null; } catch (_) { /* engine not reachable */ }
  try { const d = desktop(); if (d && d.getPrivacy) { const p = await d.getPrivacy(); app = p && !p.error ? Boolean(p.offline) : null; } } catch (_) { /* browser */ }
  if (engine === true && app === false) { try { await desktop().setOffline(true); app = true; } catch (_) { /* keep */ } }
  if (app === true && engine === false) {
    try {
      // the desktop app sets the engine itself (as the owner of this PC); an older one leaves it to the account
      const r = await desktop().setOffline(true);
      if (r && 'engineError' in r) engine = r.engine === true ? true : engine;
      else { await engineSet(token, true); engine = true; }
    } catch (_) { /* keep */ }
  }
  return { offline: engine === true || app === true, desktop: app, engine };
}

// Returns the new state; throws an OfflineSwitchError when it could not be changed (read the real state with
// readOffline afterwards). In the desktop app, the app's switch sets both: the person at the app owns this PC, so the
// engine accepts it from the app (desktop/engine-offline.js). In a browser, the engine decides: every account may turn
// it on; off is for the administrator and for the account that turned it on.
export async function setOffline(token, enabled) {
  const d = desktop();
  if (d && d.setOffline) {
    const r = await d.setOffline(enabled);
    keepStopped(r);
    if (!r || r.error) throw new OfflineSwitchError('failed', (r && r.error) || 'no answer from the desktop app');
    if (!('engineError' in r)) {
      // an older desktop app (2.1.0 and before) sets only itself: the engine is told by the account, as before
      try {
        await engineSet(token, enabled);
      } catch (e) {
        if (!enabled) await d.setOffline(true); // the engine stays offline, so the app does too ("offline" wins)
        throw e;
      }
    } else if (r.engineError) {
      announce(Boolean(r.offline));
      throw new OfflineSwitchError(r.engineError === 'unreachable' ? 'engine_unreachable' : 'failed', r.engineDetail || r.engineError);
    }
    announce(Boolean(r.offline));
    return Boolean(r.offline);
  }
  const s = await engineSet(token, enabled);
  const offline = s && typeof s.offline === 'boolean' ? s.offline : enabled;
  announce(offline);
  return offline;
}

export function onOfflineChange(cb) {
  const handler = (e) => cb(Boolean(e.detail));
  window.addEventListener(OFFLINE_EVENT, handler);
  return () => window.removeEventListener(OFFLINE_EVENT, handler);
}

// the desktop keeps the last 3000 app rows; one web task alone can make about 300 (MSI 42), so all of them are shown
export async function readNetworkLog(token, limit = 3000) {
  let engine = [];
  let status = null;
  let features = {};
  try {
    const res = await fetch(`/api/v1/privacy/network-log?limit=${limit}`, { headers: auth(token) });
    if (res.ok) { const b = await res.json(); engine = b.entries || []; status = b.status; features = b.features || {}; }
  } catch (_) { /* engine not reachable */ }
  let app = [];
  let appCounts = {};
  const d = desktop();
  if (d && d.getNetworkLog) {
    try { const l = await d.getNetworkLog(limit); if (Array.isArray(l)) app = l; } catch (_) { /* old desktop app */ }
    try { const p = await d.getPrivacy(); appCounts = (p && p.localCounts) || {}; } catch (_) { /* old desktop app */ }
  }
  const entries = [...engine, ...app].sort((a, b) => String(b.time).localeCompare(String(a.time)));
  const local = Object.values({ ...(status ? status.local_requests : {}) }).reduce((a, b) => a + b, 0)
    + Object.values(appCounts).reduce((a, b) => a + b, 0);
  return { entries, status, features, localRequests: local };
}

export async function clearNetworkLog(token) {
  const res = await fetch('/api/v1/privacy/network-log', { method: 'DELETE', headers: auth(token) });
  if (res.status === 403) throw new Error((await res.json().catch(() => ({}))).detail || 'not allowed');
  const d = desktop();
  if (d && d.clearNetworkLog) await d.clearNetworkLog();
}

const COLUMNS = ['time', 'source', 'feature', 'purpose', 'host', 'port', 'method', 'zone', 'outcome', 'bytes_out', 'bytes_in', 'status', 'error'];

export function toCsv(entries) {
  const cell = (v) => {
    let s = v === null || v === undefined ? '' : String(v);
    if (/^[=+\-@]/.test(s)) s = `'${s}`; // a spreadsheet program would read it as a formula
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  return `${[COLUMNS.join(','), ...entries.map((e) => COLUMNS.map((c) => cell(e[c])).join(','))].join('\n')}\n`;
}

export function download(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ---- The privacy switch: the same switch with three levels (utils/privacyLevel.js) --------------------------------
// connected, offline (the fully offline switch above) and confidential. The more private side of app and engine wins.

const LEVEL_EVENT = 'starkllm:privacy-level';
const levelOf = (s) => (s ? (isLevel(s.level) ? s.level : (s.offline ? 'offline' : 'connected')) : null);

function announceLevel(level) {
  window.dispatchEvent(new CustomEvent(LEVEL_EVENT, { detail: level }));
  announce(level !== 'connected'); // the listeners of the fully offline switch
}

async function engineSetLevel(token, level) {
  const res = await fetch('/api/v1/privacy/level', { method: 'PUT', headers: auth(token), body: JSON.stringify({ level }) });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new OfflineSwitchError(res.status === 403 ? 'not_allowed' : 'failed', body.detail || `HTTP ${res.status}`);
  }
  return levelOf(await res.json()) || level;
}

// Reads both sides and makes them equal; returns { level, desktop (level or null), engine (level or null) }.
export async function readLevel(token) {
  let engine = null;
  let app = null;
  const d = desktop();
  try { engine = levelOf(await engineStatus(token)); } catch (_) { /* engine not reachable */ }
  try { if (d && d.getPrivacy) { const p = await d.getPrivacy(); app = p && !p.error ? levelOf(p) : null; } } catch (_) { /* browser */ }
  if (engine && app && engine !== app) {
    const wanted = morePrivate(engine, app);
    try {
      if (d.setPrivacyLevel) {
        // the desktop app sets itself and the engine (as the owner of this PC)
        const r = await d.setPrivacyLevel(wanted);
        if (r && !r.error) { app = levelOf(r) || app; if (r.engineLevel) engine = r.engineLevel; }
      } else {
        // an older desktop app knows only on and off; the engine keeps the level
        if (app === 'connected') { await d.setOffline(true); app = 'offline'; }
        if (rank(engine) < rank(wanted)) engine = await engineSetLevel(token, wanted);
      }
    } catch (_) { /* keep */ }
  }
  return { level: morePrivate(engine || 'connected', app || 'connected'), desktop: app, engine };
}

// Reads the real level and tells every listener (after a change that did not work).
export async function refreshLevel(token) {
  const s = await readLevel(token);
  announceLevel(s.level);
  return s.level;
}

// Returns the new level; throws an OfflineSwitchError when it could not be changed. Whether the user must be asked
// first (a less private level) is the caller's part (components/PrivacySwitch.jsx): this function only sets.
export async function setLevel(token, level) {
  if (!isLevel(level)) throw new OfflineSwitchError('failed', `unknown level: ${level}`);
  const d = desktop();
  if (d && d.setPrivacyLevel) {
    const r = await d.setPrivacyLevel(level);
    keepStopped(r);
    if (!r || r.error) throw new OfflineSwitchError('failed', (r && r.error) || 'no answer from the desktop app');
    const now = levelOf(r) || level;
    announceLevel(now);
    if (r.engineError) throw new OfflineSwitchError(r.engineError === 'unreachable' ? 'engine_unreachable' : 'failed', r.engineDetail || r.engineError);
    return now;
  }
  if (d && d.setOffline) {
    // an older desktop app: it goes on or off, and the engine keeps the level
    if (level !== 'connected') await d.setOffline(true);
    let now;
    try {
      now = await engineSetLevel(token, level);
    } catch (e) {
      if (e.code !== 'not_allowed') throw e;
      await d.setOffline(true); // the engine stays where it is, so the app stays offline too
      throw e;
    }
    if (now === 'connected') await d.setOffline(false);
    announceLevel(now);
    return now;
  }
  const now = await engineSetLevel(token, level);
  announceLevel(now);
  return now;
}

export function onLevelChange(cb) {
  const handler = (e) => cb(e.detail);
  window.addEventListener(LEVEL_EVENT, handler);
  return () => window.removeEventListener(LEVEL_EVENT, handler);
}
