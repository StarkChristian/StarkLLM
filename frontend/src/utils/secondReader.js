// The second reader of letters (backend: services/second_reader*.py), what the inbox and Settings show of it.
// A value of it is only ever a question: it stands here until the user says that it is right.

const FIELD_ORDER = ['amount_due', 'deadlines', 'sender', 'letter_date', 'references'];

// The open questions about a letter, the important ones first; none for a letter that must not be acted on anyway.
export function toCheck(doc) {
  if (!doc || doc.suspicious || doc.replaced) return [];
  const items = doc.facts?.second?.items || [];
  return [...items].sort((a, b) => FIELD_ORDER.indexOf(a.field) - FIELD_ORDER.indexOf(b.field));
}

export const isDay = (item) => item.field === 'letter_date' || item.field === 'deadlines';

// What is sent when the user answers: the second reader's value is right (true), is not right (false)
export function decisionBody(doc, item, correct) {
  return { scope: doc.scope, document_id: doc.id, field: item.field, key: item.key, correct };
}

// "Read again" is offered for letters only, and never for one with signs of a scam or text for an AI (the rules alone
// speak about those)
export function canReadAgain(doc) {
  return Boolean(doc && doc.facts?.letter && !doc.suspicious && !doc.ai_note && !doc.replaced && !(doc.facts.warnings || []).length);
}

// Which sentence Settings shows: a key of STATE_TEXT in components/SecondReaderSettings.jsx
export function stateKey(info) {
  if (!info) return null;
  if (info.mode === 'off') return 'off';
  if (!info.model) return ['small', 'slow', 'memory'].includes(info.reason) ? `no_model_${info.reason}` : 'no_model_none';
  if (info.state === 'slow' || info.state === 'budget') return info.state;
  return 'reading_with';
}
