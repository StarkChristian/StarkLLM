// Hints before deadlines (docs/design/proactive.md, section 4; backend: services/hints_service.py). No i18n import
// here, so the node tests can load this file: the translator is handed over.
// A hint is always an offer: "can be prepared", never "will be sent".

export const hintName = (h) => h?.title || h?.sender || h?.filename || '';

// The sentence of a hint, in the UI language: t is the translator (handed over, so this file needs no i18n import);
// date and when are already in the UI's calendar and language. '' for a kind this version does not know.
export function hintSentence(h, t, date, when) {
  const p = { name: hintName(h), date, when };
  switch (h?.kind) {
    case 'notice_ahead': return t('The last day to give notice to {name} is {date} ({when}).', p);
    case 'objection_ahead': return t('The last day to object to the letter from {name} is {date} ({when}).', p);
    case 'payment_ahead': return t('A payment to {name} is due on {date} ({when}).', p);
    case 'appointment_ahead': return t('You have an appointment with {name} on {date} ({when}).', p);
    case 'overdue': return t('A deadline from {name} has passed: {date} ({when}).', p);
    default: return '';
  }
}

// What a hint offers, by the reply letter it can prepare: [the line, the button], or null
export function hintOffer(action, t) {
  if (action === 'cancel') return [t('A cancellation letter can be prepared from this letter.'), t('Prepare cancellation letter')];
  if (action === 'objection') return [t('An objection letter can be prepared from this letter.'), t('Prepare objection letter')];
  return null;
}

// The letter the reply dialog is opened for: the dialog reads scope and id (utils/replyLetter.js draftRequest)
export function hintLetter(h) {
  const s = h?.source || {};
  return { scope: s.scope, id: s.document_id, workspace_id: s.workspace_id, filename: s.filename || h?.filename, title: h?.title };
}

// What "Open the letter" hands to the page's onOpen (Inbox openDeadline / Dashboard openDoc read these fields)
export function hintOpen(h) {
  const s = h?.source || {};
  return { scope: s.scope, document_id: s.document_id, id: s.document_id, workspace_id: s.workspace_id, page: s.page, text: h?.text };
}

// The key under which the hints of a deadline were turned off ("Not for this letter"), or null. The choice may be
// stored under an older key of the deadline (keys).
export function hintsOffKey(d, offKeys) {
  const off = new Set(offKeys || []);
  return [d.key, ...(d.keys || [])].find((k) => off.has(k)) || null;
}

// the body of PUT /api/v1/hints/state that turns the hints of that deadline back on
export const hintsBackOn = (key) => ({ deadline_key: key, kind: '*', stage: null, state: 'clear' });

// the body of PUT /api/v1/hints/state
export const hintChoice = (h, state) => ({ deadline_key: h.deadline_key, kind: h.kind, stage: h.stage, state });

