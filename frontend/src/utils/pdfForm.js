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

// What the viewer says about a box whose text speaks to an AI system (the engine leaves that text out of the
// explanation, services/form_explain.py), or null.
export function aiTextNote(field) {
  return field?.speaks_to_ai ? t('This box has text meant for an AI assistant. A real form does not need that, so it is left out of the explanation. If in doubt, ask the office that sent the form.') : null;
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

// ---- Filling in (docs/design/pdf-forms.md, part 2) -------------------------------------------------------------

// One row per box that can be written, in the order of the form; the buttons of a radio group share one row, and so
// do the small boxes that take one value a character each ("IBAN" in 22 boxes: the engine's proposals say `group`).
// A proposal (from the user's memory) is put in only when it needs no check; a personal number waits for "Use".
export function fillRows(fields, proposals) {
  const byId = new Map((proposals || []).map((p) => [p.id, p]));
  const rows = [];
  const groups = new Map();
  const splits = new Map();
  for (const f of listedFields({ fields })) {
    if (f.kind === 'signature' || f.read_only) continue;
    const p = byId.get(f.id);
    if (f.kind === 'text' && p?.group) {
      const row = splits.get(p.group);
      if (row) {
        row.members.push(f.id);
        row.memberOriginals.push(f.value || '');
        row.original += f.value || '';
        row.proposal.value = row.proposal.value && p.value ? row.proposal.value + p.value : null;
        continue;
      }
      // the label without the number of the first box ("IBAN Ziffer 1" -> "IBAN Ziffer"); no length limit of one box
      const label = String(f.label || '').replace(/\s*\d+\.?(?=\s|$)/g, '').trim() || f.label;
      const created = { id: f.id, field: { ...f, label, max_len: null }, options: [], original: f.value || '',
        members: [f.id], memberOriginals: [f.value || ''], proposal: { ...p, value: p.value || null } };
      splits.set(p.group, created);
      rows.push(created);
      continue;
    }
    if (f.kind === 'radio') {
      const row = groups.get(f.name);
      if (row) {
        if (f.option) row.options.push(f.option);
        if (f.value) row.original = f.value;
        continue;
      }
      const created = { id: f.id, field: f, options: f.option ? [f.option] : [], original: f.value || '', proposal: null };
      groups.set(f.name, created);
      rows.push(created);
      continue;
    }
    const original = f.kind === 'check' ? Boolean(f.value) : f.value || '';
    rows.push({ id: f.id, field: f, options: f.options || [], original, proposal: byId.get(f.id) || null });
  }
  return rows;
}

// The value a row starts with: what the form holds, else a proposal that needs no check.
export function startValue(row) {
  const p = row.proposal;
  if (row.original !== '' && row.original !== false) return row.original;
  if (p && p.value && !p.check) return p.value;
  return row.original;
}

// The body of POST .../form/fill: only the boxes whose value differs from what the form holds.
export function fillRequest(rows, values) {
  const out = {};
  for (const row of rows) {
    const value = values[row.id];
    if (value === undefined) continue;
    if (row.members) {
      // one character to a box, without spaces; too long for the boxes: nothing is written, the row says so
      if (splitTooLong(row, value)) continue;
      const chars = String(value).replace(/\s/g, '');
      row.members.forEach((id, n) => { if ((chars[n] || '') !== row.memberOriginals[n]) out[id] = chars[n] || ''; });
    } else if (row.field.kind === 'check') {
      if (Boolean(value) !== Boolean(row.original)) out[row.id] = Boolean(value);
    } else if (String(value) !== String(row.original)) {
      out[row.id] = String(value);
    }
  }
  return { values: out };
}

// How many characters the input of a box takes. A box of single cells (comb) gets room for the two dots of a date:
// "01.02.2027" fits "Tag | Monat | Jahr" in 8 cells, and the engine writes its digits only (pdf_form_write.for_box).
// Cutting what is typed at the number of cells would lose the end of the year.
export function inputLimit(field) {
  if (!field?.max_len) return 500;
  return field.comb ? field.max_len + 2 : field.max_len;
}

// A row of one-character boxes whose value has more characters (without spaces) than there are boxes.
export function splitTooLong(row, value) {
  return Boolean(row?.members) && String(value ?? '').replace(/\s/g, '').length > row.members.length;
}

// Why a box was not written, in plain words.
export function skipText(reason) {
  switch (reason) {
    case 'never': return t('StarkLLM never fills in this box.');
    case 'read_only': return t('Filled in by the office');
    case 'not_an_option': return t('This is not one of the choices.');
    case 'too_long': return t('Too long for this box.');
    case 'letters': return t('This form cannot take these letters.');
    default: return t('This box could not be filled in.');
  }
}

// The pages that have a box to write in, from 1, in order: the preview can show each of them.
export function formPages(rows) {
  return [...new Set((rows || []).map((r) => Number(r.field?.page) || 1))].sort((a, b) => a - b);
}

// The body of POST .../form/preview: the same values as for saving, and the page to draw.
export function previewRequest(rows, values, page) {
  return { ...fillRequest(rows, values), page: Number(page) || 1 };
}

// Which document the viewer shows: the filled copy once the user opened it from the fill list (from its first page),
// else the document it was opened with.
export function viewerDocument({ openedId, documentId, initialPage }) {
  if (openedId) return { id: openedId, page: 1 };
  return { id: documentId, page: initialPage || 1 };
}

// "Remember for the next form": the lines the engine offers after saving (backend pdf_form_fill.remember_lines),
// all ticked at first. Only the ticked ones become memories, each through the memory route, on the user's click.
export function rememberStart(lines) {
  return Object.fromEntries((lines || []).map((l) => [l.id, true]));
}

export function rememberBodies(lines, ticked) {
  return (lines || []).filter((l) => ticked?.[l.id] && l.text).map((l) => ({ content: l.text }));
}

// The values after new proposals came (the model's guess for unknown boxes, asked after the first ones): a box the
// user changed keeps what they typed; every other box starts again from its row.
export function nextValues(prev, oldRows, newRows) {
  const before = new Map((oldRows || []).map((r) => [r.id, r]));
  return Object.fromEntries((newRows || []).map((r) => {
    const old = before.get(r.id);
    const touched = old && prev && r.id in prev && prev[r.id] !== startValue(old);
    return [r.id, touched ? prev[r.id] : startValue(r)];
  }));
}

// Whether to ask the model of this computer about the boxes the rules do not know: only with memory on (a value can
// only come from there) and when there is such a box to write in.
export function shouldGuess(data, fields) {
  if (!data?.memory) return false;
  const text = new Set((fields || []).filter((f) => f.kind === 'text').map((f) => f.id));
  return (data.proposals || []).some((p) => !p.kind && text.has(p.id));
}

// ---- Printing (docs/design/pdf-forms.md, part 2: "offers to print it") ----------------------------------------
// The app prints pictures of the pages with the values the user sees, drawn by the engine from a copy it keeps in
// memory (POST .../form/preview with for_print). The pictures stay in this window's memory: no file is written.
export const MAX_PRINT_PAGES = 50;

export function printPages(count) {
  const n = Math.min(Math.max(0, Math.floor(Number(count) || 0)), MAX_PRINT_PAGES);
  return Array.from({ length: n }, (_, i) => i + 1);
}

export function printRequest(rows, values, page) {
  return { ...previewRequest(rows, values, page), for_print: true };
}

const escHtml = (s) => String(s ?? '').replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch]);

// The page to print: one picture per sheet, as large as the sheet allows, nothing else on it.
export function printableForm(urls, title) {
  const pages = (urls || []).map((u) => `<img src="${escHtml(u)}" alt="">`).join('');
  return '<!DOCTYPE html><html><head><meta charset="utf-8">'
    + `<title>${escHtml(title || 'Form')}</title>`
    + '<style>@page{margin:0}html,body{margin:0;padding:0;background:#fff}'
    + 'img{display:block;width:100vw;height:100vh;object-fit:contain;break-after:page;page-break-after:always}'
    + 'img:last-child{break-after:auto;page-break-after:auto}</style>'
    + `</head><body>${pages}</body></html>`;
}
