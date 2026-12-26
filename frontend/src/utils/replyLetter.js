// Reply letters from the inbox (2.8, option 10; backend: services/reply_letters.py). No i18n import here, so the
// node tests can load this file; the labels are in ReplyLetterModal.jsx.

// the kinds of reply letters, in the order the menu shows them
export const REPLY_KINDS = ['cancel', 'objection', 'deferral', 'correction', 'sepa_revoke', 'refuse_consent'];

// The kinds the menu offers for one letter. A rent increase asks for the tenant's consent: the reply refuses it, and
// "object to a notice" or "correct an invoice" do not fit (scenario round 50). Other letters get every kind but that.
export function replyKindsFor(doc) {
  if (doc?.facts?.type?.value === 'rent_increase') return ['refuse_consent', 'cancel', 'deferral', 'sepa_revoke'];
  return REPLY_KINDS.filter((k) => k !== 'refuse_consent');
}

// The dialog starts afresh for every letter: opened on a second letter, it showed the draft and deadlines of the first
// one under the new file name (scenario round 50). The inbox gives the dialog this key.
export function replyModalKey(doc) {
  return doc ? `${doc.scope}-${doc.id}` : 'none';
}

// What the inbox offers for a document: 'scam' (signs of a scam: a warning, never a reply letter), 'reply' (the
// action) or null (no letter: a note, a table, a book). A note to AI assistants or hidden text alone still gets the
// action; the draft is then written in careful mode (see cautionView).
export function replyActionFor(doc) {
  if (!doc) return null;
  const warnings = doc.facts?.warnings || [];
  if (warnings.includes('scam_signs')) return 'scam';
  if (doc.read_by_model?.all) return null; // only an AI model read it: no facts a letter could be written from
  if (!doc.facts?.letter && warnings.length === 0) return null;
  return 'reply';
}

// The caution above a careful draft (a letter with a note to AI assistants or hidden text): written by the engine in
// the letter's language, with the prefilled facts to check. null for an ordinary draft.
export function cautionView(draft) {
  const c = draft?.caution;
  if (!draft?.careful || !c || !c.text) return null;
  return { lang: draft.language || 'en', text: c.text, label: c.label || 'Please check', items: [...(c.items || [])] };
}

// The draft for the existing Word and PDF exports: one plain-text part (its lines are kept as they are), named after
// the subject of the letter.
export function letterExport(text, subject, label) {
  return {
    title: String(subject || '').replace(/\s+/g, ' ').trim() || 'StarkLLM',
    items: [{ role: 'user', content: String(text || '').replace(/\r\n/g, '\n').replace(/\s+$/, ''), time: '', sources: [] }],
    words: { user: label, assistant: label },
  };
}

// The deadlines of the draft view, nearest first; each keeps the sentence and page it was read from. An empty list
// means the letter states no deadline: the view then says "Please check the deadline" and never makes one up.
export function shownDeadlines(draft) {
  return [...(draft?.deadlines || [])].sort((a, b) => String(a.date || '9999').localeCompare(String(b.date || '9999')));
}

// The amounts the inbox shows for a letter (at most three, those without a role): the one that belongs to the payment
// date or deadline comes first (what is due, like reply_letters._main_amount), then the others in the order of the
// letter. Without it, a policy's cover limits stood before the 446.40 to pay.
export function dueAmounts(facts, limit = 3) {
  const due = (facts?.amounts || []).filter((a) => !a.role);
  const owed = (facts?.dates || []).filter((d) => (d.kind === 'payment' || d.kind === 'deadline') && d.amount)
    .map((d) => due.find((a) => a.value === d.amount)).find(Boolean);
  return (owed ? [owed, ...due.filter((a) => a !== owed)] : due).slice(0, limit);
}

// The profile is complete when a letter can carry the user's name and address.
export function profileComplete(p) {
  return Boolean(p && String(p.full_name || '').trim() && String(p.street || '').trim() && String(p.city || '').trim());
}

// The languages a reply can be written in (services/reply_letters.py, LANGS); '' is the language of the letter. Ordered by
// total number of speakers, like every language list of the app (owner's rule of 2 Dec 2026; i18n/locales.js languageList).
export const REPLY_LANGUAGES = ['', 'en', 'zh', 'hi', 'es', 'ar', 'fr', 'pt', 'ru', 'id', 'de', 'ja', 'tr', 'fa', 'it'];
// What the engine is asked for: the choice only when there is one.
export const draftRequest = (doc, kind, uiLanguage, chosen) => ({
  scope: doc.scope, document_id: doc.id, kind, ui_language: uiLanguage, ...(chosen && REPLY_LANGUAGES.includes(chosen) ? { language: chosen } : {}),
});

// The direction a letter in this language is written in (Persian and Arabic drafts, S18).
export const letterDirection = (lang) => (['fa', 'ar', 'he', 'ur'].includes(String(lang || '').slice(0, 2)) ? 'rtl' : 'ltr');
