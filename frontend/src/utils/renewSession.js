// A restored backup ends the session of this window: the account in the backup has another password. On the person's own
// PC the desktop app gets a new session for the account "local" while it has no password (desktop/main.js,
// renewLocalSession; the engine decides). Everybody else signs in, and the sign-in page says with what.
import { isolate } from './bidi';
import { t } from '../i18n';

const RESTORED = 'starkllm_restored';
const LOCAL_PASSWORD_COMMAND = 'docker compose exec backend python -m app.local_password';
const asking = new Map();    // the refused session -> the answer that is still to come
const given = new Set();     // sessions from here: when one of them is refused too, the person signs in

const desktopApp = () => (typeof window === 'undefined' ? null : window.starkllmDesktop);

// A new session for the one the engine refused, or null. byHand: the person pressed the button.
export async function renewSession(refused, { desktop = desktopApp(), byHand = false } = {}) {
  if (!refused || !desktop?.renewSession || (given.has(refused) && !byHand)) return null;
  if (!asking.has(refused)) {
    asking.set(refused, Promise.resolve().then(() => desktop.renewSession(refused)).then((r) => r?.token || null, () => null));
  }
  const token = await asking.get(refused);
  if (token) given.add(token);
  else asking.delete(refused);       // asked again the next time
  return token;
}

async function refusedByEngine(token, fetchImpl) {
  const res = await fetchImpl('/api/v1/auth/me', { headers: { Authorization: `Bearer ${token}` } });
  if (res.status !== 401 && !res.ok) throw new Error(`HTTP ${res.status}`);
  return res.status === 401;
}

// "Continue on this PC": a session that works, or null.
export async function continueOnThisPc(token, { desktop, fetchImpl = fetch } = {}) {
  try {
    return (await refusedByEngine(token, fetchImpl)) ? await renewSession(token, { desktop, byHand: true }) : token;
  } catch {
    return null;
  }
}

// Right after a restore: the session that works from now on. Without one, the sign-in page tells what to do.
export async function sessionAfterRestore(token, { desktop, fetchImpl = fetch } = {}) {
  try {
    if (!(await refusedByEngine(token, fetchImpl))) return token;
  } catch {
    return token;                    // not known: the page finds out after it was loaded again
  }
  const next = await renewSession(token, { desktop });
  try {
    if (next) localStorage.setItem('token', next);
    else sessionStorage.setItem(RESTORED, '1');
  } catch { /* no storage */ }
  return next || token;
}

export function restoredNotice(desktop = desktopApp()) {
  try { if (!sessionStorage.getItem(RESTORED)) return ''; } catch { return ''; }
  const first = t('The backup is restored. Please sign in with the name and password from the backup.');
  return first + ' ' + (desktop
    ? t('If you never chose a password, please close StarkLLM completely and open it again.')
    : t('If the account “local” in the backup has no password yet, please set one first.') + ' '
      + t('Without the desktop app, use this command: {command}', { command: isolate(LOCAL_PASSWORD_COMMAND) }));
}

export function forgetRestored() {
  try { sessionStorage.removeItem(RESTORED); } catch { /* no storage */ }
}
