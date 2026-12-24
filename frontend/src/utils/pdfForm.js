// The boxes of a PDF form in the document viewer and "What do I put here?" (docs/design/pdf-forms.md, part 1).
// The engine reads the form (services/pdf_form.py) and explains one box with the model of this PC
// (services/form_explain.py). Nothing is written into the form.
import { t } from '../i18n';

// What kind of box it is, in the user's language.
export function kindText(kind) {
  switch (kind) {
    case 'check': return t('Box to tick');
    case 'radio': return t('One choice of several');
    case 'choice': return t('List to choose from');
    case 'signature': return t('Signature');
    default: return t('Box to write in');
  }
}

// The label of a box; marked when the form's help text and the printed text do not match.
export function fieldLabel(field) {
  const label = String(field?.label || '');
  return field?.label_unsure ? `${label} ${t('(label uncertain)')}` : label;
}

// The boxes worth listing: a push button (print, reset, send) asks nothing of the user.
export function listedFields(form) {
  return (form?.fields || []).filter((f) => f && f.kind !== 'button');
}

// What the viewer says above the list, or null: a form that cannot be read here, or one read in part.
export function formNote(form, count) {
  if (form?.unsupported === 'xfa') return t('This form cannot be read here. Please open it in a PDF program.');
  if (form?.unsupported === 'password') return t('This PDF has a password. Its boxes cannot be read.');
  if (form?.left_out) return t('Only the first {count} boxes are shown.', { count });
  return null;
}

// The body of POST .../form/explain: always the model of this PC.
export function explainRequest({ fieldId, question, model, language }) {
  const body = { field_id: String(fieldId), provider: 'ollama' };
  const asked = String(question || '').trim();
  if (asked) body.question = asked.slice(0, 1000);
  if (model) body.model = model;
  if (language) body.language = language;
  return body;
}

export function formUrl(workspaceId, documentId) {
  return `/api/v1/documents/${workspaceId}/documents/${documentId}/form`;
}
