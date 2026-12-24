// "+" > "From my documents" (components/DocPicker.jsx): the user picks letters that are already in the workspace and
// attaches them to the next question, like an upload (2.9.0-beta.2 test: a letter already there could not be attached,
// uploading it again was refused as a duplicate). The chat request sends their ids as attached_document_ids; the
// server counts them like an upload of this chat (backend services/picked_documents.py). Pure, no React: node tests it
// (tests/docPicker.test.mjs).

export const MAX_PICKED = 5;

// lower case, no accents, Arabic/Persian letter forms made one, so "Stromrechnung" finds "stromrechnung-2026.pdf",
// "facture" finds "Facturé" and a Persian search finds a name typed with the Arabic keyboard
export function fold(text) {
  return String(text || '')
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/\u0643/g, '\u06a9').replace(/[\u064a\u0649]/g, '\u06cc').replace(/\u0629/g, '\u0647')
    .replace(/[\u0623\u0625\u0622]/g, '\u0627').replace(/[\u200c\u0640]/g, '')
    .replace(/ß/g, 'ss');
}

// the documents that can be attached: read (indexed), newest first; info: { [id]: { sender, date } } from the inbox
// (where StarkLLM found them); every word of the search must be in the file name, the sender or the date
export function pickable(docs, query = '', info = {}) {
  const words = fold(query).split(/[\s_.,;:/\\-]+/).filter(Boolean);
  return (docs || [])
    .filter((d) => d && Number.isInteger(d.id) && d.status === 'indexed' && d.filename)
    .filter((d) => {
      if (!words.length) return true;
      const i = info[d.id] || {};
      const hay = fold([d.filename, d.title, i.sender, i.date, d.parent_name].filter(Boolean).join(' '));
      return words.every((w) => hay.includes(w));
    })
    .sort((a, b) => String(b.created_at || '').localeCompare(String(a.created_at || '')));
}

// the inbox (GET /dashboard/inbox) -> { [id]: { sender, date } } of the documents of one workspace
export function inboxInfo(inbox, workspaceId) {
  const out = {};
  for (const d of (inbox && inbox.documents) || []) {
    if (!d || d.scope !== 'ws' || d.workspace_id !== workspaceId) continue;
    const f = d.facts || {};
    const sender = f.sender && f.sender.value;
    const date = f.date && f.date.value;
    if (sender || date) out[d.id] = { sender: sender || '', date: date || '' };
  }
  return out;
}

// a click, Space or Enter on a row: picked or not; never more than MAX_PICKED
export function toggle(picked, id) {
  const now = picked || [];
  if (now.includes(id)) return now.filter((x) => x !== id);
  return now.length >= MAX_PICKED ? now : [...now, id];
}

// the arrow keys, Home and End in the list: the index of the row that gets the focus (or null: not our key)
export function moveIndex(key, index, count) {
  if (!count) return null;
  if (key === 'ArrowDown') return Math.min(count - 1, index + 1);
  if (key === 'ArrowUp') return Math.max(0, index - 1);
  if (key === 'Home') return 0;
  if (key === 'End') return count - 1;
  return null;
}

// the letters the user attached from the documents since the chat's last answer (the lines App.jsx adds with
// pickedDocId); they go with the next question only
export function pickedDocIds(messages) {
  const ids = [];
  for (let i = (messages || []).length - 1; i >= 0; i--) {
    const m = messages[i] || {};
    if (m.role === 'assistant' && !m.greeting) break;
    if (Number.isInteger(m.pickedDocId) && !ids.includes(m.pickedDocId)) ids.push(m.pickedDocId);
  }
  return ids.reverse().slice(-MAX_PICKED);
}

// once the question is sent, the line of an attached letter keeps its words but loses "Remove"
export function sentPick(m) {
  return m && Number.isInteger(m.pickedDocId) && !m.pickedSent ? { ...m, pickedSent: true } : m;
}
