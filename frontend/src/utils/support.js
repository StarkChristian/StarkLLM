// Lucy's answers and the support / suggestion form of the help (2.8.1): the calls to the engine and the small rules the
// components use. No translation here (node tests import this file); the texts are in components/HelpAsk.jsx and
// components/SupportForm.jsx.
//
// Lucy: utils/help.js finds the sections of the help that answer a question (lucyFind); the engine's local model may
// put them into a short answer (POST /api/v1/help/answer, backend/app/api/help.py: the model of this PC only, never
// one that runs elsewhere). It answers NO_ANSWER when the sections do not answer the question.
// Support: POST /api/v1/help/support sends exactly the payload the form showed (utils/help.js, supportRequest), through
// the engine's network layer: recorded in Settings > Privacy & network, refused in Offline and Confidential.
import { DIAGNOSTIC_KEYS } from './help.js';

export const NO_ANSWER = 'NO_ANSWER';

const auth = (token) => ({ Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' });

/** The model said the help does not answer it (also while it is still writing the word). */
export function isNoAnswer(text) {
  const t = String(text || '').trim().toUpperCase().replace(/[\s"'.]+/g, '_').replace(/^_+|_+$/g, '');
  return !t || t.includes(NO_ANSWER) || NO_ANSWER.startsWith(t);
}

/**
 * What Lucy shows: { kind: 'answer', text, passages } (the model's answer, with the sections it comes from),
 * { kind: 'passages', ... } (no answer from the model: the sections themselves) or { kind: 'none' } (the help has
 * nothing; the support form is offered).
 */
export function answerState(find, modelText = '') {
  const passages = find?.passages || [];
  // "Who made you?": the help has no section for it, the engine answers from the facts of the app
  if (find && !find.found && !passages.length && !isNoAnswer(modelText)) return { kind: 'answer', text: String(modelText).trim(), passages };
  if (!find?.found || !passages.length) return { kind: 'none', text: '', passages };
  if (isNoAnswer(modelText)) return { kind: 'passages', text: '', passages };
  return { kind: 'answer', text: String(modelText).trim(), passages };
}

/** The technical details as rows of the form (the ones that have a value, in the order the engine accepts them). */
export function diagnosticsList(diagnostics) {
  return DIAGNOSTIC_KEYS.filter((k) => diagnostics && diagnostics[k] !== undefined && diagnostics[k] !== null && diagnostics[k] !== '')
    .map((key) => ({ key, value: diagnostics[key] }));
}

/** The technical details the user may add (off by default): version, system, app or browser, language, mode, model. */
export async function gatherDiagnostics(token, { level = '', language = '' } = {}) {
  const out = { app_version: '', platform: '', desktop_app: false, ui_language: language, privacy_level: level, model: '' };
  try {
    const r = await fetch('/api/v1/version');
    if (r.ok) out.app_version = String((await r.json()).version || '');
  } catch (_) { /* engine not reachable */ }
  try {
    const r = await fetch('/api/v1/auth/me', { headers: auth(token) });
    if (r.ok) out.model = String((await r.json()).default_model || '');
  } catch (_) { /* not signed in */ }
  const nav = typeof navigator !== 'undefined' ? navigator : {};
  out.platform = String(nav.userAgentData?.platform || nav.platform || '').slice(0, 60);
  out.desktop_app = typeof window !== 'undefined' && Boolean(window.starkllmDesktop);
  return out;
}

/**
 * Lucy's short answer from the local model, streamed into onText(textSoFar). Resolves to the whole text, or '' when
 * the engine has no model on this PC for it (the sections are then shown as they are).
 */
export async function askLocalModel(token, { question, passages, language, signal, onText = () => {} }) {
  let res;
  try {
    res = await fetch('/api/v1/help/answer', {
      method: 'POST', headers: auth(token), signal,
      body: JSON.stringify({ question, language, passages: passages.map(({ topic, title, text }) => ({ topic, title, text })) }),
    });
  } catch (_) {
    return '';
  }
  if (!res.ok || !res.body) return '';
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let text = '';
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    text += decoder.decode(value, { stream: true });
    onText(text);
  }
  return text;
}

/**
 * Sends the question or suggestion. Returns { ok: true } or { ok: false, error } with error one of offline,
 * confidential, wait (one message every 30 seconds), busy (the website's limit), invalid, unreachable, failed.
 */
export async function sendSupport(token, payload) {
  let res;
  try {
    res = await fetch('/api/v1/help/support', { method: 'POST', headers: auth(token), body: JSON.stringify(payload) });
  } catch (_) {
    return { ok: false, error: 'unreachable' };
  }
  if (res.ok) return { ok: true };
  const body = await res.json().catch(() => ({}));
  const detail = typeof body.detail === 'string' ? body.detail : '';
  if (res.status === 409) return { ok: false, error: detail === 'confidential' ? 'confidential' : 'offline' };
  if (res.status === 429) return { ok: false, error: detail === 'wait' ? 'wait' : 'busy' };
  if (res.status === 422) return { ok: false, error: 'invalid' };
  return { ok: false, error: detail === 'unreachable' ? 'unreachable' : 'failed' };
}
